"""
Asifah Analytics — Europe Backend v2
JUne 24, 2026

European Conflict Probability Dashboard Backend
Targets: Greenland, Ukraine, Russia, Poland

Architecture modeled on Middle East backend (app.py v2.2.0)
Adapted for European geopolitical monitoring with:
  - European source weights (Meduza, Ukrainska Pravda, Le Monde, etc.)
  - GDELT languages: English, Russian, French, Ukrainian
  - European Reddit subreddits
  - European NOTAM monitoring (FAA NOTAM API)
  - European flight disruption tracking
  - Military posture integration hooks

v1.1.0 — Added in-memory response caching + background refresh thread
  - All threat/NOTAM/flight data cached in memory with 4-hour TTL
  - Background thread refreshes all caches every 4 hours automatically
  - Normal page loads return cached data in <100ms
  - Force fresh scan with ?force=true query parameter
  - /api/europe/dashboard endpoint returns all 4 country scores in one call

© 2026 Asifah Analytics. All rights reserved.
"""

from flask import Flask, jsonify, request
from flask_cors import cross_origin   # CORS headers are set in the after_request hook
import requests
from datetime import datetime, timezone
import os
import time
import re
import math
import xml.etree.ElementTree as ET
import threading
import json
import gc

# ── v1.10.1 (Nov 5 2026, source census): lenient feed parsing ──
# Nasha Niva and Zviazda failed on a stray control character / bare '&';
# these tolerate a BOM or blank line before <?xml, control characters and
# bare ampersands. An HTML block page still fails, as it should.
_BAD_XML_CHARS = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')
_BARE_AMP = re.compile(r'&(?!#?[A-Za-z0-9]+;)')


def _lenient_root(content):
    try:
        return ET.fromstring(content)
    except ET.ParseError:
        text = content.decode('utf-8', 'replace') if isinstance(content, bytes) else content
        text = _BAD_XML_CHARS.sub('', text.lstrip('\ufeff \r\n\t'))
        text = _BARE_AMP.sub('&amp;', text)
        return ET.fromstring(text.encode('utf-8'))


try:
    from telegram_signals_europe import fetch_europe_telegram_signals
    TELEGRAM_AVAILABLE = True
    print("[Europe Backend] ✅ Telegram signals available")
except ImportError:
    TELEGRAM_AVAILABLE = False
    print("[Europe Backend] ⚠️ Telegram signals not available")

# Ukraine humanitarian data module (DTM API + ReliefWeb + OCHA)
try:
    from ukraine_humanitarian import register_ukraine_humanitarian_endpoints
    UKRAINE_HUMANITARIAN_AVAILABLE = True
    print("[Europe Backend] ✅ Ukraine humanitarian module loaded")
except ImportError:
    UKRAINE_HUMANITARIAN_AVAILABLE = False
    print("[Europe Backend] ⚠️ Ukraine humanitarian module not available")

# Greenland sovereignty rhetoric tracker
try:
    from rhetoric_tracker_greenland import register_greenland_rhetoric_routes
    GREENLAND_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Greenland rhetoric tracker loaded")
except ImportError:
    GREENLAND_RHETORIC_AVAILABLE = False
    print("[Europe Backend] ⚠️ Greenland rhetoric tracker not available")

# Cyprus division-pressure rhetoric tracker (Dial 2 - inverted, vectored: turkey_posture,
# trnc_politics, green_line, eez_maritime, settlement_track). Emits spoke:turkey:cyprus
# fingerprint for the Turkey hub-and-spoke layer.
try:
    from rhetoric_tracker_cyprus import register_cyprus_rhetoric_endpoints
    CYPRUS_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Cyprus rhetoric tracker loaded")
except ImportError as e:
    CYPRUS_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Cyprus rhetoric tracker not available: {e}")

# Azerbaijan rhetoric tracker (v1.0 -- Jun 28, 2026 -- four-wheel agent tracker)
try:
    from rhetoric_tracker_azerbaijan import register_azerbaijan_rhetoric_endpoints
    AZERBAIJAN_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Azerbaijan rhetoric tracker loaded")
except ImportError as e:
    AZERBAIJAN_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Azerbaijan rhetoric tracker not available: {e}")

# Greece rhetoric tracker (v1.0 -- Jun 28, 2026 -- 6-vector anchored-frontline spoke)
try:
    from rhetoric_tracker_greece import register_greece_rhetoric_endpoints
    GREECE_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Greece rhetoric tracker loaded")
except ImportError as e:
    GREECE_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Greece rhetoric tracker not available: {e}")

# Greece migration pressure (sensor) -- UNHCR ODP arrivals + static fallback
try:
    from greece_migration import register_greece_migration_endpoints
    GREECE_MIGRATION_AVAILABLE = True
    print("[Europe Backend] ✅ Greece migration module loaded")
except ImportError as e:
    GREECE_MIGRATION_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Greece migration module not available: {e}")

# Poland refugee tracker (sensor) -- UNHCR RDF annual + Eurostat monthly TPD
try:
    from poland_refugee_tracker import register_poland_refugee_endpoints
    POLAND_REFUGEES_AVAILABLE = True
    print("[Europe Backend] ✅ Poland refugee tracker module loaded")
except ImportError as e:
    POLAND_REFUGEES_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Poland refugee tracker not available: {e}")

# Moldova refugee tracker (sensor) -- DUAL-READ: UKR->MDA inflow (UNHCR+Eurostat)
# + MDA emigration/remittance outflow (UNHCR + World Bank). Bidirectional
# migration model (Syria/Lebanon/Sudan/Cuba family).
try:
    from moldova_refugee_tracker import register_moldova_refugee_endpoints
    MOLDOVA_REFUGEES_AVAILABLE = True
    print("[Europe Backend] ✅ Moldova refugee tracker module loaded")
except ImportError as e:
    MOLDOVA_REFUGEES_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Moldova refugee tracker not available: {e}")

# Russia rhetoric tracker + signals interpreter
try:
    from rhetoric_tracker_russia import (
        register_russia_rhetoric_endpoints,
        start_background_refresh as start_russia_rhetoric_refresh,
    )
    from russia_signal_interpreter import interpret_signals as russia_interpret_signals
    RUSSIA_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Russia rhetoric tracker loaded")
except ImportError:
    RUSSIA_RHETORIC_AVAILABLE = False
    print("[Europe Backend] ⚠️ Russia rhetoric tracker not available")

# Belarus rhetoric tracker + signals interpreter
try:
    from rhetoric_tracker_belarus import (
        register_belarus_rhetoric_endpoints,
        start_background_refresh as start_belarus_rhetoric_refresh,
    )
    from belarus_signal_interpreter import interpret_signals as belarus_interpret_signals
    BELARUS_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Belarus rhetoric tracker loaded")
except ImportError as e:
    BELARUS_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Belarus rhetoric tracker not available: {e}")

# Ukraine rhetoric tracker + signals interpreter
try:
    from rhetoric_tracker_ukraine import (
        register_ukraine_rhetoric_endpoints,
        start_background_refresh as start_ukraine_rhetoric_refresh,
    )
    from ukraine_signal_interpreter import interpret_signals as ukraine_interpret_signals
    UKRAINE_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Ukraine rhetoric tracker loaded")
except ImportError as e:
    UKRAINE_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Ukraine rhetoric tracker not available: {e}")

# Armenia rhetoric tracker + signals interpreter (v1.0 -- Jul 12, 2026)
# Multi-vector hybrid (Ukraine model): TRIPP corridor vector (portable
# corridor family #1), treaty/referendum track, Russia interference tempo,
# westward drift axis, Iran conditional buffer, Turkiye normalization.
# Emits crosstheater:armenia:fingerprint (Russia wheel, tenth rim spoke)
# and spoke:turkey:armenia (Turkey wheel periphery).
try:
    from rhetoric_tracker_armenia import (
        register_armenia_rhetoric_endpoints,
        start_background_refresh as start_armenia_rhetoric_refresh,
    )
    from armenia_signal_interpreter import interpret_signals as armenia_interpret_signals
    ARMENIA_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Armenia rhetoric tracker loaded")
except ImportError as e:
    ARMENIA_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Armenia rhetoric tracker not available: {e}")

# Kazakhstan Multi-Vector Tracker (v1.0 -- Jul 12, 2026)
# Hedging-integrity sensor: Middle Corridor (corridor family #2) / Russia levers /
# China dual-track (elite pull vs street friction) / Jan-2022 domestic pattern class /
# three-pole hedge index / succession / Turkic axis / CONVERGENCE-GATED commodity.
# Emits crosstheater:kazakhstan:fingerprint (Russia wheel) and
# spoke:china:kazakhstan (*** THE FIRST CHINA-WHEEL SPOKE ***).
try:
    from rhetoric_tracker_kazakhstan import (
        register_kazakhstan_rhetoric_endpoints,
        start_background_refresh as start_kazakhstan_rhetoric_refresh,
    )
    from kazakhstan_signal_interpreter import interpret_signals as kazakhstan_interpret_signals
    KAZAKHSTAN_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Kazakhstan multi-vector tracker loaded")
except ImportError as e:
    KAZAKHSTAN_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Kazakhstan multi-vector tracker not available: {e}")

# Moldova capture-vs-anchor tracker (inbound-target node class -- Russia acts
# UPON Moldova: energy blackmail, election interference, Transnistria/Gagauzia).
try:
    from rhetoric_tracker_moldova import (
        register_moldova_rhetoric_endpoints,
        start_background_refresh as start_moldova_rhetoric_refresh,
    )
    from moldova_signal_interpreter import interpret_signals as moldova_interpret_signals
    MOLDOVA_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Moldova capture-vs-anchor tracker loaded")
except ImportError as e:
    MOLDOVA_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Moldova capture-vs-anchor tracker not available: {e}")

# Kazakhstan Financial Pulse (v1.0 -- Jul 12, 2026)
# 4 tiles: Brent (+CPC route-dependency inline) / USD-KZT (inverted polarity) /
# Kazatomprom KAP.IL (uranium chokepoint) / Halyk HSBK.IL (banking integrity)
try:
    from kazakhstan_financial_pulse import (
        register_kazakhstan_financial_endpoints,
        start_background_refresh as start_kz_financial_refresh,
    )
    KZ_FINANCIAL_AVAILABLE = True
    print("[Europe Backend] ✅ Kazakhstan financial pulse loaded")
except ImportError as e:
    KZ_FINANCIAL_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Kazakhstan financial pulse not available: {e}")

# Poland Financial Pulse (v1.0 -- Jul 12, 2026)
# 4 tiles: WIG20 / USD-PLN (inverted) / ATTRITION (PL 10Y yield -> EUAD substitute,
# the debt-financed cost of the armament spiral) / Orlen (post-Russian-gas energy)
try:
    from poland_financial_pulse import (
        register_poland_financial_endpoints,
        start_background_refresh as start_pl_financial_refresh,
    )
    PL_FINANCIAL_AVAILABLE = True
    print("[Europe Backend] ✅ Poland financial pulse loaded")
except ImportError as e:
    PL_FINANCIAL_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Poland financial pulse not available: {e}")

# Poland Consensus Tracker (v1.0 -- Jul 12, 2026)
# Consensus-integrity instrument · domain-split hybrid ladder (kinetic/cyber/
# cognitive) · casualty Black Swan tripwire · corridor family #3 (military_logistics)
# and #4 (instrumentalized_migration, inverted polarity).
# Emits crosstheater:poland:fingerprint with node_class: inbound_target.
try:
    from rhetoric_tracker_poland import (
        register_poland_rhetoric_endpoints,
        start_poland_rhetoric_scanner,
    )
    PL_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Poland consensus tracker loaded")
except ImportError as e:
    PL_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Poland consensus tracker not available: {e}")

# Turkey rhetoric tracker + signals interpreter (v1.0 -- Jun 11, 2026)
# First Asifah SWING-STATE tracker: dual alignment indices (NATO-anchor vs
# strategic-autonomy), Lebanon-vector playbook ladder, mirror-imaging
# friction index. Emits cross-theater fingerprints: turkey_lebanon_vector,
# turkey_israel_friction, turkey_nato_divergence, turkey_east_alignment.
try:
    from rhetoric_tracker_turkey import (
        register_turkey_rhetoric_endpoints,
        start_background_refresh as start_turkey_rhetoric_refresh,
    )
    from turkey_signal_interpreter import interpret_signals as turkey_interpret_signals
    TURKEY_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Turkey rhetoric tracker loaded")
except ImportError as e:
    TURKEY_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Turkey rhetoric tracker not available: {e}")

# Hungary rhetoric tracker + signals interpreter (v1.0 -- May 17, 2026)
# First Asifah tracker for a country undergoing axis reversal (post-Apr 2026 Tisza
# landslide). Emits cross-theater fingerprints: hungary_axis_reversal_active,
# hungary_orban_revival_signal, druzhba_pipeline_status.
try:
    from rhetoric_tracker_hungary import (
        register_hungary_rhetoric_endpoints,
        start_background_refresh as start_hungary_rhetoric_refresh,
    )
    from hungary_signal_interpreter import interpret_signals as hungary_interpret_signals
    HUNGARY_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Hungary rhetoric tracker loaded")
except ImportError as e:
    HUNGARY_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Hungary rhetoric tracker not available: {e}")

# Russia stability index
try:
    from russia_stability import register_russia_stability_endpoints
    RUSSIA_STABILITY_AVAILABLE = True
    print("[Europe Backend] ✅ Russia stability module loaded")
except ImportError as e:
    RUSSIA_STABILITY_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Russia stability not available: {e}")

# Azerbaijan financial pulse
try:
    from azerbaijan_financial_pulse import register_azerbaijan_financial_endpoints
    AZERBAIJAN_PULSE_AVAILABLE = True
    print("[Europe Backend] ✅ Azerbaijan financial pulse module loaded")
except ImportError as e:
    AZERBAIJAN_PULSE_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Azerbaijan financial pulse not available: {e}")

# Greece financial pulse
try:
    from greece_financial_pulse import register_greece_financial_endpoints
    GREECE_PULSE_AVAILABLE = True
    print("[Europe Backend] ✅ Greece financial pulse module loaded")
except ImportError as e:
    GREECE_PULSE_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Greece financial pulse not available: {e}")

# Hungary financial pulse (v1.9.0, Nov 3 2026 -- the stability page's first backend)
try:
    from hungary_financial_pulse import register_hungary_financial_endpoints
    HUNGARY_PULSE_AVAILABLE = True
    print("[Europe Backend] ✅ Hungary financial pulse module loaded")
except ImportError as e:
    HUNGARY_PULSE_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Hungary financial pulse not available: {e}")

# (Dec 23 2026: Romania financial pulse removed -- Rachel's market rule: a market card only where the
#  country moves markets beyond its borders. Romania's gas and grain rows stay in the commodity tracker.)

# UK rhetoric tracker (v1.10.0, Nov 4 2026 night -- first tracker on europe_rhetoric_engine)
try:
    from rhetoric_tracker_uk import register_uk_rhetoric_endpoints
    UK_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ UK rhetoric tracker loaded")
except ImportError as e:
    UK_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ UK rhetoric tracker not available: {e}")

# Romania rhetoric tracker (Dec 23 2026 -- europe_rhetoric_engine; Russia-front build #1)
try:
    from rhetoric_tracker_romania import register_romania_rhetoric_endpoints
    ROMANIA_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Romania rhetoric tracker loaded")
except ImportError as e:
    ROMANIA_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Romania rhetoric tracker not available: {e}")

# Baltics rhetoric tracker (Dec 23 2026 -- europe_rhetoric_engine; Russia-front build #2)
try:
    from rhetoric_tracker_baltics import register_baltics_rhetoric_endpoints
    BALTICS_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Baltics rhetoric tracker loaded")
except ImportError as e:
    BALTICS_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Baltics rhetoric tracker not available: {e}")

# Bulgaria rhetoric tracker (Dec 23 2026 -- europe_rhetoric_engine; Russia-front build #3)
try:
    from rhetoric_tracker_bulgaria import register_bulgaria_rhetoric_endpoints
    BULGARIA_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Bulgaria rhetoric tracker loaded")
except ImportError as e:
    BULGARIA_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Bulgaria rhetoric tracker not available: {e}")

# Finland rhetoric tracker (Dec 24 2026 -- europe_rhetoric_engine; Russia-front build #4)
try:
    from rhetoric_tracker_finland import register_finland_rhetoric_endpoints
    FINLAND_RHETORIC_AVAILABLE = True
    print("[Europe Backend] ✅ Finland rhetoric tracker loaded")
except ImportError as e:
    FINLAND_RHETORIC_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Finland rhetoric tracker not available: {e}")

# UK City of London & financial pulse (v1.9.3, Nov 4 2026 -- uk-stability.html's backend)
try:
    from uk_city_pulse import register_uk_city_endpoints
    UK_CITY_AVAILABLE = True
    print("[Europe Backend] ✅ UK City pulse module loaded")
except ImportError as e:
    UK_CITY_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ UK City pulse not available: {e}")

# v1.0: Europe Regional BLUF Engine
# Synthesizes top_signals[] across Russia + Greenland (and future Ukraine/Hungary/Poland trackers).
# Required for Global Pressure Index downstream consumption.
try:
    from europe_regional_bluf import register_europe_bluf_routes
    EUROPE_BLUF_AVAILABLE = True
    print("[Europe Backend] ✅ Europe regional BLUF loaded")
except Exception as e:
    import traceback
    EUROPE_BLUF_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Europe regional BLUF not available — {type(e).__name__}: {e}")
    print("[Europe Backend] === EUROPE BLUF IMPORT TRACEBACK ===")
    traceback.print_exc()
    print("[Europe Backend] === END EUROPE BLUF IMPORT TRACEBACK ===")

# Europe Actor Matrix v1.0.0 (Nov 3 2026) -- reader only: who is pressing whom, Moscow's fronts side by side
try:
    from europe_actor_matrix import register_europe_actor_matrix
    EUROPE_MATRIX_AVAILABLE = True
    print("[Europe Backend] ✅ Europe actor matrix loaded")
except Exception as e:
    EUROPE_MATRIX_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Europe actor matrix not available — {type(e).__name__}: {e}")

# Weather bundle (replaces 9 frontend open-meteo calls with 1 cached backend call)
try:
    from europe_weather_bundle import (
        register_weather_endpoints,
        start_weather_refresh,
    )
    WEATHER_BUNDLE_AVAILABLE = True
    print("[Europe Backend] ✅ Weather bundle module loaded")
except ImportError as e:
    WEATHER_BUNDLE_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Weather bundle not available: {e}")

# Corridor registry (v1.0.0, Oct 4 2026) -- route integrity as a STATE.
# Lives here because the corridor is physically in Europe's theatre (Odesa,
# Pivdennyi, Novorossiysk, Constanta, Gdansk/Gdynia) and Europe owns the
# Russia + Ukraine trackers. ONE writer; ME and the GPI read the Redis keys.
# Launches with every corridor in 'unknown' -- no leading instrument is wired
# yet, and reporting 'open' because we cannot see is the one failure mode the
# platform exists to prevent. See claude/CORRIDOR_SENSOR_SCOPING.md.
try:
    from corridor_registry import (
        register_corridor_endpoints,
        publish_corridors,
    )
    CORRIDOR_REGISTRY_AVAILABLE = True
    print("[Europe Backend] ✅ Corridor registry module loaded")
except ImportError as e:
    CORRIDOR_REGISTRY_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Corridor registry not available: {e}")

# Commodity proxy — pulls from ME backend, caches locally with 12hr TTL
try:
    from commodity_proxy_europe import register_commodity_proxy
    COMMODITY_PROXY_AVAILABLE = True
    print("[Europe Backend] ✅ Commodity proxy module loaded")
except ImportError as e:
    COMMODITY_PROXY_AVAILABLE = False
    print(f"[Europe Backend] ⚠️ Commodity proxy not available: {e}")

app = Flask(__name__)
# CORS handled by after_request handler

# ========================================
# CONFIGURATION
# ========================================
NEWSAPI_KEY = os.environ.get('NEWSAPI_KEY')
GDELT_BASE_URL = "https://api.gdeltproject.org/api/v2/doc/doc"  # Jul 23 2026: was http:// -- every request paid a redirect before starting

# Cache TTL in seconds (4 hours)
CACHE_TTL = 12 * 60 * 60

# NOTAM cache TTL (2 hours — NOTAMs change faster than threat scores)
NOTAM_CACHE_TTL = 2 * 60 * 60

# Upstash Redis (persistent cache across Render cold starts)
UPSTASH_REDIS_URL = os.environ.get('UPSTASH_REDIS_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN')
NOTAM_REDIS_KEY = 'europe_notam_cache'
# FLIGHT_REDIS_KEY retired Nov 1 2026 -- flight_watch.py uses flights:europe:latest
FLIGHT_CACHE_TTL = 12 * 60 * 60  # 12 hours
THREAT_REDIS_PREFIX = 'europe_threat_'  # e.g. europe_threat_turkey_7d
THREAT_CACHE_TTL = 4 * 60 * 60  # 4 hours

# Rate limiting
RATE_LIMIT = 100
RATE_LIMIT_WINDOW = 86400
rate_limit_data = {
    'requests': 0,
    'reset_time': time.time() + RATE_LIMIT_WINDOW
}

# ========================================
# IN-MEMORY RESPONSE CACHE
# ========================================
_cache = {}
_cache_lock = threading.Lock()


def cache_get(key):
    """Get a cached response if it exists and is fresh."""
    with _cache_lock:
        entry = _cache.get(key)
        if entry is None:
            return None
        age = time.time() - entry['timestamp']
        if age > CACHE_TTL:
            return None  # Stale
        return entry['data']


def cache_set(key, data):
    """Store a response in the cache."""
    with _cache_lock:
        _cache[key] = {
            'data': data,
            'timestamp': time.time()
        }


def cache_age(key):
    """Return how many seconds old a cache entry is, or None if missing."""
    with _cache_lock:
        entry = _cache.get(key)
        if entry is None:
            return None
        return time.time() - entry['timestamp']


def cache_clear(key=None):
    """Clear one key or entire cache."""
    with _cache_lock:
        if key:
            _cache.pop(key, None)
        else:
            _cache.clear()


# ========================================
# REDIS NOTAM CACHE (persistent across deploys)
# ========================================





# ========================================
# REDIS FLIGHT CACHE (persistent across deploys)
# ========================================





# ========================================
# REDIS THREAT SCORE CACHE (persistent across deploys)
# ========================================
def upstash_unwrap(raw):
    """Read back a value stored in Upstash.

    Dec 23 2026 FIX -- the stored Pressure Index never came back.
    The old save posted to /set/<key> with json={"value": payload}. Upstash
    stores the request body as the value, so Redis held the literal text
    {"value": "<the scan>"}. The reader parsed that, found no 'cached_at', and
    treated every stored scan as missing: after each deploy, and on whichever
    gunicorn worker did not run the refresh, every card read "Awaiting first
    background scan". This reads both shapes -- the old wrapped one still in
    Redis, and the plain one saves now write."""
    try:
        obj = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
    except Exception:
        return None
    if isinstance(obj, dict) and set(obj.keys()) == {'value'} and isinstance(obj['value'], str):
        try:
            return json.loads(obj['value'])
        except Exception:
            return None
    return obj


def upstash_set(key, value_str, ex_seconds=None, timeout=10):
    """SET key value [EX n] as an Upstash command, so Redis holds the value
    itself (not a {"value": ...} wrapper). Returns True on HTTP 200."""
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    cmd = ['SET', key, value_str]
    if ex_seconds:
        cmd += ['EX', str(int(ex_seconds))]
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}",
                                   "Content-Type": "application/json"},
                          json=cmd, timeout=timeout)
        return r.status_code == 200
    except Exception as e:
        print(f"[Redis] SET {key} error: {str(e)[:100]}")
        return False


def upstash_lock(key, ttl_seconds):
    """SET key 1 NX EX ttl -- True if this process got the lock (or Redis is
    unreachable, so work is never blocked by a missing cache)."""
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return True
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}",
                                   "Content-Type": "application/json"},
                          json=['SET', key, '1', 'NX', 'EX', str(int(ttl_seconds))], timeout=5)
        return r.json().get('result') == 'OK'
    except Exception:
        return True


def load_threat_cache_redis(target, days=7):
    """Load threat score from Upstash Redis."""
    key = f"{THREAT_REDIS_PREFIX}{target}_{days}d"
    if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
        try:
            resp = requests.get(
                f"{UPSTASH_REDIS_URL}/get/{key}",
                headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                timeout=5
            )
            data = resp.json()
            if data.get("result"):
                cache = upstash_unwrap(data["result"])
                if isinstance(cache, dict) and cache:
                    print(f"[Threat Cache] Loaded {target} from Redis")
                    return cache
        except Exception as e:
            print(f"[Threat Cache] Redis load error for {target}: {e}")
    return None


def save_threat_cache_redis(target, data, days=7):
    """Save threat score to Upstash Redis."""
    key = f"{THREAT_REDIS_PREFIX}{target}_{days}d"
    data['cached_at'] = datetime.now(timezone.utc).isoformat()
    if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
        try:
            payload = json.dumps(data, default=str)
            # Dec 23 2026: plain SET (was /set/<key> + {"value": ...}, which
            # stored a wrapper the reader could not use -- see upstash_unwrap).
            if upstash_set(key, payload):
                print(f"[Threat Cache] ✅ Saved {target} to Redis")
        except Exception as e:
            print(f"[Threat Cache] Redis save error for {target}: {e}")


def is_threat_cache_fresh_redis(target, days=7):
    """Check if threat Redis cache is still valid."""
    cached = load_threat_cache_redis(target, days)
    if not cached or 'cached_at' not in cached:
        return False, None
    try:
        cached_at = datetime.fromisoformat(cached['cached_at'])
        age = (datetime.now(timezone.utc) - cached_at).total_seconds()
        if age < THREAT_CACHE_TTL:
            print(f"[Threat Cache] {target} fresh ({age/60:.0f}min old)")
            return True, cached
        print(f"[Threat Cache] {target} stale ({age/60:.0f}min old)")
        return False, cached
    except:
        return False, None
      
# ========================================
# BACKGROUND REFRESH THREAD
# ========================================
def _stored_scan_age(target, days=7):
    """Seconds since this country's stored scan was saved, or None if none."""
    cached = load_threat_cache_redis(target, days)
    if not isinstance(cached, dict) or not cached.get('cached_at'):
        return None, None
    try:
        at = datetime.fromisoformat(str(cached['cached_at']).replace('Z', '+00:00'))
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - at).total_seconds(), cached
    except Exception:
        return None, cached


REFRESH_CHECK_SECONDS = 30 * 60      # how often the loop looks for countries that are due
TRAVEL_ADVISORY_TTL = 24 * 60 * 60   # State Dept advisories change rarely


def _refresh_all_caches():
    """
    Keep every country's 7-day Pressure Index no more than 12h old.

    Dec 23 2026 -- twice a day PER COUNTRY, not once per deploy.
    Before: every boot waited 90s and re-scanned all ~22 countries (7-8 minutes
    of GDELT/RSS/Bluesky/Telegram), then slept 12h. On a day with ten deploys
    that was ten full re-scans, and with two gunicorn workers each running this
    loop, up to twice that. Now the loop wakes every 30 minutes, reads each
    country's stored scan from Redis, and scans only the countries whose stored
    read is 12h old or more. A Redis lock per country stops the second worker
    (or an overlapping instance during a deploy) from scanning the same country
    at the same time. Countries still get a fresh read twice a day; deploys no
    longer cost a full re-scan.
    """
    print("[Background Refresh] Waiting 90s for app to stabilize before first check...")
    time.sleep(90)

    while True:
        targets = list(TARGET_KEYWORDS.keys())
        scanned, warmed = [], []
        for target in targets:
            try:
                age, stored = _stored_scan_age(target, 7)
                if age is not None and age < CACHE_TTL:
                    # Still fresh: warm this worker's memory, no scan.
                    if stored and not cache_get(f'threat_{target}_7d'):
                        cache_set(f'threat_{target}_7d', stored)
                    warmed.append(target)
                    continue
                if not upstash_lock(f'refresh_lock:europe:threat:{target}', 15 * 60):
                    continue   # another worker is scanning this country right now
                print(f"[Background Refresh] Refreshing {target} (stored read "
                      f"{'missing' if age is None else f'{age/3600:.1f}h old'})...")
                data = _run_threat_scan(target, days=7)
                cache_set(f'threat_{target}_7d', data)
                save_threat_cache_redis(target, data, days=7)
                scanned.append(target)
                print(f"[Background Refresh] ✓ {target} cached (probability: {data.get('probability', '?')}%)")
            except Exception as e:
                print(f"[Background Refresh] ✗ {target} failed: {e}")
            # Release this target's article list before the next one loads.
            # Serial-without-gc still accumulates (the 1:30am/1:30pm OOM).
            gc.collect()
            time.sleep(5)

        # (Nov 1 2026) NOTAM and flight refresh live in their own modules.

        # Travel advisories: once a day, stored in Redis so a cold start never
        # makes a visitor wait on the State Dept API.
        try:
            ta = load_threat_cache_redis('travel_advisories', days=1)
            ta_age = None
            if isinstance(ta, dict) and ta.get('cached_at'):
                try:
                    ta_age = (datetime.now(timezone.utc) - datetime.fromisoformat(ta['cached_at'])).total_seconds()
                except Exception:
                    ta_age = None
            if ta_age is not None and ta_age < TRAVEL_ADVISORY_TTL and ta.get('advisories'):
                if not cache_get('travel_advisories'):
                    cache_set('travel_advisories', ta)
            elif upstash_lock('refresh_lock:europe:travel_advisories', 15 * 60):
                ta_data = _run_travel_advisory_scan()
                if ta_data.get('advisories'):
                    cache_set('travel_advisories', ta_data)
                    save_threat_cache_redis('travel_advisories', ta_data, days=1)
                print(f"[Background Refresh] ✓ Travel advisories ({len(ta_data.get('advisories', {}))} countries)")
        except Exception as e:
            print(f"[Background Refresh] ✗ Travel advisories failed: {e}")

        gc.collect()
        if scanned:
            print(f"[Background Refresh] Scanned {len(scanned)} due countries: {', '.join(scanned)}; "
                  f"{len(warmed)} still fresh.")
        time.sleep(REFRESH_CHECK_SECONDS)


def start_background_refresh():
    """Start the background refresh thread (daemon so it dies with the app)."""
    thread = threading.Thread(target=_refresh_all_caches, daemon=True)
    thread.start()
    print("[Background Refresh] Thread started -- each country re-scanned when its stored read is 12h old")

# ========================================
# U.S. STATE DEPT TRAVEL ADVISORIES
# ========================================
TRAVEL_ADVISORY_API = "https://cadataapi.state.gov/api/TravelAdvisories"

TRAVEL_ADVISORY_CODES = {
    'albania': ['AL'],
    'belgium': ['BE'],
    'greenland': ['GL', 'DA'],
    'ukraine': ['UP'],
    'russia': ['RS'],
    'poland': ['PL'],
    'turkey': ['TU'],
    'cyprus': ['CY'],
    'greece': ['GR'],
    'azerbaijan': ['AJ'],
    'armenia': ['AM'],
    'hungary': ['HU'],
    'belarus': ['BO'],          # State Dept code for Belarus is 'BO'
    'turkmenistan': ['TX'],     # State Dept code for Turkmenistan is 'TX'
    'kazakhstan': ['KZ'],       # State Dept code for Kazakhstan is 'KZ'
    'moldova': ['MD'],          # FIPS 'MD' (matches ISO here, unlike UP/RS/BO).
                                # Advisory is L2 nationally with an L4 do-not-travel
                                # carve-out for Transnistria -- the split IS the story.
    'uk': ['UK'],               # FIPS 'UK' = United Kingdom (ISO is GB). v1.9.2
    'romania': ['RO'],          # FIPS 'RO' (matches ISO). Dec 23 2026
    'lithuania': ['LH'],        # FIPS 'LH' (ISO is LT). Dec 23 2026
    'latvia': ['LG'],           # FIPS 'LG' (ISO is LV). Dec 23 2026
    'estonia': ['EN'],          # FIPS 'EN' (ISO is EE). Dec 23 2026
    'bulgaria': ['BU'],         # FIPS 'BU' (ISO is BG). Dec 23 2026
    'finland': ['FI'],          # FIPS 'FI' (matches ISO). Dec 24 2026
}

TRAVEL_ADVISORY_LEVELS = {
    1: {'label': 'Exercise Normal Precautions', 'short': 'Normal Precautions', 'color': '#10b981'},
    2: {'label': 'Exercise Increased Caution', 'short': 'Increased Caution', 'color': '#f59e0b'},
    3: {'label': 'Reconsider Travel', 'short': 'Reconsider Travel', 'color': '#f97316'},
    4: {'label': 'Do Not Travel', 'short': 'Do Not Travel', 'color': '#ef4444'}
}

# ========================================
# SOURCE WEIGHTS — EUROPEAN EDITION
# ========================================
SOURCE_WEIGHTS = {
    'premium': {
        'sources': [
            'The New York Times', 'The Washington Post', 'Reuters',
            'Associated Press', 'AP News', 'BBC News', 'The Guardian',
            'Financial Times', 'Wall Street Journal', 'The Economist',
            'Le Monde', 'Der Spiegel', 'Frankfurter Allgemeine'
        ],
        'weight': 1.0
    },
    'regional_europe': {
        'sources': [
            'Ukrainska Pravda', 'Kyiv Independent', 'Kyiv Post',
            'Meduza', 'Moscow Times', 'TASS', 'Interfax',
            'Gazeta Wyborcza', 'TVN24', 'Polsat News',
            'Arctic Today', 'Sermitsiaq', 'KNR Greenland',
            'DR (Denmark)', 'Berlingske', 'Politiken',
            'France 24', 'RFI', 'Deutsche Welle',
            'Euronews', 'EUobserver', 'Politico Europe',
            'The Barents Observer', 'High North News',
            'Daily Sabah', 'Defence Turkey', 'Hurriyet Daily News', 'TRT World',
            'Cyprus Mail', 'In-Cyprus', 'Kathimerini',
            'Ekathimerini', 'ANA-MPA', 'Greek City Times', 'Naftemporiki', 'To Vima',
            'Ukrinform', 'Defence24', 'Notes from Poland',
            'Exit.al', 'Tirana Times', 'Euronews Albania',
            'The Brussels Times', 'VRT', 'RTBF', 'Le Soir',
            'NewsMaker', 'Ziarul de Garda', 'IPN', 'TV8 Moldova', 'Nokta'
        ],
        'weight': 0.85
    },
    'standard': {
        'sources': [
            'CNN', 'MSNBC', 'Fox News', 'NBC News', 'CBS News',
            'ABC News', 'Bloomberg', 'CNBC', 'Sky News',
            'Al Jazeera', 'RT'
        ],
        'weight': 0.6
    },
    'think_tank': {
        'sources': [
            'War on the Rocks', 'ISW', 'RUSI', 'IISS',
            'Carnegie', 'Chatham House', 'CSIS', 'RAND',
            'Atlantic Council', 'Brookings', 'Council on Foreign Relations'
        ],
        'weight': 0.9
    },
    'gdelt': {
        'sources': ['GDELT'],
        'weight': 0.4
    },
    'social': {
        # Dec 22, 2026: Bluesky keyword search and Lemmy carry Reddit's weight.
        'sources': ['Reddit', 'r/', 'Bluesky search', 'Lemmy'],
        'weight': 0.3
    }
}

# ========================================
# KEYWORD SEVERITY
# ========================================
KEYWORD_SEVERITY = {
    'active_war': {
        'keywords': [
            'intercepts ballistic missile', 'intercepts missile',
            'shoots down drone', 'shoots down missile',
            'base hit by missile', 'base struck by missile',
            'base attacked', 'embassy hit', 'embassy struck',
            'embassy attacked', 'port struck', 'port attacked',
            'air defense activated', 'air defense fires',
            'scrambles jets', 'jets scrambled',
            'invokes article 5', 'article 5 invoked',
            'regime change operation',
            'ballistic missile intercepted over',
        ],
        'multiplier': 3.0
    },
    'diplomatic_crisis': {
        'keywords': [
            'ordered departure', 'authorized departure',
            'embassy evacuation', 'evacuate embassy',
            'embassy closure', 'embassy closed',
            'drawdown of personnel', 'drawdown of staff',
            'suspend embassy operations',
            'non-emergency personnel ordered',
        ],
        'multiplier': 3.5
    },
    'critical': {
        'keywords': [
            'nuclear strike', 'nuclear attack', 'nuclear threat', 'nuclear escalation',
            'full-scale war', 'declaration of war', 'state of war',
            'mobilization order', 'reserves called up', 'troops deployed',
            'article 5', 'nato article 5', 'collective defense',
            'tactical nuclear', 'nuclear warhead'
        ],
        'multiplier': 2.5
    },
    'high': {
        'keywords': [
            'imminent strike', 'imminent attack', 'preparing to strike',
            'military buildup', 'forces gathering', 'will strike',
            'vowed to attack', 'threatened to strike',
            'invasion', 'incursion', 'annexation',
            'cruise missile', 'ballistic missile', 'hypersonic',
            'drone swarm', 'airspace violation', 'sovereignty violation',
            'territorial violation', 'border breach'
        ],
        'multiplier': 2.0
    },
    'elevated': {
        'keywords': [
            'strike', 'attack', 'airstrike', 'bombing', 'missile',
            'rocket', 'retaliate', 'retaliation', 'response',
            'offensive', 'counteroffensive', 'shelling', 'artillery',
            'drone strike', 'drone attack', 'sabotage',
            'cyber attack', 'hybrid warfare', 'disinformation campaign'
        ],
        'multiplier': 1.5
    },
    'moderate': {
        'keywords': [
            'threatens', 'warned', 'tensions', 'escalation',
            'conflict', 'crisis', 'provocation', 'sanctions',
            'troop movement', 'military exercise', 'naval exercise',
            'reconnaissance', 'surveillance', 'posturing'
        ],
        'multiplier': 1.0
    }
}

# ========================================
# v2.9 TRAVEL ADVISORY FLOOR SYSTEM
# ========================================
DIPLOMATIC_SIGNAL_KEYWORDS = {
    'embassy_closure': {
        'phrases': [
            'embassy closed', 'embassy closure', 'suspend embassy operations',
            'suspended embassy operations', 'shuttered embassy', 'closing the embassy',
        ],
        'floor_schedule': [
            (14, 92),
            (28, 80),
            (45, 65),
        ],
    },
    'ordered_departure': {
        'phrases': [
            'ordered departure', 'authorized departure',
            'drawdown of personnel', 'drawdown of staff',
            'embassy evacuation', 'evacuate embassy', 'evacuating embassy',
            'non-emergency personnel ordered to leave',
            'departure of non-emergency',
            'family members ordered to depart',
        ],
        'floor_schedule': [
            (14, 85),
            (28, 70),
            (45, 55),
        ],
    },
    'level_4_do_not_travel': {
        'phrases': [
            'level 4: do not travel',
            'do not travel',
        ],
        'floor_schedule': [
            (14, 70),
            (28, 55),
            (45, 40),
        ],
    },
    'level_3_reconsider': {
        'phrases': [
            'level 3: reconsider travel',
            'reconsider travel',
        ],
        'floor_schedule': [
            (14, 45),
            (28, 35),
            (45, 30),
        ],
    },
}

# ========================================
# DE-ESCALATION KEYWORDS
# ========================================
DEESCALATION_KEYWORDS = [
    'ceasefire', 'cease-fire', 'truce', 'peace talks', 'peace agreement',
    'diplomatic solution', 'negotiations', 'de-escalation', 'de-escalate',
    'tensions ease', 'tensions cool', 'tensions subside', 'calm',
    'defused', 'avoided', 'no plans to', 'ruled out', 'backs down',
    'restraint', 'diplomatic efforts', 'unlikely to strike',
    'peace summit', 'peace plan', 'peace deal', 'Minsk agreement',
    'withdrawal', 'pullback', 'disengagement', 'humanitarian corridor',
    'prisoner exchange', 'grain deal', 'diplomatic channel',
    # ── Democratic transition de-escalation signals (Hungary v1.0.0) ──
    'democratic transition', 'peaceful transfer', 'concedes peacefully',
    'congratulates winner', 'accepts result', 'accepts defeat',
    'eu welcomes', 'eu congratulates', 'brussels welcomes',
    'von der leyen congratulates', 'nato welcomes',
    'transition of power', 'handover of power', 'peaceful election',
    'free and fair', 'democratic mandate', 'historic mandate',
    'voters chose', 'democracy prevails', 'democracy wins',
    'reconciliation', 'unity government', 'national unity',
    'eu funds unlocked', 'frozen funds released', 'sanctions lifted',
    'rule of law restored', 'judicial independence',
    'rejoins european', 'rejoins eu', 'eu reintegration',
    'nato reintegration', 'pro-european victory',
]

# ========================================
# TARGET-SPECIFIC BASELINES — EUROPE
# ========================================
TARGET_BASELINES = {
    'greenland': {
        'base_adjustment': +3,
        'description': 'US aggressive rhetoric re: Greenland acquisition; Danish sovereignty tensions'
    },
    'ukraine': {
        'base_adjustment': +15,
        'description': 'Active war zone — Russia-Ukraine conflict ongoing since Feb 2022'
    },
    'russia': {
        'base_adjustment': +12,
        'description': 'Active aggressor in Ukraine; elevated NATO tensions; nuclear rhetoric'
    },
    'poland': {
        'base_adjustment': +5,
        'description': 'NATO frontline state; recent Russian drone incursions; Belarus border tensions'
    },
    'turkey': {
        'base_adjustment': +12,
        'description': 'NATO member; Incirlik base targeted; actively intercepting Iranian missiles; Iran border tensions'
    },
    'cyprus': {
        'base_adjustment': +10,
        'description': 'Active Iranian drone strikes on RAF Akrotiri; European reinforcements deploying; US evacuation'
    },
    'greece': {
        'base_adjustment': +5,
        'description': 'NATO member; Aegean/Greece-Turkey friction; Souda Bay (Crete) US naval hub; Eastern-Med projection + Cyprus reinforcement role'
    },
    'azerbaijan': {
        'base_adjustment': +8,
        'description': 'Iranian border tensions; drone supplier to region; Nagorno-Karabakh victor; energy corridor risk'
    },
    'armenia': {
        'base_adjustment': +5,
        'description': 'Post-Karabakh vulnerability; Russian alliance strain; Iranian border proximity'
    },
    'hungary': {
        'base_adjustment': +4,
        'description': 'Democratic transition — Magyar/Tisza won April 2026 supermajority. Pressure signals: Fidesz opposition reaction, Russian interference, EU re-integration, rule of law reform, constitutional overhaul risk'
    },
    'belarus': {
        'base_adjustment': +9,
        'description': 'Russian client state hosting Russian nuclear weapons; Suwałki Gap NATO proximity; Iran defense cooperation activated April 2026 (IR-RU-BY trilateral); Lukashenko succession question; Tikhanovskaya opposition in exile; Wagner remnants; Ukraine border militarization'
    },
    'turkmenistan': {
        'base_adjustment': +4,
        'description': 'Closed-society gas giant deeply dependent on China (80%+ of exports via CAGP); Galkynysh Phase 4 with CNPC launched April 2026; TAPI pipeline progressing through Afghanistan/Pakistan war zone; Trans-Caspian pipeline stalled; father-son Berdimuhamedov dynasty; permanent neutrality doctrine; Iran transit corridor (Caspian shipping origin per WSJ April 2026)'
    },
    'kazakhstan': {
        'base_adjustment': +6,
        'description': 'Central Asia\'s indispensable state — world #1 uranium producer (~40% global supply); CPC pipeline (Russia-routed oil export vulnerability); Tengiz/Karachaganak/Kashagan supergiant fields; March 15 2026 constitutional referendum (87.15% approval) consolidating Tokayev authority via Kurultai + Vice Presidency; Middle Corridor anchor bypassing Russia/Iran; Russian-language northern minority demographic vulnerability; Iran transit corridor via Caspian (Aktau port)'
    },
    'moldova': {
        'base_adjustment': +8,
        'description': 'Highest-activity Russian interference target in Europe -- election meddling + vote-buying networks (Shor), Transnistria garrison (OGRF ~1,500 + Cobasna depot), Gagauzia separatist pressure, recurring energy blackmail (Gazprom/Cuciurgan), EU-accession counterpressure'
    },
    # v1.9.2 (Nov 4 2026) -- United Kingdom. Not a conflict state; a pressure
    # state. The baseline reads four standing loads: the City of London as the
    # laundromat other people's influence runs through (Russian + Gulf money),
    # a gilt market that has punished fiscal wobbles before (2022) and twitched
    # again in Sep 2026, the overseas-territory edge (Falklands, Gibraltar,
    # Chagos/Diego Garcia, Akrotiri), and a seventh PM in ten years (Burnham,
    # Jul 2026). Low base on purpose: the UK should only climb on evidence.
    'uk': {
        'base_adjustment': +3,
        'description': 'Pressure state, not conflict state -- City of London dirty-money exposure (Russian/Gulf capital, OFSI sanctions enforcement), gilt-market fiscal sensitivity (Burnham government, Chancellor Healey, first budget Oct 28 2026), overseas-territory flashpoints (Falklands, Gibraltar, Chagos/Diego Garcia, Akrotiri), Scotland/Northern Ireland union questions, AUKUS and Ukraine commitments'
    },
    # Dec 23 2026 -- Romania (Russia-front build #1). A front-line NATO state,
    # not a conflict state: Russian drones aimed at Ukraine's Danube ports
    # cross into Tulcea and Galati, drones have hit merchant ships off Sulina
    # since Oct 2026, and the Defence Ministry reports Russian-coordinated
    # sabotage plots. Base sits between Poland (front line) and the UK (+3).
    'romania': {
        'base_adjustment': +6,
        'description': 'Front-line NATO state on the Black Sea -- Russian drones crossing from strikes on Ukraine\'s Danube ports (Izmail, Reni) into Tulcea/Galati, drone hits on merchant ships off Sulina (Oct-Dec 2026), Russian-coordinated sabotage plots (Defence Ministry, Dec 2026), the cancelled 2024 election over Russian-linked interference, Moldova\'s EU anchor, Constanta grain route, Mihail Kogalniceanu and Deveselu (US missile defence)'
    },
    # Dec 23 2026 -- the Baltics (Russia-front build #2). Front-line NATO
    # states, same base as Poland (+5): an event confirmed by 2+ outlets is
    # what should move them, not their location.
    'lithuania': {
        'base_adjustment': +5,
        'description': 'Front-line NATO state between Belarus and Russia\'s Kaliningrad, guarding the Suwalki Gap; drones from Belarus shot down over its territory (Sep-Nov 2026); smuggling balloons from Belarus closing Vilnius airport and border crossings; Germany\'s permanent brigade'
    },
    'latvia': {
        'base_adjustment': +5,
        'description': 'Front-line NATO state bordering Russia and Belarus; a drone hit an oil depot at Rezekne (May 2026); large Russian-speaking minority; migrant pressure from Belarus; Baltic Sea cable and shadow-fleet exposure'
    },
    'estonia': {
        'base_adjustment': +5,
        'description': 'Front-line NATO state on Russia\'s border at Narva; Russian jets and drones crossing its airspace (Article 4 request Sep 2025); a strike on the Auvere power station (Mar 2026); undersea cables and pipelines to Finland cut; GPS jamming'
    },
    # Dec 23 2026 -- Bulgaria (Russia-front build #3). Black Sea NATO state
    # with a government that argues against tougher Russia sanctions. Fewer
    # direct Russian incidents than Romania or the Baltics, so +4: an event
    # confirmed by 2+ outlets is what should move it.
    'bulgaria': {
        'base_adjustment': +4,
        'description': 'Black Sea NATO and EU state -- drones hit four ships near its coast in one week (Oct 2026); TurkStream, Russia\'s last gas pipeline into the EU, crosses it to Serbia and Hungary; Lukoil\'s Burgas refinery under a state administrator; PM Radev\'s majority government (since May 2026) held up EU sanctions and opposes a Russian visa ban; arms-depot sabotage history (GRU)'
    },
    # Dec 24 2026 -- Finland (Russia-front build #4). NATO's longest land
    # border with Russia; same base as Poland and the Baltics (+5).
    'finland': {
        'base_adjustment': +5,
        'description': 'Front-line NATO state with a 1,340 km border with Russia, closed since Dec 2023 (to end-2028); an object from the east shot down over central Finland (Dec 23 2026, type and origin unconfirmed); drones straying from Ukrainian strikes on Russian Baltic ports; the Gulf of Finland war at sea and cable cuts; Lapland facing the Kola Peninsula and NATO\'s Sweden-led land force in Rovaniemi'
    },
}

# ========================================
# TARGET KEYWORDS — EUROPE
# ========================================
TARGET_KEYWORDS = {
    'albania': {
        'keywords': [
            'albania', 'albanian', 'tirana', 'edi rama', 'rama government',
            'albania protest', 'albania protests', 'flamingo revolution',
            'albania is not for sale', 'kushner albania', 'jared kushner albania',
            'affinity partners', 'sazan island', 'sazan', 'vjosa', 'narta',
            'vjosa-narta', 'zvernec', 'vlora', 'albania resort', 'luxury resort albania',
            'albania riot police', 'albania water cannon', 'albania rally',
            'albania demonstrations', 'albania eu accession', 'albania eu membership',
            'rama resign', 'albania corruption',
            # v1.9.1 -- the autumn 2026 student wave and the Italy centres
            'albania students', 'albania student protest', 'tirana students',
            'albania tear gas', 'albania police clashes', 'gjader', 'shengjin',
            'italy albania migrants', 'italy albania centres', 'albania accession chapter'
        ],
        'reddit_keywords': [
            'Albania', 'Tirana', 'Rama', 'Kushner', 'protest',
            'Flamingo Revolution', 'Sazan', 'Vjosa', 'resort', 'EU accession'
        ]
    },
    'belgium': {
        'keywords': [
            'belgium', 'belgian', 'brussels', 'antwerp', 'belgium government',
            'belgium coalition', 'belgium election', 'belgium parliament',
            'belgium nato', 'belgium eu', 'brussels eu summit', 'belgium defense',
            'belgium strike', 'belgium protest', 'belgium security alert',
            'belgium terror', 'antwerp diamond', 'belgium diamond', 'belgium energy',
            # v1.9.1 -- Russia's money runs through Belgium: the Euroclear file
            'euroclear', 'frozen russian assets', 'russian frozen assets',
            'reparations loan', 'de wever', 'russian central bank assets',
            'russian diamonds', 'g7 diamond'
        ],
        'reddit_keywords': [
            'Belgium', 'Brussels', 'Antwerp', 'NATO', 'EU',
            'strike', 'election', 'diamond', 'security', 'Euroclear', 'frozen assets'
        ]
    },
    'greenland': {
        'keywords': [
            'greenland', 'grønland', 'kalaallit nunaat',
            'greenland sovereignty', 'greenland acquisition', 'greenland trump',
            'greenland nato', 'greenland arctic', 'greenland denmark',
            'thule air base', 'pituffik space base', 'nuuk',
            'greenland independence', 'greenland autonomy',
            'greenland rare earth', 'greenland critical minerals',
            'greenland military base', 'greenland us military',
            'múte egede', 'greenland mineral',
            'jens-frederik nielsen', 'naalakkersuisut', 'inatsisartut',
            'pituffik', 'thule air base',
            'kvanefjeld', 'kuannersuit', 'tanbreez', 'amaroq', 'nalunaq',
            'grønland usa', 'grønland trump', 'grønland selvstændighed',
            'grønland sjældne jordarter', 'grønlands regering',
            'arctic sovereignty', 'arctic nato', 'arctic military',
            'canadian arctic dispute', 'trump greenland purchase',
            'greenland referendum', 'greenland self-rule',
            'greenland strategic', 'greenland china', 'greenland mining'
        ],
        'reddit_keywords': [
            'Greenland', 'Denmark', 'Arctic', 'Trump Greenland',
            'sovereignty', 'NATO', 'Thule', 'Pituffik', 'Nuuk',
            'rare earth', 'acquisition'
        ]
    },
    'ukraine': {
        'keywords': [
            'ukraine', 'ukrainian', 'kyiv', 'kiev', 'zelensky', 'zelenskyy',
            'donbas', 'donbass', 'donetsk', 'luhansk', 'zaporizhzhia',
            'kherson', 'crimea', 'mariupol', 'bakhmut', 'avdiivka',
            'ukraine war', 'ukraine offensive', 'ukraine counteroffensive',
            'ukraine frontline', 'ukraine ceasefire', 'ukraine peace',
            'ukraine nato', 'ukraine eu', 'ukraine aid'
        ],
        'reddit_keywords': [
            'Ukraine', 'Kyiv', 'Zelensky', 'frontline', 'war',
            'Donbas', 'offensive', 'missile', 'drone', 'ceasefire',
            'NATO', 'aid', 'sanctions'
        ]
    },
    'russia': {
        'keywords': [
            'russia', 'russian', 'moscow', 'kremlin', 'putin',
            'russian military', 'russian forces', 'russian army',
            'russia nato', 'russia nuclear', 'russia sanctions',
            'russia economy', 'russia mobilization',
            'wagner', 'prigozhin', 'shoigu', 'gerasimov',
            'russia ukraine', 'russia europe', 'russia baltic',
            'russia arctic', 'kaliningrad', 'russia drone',
            'russia poland', 'russia airspace'
        ],
        'reddit_keywords': [
            'Russia', 'Putin', 'Kremlin', 'Moscow', 'sanctions',
            'nuclear', 'NATO', 'Wagner', 'mobilization', 'frontline',
            'Ukraine war', 'Baltic', 'Arctic'
        ]
    },
    'poland': {
        'keywords': [
            'poland', 'polish', 'warsaw', 'poland nato', 'poland military',
            'poland border', 'poland russia', 'poland drone',
            'poland airspace', 'poland ukraine', 'poland belarus',
            'poland missile', 'przewodów', 'poland patriot',
            'poland defense', 'poland troops', 'tusk',
            'poland migration', 'suwalki gap', 'poland f-35',
            'poland air shield', 'poland army modernization'
        ],
        'reddit_keywords': [
            'Poland', 'Warsaw', 'NATO', 'border', 'Russia',
            'drone', 'airspace', 'Belarus', 'Suwalki', 'missile',
            'defense', 'Ukraine'
        ]
    },
    'turkey': {
        'keywords': [
            'turkey', 'turkish', 'ankara', 'istanbul', 'erdogan',
            'turkey military', 'turkish armed forces', 'turkish army',
            'turkey nato', 'turkey article 5', 'nato turkey',
            'incirlik', 'incirlik air base', 'incirlik attack',
            'incirlik strike', 'incirlik base alert',
            'turkish air force', 'turkish navy', 'turkish drone',
            'bayraktar', 'akinci drone', 'turkish f-16',
            'turkey syria', 'turkey syria operation', 'operation claw',
            'turkey pkk', 'turkey northern iraq',
            'turkey iran', 'iran attack turkey', 'iranian missile turkey',
            'turkish airspace', 'turkish airspace violation',
            'turkey intercept', 'turkey air defense',
            'bosphorus military', 'turkish straits',
            'turkey border', 'turkey border alert',
            'turkey war', 'turkey conflict',
            'turkey defense spending', 'turkish military exercise',
            'turkish navy mediterranean', 'turkish naval exercise',
            'turkey earthquake', 'turkey refugees',
            'turkey election', 'turkey economy',
            'turkey greece tensions', 'aegean dispute',
            # Active war keywords (v1.2.0)
            'turkey intercepts missile', 'turkey intercepts ballistic',
            'turkey shoots down drone', 'turkey shoots down missile',
            'turkish intercept iran', 'turkey missile intercept',
            'incirlik high alert', 'incirlik closed', 'incirlik attacked',
            'incirlik strike', 'incirlik hit', 'incirlik drone',
            'iran strikes turkey', 'iran attacks turkey', 'iran missile turkey',
            'iranian missile hits turkey', 'iranian drone turkey',
            'turkey scrambles jets', 'turkish jets scramble',
            'turkey activates air defense', 'turkey air defense alert',
            'turkey nato article 5', 'turkey invokes article 5',
            'article 5 turkey', 'nato defends turkey',
            'debris falls turkey', 'shrapnel turkey', 'fragments turkey',
            'missile intercepted over turkey', 'ballistic missile turkey',
            'ankara shelter', 'istanbul shelter', 'ankara attack',
            'istanbul attack', 'turkey casualties', 'turkey killed',
            'turkish airspace closed', 'turkey flights cancelled',
            'turkey war iran', 'iran war turkey'
        ],
        'reddit_keywords': [
            'Turkey', 'Erdogan', 'Ankara', 'Istanbul', 'NATO',
            'Incirlik', 'Turkish military', 'Syria', 'Iran',
            'Article 5', 'Bayraktar', 'airspace', 'Mediterranean',
            'intercept', 'missile', 'drone', 'attack', 'war'
        ]
    },
    'cyprus': {
        'keywords': [
            'cyprus', 'cypriot', 'nicosia', 'limassol', 'larnaca', 'paphos',
            'cyprus military', 'cyprus defense', 'cyprus defence',
            'akrotiri', 'raf akrotiri', 'akrotiri base',
            'akrotiri attack', 'akrotiri drone', 'akrotiri strike',
            'dhekelia', 'dhekelia base', 'sovereign base areas',
            'british bases cyprus', 'uk bases cyprus', 'uk forces cyprus',
            'cyprus nato', 'cyprus eu',
            'iran attack cyprus', 'iranian drone cyprus',
            'iranian strike cyprus', 'iran missile cyprus',
            'cyprus airspace closed', 'cyprus flights cancelled',
            'cyprus evacuation', 'us evacuate cyprus',
            'cyprus shelter', 'nicosia attack',
            'andreas papandreou air base', 'paphos air base',
            'cyprus intercept', 'cyprus air defense',
            'european forces cyprus', 'france cyprus',
            'greece deploy cyprus', 'greece cyprus military',
            'cyprus reinforcement', 'destroyer cyprus',
            'cyprus war', 'cyprus conflict',
            'cyprus turkey tensions', 'northern cyprus',
            'cyprus division', 'cyprus buffer zone', 'unficyp',
            'cyprus gas', 'cyprus energy', 'east med gas',
            # Active war keywords (v1.2.0)
            'akrotiri hit', 'akrotiri struck', 'akrotiri attacked',
            'akrotiri drone hit', 'akrotiri missile',
            'iran strikes akrotiri', 'iranian drone akrotiri',
            'iranian drone hits cyprus', 'iran attacks cyprus',
            'cyprus airspace closed', 'cyprus flights grounded',
            'cyprus flights cancelled', 'larnaca airport closed',
            'paphos airport closed', 'nicosia shelter',
            'limassol attack', 'larnaca attack',
            'uk reinforces cyprus', 'uk deploys cyprus',
            'british troops cyprus', 'royal air force cyprus',
            'greece reinforces cyprus', 'greek jets cyprus',
            'greek f-16 cyprus', 'greece intercepts drone',
            'debris cyprus', 'shrapnel cyprus', 'fragments cyprus',
            'cyprus casualties', 'cyprus killed',
            'sovereign base areas attack', 'dhekelia attack',
            'cyprus war', 'cyprus conflict iran',
            'eastern mediterranean war', 'east med conflict'
        ],
        'reddit_keywords': [
            'Cyprus', 'Akrotiri', 'RAF', 'UK base', 'Iran drone',
            'evacuation', 'Nicosia', 'Limassol', 'NATO',
            'British forces', 'Mediterranean', 'Turkey Cyprus',
            'intercept', 'drone', 'attack', 'missile', 'Greek F-16'
        ]
    },
    'greece': {
        'keywords': [
            'greece', 'greek', 'hellenic', 'athens', 'thessaloniki',
            'greece military', 'greek armed forces', 'hellenic army',
            'hellenic navy', 'hellenic air force', 'greek defense', 'greek defence',
            # Aegean / Greece-Turkey
            'greece turkey', 'greece turkey tensions', 'aegean', 'aegean dispute',
            'aegean airspace', 'turkish overflight', 'greek airspace violation',
            'greek f-16', 'greek rafale', 'greek mirage', 'dogfight aegean',
            'casus belli', 'kastellorizo', 'imia', 'greek islands militarization',
            # Evros border
            'evros', 'evros border', 'greece turkey border', 'greek border guards',
            'evros migrants', 'greece pushback',
            # Air defense / hardware
            'greek s-300', 's-300 crete', 'belharra frigate', 'greek navy frigate',
            # Bases
            'souda bay', 'souda crete', 'larissa air base', 'alexandroupoli',
            # Cyprus / Eastern Med projection
            'greece cyprus', 'greek jets cyprus', 'greece deploys cyprus',
            'eastern mediterranean', 'greece eez', 'greece libya maritime',
            'greece egypt', 'greece france defense', 'greece nato', 'greece israel',
            'greece energy', 'east med gas',
            # Greek-language
            'Ελλάδα', 'ελληνικός στρατός',
            'πολεμική αεροπορία', 'αιγαίο',
            'ελληνοτουρκικά', 'Έβρος',
        ],
        'reddit_keywords': [
            'Greece', 'Greek', 'Aegean', 'Turkey Greece', 'Hellenic',
            'Evros', 'Souda', 'F-16', 'Cyprus', 'Eastern Mediterranean',
            'NATO', 'geopolitics'
        ]
    },
    'azerbaijan': {
        'keywords': [
            'azerbaijan', 'azerbaijani', 'baku', 'aliyev',
            'nagorno-karabakh', 'karabakh', 'nakhchivan',
            'azerbaijan military', 'azerbaijan army', 'azerbaijan drone',
            'azerbaijan turkey', 'azerbaijan israel', 'azerbaijan iran',
            'baku tbilisi ceyhan', 'btc pipeline', 'shah deniz',
            'azerbaijan gas', 'azerbaijan oil', 'socar',
            'azerbaijan armenia', 'lachin corridor', 'zangezur corridor',
            'azerbaijan attack', 'azerbaijan mobilization',
            'iran azerbaijan', 'iran baku', 'iran border azerbaijan',
            'Азербайджан', 'Баку',
        ],
        'reddit_keywords': [
            'Azerbaijan', 'Baku', 'Aliyev', 'Karabakh', 'Armenia Azerbaijan',
            'Nagorno', 'drone', 'Turkey Azerbaijan', 'Iran Azerbaijan'
        ]
    },
    'armenia': {
        'keywords': [
            'armenia', 'armenian', 'yerevan', 'pashinyan',
            'armenia military', 'armenian army', 'armenia defense',
            'armenia russia', 'armenia nato', 'armenia eu',
            'armenia azerbaijan', 'armenia border', 'armenia attack',
            'armenia iran', 'armenia turkey', 'syunik',
            'zangezur corridor', 'lachin', 'artsakh',
            'armenia mobilization', 'armenia protest',
            'CSTO', 'armenia peacekeepers', 'armenia genocide',
            'Армения', 'Ереван',
        ],
        'reddit_keywords': [
            'Armenia', 'Yerevan', 'Pashinyan', 'Karabakh', 'Azerbaijan Armenia',
            'CSTO', 'Russia Armenia', 'Turkey Armenia', 'Iran Armenia'
        ]
  },
    'hungary': {
        'keywords': [
            # ── New government / transition ──────────────────────────────
            'hungary', 'hungarian', 'budapest', 'peter magyar', 'péter magyar',
            'tisza party', 'tisza', 'fidesz', 'orban', 'orbán', 'viktor orban',
            'magyar wins', 'magyar election', 'orban concedes',
            'hungarian election', 'hungary election 2026',
            'hungary eu', 'hungary nato', 'hungary russia',
            # ── Democratic transition signals ────────────────────────────
            'hungary democracy', 'hungary rule of law', 'hungary corruption',
            'hungary judiciary', 'hungary media freedom', 'hungary press freedom',
            'hungary constitution', 'hungary constitutional reform',
            'hungary eu funds', 'hungary frozen funds', 'hungary brussels',
            # ── Fidesz / Orban opposition signals ────────────────────────
            'fidesz opposition', 'orban opposition', 'fidesz reaction',
            'hungary far right', 'hungary illiberal', 'orban legacy',
            # ── Russian interference / geopolitical shift ─────────────────
            'russia hungary', 'hungary russia putin', 'hungary ukraine war',
            'hungary ukraine aid', 'orban putin', 'hungary kremlin',
            'russian interference hungary', 'hungary propaganda',
            # ── Regional / EU signals ────────────────────────────────────
            'hungary slovakia', 'ethnic hungarian', 'transylvania',
            'hungary poland', 'visegrad', 'hungary economy',
            'forint', 'hungarian forint',
        ],
        'reddit_keywords': [
            'Hungary', 'Budapest', 'Magyar', 'Orban', 'Tisza',
            'Fidesz', 'Hungarian election', 'Hungary EU', 'Hungary democracy',
            'Hungary Russia', 'Hungarian politics'
        ]
    },
    'belarus': {
        'keywords': [
            # ── Country & leadership ────────────────────────────────────
            'belarus', 'belarusian', 'belorussian', 'minsk',
            'lukashenko', 'aleksandr lukashenko', 'alexander lukashenko',
            'belarus president', 'lukashenka',
            # ── Russian-language transliterations + cognates ─────────────
            'беларусь', 'белоруссия', 'минск', 'лукашенко',
            'белорусский', 'беларуси',
            # ── Opposition & 2020 crisis ─────────────────────────────────
            'tikhanovskaya', 'tsikhanouskaya', 'sviatlana tsikhanouskaya',
            'belarus opposition', 'belarusian opposition', 'protasevich',
            'belarus protests', '2020 belarus', 'belarus elections',
            'belarus political prisoners', 'kalinouski regiment',
            'viasna', 'bialiatski', 'ales bialiatski',
            # ── Russia client state / Union State ────────────────────────
            'russia belarus', 'belarus russia', 'union state belarus',
            'belarus russian troops', 'belarus russian military',
            'belarus kremlin', 'putin lukashenko', 'cstO belarus',
            # ── Nuclear sharing / strategic ──────────────────────────────
            'belarus nuclear', 'russian nuclear belarus', 'tactical nuclear belarus',
            'iskander belarus', 'belarus nuclear sharing', 'nuclear weapons belarus',
            # ── NATO border / Suwałki Gap ────────────────────────────────
            'belarus nato', 'belarus poland border', 'belarus lithuania border',
            'belarus latvia border', 'belarus ukraine border',
            'suwalki gap', 'suwałki gap', 'suwalki corridor',
            'belarus border', 'belarusian border',
            # ── Wagner / military ────────────────────────────────────────
            'wagner belarus', 'wagner group belarus', 'prigozhin belarus',
            'belarus army', 'belarusian army', 'belarus military',
            'khrenin', 'viktor khrenin', 'belarus defense minister',
            'belta', 'belarus state media',
            # ── Iran cooperation (Apr 27 2026 IR-RU-BY trilateral) ───────
            'belarus iran', 'iran belarus', 'belarus iran cooperation',
            'belarus iran defense', 'talaei-nik belarus',
            'sco belarus', 'belarus shanghai cooperation',
            'iran belarus minsk', 'belarus axis',
            # ── Migrant weaponization / hybrid threats ───────────────────
            'belarus migrants', 'belarus border crisis', 'belarus poland migrants',
            'belarus hybrid warfare', 'belarus weaponized migration',
            # ── Economic / sanctions ─────────────────────────────────────
            'belarus sanctions', 'belarus economy', 'belarus ruble',
            'belarus eu sanctions', 'belarus oil',
            # ── Ukraine war angle ────────────────────────────────────────
            'belarus ukraine war', 'belarus invasion', 'belarus troop movements',
            'belarus offensive', 'belarus second front',
        ],
        'reddit_keywords': [
            'Belarus', 'Lukashenko', 'Minsk', 'Tikhanovskaya',
            'Belarus Russia', 'Belarus opposition', 'Suwalki Gap',
            'Belarus nuclear', 'Belarus NATO', 'Wagner Belarus',
            'Belarus Ukraine', 'Belarus border'
        ]
    },
    'turkmenistan': {
        'keywords': [
            # ── Country & leadership ──────────────────────────────────────
            'turkmenistan', 'turkmen', 'ashgabat', 'mary province',
            'serdar berdimuhamedov', 'serdar berdymukhamedov',
            'gurbanguly berdimuhamedov', 'gurbanguly berdymukhamedov',
            'halk maslahaty', 'national leader turkmen',
            'turkmen president', 'turkmen government',
            # ── Russian-language transliterations ─────────────────────────
            'туркменистан', 'ашхабад', 'бердымухамедов',
            'сердар бердымухамедов', 'гурбангулы бердымухамедов',
            # ── Turkmen-language native (Latin script) ────────────────────
            'türkmenistan', 'aşgabat', 'türkmengaz', 'türkmen',
            'halk maslahaty türkmenistan',
            # ── Energy: Galkynysh + gas exports ───────────────────────────
            'galkynysh', 'galkynysh gas field', 'galkynysh phase 4',
            'turkmengaz', 'turkmen gas', 'turkmenistan gas',
            'yashlar', 'garakol gas field', 'turkmen oil',
            'cnpc turkmenistan', 'cnpc galkynysh',
            # ── China vector ──────────────────────────────────────────────
            'china turkmenistan', 'turkmenistan china', 'central asia china pipeline',
            'cagp', 'cagp line d', 'central asia gas pipeline',
            'turkmenistan china gas', 'ding xuexiang turkmenistan',
            # ── TAPI pipeline ─────────────────────────────────────────────
            'tapi pipeline', 'tapi gas pipeline',
            'turkmenistan afghanistan pakistan india',
            'tapi afghanistan', 'tapi serhetabat', 'tapi herat',
            # ── Trans-Caspian / Europe export aspirations ─────────────────
            'trans-caspian pipeline', 'trans caspian gas',
            'turkmenistan europe gas', 'turkmenistan eu energy',
            'turkmenistan azerbaijan gas',
            # ── Iran transit corridor (WSJ April 2026 vector) ─────────────
            'turkmenistan iran', 'iran turkmenistan', 'turkmenbashi port',
            'turkmen caspian shipping', 'turkmenistan caspian export',
            'turkmenistan sanctions evasion',
            # ── Awaza / CIS summit October 2026 ───────────────────────────
            'awaza summit', 'cis summit awaza', 'turkmenistan cis',
            'turkmenistan russia summit',
            # ── Closed-society / human rights / regime ────────────────────
            'turkmenistan human rights', 'turkmenistan press freedom',
            'turkmenistan dissident', 'turkmenistan opposition',
            'turkmenistan permanent neutrality',
        ],
        'reddit_keywords': [
            'Turkmenistan', 'Berdimuhamedov', 'Galkynysh', 'Ashgabat',
            'TAPI pipeline', 'Turkmenistan China', 'Trans-Caspian',
            'Central Asia', 'Turkmen gas', 'CNPC Turkmenistan'
        ]
    },
    'kazakhstan': {
        'keywords': [
            # ── Country & leadership ──────────────────────────────────────
            'kazakhstan', 'kazakh', 'astana', 'almaty', 'aktau',
            'tokayev', 'kassym-jomart tokayev', 'kassym jomart tokayev',
            'kazakh president', 'akorda', 'akorda press',
            'olzhas bektenov', 'kazakh prime minister',
            'kazakhstan government', 'nazarbayev',
            # ── Russian-language transliterations ─────────────────────────
            'казахстан', 'астана', 'алматы', 'актау',
            'токаев', 'касым-жомарт токаев', 'назарбаев',
            'казахстанский', 'тенгиз', 'кашаган', 'карачаганак',
            # ── Kazakh-language native (Latin script per 2017 reform) ─────
            'qazaqstan', 'qazaq', 'astana qazaqstan',
            'qazaqstan respublikasy', 'kurultai qazaqstan',
            # ── Constitutional reform 2026 ────────────────────────────────
            'kazakhstan constitution', 'kazakhstan referendum',
            'kazakhstan constitutional reform', 'kurultai kazakhstan',
            'kazakhstan unicameral', 'kazakhstan vice president',
            'mazhilis abolished', 'kazakhstan senate abolished',
            'tokayev succession', 'tokayev second term',
            'new kazakhstan', 'kazakhstan halyk kenesi',
            # ── Energy: oil supergiants + CPC pipeline ────────────────────
            'tengiz oil', 'tengiz field', 'tengizchevroil',
            'kashagan field', 'kashagan oil', 'kashagan operator',
            'karachaganak field', 'karachaganak gas',
            'cpc pipeline', 'caspian pipeline consortium',
            'kazakhstan crude', 'kazakh oil exports',
            'kaztransoil', 'atasu alashankou',
            'kazmunaygas', 'kazmunaigas',
            # ── Uranium (#1 globally) ─────────────────────────────────────
            'kazakhstan uranium', 'kazatomprom', 'kazakh uranium',
            'kazakhstan nuclear fuel', 'uranium mining kazakhstan',
            'kazakhstan nuclear power', 'rosatom kazakhstan',
            'kazakhstan small modular reactor',
            # ── Russia exposure / CSTO / 2022 unrest ──────────────────────
            'kazakhstan russia', 'russia kazakhstan', 'cstO kazakhstan',
            'bloody january kazakhstan', 'january 2022 kazakhstan',
            'kazakhstan northern minority', 'kazakhstan russian language',
            'kazakhstan russian speakers', 'kazakhstan denazification',
            # ── China vector ──────────────────────────────────────────────
            'china kazakhstan', 'kazakhstan china', 'kazakhstan belt road',
            'kazakhstan bri', 'xi jinping kazakhstan',
            'kazakhstan rare earth', 'kazakhstan critical minerals',
            # ── Middle Corridor / Trans-Caspian transit ───────────────────
            'middle corridor', 'titr', 'trans caspian transport',
            'kazakhstan georgia route', 'aktau caspian shipping',
            'kazakhstan turkey corridor', 'kazakhstan azerbaijan',
            # ── Iran transit corridor (WSJ April 2026 vector) ─────────────
            'kazakhstan iran', 'iran kazakhstan', 'aktau iran shipping',
            'kazakh caspian export iran', 'kazakhstan sanctions evasion',
            # ── Western engagement ────────────────────────────────────────
            'b5+1', 'b5 plus 1', 'central asia summit',
            'kazakhstan eu critical raw materials',
            'kazakhstan blinken', 'kazakhstan us partnership',
            # ── Civil liberties / opposition ──────────────────────────────
            'kazakhstan opposition', 'kazakhstan dissident',
            'kazakhstan press freedom', 'kazakhstan protest',
            'kazakhstan civil society',
        ],
        'reddit_keywords': [
            'Kazakhstan', 'Tokayev', 'Astana', 'Almaty',
            'Tengiz', 'Kashagan', 'Kazatomprom', 'CPC pipeline',
            'Middle Corridor', 'Kazakhstan China', 'Kazakhstan Russia',
            'Kazakhstan uranium', 'Kazakhstan referendum'
        ]
    },
    'moldova': {
        # ── QUERY TIER (first 8 = the only keywords APIs ever see) ──
        'keywords': [
            'Moldova', 'Transnistria', 'Gagauzia', 'Maia Sandu',
            'Moldova Russia', 'Moldova election', 'Chisinau', 'Moldova energy',
            # ── RELEVANCE NET (v1.5 gate reads the FULL list) ──
            # Political / interference axis
            'Igor Dodon', 'Ilan Shor', 'Shor network', 'Victory bloc',
            'Moldova interference', 'Moldova hybrid', 'Moldova disinformation',
            'vote buying Moldova', 'Moldova referendum', 'Moldova EU accession',
            'Moldova pro-Russian', 'Moldova opposition protest',
            # Transnistria / security axis
            'Tiraspol', 'Operational Group of Russian Forces',
            'Russian peacekeepers Transnistria', 'Security Zone Dniester',
            'Cobasna ammunition', 'Transnistria settlement',
            # Gagauzia axis
            'Evghenia Gutul', 'Comrat', 'Gagauzia autonomy',
            # Energy blackmail axis
            'Moldovagaz', 'Gazprom Moldova', 'Cuciurgan', 'MGRES',
            'Moldova gas crisis', 'Moldova electricity', 'Moldova blackout',
            # Romanian (native script -- the gate and native GDELT read these)
            'alegeri Moldova', 'ingerința rusă', 'șantaj energetic',
            'Transnistria separatism', 'aderare UE Moldova',
            # Russian (Transnistria/Gagauzia information space is RU-first)
            'Приднестровье', 'Гагаузия',
            'выборы в Молдове', 'Кишинёв',
            'вмешательство России Молдова',
            'энергетический кризис Молдова',
            'миротворцы Приднестровье',
            'Тирасполь',
        ],
        'reddit_keywords': [
            'moldova', 'transnistria', 'gagauzia', 'sandu', 'chisinau',
            'moldova election', 'moldova russia', 'moldovan',
            'tiraspol', 'moldova energy',
        ]
    },
    'uk': {
        # v1.9.2 (Nov 4 2026). NEVER add bare 'UK' or 'uk' here: the v1.5
        # relevance gate is a substring match and 'uk' sits inside 'Ukraine'.
        # Same reason the Telegram branch below skips the UK.
        # ── QUERY TIER (first 8 = the only keywords APIs ever see) ──
        'keywords': [
            'United Kingdom', 'Britain', 'Downing Street', 'Andy Burnham',
            'City of London', 'gilts', 'Falklands', 'British government',
            # ── RELEVANCE NET (v1.5 gate reads the FULL list) ──
            # Government / politics
            'Westminster', 'Whitehall', 'Burnham government', 'John Healey',
            'Chancellor of the Exchequer', 'Treasury UK', 'Ed Miliband',
            'Reform UK', 'Nigel Farage', 'Kemi Badenoch', 'British prime minister',
            'Starmer', 'British',
            # City of London / dirty money (lens 1: other people's influence)
            'Londongrad', 'London laundromat', 'OFSI', 'Office of Financial Sanctions',
            'Companies House', 'unexplained wealth order', 'National Crime Agency',
            'oligarch London', 'Russian money London', 'Gulf investment London',
            'Qatar Investment Authority', 'sovereign wealth London', 'London property sanctions',
            'Lloyds of London', 'London Metal Exchange', 'shadow fleet insurance',
            # City of London / UK economy (lens 2: why the City matters at home)
            'FTSE 100', 'Bank of England', 'sterling', 'pound sterling', 'gilt yields',
            'UK borrowing', 'Office for Budget Responsibility', 'fiscal rules',
            'Autumn Budget', 'UK inflation', 'UK recession', 'London Stock Exchange',
            'wealth tax', 'non-dom', 'UK tax rise',
            # Overseas territories / bases
            'Falkland Islands', 'Malvinas', 'Gibraltar', 'Chagos', 'Diego Garcia',
            'Akrotiri', 'Dhekelia', 'British Indian Ocean Territory',
            'British overseas territory', 'South Georgia', 'British Antarctic Territory',
            # Union / devolution
            'Scotland independence', 'SNP', 'Holyrood', 'Northern Ireland',
            'Stormont', 'Windsor Framework', 'Irish Sea border',
            # Security / alliances
            'AUKUS', 'Royal Navy', 'British Army', 'Royal Air Force', 'Ministry of Defence',
            'Trident', 'Faslane', 'GCHQ', 'MI5', 'MI6', 'Five Eyes',
            'British troops Ukraine', 'coalition of the willing', 'Storm Shadow',
            # Hybrid / sabotage (the Russia-in-Britain lane)
            'undersea cable UK', 'Russian sabotage Britain', 'Salisbury',
            'arson London Russia', 'UK espionage',
        ],
        'reddit_keywords': [
            'United Kingdom', 'Britain', 'British', 'Burnham', 'Downing Street',
            'City of London', 'gilts', 'Bank of England', 'Falklands',
            'Gibraltar', 'Chagos', 'AUKUS', 'Scotland independence',
            'Northern Ireland', 'Healey budget',
        ]
    },
    # Dec 23 2026 -- Romania (Russia-front build #1). The deep reading lives
    # in rhetoric_tracker_romania.py; this entry feeds the Europe landing card.
    'romania': {
        # ── QUERY TIER (first 8 = the only keywords APIs ever see) ──
        'keywords': [
            'Romania', 'Bucharest', 'Romanian airspace', 'Constanta',
            'Romania drone', 'Nicusor Dan', 'Tulcea', 'Sulina',
            # ── RELEVANCE NET (v1.5 gate reads the FULL list) ──
            'Romanian', 'Luca Niculescu', 'Galati', 'Danube Delta', 'Mihail Kogalniceanu',
            'Deveselu', 'Romania NATO', 'Romania Russia', 'Romania sabotage',
            'Romania Black Sea', 'Romanian waters', 'Romania Moldova', 'Calin Georgescu',
            'Romania election', 'AUR party', 'George Simion', 'Neptun Deep',
            # Romanian (native script -- the gate and native GDELT read these)
            'România', 'spațiul aerian', 'dronă rusească', 'drona ruseasca',
            'Marea Neagră', 'MApN', 'CSAT', 'sabotaj', 'Nicușor Dan',
            # Russian (how Moscow frames it)
            'Румыния', 'Бухарест', 'Констанца',
        ],
        'reddit_keywords': [
            'romania', 'romanian', 'bucharest', 'constanta', 'tulcea',
            'romania drone', 'romania russia', 'nicusor dan',
        ]
    },
    # Dec 23 2026 -- the Baltics (Russia-front build #2). The deep reading is in
    # rhetoric_tracker_baltics.py; these feed the three Europe landing cards.
    # NEVER add bare 'Riga': the v1.5 gate is a substring match and 'riga'
    # sits inside 'frigate'.
    'lithuania': {
        # ── QUERY TIER (first 8 = the only keywords APIs ever see) ──
        'keywords': [
            'Lithuania', 'Vilnius', 'Lithuanian', 'Suwalki Gap',
            'Lithuania drone', 'Lithuania Belarus', 'Kaliningrad', 'Lithuania balloons',
            # ── RELEVANCE NET (v1.5 gate reads the FULL list) ──
            'Gitanas Nauseda', 'Seimas', 'Kaunas', 'Klaipeda', 'Vilnius airport',
            'Lithuanian airspace', 'Lithuania border', 'German brigade Lithuania',
            'Panzerbrigade 45', 'Lithuania Russia', 'Lithuania NATO', 'Lithuania sabotage',
            # Lithuanian
            'Lietuva', 'Lietuvos', 'dronas', 'balionai', 'Baltarusija',
            # Russian
            'Литва', 'Вильнюс', 'Калининград',
        ],
        'reddit_keywords': [
            'lithuania', 'lithuanian', 'vilnius', 'suwalki', 'kaliningrad', 'lithuania belarus',
        ]
    },
    'latvia': {
        'keywords': [
            'Latvia', 'Latvian', 'Riga Latvia', 'Latvia drone',
            'Latvia Russia', 'Latvia Belarus', 'Daugavpils', 'Rezekne',
            'Edgars Rinkevics', 'Saeima', 'Latvian airspace', 'Latvia border',
            'Latvia NATO', 'Latvia sabotage', 'Latvia Russian speakers', 'Latvia migrants',
            'in Riga', 'Riga airport',
            # Latvian
            'Latvija', 'Latvijas', 'drons', 'Krievija', 'Baltkrievija',
            # Russian
            'Латвия', 'Рига',
        ],
        'reddit_keywords': [
            'latvia', 'latvian', 'riga', 'daugavpils', 'latvia russia',
        ]
    },
    'estonia': {
        'keywords': [
            'Estonia', 'Tallinn', 'Estonian', 'Narva',
            'Estonia airspace', 'Estonia Russia', 'Estlink', 'Estonia drone',
            'Riigikogu', 'Tartu', 'Estonian airspace',
            'Estonia border', 'Estonia NATO', 'Estonia sabotage', 'Gulf of Finland',
            'Balticconnector', 'Estonia GPS jamming', 'Auvere',
            # Estonian
            'Eesti', 'Venemaa', 'droon', 'õhuruum',
            # Russian
            'Эстония', 'Таллин', 'Нарва',
        ],
        'reddit_keywords': [
            'estonia', 'estonian', 'tallinn', 'narva', 'estonia russia',
        ]
    },
    # Dec 23 2026 -- Bulgaria (Russia-front build #3). The deep reading lives in
    # rhetoric_tracker_bulgaria.py; this entry feeds the Europe landing card.
    # No bare 'Sofia' (a common first name) and no bare Cyrillic 'дрон' (Russian
    # uses the same word): the v1.5 gate is a substring match.
    'bulgaria': {
        # ── QUERY TIER (first 8 = the only keywords APIs ever see) ──
        'keywords': [
            'Bulgaria', 'Bulgarian', 'Rumen Radev', 'Varna',
            'Burgas', 'Bulgaria Russia', 'Bulgaria drone', 'Bulgaria Black Sea',
            # ── RELEVANCE NET (v1.5 gate reads the FULL list) ──
            'Sofia, Bulgaria', 'Roumen Radev', 'Iliana Iotova', 'Progressive Bulgaria',
            'Kozloduy', 'Novo Selo', 'Bezmer', 'Graf Ignatievo', 'TurkStream', 'Balkan Stream',
            'Lukoil Neftohim', 'Bulgarian waters', 'Bulgaria NATO', 'Bulgaria sanctions',
            'Bulgaria veto', 'Shabla',
            # Bulgarian (native script -- the gate and native GDELT read these)
            'България', 'Радев', 'Черно море', 'Бургас', 'Варна', 'Козлодуй', 'Нефтохим',
            # Russian (how Moscow frames it)
            'Болгария', 'Болгарии',
        ],
        'reddit_keywords': [
            'bulgaria', 'bulgarian', 'radev', 'varna', 'burgas', 'bulgaria russia',
        ]
    },
    # Dec 24 2026 -- Finland (Russia-front build #4). The deep reading lives in
    # rhetoric_tracker_finland.py; this entry feeds the Europe landing card.
    # No bare 'Suomi' alone in the query tier; no 'finnish' alone in reddit.
    'finland': {
        # ── QUERY TIER (first 8 = the only keywords APIs ever see) ──
        'keywords': [
            'Finland', 'Finnish', 'Helsinki', 'Gulf of Finland',
            'Finland Russia', 'Finland drone', 'Finland border', 'Lapland',
            # ── RELEVANCE NET (v1.5 gate reads the FULL list) ──
            'Alexander Stubb', 'Petteri Orpo', 'Antti Hakkanen', 'Finnish airspace', 'Finnish Air Force',
            'Finnish Border Guard', 'Rovaniemi', 'Kouvola', 'Kotka', 'Loviisa', 'Porvoo', 'Pihtipudas',
            'Estlink', 'Balticconnector', 'Kola Peninsula', 'Finland NATO', 'Finland sabotage',
            # Finnish (native script -- the gate and native GDELT read these)
            'Suomen', 'Venäjä', 'itäraja', 'drooni', 'ilmatila', 'Rajavartiolaitos', 'Puolustusvoimat',
            # Russian (how Moscow frames it)
            'Финляндия', 'Финляндии', 'Финский залив',
        ],
        'reddit_keywords': [
            'finland', 'helsinki', 'gulf of finland', 'finland russia', 'stubb', 'orpo',
        ]
    },
}

# ========================================
# REDDIT CONFIGURATION — EUROPE
# ========================================
EUROPE_BACKEND_VERSION = '1.11.0'  # Dec 23 2026: stored Pressure Index readable from Redis again (upstash_unwrap), refresh per country every 12h instead of a full re-scan per deploy, 24h/48h/30d rescans gated per window, travel advisories kept in Redis; (1.10.2) Nov 6 2026: dashboard serves the last stored score between refreshes (was a blank card 4h-12h after each refresh) and sends cached_at; (1.10.1) Nov 5 2026: source census -- 10 blocked/dead feeds via Google News site: queries, lenient XML parsing; (1.10.0) Nov 4 2026 (night): UK rhetoric tracker on europe_rhetoric_engine; (1.9.3) Nov 4 2026 (late): uk_city_pulse (City of London, gilts, Lloyd's, LME); (1.9.2) United Kingdom target (City of London, gilts, territories, AUKUS); (1.9.1) Nov 3 2026 (late): Belgium Euroclear + Albania protest/migrant keywords; (1.9.0) Hungary financial pulse; (1.8.0) Europe actor matrix; (1.7.0) every live tracker boosts its card, military read

# v1.4.1 (Oct 3 2026) -- ONE version, ONE User-Agent.
# Europe was carrying both problems at once. The version: '/' said 1.1.0, the
# dashboard said 1.2.0, the Reddit UA said 1.4.0, and the API banner said
# v1.1.0 -- four answers to "which build is live?" from one process. The UA:
# ten copies of a spoofed Chrome string, the largest concentration on the
# platform.
# Both now derive from the line above.
REDDIT_USER_AGENT = f"AsifahAnalytics-Europe/{EUROPE_BACKEND_VERSION} (OSINT monitoring tool)"

# ── v1.5.0 (Nov 1 2026) public ?force gate ─────────────────────────────
# ?force=true on a public endpoint ran a live scan for anyone on the internet.
# Now: one forced rescan per endpoint path per 15 minutes (Upstash SET NX EX).
# Inside the window the request gets the cache. No Redis -> allowed (fail-open).
def _public_force_allowed(key):
    _url = os.environ.get('UPSTASH_REDIS_URL')
    _tok = os.environ.get('UPSTASH_REDIS_TOKEN')
    if not (_url and _tok):
        return True
    try:
        _r = requests.get(f"{_url}/set/force_gate:europe:{key.strip('/').replace('/', ':')}/1/NX/EX/900",
                          headers={'Authorization': f'Bearer {_tok}'}, timeout=4)
        return _r.json().get('result') == 'OK'
    except Exception:
        return True


# WATCH AFTER DEPLOY -- Europe is the one to actually watch. Its feeds are
# Meduza, The Moscow Times, Kyiv Independent, Ukrinform and ISW: exile and
# wartime outlets that are themselves under attack and therefore the most
# likely on the platform to sit behind hostile-bot filtering. If any of them
# starts refusing an identified client, feed_health will name it, and the fix
# is a documented per-feed exception at that call site -- NOT a quiet return
# to ten disguises. An honest default with three named exceptions is a
# position you can defend; ten anonymous ones is not.
EUROPE_USER_AGENT = (f"AsifahAnalytics-Europe/{EUROPE_BACKEND_VERSION} "
                     f"(OSINT monitoring tool; +https://asifahanalytics.com)")

# Nov 1 2026: crawler-form UA for feeds that reject non-browser-looking clients
# (Meduza and the other independent-Russian-media RSS). Names us truthfully --
# the convention Googlebot uses -- instead of the spoofed Chrome string that
# lived at seven call sites. If a feed starts 403-ing, feed_health will say so.
EUROPE_FEED_USER_AGENT = (f"Mozilla/5.0 (compatible; AsifahAnalytics-Europe/{EUROPE_BACKEND_VERSION}; "
                          f"+https://asifahanalytics.com)")
# v1.2.0 (Sep 21 2026) -- per-target Reddit outcome, surfaced on /health.
# v1.3.0 (Sep 27 2026) -- ALSO written to Redis. This process gets OOM-killed
# at 512MB every few days (Render events: Sep 23, Sep 26), and an in-memory
# dict does not survive that. On Sep 27 /health reported last_run=null and
# cache_entries=0 six hours after a clean 16-country scan, which read exactly
# like "Europe never ran" -- for an hour, we believed it.
REDDIT_HEALTH = {'mechanism': 'search.rss', 'targets': {}, 'last_run': None}
# Dec 19, 2026 -- Reddit closed its public feeds; /health says so (reddit_status.py).
from reddit_status import health_block as _reddit_health_block
REDDIT_HEALTH.update(_reddit_health_block())
try:
    import social_search   # Dec 22, 2026: Bluesky keyword search + Lemmy
    SOCIAL_SEARCH_AVAILABLE = True
except Exception as _e:   # never let a new source stop the backend booting
    social_search = None
    SOCIAL_SEARCH_AVAILABLE = False
    print(f"[Social Search] module unavailable: {_e}")
REDDIT_HEALTH_REDIS_KEY = 'europe:reddit:health'
PROCESS_STARTED_AT = datetime.now(timezone.utc).isoformat()


def _save_reddit_health_redis():
    """Persist the Reddit health block so a restart cannot erase the record."""
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    try:
        requests.post(
            f"{UPSTASH_REDIS_URL}/set/{REDDIT_HEALTH_REDIS_KEY}",
            headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}",
                     "Content-Type": "application/json"},
            params={"EX": 7 * 24 * 3600},
            data=json.dumps(REDDIT_HEALTH, default=str),
            timeout=5,
        )
        return True
    except Exception as e:
        print(f"[Europe v1.3] Reddit health save error: {str(e)[:80]}")
        return False


# ── Feed health (v1.4.0, Sep 27 2026) ─────────────────────────────────
# Nine RSS fetchers in this file, each of them careful about a single bad
# fetch and none of them keeping any history. A feed can therefore fail
# every time, forever, and never look worse than a bad night -- which is
# how feeds.reuters.com stayed in the config for days after Reuters
# retired it. feed_health keeps the history in Upstash and says which of
# quiet / silent / failing / dead a feed actually is.
try:
    from feed_health import record_fetch as _feed_record, feed_report as _feed_report
    _FEED_HEALTH = True
except ImportError:
    _feed_record = None
    _feed_report = None
    _FEED_HEALTH = False
    print("[Europe v1.4] feed_health not installed -- feed deaths will stay silent")


def _rss_record(feed_url, label, items=0, http_status=None, error=None, t0=None):
    """One line per fetch outcome. Never raises -- instrumentation must not
    be able to break the thing it is measuring."""
    if not _feed_record:
        return
    try:
        _feed_record('europe', feed_url, items=items, label=label,
                     http_status=http_status, error=error,
                     duration_ms=((time.time() - t0) * 1000) if t0 else None)
    except Exception as _e:
        print(f"[Europe v1.4] feed_health record failed: {str(_e)[:80]}")


def get_feed_health_report():
    """Feed-by-feed status for /health. 'needs_attention' is the list to read."""
    if not _feed_report:
        return {'state': 'could_not_assess',
                'reason': 'feed_health module not installed'}
    return _feed_report('europe')


def _load_reddit_health_redis():
    """Read the persisted Reddit health block (survives OOM restarts)."""
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return None
    try:
        r = requests.get(
            f"{UPSTASH_REDIS_URL}/get/{REDDIT_HEALTH_REDIS_KEY}",
            headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
            timeout=5,
        )
        if r.ok:
            raw = (r.json() or {}).get('result')
            if raw:
                return json.loads(raw) if isinstance(raw, str) else raw
    except Exception as e:
        print(f"[Europe v1.3] Reddit health load error: {str(e)[:80]}")
    return None
REDDIT_SUBREDDITS = {
    'greenland': ['Greenland', 'europe', 'geopolitics', 'worldnews', 'Denmark', 'Arctic', 'Mining', 'RareEarthMetals'],
    'ukraine': ['ukraine', 'UkraineWarVideoReport', 'UkrainianConflict', 'europe', 'geopolitics', 'worldnews'],
    'russia': ['russia', 'europe', 'geopolitics', 'worldnews'],
    'poland': ['poland', 'Polska', 'europe', 'geopolitics', 'worldnews'],
    'turkey': ['Turkey', 'turkish', 'europe', 'geopolitics', 'worldnews', 'syriancivilwar'],
    'cyprus': ['cyprus', 'europe', 'geopolitics', 'worldnews', 'unitedkingdom'],
    'greece': ['greece', 'europe', 'geopolitics', 'worldnews', 'CredibleDefense'],
    'azerbaijan': ['azerbaijan', 'europe', 'geopolitics', 'worldnews', 'CredibleDefense'],
    'armenia': ['armenia', 'europe', 'geopolitics', 'worldnews', 'CredibleDefense', 'ArmeniaAzerbaijan'],
    'hungary': ['hungary', 'europe', 'geopolitics', 'worldnews', 'europeanunion'],
    'belarus': ['belarus', 'europe', 'geopolitics', 'worldnews', 'CredibleDefense'],
    'turkmenistan': ['CentralAsia', 'geopolitics', 'worldnews', 'energy'],
    'kazakhstan': ['Kazakhstan', 'CentralAsia', 'geopolitics', 'worldnews', 'CredibleDefense'],
    # v1.2.0 (Sep 21 2026) -- these three had reddit_keywords but no subreddits
    'albania': ['albania', 'europe', 'geopolitics', 'worldnews'],
    'belgium': ['belgium', 'europe', 'geopolitics', 'worldnews'],
    'moldova': ['moldova', 'romania', 'europe', 'geopolitics', 'worldnews'],
    'uk': ['unitedkingdom', 'ukpolitics', 'UKPersonalFinance', 'Scotland', 'northernireland', 'europe', 'geopolitics', 'worldnews'],   # v1.9.2
    'romania': ['romania', 'europe', 'geopolitics', 'worldnews', 'CredibleDefense'],   # Dec 23 2026
    'lithuania': ['lithuania', 'baltics', 'europe', 'geopolitics', 'worldnews'],    # Dec 23 2026
    'latvia': ['latvia', 'baltics', 'europe', 'geopolitics', 'worldnews'],          # Dec 23 2026
    'estonia': ['Eesti', 'baltics', 'europe', 'geopolitics', 'worldnews'],          # Dec 23 2026
    'bulgaria': ['bulgaria', 'europe', 'geopolitics', 'worldnews'],                  # Dec 23 2026
    'finland': ['Finland', 'europe', 'geopolitics', 'worldnews', 'CredibleDefense'],   # Dec 24 2026
}

# ========================================
# EUROPEAN ESCALATION KEYWORDS
# ========================================
ESCALATION_KEYWORDS = [
    'strike', 'attack', 'bombing', 'airstrike', 'missile', 'rocket',
    'military operation', 'offensive', 'retaliate', 'retaliation',
    'response', 'counterattack', 'invasion', 'incursion',
    'shelling', 'artillery', 'drone strike', 'drone attack',
    'threatens', 'warned', 'vowed', 'promised to strike',
    'will respond', 'severe response', 'consequences',
    'mobilization', 'troops deployed', 'forces gathering',
    'military buildup', 'reserves called up',
    'killed', 'dead', 'casualties', 'wounded', 'injured',
    'death toll', 'fatalities',
    'article 5', 'collective defense', 'nato response',
    'nuclear threat', 'nuclear posture', 'tactical nuclear',
    'airspace violation', 'airspace closed', 'no-fly zone',
    'sovereignty violation', 'territorial integrity',
    'flight cancellations', 'cancelled flights', 'suspend flights',
    'suspended flights', 'airline suspends', 'halted flights',
    'grounded flights', 'travel advisory',
    'do not travel', 'avoid all travel', 'reconsider travel',
    'lufthansa suspend', 'lufthansa cancel',
    'air france suspend', 'air france cancel',
    'british airways suspend', 'british airways cancel',
    'klm suspend', 'klm cancel',
    'ryanair suspend', 'ryanair cancel',
    'wizz air suspend', 'wizz air cancel',
    'lot polish suspend', 'lot polish cancel',
    'sas suspend', 'sas cancel',
    'finnair suspend', 'finnair cancel',
    'norwegian air suspend', 'norwegian air cancel',
    'border incident', 'border violation', 'hybrid attack',
    'cyber attack', 'sabotage', 'disinformation',
    # Active war escalation (v1.2.0)
    'intercepts missile', 'intercepts ballistic missile',
    'intercepts drone', 'shoots down drone', 'shoots down missile',
    'air defense activated', 'air defense fires',
    'base attacked', 'base hit', 'base struck',
    'embassy hit', 'embassy attacked', 'embassy struck',
    'port attacked', 'port struck', 'oil facility attacked',
    'invokes article 5', 'article 5 invoked',
    'scrambles jets', 'jets scrambled',
    'airspace closed war', 'flights grounded war',
    'fragments fell', 'debris fell', 'shrapnel hit',
    'ballistic missile intercepted', 'cruise missile intercepted',
    'regime change', 'operation epic fury'
]

# ========================================
# EUROPEAN NOTAM MONITORING
# ========================================



# ========================================
# SCORING ALGORITHM HELPER FUNCTIONS
# ========================================
def calculate_time_decay(published_date, current_time, half_life_days=2.0):
    """Calculate exponential time decay for article relevance"""
    try:
        if isinstance(published_date, str):
            pub_dt = datetime.fromisoformat(published_date.replace('Z', '+00:00'))
        else:
            pub_dt = published_date

        if pub_dt.tzinfo is None:
            pub_dt = pub_dt.replace(tzinfo=timezone.utc)

        age_hours = (current_time - pub_dt).total_seconds() / 3600
        age_days = age_hours / 24

        decay_factor = math.exp(-math.log(2) * age_days / half_life_days)
        return decay_factor
    except Exception:
        return 0.1


def get_source_weight(source_name):
    """Get credibility weight for a source"""
    if not source_name:
        return 0.3

    source_lower = source_name.lower()

    for tier_data in SOURCE_WEIGHTS.values():
        for source in tier_data['sources']:
            if source.lower() in source_lower or source_lower in source.lower():
                return tier_data['weight']

    return 0.5


def detect_keyword_severity(text):
    """Detect highest severity keywords in text"""
    if not text:
        return 1.0

    text_lower = text.lower()

    for severity_level in ['active_war', 'diplomatic_crisis', 'critical', 'high', 'elevated', 'moderate']:
        for keyword in KEYWORD_SEVERITY[severity_level]['keywords']:
            if keyword in text_lower:
                return KEYWORD_SEVERITY[severity_level]['multiplier']

    return 1.0


def detect_deescalation(text):
    """Check if article indicates de-escalation"""
    if not text:
        return False

    text_lower = text.lower()

    for keyword in DEESCALATION_KEYWORDS:
        if keyword in text_lower:
            return True

    return False


SOCIAL_SOURCE_HINTS = (
    'r/', 'reddit', 'bluesky', 'bsky', 'telegram', 'nitter',
    'social', 'mirror', 'lemmy')

EXPANDED_PRESSURE_SIGNALS = {
    'kinetic': {
        'weight': 1.8,
        'phrases': [
            'missile strike', 'drone strike', 'air strike', 'airstrike',
            'shelling', 'artillery barrage', 'cross-border fire',
            'frontline breakthrough', 'incursion', 'sabotage',
            'intercepts', 'explosions', 'hybrid attack',
            # RU / UK / FR -- repaired Jul 16 2026: previous strings were
            # UTF-8 double-encoded (mojibake) and could never match.
            'ракетный удар', 'беспилотник', 'обстрел',
            'ракетний удар', 'дрон', 'обстріл',
            'frappe de missile', 'attaque de drone', 'bombardement',
        ],
    },
    'mobilization': {
        'weight': 1.2,
        'phrases': [
            'mobilization', 'reserve call-up', 'troop movement',
            'nato reinforcement', 'air defense activation', 'snap exercise',
            'state of emergency', 'embassy drawdown', 'border closure',
            'мобилизация', 'призыв резервистов', 'учения',
            'мобілізація', 'евакуація', 'посилення ппо',
            'mobilisation', 'evacuation', 'renforts',
        ],
    },
    'structural': {
        'weight': 0.8,
        'phrases': [
            'energy infrastructure', 'power outage', 'blackout',
            'refugee surge', 'grain corridor', 'port closure',
            'sanctions evasion', 'rail sabotage', 'cyberattack',
            'отключение электроэнергии', 'беженцы',
            'відключення світла', 'біженці',
            'coupure de courant', 'refugies', 'cyberattaque',
        ],
    },
}


def _article_source_name(article):
    source = article.get('source', 'Unknown')
    if isinstance(source, dict):
        return source.get('name', 'Unknown')
    return str(source or 'Unknown')


def _is_social_source(source_name):
    source_lower = (source_name or '').lower()
    return any(hint in source_lower for hint in SOCIAL_SOURCE_HINTS)


def _calibrated_source_weight(source_name, source_weight):
    if not _is_social_source(source_name):
        return source_weight
    if 'telegram' in source_name.lower():
        return min(source_weight, 0.55)
    return min(source_weight, 0.42)


def detect_expanded_pressure_signals(text):
    """Return additive pressure bonus and labels from multilingual pressure phrases."""
    text_lower = (text or '').lower()
    labels = []
    bonus = 0.0
    for label, config in EXPANDED_PRESSURE_SIGNALS.items():
        if any(phrase.lower() in text_lower for phrase in config['phrases']):
            labels.append(label)
            bonus += config['weight']
    return min(bonus, 3.0), labels


def detect_diplomatic_signals(articles):
    """
    Scan articles for official diplomatic action signals (OD, embassy closure, etc.).
    Returns the highest-severity signal found and when it was first detected.
    """
    best_signal = {
        'signal_type': None,
        'signal_detected_at': None,
        'signal_phrase': None,
        'signal_source': None,
        'signal_url': None,
    }

    signal_priority = ['embassy_closure', 'ordered_departure', 'level_4_do_not_travel', 'level_3_reconsider']
    best_priority_index = len(signal_priority)

    for article in articles:
        title = (article.get('title') or '').lower()
        description = (article.get('description') or '').lower()
        content = (article.get('content') or '').lower()
        full_text = f"{title} {description} {content}"

        source_name = article.get('source', {}).get('name', 'Unknown')
        published_date = article.get('publishedAt', '')

        for signal_type in signal_priority:
            signal_config = DIPLOMATIC_SIGNAL_KEYWORDS[signal_type]
            priority_index = signal_priority.index(signal_type)

            for phrase in signal_config['phrases']:
                if phrase in full_text:
                    try:
                        if isinstance(published_date, str):
                            pub_dt = datetime.fromisoformat(published_date.replace('Z', '+00:00'))
                        else:
                            pub_dt = published_date
                        if pub_dt.tzinfo is None:
                            pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                    except Exception:
                        pub_dt = datetime.now(timezone.utc)

                    if (priority_index < best_priority_index or
                        (priority_index == best_priority_index and
                         best_signal['signal_detected_at'] is not None and
                         pub_dt > best_signal['signal_detected_at'])):

                        best_priority_index = priority_index
                        best_signal = {
                            'signal_type': signal_type,
                            'signal_detected_at': pub_dt,
                            'signal_phrase': phrase,
                            'signal_source': source_name,
                            'signal_url': article.get('url', ''),
                        }
                    break

    if best_signal['signal_type']:
        print(f"[Europe v1.1] DIPLOMATIC SIGNAL: {best_signal['signal_type']}")
        print(f"  Phrase: \"{best_signal['signal_phrase']}\"")
        print(f"  Source: {best_signal['signal_source']}")
        print(f"  Date: {best_signal['signal_detected_at']}")

    return best_signal


def calculate_advisory_floor(signal_type, signal_detected_at):
    """
    Calculate the current probability floor based on signal type and time decay.
    Returns int floor percentage, or 0 if no floor applies.
    """
    if not signal_type or not signal_detected_at:
        return 0

    signal_config = DIPLOMATIC_SIGNAL_KEYWORDS.get(signal_type)
    if not signal_config:
        return 0

    now = datetime.now(timezone.utc)

    if signal_detected_at.tzinfo is None:
        signal_detected_at = signal_detected_at.replace(tzinfo=timezone.utc)

    days_since = (now - signal_detected_at).total_seconds() / 86400

    for max_days, floor_pct in signal_config['floor_schedule']:
        if days_since <= max_days:
            print(f"[Europe v1.1] Advisory floor: {floor_pct}% ({signal_type}, {days_since:.1f}d since detection)")
            return floor_pct

    print(f"[Europe v1.1] Advisory floor: 0% (signal expired, {days_since:.1f}d old)")
    return 0


# ============================================
# RHETORIC + MILITARY POSTURE BOOST HELPERS
# v1.2.0 — April 2026
# Reads Greenland rhetoric tracker from Redis and
# military posture alert level to apply calibrated
# boosts to calculate_threat_probability().
# Same pattern as ME backend Lebanon/Yemen wiring.
# ============================================

# Rhetoric level → probability boost (Greenland inverted model:
# US pressure = primary threat signal, not classic outbound strike actor)
RHETORIC_BOOST_TABLE = {
    0: 0,    # Baseline — no boost
    1: 2,    # Rhetoric — minor signal
    2: 6,    # Pressure — active coercion detected
    3: 10,   # Crisis — formal protests, NATO consultations
    4: 14,   # Confrontation — unilateral actions, military deployment
    5: 20,   # Rupture — military incident, annexation attempt
}

# Military posture alert_level → probability boost
MILITARY_POSTURE_BOOST_TABLE = {
    'normal':   0,
    'elevated': 4,
    'high':     9,
    'surge':    15,
}


# v1.7.0 (Nov 2 2026): the ME military tracker writes its scan to
# 'military_tracker_cache', per-actor reads under actor_summaries[<id>].
# Every regional reader (this file, Asia, WHA) asked for 'military_cache',
# a key nothing writes -- so every regional military boost has read nothing.
MILITARY_CACHE_KEY = 'military_tracker_cache'
_MIL_LEVELS = ('normal', 'elevated', 'high', 'surge')

# Europe cards whose country is a military-tracker actor. Russia is left out
# on purpose: its rhetoric read already folds in russia_military_level, so a
# second military boost would count the same evidence twice.
MILITARY_BOOST_TARGETS = {'ukraine', 'poland', 'turkey', 'greece', 'cyprus',
                          'armenia', 'hungary', 'kazakhstan',
                          'uk',   # v1.9.2: Royal Navy / Akrotiri / South Atlantic posture
                          'romania',   # Dec 23 2026: ME military tracker 'romania' actor
                          'lithuania', 'latvia', 'estonia',   # Dec 23 2026: need the ME military tracker's Baltic actors (read nothing until then)
                          'bulgaria',   # Dec 23 2026: ME military tracker 'bulgaria' actor
                          'finland'}    # Dec 24 2026: ME military tracker 'finland' actor (ME PR with this build)


def _read_military_cache():
    """The ME military tracker's last scan (dict) or None. Never raises."""
    try:
        if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
            return None
        resp = requests.get(
            f'{UPSTASH_REDIS_URL}/get/{MILITARY_CACHE_KEY}',
            headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
            timeout=4
        )
        result = resp.json().get('result')
        return json.loads(result) if result else None
    except Exception as e:
        print(f'[Europe v1.7] Military cache read error: {str(e)[:80]}')
        return None


def _get_military_posture_level(target):
    """(alert_level, state) for one actor from the ME military tracker.

    v1.7.0: was a placeholder returning the TUPLE ('normal', 0), which callers
    then used as a dict key -- the boost was always 0 and the card payload
    carried a tuple where a word belonged. state: 'read' | 'unread'.
    """
    data = _read_military_cache()
    if not data:
        return 'normal', 'unread'
    actor = (data.get('actor_summaries') or {}).get(target) or {}
    level = actor.get('alert_level', 'normal')
    if level not in _MIL_LEVELS:
        level = 'normal'
    return level, 'read'


def _get_generic_rhetoric_level(target):
    """(level, state) for any Europe tracker, translated exactly as the Europe
    BLUF translates it (europe_regional_bluf.get_theatre_level). v1.7.0."""
    try:
        from europe_regional_bluf import get_theatre_level, TRACKER_KEYS as _EU_TRACKERS
        if target not in _EU_TRACKERS:
            return 0, 'not_tracked'      # Albania, Belgium, Turkmenistan: no tracker yet
        return get_theatre_level(target)
    except Exception as e:
        print(f'[Europe v1.7] {target} rhetoric read error: {str(e)[:80]}')
        return 0, 'unread'


def _get_russia_rhetoric_level():
    """
    Read Russia rhetoric tracker levels from Redis.
    Returns (theatre_level, military_level, nuclear_level) tuple.
    Falls back to (0, 0, 0) gracefully if unavailable.

    Redis key: rhetoric:russia:latest
    Written by: rhetoric_tracker_russia.py every 12h
    """
    try:
        if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
            return 0, 0, 0
        resp = requests.get(
            f'{UPSTASH_REDIS_URL}/get/rhetoric:russia:latest',
            headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
            timeout=4
        )
        result = resp.json().get('result')
        if not result:
            return 0, 0, 0
        data = json.loads(result)
        theatre_level  = data.get('theatre_level', 0)
        military_level = data.get('russia_military_level', 0)
        nuclear_level  = data.get('nuclear_level', 0)
        arctic_level   = data.get('arctic_level', 0)
        hybrid_level   = data.get('hybrid_level', 0)
        print(f'[Europe v1.3] Russia rhetoric: theatre L{theatre_level}, '
              f'mil L{military_level}, nuc L{nuclear_level}, '
              f'arctic L{arctic_level}, hybrid L{hybrid_level}')
        # Use the highest signal vector as the driver
        # Nuclear elevates more aggressively — it's a qualitative escalation
        effective_level = max(theatre_level, military_level)
        if nuclear_level >= 3:
            effective_level = max(effective_level, nuclear_level + 1)
        return effective_level, military_level, nuclear_level
    except Exception as e:
        print(f'[Europe v1.3] Russia rhetoric Redis read error: {str(e)[:80]}')
        return 0, 0, 0


def _get_greenland_rhetoric_level():
    """
    Read Greenland rhetoric tracker composite level from Redis.
    Returns (theatre_level, us_pressure_level) tuple.
    Falls back to (0, 0) gracefully if unavailable.
    """
    try:
        if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
            return 0, 0
        resp = requests.get(
            f'{UPSTASH_REDIS_URL}/get/rhetoric:greenland:latest',
            headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
            timeout=4
        )
        result = resp.json().get('result')
        if not result:
            return 0, 0
        data = json.loads(result)
        theatre_level  = data.get('theatre_level', 0)
        us_level       = data.get('us_pressure_level', 0)
        print(f'[Europe v1.2] Greenland rhetoric: theatre L{theatre_level}, US pressure L{us_level}')
        return theatre_level, us_level
    except Exception as e:
        print(f'[Europe v1.2] Rhetoric Redis read error: {str(e)[:80]}')
        return 0, 0


def _get_greenland_military_boost():
    """
    Arctic-specific military boost for Greenland conflict probability.

    Problem this solves: the NATO theatre alert level runs HIGH/SURGE due to
    Turkey/Cyprus/Israel posture from the Iran conflict. Reading NATO or even
    the EUCOM theatre-level bleeds that into Greenland inappropriately.

    Solution: read Denmark and Greenland actor signals directly from Redis,
    then filter to only count signals that are genuinely Arctic/sovereignty-
    related (Arktisk Kommando, Pituffik, Danish frigate, Sirius patrol).
    A Danish frigate deployment to Nuuk = real Greenland signal.
    Incirlik on alert = not a Greenland signal.

    Returns (posture_label, boost_int) tuple.
    """
    ARCTIC_KEYWORDS = [
        'arktisk', 'arctic', 'greenland', 'grønland', 'pituffik', 'thule',
        'nuuk', 'sirius', 'danish frigate', 'danish navy', 'danish patrol',
        'p-8 greenland', 'danish armed forces greenland', 'danish defence',
        'baffin', 'giuk', 'kola', 'northern fleet', 'svalbard',
    ]

    try:
        if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
            return 'normal', 0

        # v1.7.0: right key ('military_tracker_cache') and right shape
        # (actor_summaries) -- this read 'military_cache'.'actors', which
        # does not exist, so Greenland's military boost was always 0.
        data = _read_military_cache()
        if not data:
            return 'normal', 0
        actors = data.get('actor_summaries') or {}

        # Only look at Denmark and Greenland actors — never NATO aggregate
        arctic_actors = ['denmark', 'greenland']
        arctic_signal_count = 0
        max_actor_level = 'normal'
        level_order = ['normal', 'elevated', 'high', 'surge']

        for actor_id in arctic_actors:
            actor = actors.get(actor_id, {})
            if not actor:
                continue

            alert_level = actor.get('alert_level', 'normal')
            top_signals = actor.get('top_signals', [])

            # Count only signals that contain Arctic-specific keywords
            for sig in top_signals:
                sig_text = (
                    sig.get('article_title', '') + ' ' +
                    sig.get('hotspot_location', '') + ' ' +
                    sig.get('query', '')
                ).lower()

                if any(kw in sig_text for kw in ARCTIC_KEYWORDS):
                    arctic_signal_count += 1

            # Only elevate if this actor has Arctic-specific signals
            if arctic_signal_count > 0:
                if level_order.index(alert_level) > level_order.index(max_actor_level):
                    max_actor_level = alert_level

        # Apply a dampened boost table for Greenland military —
        # Danish military activity is sovereignty DEFENSE, not offense.
        # Cap at +6 (elevated equivalent) unless we have strong Arctic signals.
        GREENLAND_MIL_BOOST = {
            'normal':   0,
            'elevated': 3,   # Dampened vs standard +4
            'high':     6,   # Dampened vs standard +9
            'surge':    10,  # Dampened vs standard +15
        }

        # Further dampen if we have few specific Arctic signals
        boost = GREENLAND_MIL_BOOST.get(max_actor_level, 0)
        if arctic_signal_count == 0:
            boost = 0
            max_actor_level = 'normal'
            print('[Europe v1.2] Greenland mil: no Arctic-specific signals found — boost suppressed')
        elif arctic_signal_count < 3 and boost > 3:
            boost = 3
            print(f'[Europe v1.2] Greenland mil: only {arctic_signal_count} Arctic signals — boost dampened to +{boost}')

        print(f'[Europe v1.2] Greenland mil: {arctic_signal_count} Arctic signals, actor level {max_actor_level}, boost +{boost}')
        return max_actor_level, boost

    except Exception as e:
        print(f'[Europe v1.2] Greenland mil boost error: {str(e)[:80]}')
        return 'normal', 0


import pressure_index  # Dec 23 2026: shared Pressure Index rules

_pi_rx_cache = {}


def _pi_target_rx(target):
    """Words that mark an English article as about this target (accent-blind)."""
    if target not in _pi_rx_cache:
        terms = list(TARGET_KEYWORDS.get(target, {}).get('keywords', []) or [])
        terms.append(str(target or '').replace('_', ' '))
        _pi_rx_cache[target] = pressure_index.terms_regex(terms)
    return _pi_rx_cache[target]


def calculate_threat_probability(articles, days_analyzed=7, target='ukraine'):
    """
    Calculate sophisticated threat probability score.
    Same v2.1 algorithm as Middle East backend.

    Dec 23 2026: counting and scale come from the shared pressure_index.py
    (only articles about the country, each once; points bend toward 95;
    rhetoric and military boosts go inside the curve).
    """

    articles_offered = len(articles or [])
    articles, off_topic_dropped, repeats_dropped = pressure_index.relevant_articles(
        articles, _pi_target_rx(target))
    if articles_offered:
        print(f"[{target}] Pressure Index: {len(articles)} of {articles_offered} articles counted "
              f"({off_topic_dropped} off-topic, {repeats_dropped} repeats)")

    if not articles:
        baseline_adjustment = TARGET_BASELINES.get(target, {}).get('base_adjustment', 0)
        return {
            'probability': min(25 + baseline_adjustment, 99),
            'momentum': 'stable',
            'breakdown': {
                'base_score': 25,
                'baseline_adjustment': baseline_adjustment,
                'article_count': 0,
                'weighted_score': 0,
                'time_decay_applied': True,
                'deescalation_detected': False
            }
        }

    current_time = datetime.now(timezone.utc)

    weighted_score = 0
    deescalation_count = 0
    recent_articles = 0
    older_articles = 0

    article_details = []

    for article in articles:
        title = article.get('title', '')
        description = article.get('description', '')
        content = article.get('content', '')
        full_text = f"{title} {description} {content}"

        source_name = _article_source_name(article)
        published_date = article.get('publishedAt', '')

        time_decay = calculate_time_decay(published_date, current_time)
        source_weight = _calibrated_source_weight(source_name, get_source_weight(source_name))
        severity_multiplier = detect_keyword_severity(full_text)
        pressure_bonus, pressure_labels = detect_expanded_pressure_signals(full_text)
        severity_multiplier = min(severity_multiplier + pressure_bonus, 8.0)
        is_deescalation = detect_deescalation(full_text)

        if is_deescalation:
            article_contribution = -3 * time_decay * source_weight
            deescalation_count += 1
        else:
            article_contribution = time_decay * source_weight * severity_multiplier

        weighted_score += article_contribution

        try:
            pub_dt = datetime.fromisoformat(published_date.replace('Z', '+00:00'))
            age_hours = (current_time - pub_dt).total_seconds() / 3600

            if age_hours <= 48:
                recent_articles += 1
            else:
                older_articles += 1
        except Exception:
            older_articles += 1

        article_details.append({
            'source': source_name,
            'source_weight': source_weight,
            'time_decay': round(time_decay, 3),
            'severity': severity_multiplier,
            'pressure_signals': pressure_labels,
            'is_social_source': _is_social_source(source_name),
            'deescalation': is_deescalation,
            'contribution': round(article_contribution, 2)
        })

    # Calculate momentum
    if recent_articles > 0 and older_articles > 0:
        recent_density = recent_articles / 2.0
        older_density = older_articles / (days_analyzed - 2) if days_analyzed > 2 else older_articles
        momentum_ratio = recent_density / older_density if older_density > 0 else 2.0

        if momentum_ratio > 1.5:
            momentum = 'increasing'
            momentum_multiplier = 1.2
        elif momentum_ratio < 0.7:
            momentum = 'decreasing'
            momentum_multiplier = 0.8
        else:
            momentum = 'stable'
            momentum_multiplier = 1.0
    else:
        momentum = 'stable'
        momentum_multiplier = 1.0

    weighted_score *= momentum_multiplier

    unique_sources = len(set(d['source'] for d in article_details))
    social_signal_count = sum(1 for d in article_details if d.get('is_social_source'))
    non_social_signal_count = len(article_details) - social_signal_count
    pressure_signal_count = sum(1 for d in article_details if d.get('pressure_signals'))
    source_diversity_bonus = min(5.0, max(0, unique_sources - 3) * 0.4)
    social_corroboration_bonus = 0.0
    if social_signal_count and non_social_signal_count >= 2:
        social_corroboration_bonus = min(4.0, social_signal_count * 0.35)
    weighted_score += source_diversity_bonus + social_corroboration_bonus

    base_score = 25
    baseline_adjustment = TARGET_BASELINES.get(target, {}).get('base_adjustment', 0)

    if weighted_score < 0:
        probability = max(10, base_score + baseline_adjustment + weighted_score)
    else:
        probability = base_score + baseline_adjustment + (weighted_score * 0.8)

    # Dec 23 2026: keep the raw points; the one bend toward 95 comes at the end.
    raw_points = max(10.0, float(probability))
    probability = int(pressure_index.soft_ceiling(raw_points))

    # ========================================
    # v2.9.0: TRAVEL ADVISORY FLOOR SYSTEM
    # Highest number wins: OSINT score vs advisory floor
    # ========================================
    diplomatic_signal = detect_diplomatic_signals(articles)
    advisory_floor = 0

    if diplomatic_signal['signal_type']:
        advisory_floor = calculate_advisory_floor(
            diplomatic_signal['signal_type'],
            diplomatic_signal['signal_detected_at']
        )

    if advisory_floor > 0 and advisory_floor > probability:
        print(f"[Europe v1.1] FLOOR OVERRIDE: OSINT={probability}% -> Advisory floor={advisory_floor}%")
        probability = advisory_floor

    # Final cap (advisory floor can push to 95% max, never 100%)
    probability = min(probability, 95)

    # ============================================
    # RHETORIC + MILITARY POSTURE BOOSTS (v1.2.0; rewired v1.7.0 Nov 2 2026)
    # Applied after the advisory floor.
    # v1.7.0: only Greenland and Russia were ever wired, so eleven live
    # trackers (Ukraine, Poland, Moldova, Belarus, Turkey, Greece, Cyprus,
    # Armenia, Azerbaijan, Hungary, Kazakhstan) never touched their own card.
    # Greenland and Russia keep their bespoke reads; every other tracker uses
    # the Europe BLUF's translation. Military posture is read from the ME
    # military tracker for the countries it tracks (see MILITARY_BOOST_TARGETS).
    # ============================================
    rhetoric_boost    = 0
    mil_boost         = 0
    rhetoric_level    = 0
    rhetoric_state    = 'not_tracked'
    us_pressure_level = 0
    mil_posture       = 'normal'
    mil_state         = 'not_tracked'

    if target == 'greenland':
        # Read rhetoric tracker — theatre level drives primary boost.
        # US pressure level adds secondary signal (it's the threat actor here).
        rhetoric_level, us_pressure_level = _get_greenland_rhetoric_level()
        rhetoric_boost = RHETORIC_BOOST_TABLE.get(rhetoric_level, 0)

        # US pressure amplifier: if US pressure level yields a higher boost,
        # use that instead (more conservative = higher probability)
        us_boost = RHETORIC_BOOST_TABLE.get(us_pressure_level, 0)
        if us_boost > rhetoric_boost:
            rhetoric_boost = us_boost
            print(f'[Europe v1.2] Greenland: US pressure L{us_pressure_level} overrides theatre L{rhetoric_level} boost')

        # Military posture — only count Arctic-specific signals from Denmark/Greenland
        # actors. Explicitly excludes NATO aggregate to prevent Iran-conflict
        # theatre elevation (Turkey/Cyprus/Israel) from bleeding into Greenland score.
        mil_posture, mil_boost = _get_greenland_military_boost()
        mil_state = 'read'

    elif target == 'russia':
        # Russia rhetoric tracker is live — read from Redis directly
        rhetoric_level, military_level, nuclear_level = _get_russia_rhetoric_level()
        rhetoric_boost = RHETORIC_BOOST_TABLE.get(rhetoric_level, 0)
        # Nuclear signaling adds a flat penalty on top — it's qualitatively different
        if nuclear_level >= 3:
            rhetoric_boost = min(rhetoric_boost + 5, 20)
            print(f'[Europe v1.3] Russia nuclear L{nuclear_level} — +5 penalty applied')

    else:
        rhetoric_level, rhetoric_state = _get_generic_rhetoric_level(target)
        rhetoric_boost = RHETORIC_BOOST_TABLE.get(rhetoric_level, 0)

    if target in ('greenland', 'russia'):
        rhetoric_state = 'read'

    if target in MILITARY_BOOST_TARGETS:
        mil_posture, mil_state = _get_military_posture_level(target)
        mil_boost = MILITARY_POSTURE_BOOST_TABLE.get(mil_posture, 0)

    total_boost = rhetoric_boost + mil_boost

    # Dec 23 2026 (shared Pressure Index): boosts join the raw points before
    # the bend, so they no longer land on top of a capped score.
    pre_boost   = probability
    probability = pressure_index.finalize(raw_points, {'rhetoric': rhetoric_boost, 'military': mil_boost},
                                          floor=advisory_floor)
    if total_boost > 0:
        print(f'[Europe v1.2] {target} boost: rhetoric +{rhetoric_boost} (L{rhetoric_level}) + mil +{mil_boost} ({mil_posture}) = +{total_boost} | {pre_boost}% → {probability}%')

    print(f"[Europe v1.1] {target} scoring:")
    print(f"  Base score: {base_score}")
    print(f"  Baseline adjustment: {baseline_adjustment}")
    print(f"  Total articles: {len(articles)}")
    print(f"  Recent (48h): {recent_articles}")
    print(f"  Weighted score: {weighted_score:.2f}")
    print(f"  Momentum: {momentum} ({momentum_multiplier}x)")
    print(f"  De-escalation articles: {deescalation_count}")
    print(f"  Advisory floor: {advisory_floor}% ({diplomatic_signal.get('signal_type', 'none')})")
    print(f"  Final probability: {probability}%")

    return {
        'probability': probability,
        'momentum': momentum,
        'breakdown': {
            'raw_points': round(raw_points + total_boost, 1),
            'articles_offered': articles_offered,
            'off_topic_dropped': off_topic_dropped,
            'repeats_dropped': repeats_dropped,
            'formula': 'shared pressure_index: soft_ceiling(base 25 + adjustment + weighted*0.8 + boosts), floor = advisory',
            'base_score': base_score,
            'baseline_adjustment': baseline_adjustment,
            'article_count': len(articles),
            'recent_articles_48h': recent_articles,
            'older_articles': older_articles,
            'weighted_score': round(weighted_score, 2),
            'source_diversity_bonus': round(source_diversity_bonus, 2),
            'social_corroboration_bonus': round(social_corroboration_bonus, 2),
            'unique_sources': unique_sources,
            'social_signal_count': social_signal_count,
            'non_social_signal_count': non_social_signal_count,
            'pressure_signal_count': pressure_signal_count,
            'momentum_multiplier': momentum_multiplier,
            'deescalation_count': deescalation_count,
            'advisory_floor': advisory_floor,
            'advisory_signal_type': diplomatic_signal.get('signal_type'),
            'advisory_signal_phrase': diplomatic_signal.get('signal_phrase'),
            'advisory_signal_source': diplomatic_signal.get('signal_source'),
            'rhetoric_boost':         rhetoric_boost,
            'rhetoric_level':         rhetoric_level,
            'rhetoric_state':         rhetoric_state,   # read | stale | unread | not_tracked (v1.7.0)
            'military_state':         mil_state,        # read | unread | not_tracked (v1.7.0)
            'us_pressure_level':      us_pressure_level,
            'military_posture':       mil_posture,
            'military_boost':         mil_boost,
            'time_decay_applied': True,
            'source_weighting_applied': True,
            'formula': 'max(base(25) + adjustment + (weighted_score * 0.8), advisory_floor)'
        },
        'top_contributors': sorted(article_details,
                                   key=lambda x: abs(x['contribution']),
                                   reverse=True)[:15]
    }


# ========================================
# RATE LIMITING
# ========================================
def check_rate_limit():
    """Check if rate limit has been exceeded"""
    global rate_limit_data

    current_time = time.time()

    if current_time >= rate_limit_data['reset_time']:
        rate_limit_data['requests'] = 0
        rate_limit_data['reset_time'] = current_time + RATE_LIMIT_WINDOW

    if rate_limit_data['requests'] >= RATE_LIMIT:
        return False

    rate_limit_data['requests'] += 1
    return True


def get_rate_limit_info():
    """Get current rate limit status"""
    current_time = time.time()
    remaining = RATE_LIMIT - rate_limit_data['requests']
    resets_in = int(rate_limit_data['reset_time'] - current_time)

    return {
        'requests_used': rate_limit_data['requests'],
        'requests_remaining': max(0, remaining),
        'requests_limit': RATE_LIMIT,
        'resets_in_seconds': max(0, resets_in)
    }


# ========================================
# NEWS API FUNCTIONS
# ========================================
# ── NewsAPI via the shared newsapi_gateway (Oct 18 2026) ──────────────
# A FALLBACK, not a feed: real requests only when GDELT is blind (or have=
# says this scan is thin); 24h cache; one 100/day key budgeted across all
# five backends. [] is never "no news" -- the reason is in the log and at
# GET /api/newsapi/health. Key: NEWSAPI_GATEWAY_KEY (NEWSAPI_KEY retired).
try:
    from newsapi_gateway import newsapi_fetch as _napi_fetch, register_newsapi_routes
    register_newsapi_routes(app)
except ImportError:
    _napi_fetch = None
    print("[Europe v1.1] newsapi_gateway missing -- NewsAPI off (no direct fallback, by design)")

# Article Reader (Dec 19 2026, trafilatura). Registers /api/feeds/replacements
# (feed addresses that dead/failing outlets publish today -- suggestions only)
# and /api/feeds/article-reader (status).
try:
    from article_reader import register_feed_finder_routes
    register_feed_finder_routes(app, 'europe')
except Exception as e:
    print(f"[App] Article Reader routes failed to register: {e}")

def fetch_newsapi_articles(query, days=7, language='en', label=None, have=None):
    """NewsAPI through the gateway. NewsAPI-native dicts."""
    if _napi_fetch is None:
        return []
    return _napi_fetch(query, days=days, language=language, page_size=100,
                       label=label, have=have, prefix='europe')


# ── Shared GDELT gateway (Jul 23 2026) ────────────────────────────────
# Europe runs ~20 background threads on 6-12h cycles that boot within seconds
# of each other, so they re-align and hammer GDELT together. A live scan showed
# dozens of consecutive "GDELT eng: HTTP 429" lines and Russia reporting
# "827 articles fetched (0 from GDELT)". The gateway serialises and paces every
# GDELT call on this backend behind one semaphore.
try:
    from gdelt_gateway import gdelt_fetch as _gw_fetch
    _GDELT_GATEWAY = True
except ImportError:
    print("[Europe v1.1] gdelt_gateway not available -- using direct GDELT calls")
    _GDELT_GATEWAY = False

# ═══════════════════════════════════════════════════════════════════════
# BOOT STAGGER (Jul 23 2026)
# ═══════════════════════════════════════════════════════════════════════
# Europe starts ~20 background threads within seconds of each other. Each then
# loops on a 6h or 12h cycle -- so they stay IN PHASE and re-converge on every
# tick, producing a simultaneous spike of article fetching, GDELT calls and
# memory four times a day. The boot log shows the first of those spikes
# directly: several trackers scanning while the app is still coming up.
#
# Rather than bury a different delay inside each of ~20 tracker files, this
# defers the START CALL itself. Each tracker keeps its own loop untouched; it
# simply begins its cycle at a different wall-clock minute, and stays offset
# from then on.
#
# Offsets are minutes. Keep them distinct; the exact values matter less than
# the spacing. Weather is left immediate -- it is cheap and short.
import threading as _stagger_threading
import time as _stagger_time

_STAGGER_ENABLED = os.environ.get('DISABLE_BOOT_STAGGER', '').lower() not in ('1', 'true', 'yes')


def _staggered_start(fn, delay_minutes, name):
    """Start a background refresh after `delay_minutes`, off the boot path."""
    if not _STAGGER_ENABLED or delay_minutes <= 0:
        try:
            fn()
        except Exception as e:
            print(f"[Stagger] {name}: immediate start failed: {str(e)[:110]}")
        return

    def _runner():
        _stagger_time.sleep(delay_minutes * 60)
        try:
            fn()
            print(f"[Stagger] {name}: background refresh started (+{delay_minutes}m)")
        except Exception as e:
            print(f"[Stagger] {name}: start failed: {str(e)[:110]}")

    _stagger_threading.Thread(target=_runner, daemon=True,
                              name=f'stagger-{name}').start()
    print(f"[Stagger] {name}: queued for +{delay_minutes}m")


def fetch_gdelt_articles(query, days=7, language='eng'):
    """Fetch articles from GDELT -- routed through the shared gateway.

    This is the busiest GDELT caller on the backend: it is invoked per theatre
    per language, which is why the logs fill with "[Europe v1.1] GDELT eng:
    HTTP 429". Article shape preserved exactly (`source` is a dict).
    """
    if _GDELT_GATEWAY:
        _lang_map_gw = {'eng': 'en', 'rus': 'ru', 'fra': 'fr', 'ukr': 'uk',
                        'pol': 'pl', 'dan': 'da', 'deu': 'de', 'ara': 'ar',
                        'hun': 'hu', 'ron': 'ro', 'bel': 'be', 'bul': 'bg', 'fin': 'fi'}
        _q = f"({query})" if ' OR ' in query else query
        raw = _gw_fetch(_q, language=language, timespan=f'{days}d',
                        maxrecords=75, label=f'europe/{language}')
        return [{
            'title':       a.get('title', ''),
            'description': a.get('title', ''),
            'url':         a.get('url', ''),
            'publishedAt': a.get('published', ''),
            'source':      {'name': a.get('source') or 'GDELT'},
            'content':     a.get('title', ''),
            'language':    _lang_map_gw.get(language, 'en'),
        } for a in raw]

    try:
        wrapped_query = f"({query})" if ' OR ' in query else query

        params = {
            'query': wrapped_query,
            'mode': 'artlist',
            'maxrecords': 75,
            'timespan': f'{days}d',
            'format': 'json',
            'sourcelang': language
        }

        response = requests.get(GDELT_BASE_URL, params=params, timeout=(5, 15))

        if response.status_code == 200:
            data = response.json()
            articles = data.get('articles', [])

            standardized = []
            lang_map = {
                'eng': 'en', 'rus': 'ru', 'fra': 'fr',
                'ukr': 'uk', 'pol': 'pl', 'dan': 'da',
                'deu': 'de', 'ara': 'ar', 'bul': 'bg', 'fin': 'fi'
            }
            lang_code = lang_map.get(language, 'en')

            for article in articles:
                standardized.append({
                    'title': article.get('title', ''),
                    'description': article.get('title', ''),
                    'url': article.get('url', ''),
                    'publishedAt': article.get('seendate', ''),
                    'source': {'name': article.get('domain', 'GDELT')},
                    'content': article.get('title', ''),
                    'language': lang_code
                })

            print(f"[Europe v1.1] GDELT {language}: Fetched {len(standardized)} articles")
            return standardized

        print(f"[Europe v1.1] GDELT {language}: HTTP {response.status_code}")
        return []
    except Exception as e:
        print(f"[Europe v1.1] GDELT {language} error: {e}")
        return []


def fetch_reddit_posts(target, keywords, days=7):
    """Fetch Reddit posts via search.rss (Atom). v1.2.0 -- Sep 21, 2026.

    Was search.json. search.rss needs no OAuth and no UA games, and was
    verified live Sep 20. Every non-200 is now RECORDED in REDDIT_HEALTH
    instead of falling through in silence, and a 429 stands down the rest
    of this target's subreddits rather than knocking on each one.
    """
    # v-Dec19-2026: Reddit closed its public feeds (see reddit_status.py).
    from reddit_status import reddit_off
    if reddit_off('Europe threat scan'):
        return []
    print(f"[Europe v1.2] Reddit: Starting fetch for {target}")

    subreddits = REDDIT_SUBREDDITS.get(target, [])
    if not subreddits:
        REDDIT_HEALTH['targets'][target] = {
            'status': 'no_subreddits_configured',
            'at': datetime.now(timezone.utc).isoformat()}
        return []

    from html import unescape as _unescape
    all_posts = []
    atom = '{http://www.w3.org/2005/Atom}'

    if days <= 1:
        time_filter = "day"
    elif days <= 7:
        time_filter = "week"
    elif days <= 30:
        time_filter = "month"
    else:
        time_filter = "year"

    # NOTE: still the first 3 reddit_keywords (see handover 4.1 -- a
    # deliberate precision guard until the keyword lists are restructured).
    query = " OR ".join(keywords[:3])
    counts = {'ok': 0, 'empty': 0, 'http_error': 0, 'rate_limited': 0,
              'parse_error': 0, 'exception': 0, 'skipped_after_429': 0}

    for i, subreddit in enumerate(subreddits):
        if counts['rate_limited']:
            counts['skipped_after_429'] = len(subreddits) - i
            print(f"[Europe v1.2] Reddit: 429 earlier -- skipping "
                  f"{len(subreddits) - i} remaining subreddits for {target}")
            break
        try:
            url = f"https://www.reddit.com/r/{subreddit}/search.rss"
            params = {
                "q": query,
                "restrict_sr": "on",
                "sort": "new",
                "t": time_filter,
                "limit": 25
            }
            headers = {"User-Agent": REDDIT_USER_AGENT}

            time.sleep(2)
            response = requests.get(url, params=params, headers=headers, timeout=10)

            if response.status_code == 429:
                counts['rate_limited'] += 1
                print(f"[Europe v1.2] Reddit r/{subreddit}: HTTP 429 rate limited")
                continue
            if response.status_code != 200:
                counts['http_error'] += 1
                print(f"[Europe v1.2] Reddit r/{subreddit}: HTTP {response.status_code}")
                continue

            try:
                root = _lenient_root(response.content)
            except ET.ParseError:
                counts['parse_error'] += 1
                print(f"[Europe v1.2] Reddit r/{subreddit}: unparseable feed "
                      f"({len(response.content)} bytes)")
                continue

            entries = root.findall(f'{atom}entry')
            for entry in entries:
                title = (entry.findtext(f'{atom}title') or '').strip()
                link_el = entry.find(f'{atom}link')
                link = link_el.get('href', '') if link_el is not None else ''
                published = (entry.findtext(f'{atom}published')
                             or entry.findtext(f'{atom}updated') or '')
                raw_html = entry.findtext(f'{atom}content') or ''
                text = _unescape(re.sub(r'<[^>]+>', ' ', raw_html))
                text = re.sub(r'\s+', ' ', text).strip()
                # Reddit's own boilerplate, not content
                text = re.sub(r'submitted by\s+/u/\S+.*$', '', text).strip()

                all_posts.append({
                    "title": title[:200],
                    "description": text[:300],
                    "url": link,
                    "publishedAt": published,
                    "source": {"name": f"r/{subreddit}"},
                    "content": text,
                    "language": "en"
                })

            if entries:
                counts['ok'] += 1
            else:
                counts['empty'] += 1
            print(f"[Europe v1.2] Reddit r/{subreddit}: Found {len(entries)} posts")

        except Exception as e:
            counts['exception'] += 1
            print(f"[Europe v1.2] Reddit r/{subreddit} error: {str(e)[:120]}")
            continue

    REDDIT_HEALTH['targets'][target] = dict(
        counts, posts=len(all_posts), subreddits=len(subreddits),
        at=datetime.now(timezone.utc).isoformat())
    REDDIT_HEALTH['last_run'] = datetime.now(timezone.utc).isoformat()
    _save_reddit_health_redis()      # v1.3.0 -- survive the OOM restart
    print(f"[Europe v1.2] Reddit: Total {len(all_posts)} posts | {counts}")
    return all_posts


# Dec 22, 2026: where a Reddit keyword is a common word elsewhere ('Turkey'
# the bird in Christmas week, 'Rama', 'RAF'), social search uses these.
SOCIAL_KEYWORD_OVERRIDES = {
    'turkey':  ['Erdogan', 'Ankara', 'Turkish'],
    'albania': ['Albania', 'Tirana', 'Albanian'],
    'cyprus':  ['Cyprus', 'Nicosia', 'Akrotiri'],
}


def fetch_social_lane(target, keywords, days=7):
    """The social-commentary lane for a threat scan. v1.0 -- Dec 22, 2026.

    Reddit (empty while REDDIT_ENABLED is off) plus the open replacement:
    Bluesky keyword search and Lemmy, searched with the target's existing
    reddit_keywords. Same as the Middle East backend. Never raises.
    """
    posts = fetch_reddit_posts(target, keywords, days)
    if SOCIAL_SEARCH_AVAILABLE:
        try:
            posts = posts + social_search.search_commentary(
                target, SOCIAL_KEYWORD_OVERRIDES.get(target, keywords), days)
        except Exception as e:
            print(f"[Social Search] {target} error: {str(e)[:120]}")
    return posts


# ========================================
# EUROPEAN RSS FEEDS
# ========================================
def fetch_kyiv_independent_rss():
    """Fetch articles from Kyiv Independent RSS"""
    articles = []
    feed_url = 'https://news.google.com/rss/search?q=site:kyivindependent.com&hl=en&gl=US&ceid=US:en'   # census Nov 5: own feed 404

    try:
        print("[Europe v1.1] Kyiv Independent: Fetching RSS...")
        headers = {
            'User-Agent': EUROPE_USER_AGENT,
        }
        _t0 = time.time()
        response = requests.get(feed_url, headers=headers, timeout=15)

        if response.status_code != 200:
            print(f"[Europe v1.1] Kyiv Independent: HTTP {response.status_code}")
            _rss_record(feed_url, 'Kyiv Independent', http_status=response.status_code, t0=_t0)
            return []

        root = _lenient_root(response.content)
        items = root.findall('.//item')

        for item in items[:20]:
            title_elem = item.find('title')
            link_elem = item.find('link')
            pubDate_elem = item.find('pubDate')
            description_elem = item.find('description')

            if title_elem is not None and link_elem is not None:
                pub_date = pubDate_elem.text if pubDate_elem is not None else datetime.now(timezone.utc).isoformat()
                description = ''
                if description_elem is not None and description_elem.text:
                    description = description_elem.text[:500]

                articles.append({
                    'title': title_elem.text or '',
                    'description': description,
                    'url': link_elem.text or '',
                    'publishedAt': pub_date,
                    'source': {'name': 'Kyiv Independent'},
                    'content': description,
                    'language': 'en'
                })

        print(f"[Europe v1.1] Kyiv Independent: ✓ Fetched {len(articles)} articles")

        _rss_record(feed_url, 'Kyiv Independent', items=len(articles), http_status=200, t0=_t0)

    except Exception as e:
        print(f"[Europe v1.1] Kyiv Independent error: {str(e)[:100]}")
        _rss_record(feed_url, 'Kyiv Independent', error=e, t0=_t0)

    return articles


def fetch_meduza_rss():
    """Fetch articles from Meduza (independent Russian media, English edition)"""
    articles = []
    feed_url = 'https://meduza.io/rss/en/all'

    try:
        print("[Europe v1.1] Meduza: Fetching RSS...")
        headers = {
            'User-Agent': EUROPE_FEED_USER_AGENT
        }
        _t0 = time.time()
        response = requests.get(feed_url, headers=headers, timeout=15)

        if response.status_code != 200:
            print(f"[Europe v1.1] Meduza: HTTP {response.status_code}")
            _rss_record(feed_url, 'Meduza', http_status=response.status_code, t0=_t0)
            return []

        root = _lenient_root(response.content)
        items = root.findall('.//item')

        for item in items[:20]:
            title_elem = item.find('title')
            link_elem = item.find('link')
            pubDate_elem = item.find('pubDate')
            description_elem = item.find('description')

            if title_elem is not None and link_elem is not None:
                pub_date = pubDate_elem.text if pubDate_elem is not None else datetime.now(timezone.utc).isoformat()
                description = ''
                if description_elem is not None and description_elem.text:
                    description = description_elem.text[:500]

                articles.append({
                    'title': title_elem.text or '',
                    'description': description,
                    'url': link_elem.text or '',
                    'publishedAt': pub_date,
                    'source': {'name': 'Meduza'},
                    'content': description,
                    'language': 'en'
                })

        print(f"[Europe v1.1] Meduza: ✓ Fetched {len(articles)} articles")

        _rss_record(feed_url, 'Meduza', items=len(articles), http_status=200, t0=_t0)

    except Exception as e:
        print(f"[Europe v1.1] Meduza error: {str(e)[:100]}")
        _rss_record(feed_url, 'Meduza', error=e, t0=_t0)

    return articles


def fetch_isw_rss():
    """Fetch articles from Institute for the Study of War (ISW)"""
    articles = []
    feed_url = 'https://news.google.com/rss/search?q=site:understandingwar.org&hl=en&gl=US&ceid=US:en'   # census Nov 5: own feed 403

    try:
        print("[Europe v1.1] ISW: Fetching RSS...")
        headers = {
            'User-Agent': EUROPE_FEED_USER_AGENT
        }
        _t0 = time.time()
        response = requests.get(feed_url, headers=headers, timeout=15)

        if response.status_code != 200:
            print(f"[Europe v1.1] ISW: HTTP {response.status_code}")
            _rss_record(feed_url, 'ISW', http_status=response.status_code, t0=_t0)
            return []

        root = _lenient_root(response.content)
        items = root.findall('.//item')

        for item in items[:15]:
            title_elem = item.find('title')
            link_elem = item.find('link')
            pubDate_elem = item.find('pubDate')
            description_elem = item.find('description')

            if title_elem is not None and link_elem is not None:
                pub_date = pubDate_elem.text if pubDate_elem is not None else datetime.now(timezone.utc).isoformat()
                description = ''
                if description_elem is not None and description_elem.text:
                    description = description_elem.text[:500]

                articles.append({
                    'title': title_elem.text or '',
                    'description': description,
                    'url': link_elem.text or '',
                    'publishedAt': pub_date,
                    'source': {'name': 'ISW'},
                    'content': description,
                    'language': 'en'
                })

        print(f"[Europe v1.1] ISW: ✓ Fetched {len(articles)} articles")

        _rss_record(feed_url, 'ISW', items=len(articles), http_status=200, t0=_t0)

    except Exception as e:
        print(f"[Europe v1.1] ISW error: {str(e)[:100]}")
        _rss_record(feed_url, 'ISW', error=e, t0=_t0)

    return articles


def fetch_arctic_today_rss():
    """Fetch articles from Arctic Today"""
    articles = []
    feed_url = 'https://news.google.com/rss/search?q=site:arctictoday.com&hl=en&gl=US&ceid=US:en'   # census Nov 5: own feed returned non-XML

    try:
        print("[Europe v1.1] Arctic Today: Fetching RSS...")
        headers = {
            'User-Agent': EUROPE_FEED_USER_AGENT
        }
        _t0 = time.time()
        response = requests.get(feed_url, headers=headers, timeout=15)

        if response.status_code != 200:
            print(f"[Europe v1.1] Arctic Today: HTTP {response.status_code}")
            _rss_record(feed_url, 'Arctic Today', http_status=response.status_code, t0=_t0)
            return []

        root = _lenient_root(response.content)
        items = root.findall('.//item')

        for item in items[:15]:
            title_elem = item.find('title')
            link_elem = item.find('link')
            pubDate_elem = item.find('pubDate')
            description_elem = item.find('description')

            if title_elem is not None and link_elem is not None:
                pub_date = pubDate_elem.text if pubDate_elem is not None else datetime.now(timezone.utc).isoformat()
                description = ''
                if description_elem is not None and description_elem.text:
                    description = description_elem.text[:500]

                articles.append({
                    'title': title_elem.text or '',
                    'description': description,
                    'url': link_elem.text or '',
                    'publishedAt': pub_date,
                    'source': {'name': 'Arctic Today'},
                    'content': description,
                    'language': 'en'
                })

        print(f"[Europe v1.1] Arctic Today: ✓ Fetched {len(articles)} articles")

        _rss_record(feed_url, 'Arctic Today', items=len(articles), http_status=200, t0=_t0)

    except Exception as e:
        print(f"[Europe v1.1] Arctic Today error: {str(e)[:100]}")
        _rss_record(feed_url, 'Arctic Today', error=e, t0=_t0)

    return articles

# ========================================
# ADDITIONAL RSS FEEDS (v1.3.0 — resilience)
# ========================================

def fetch_google_news_rss(query, source_label='Google News', max_articles=15):
    """Generic Google News RSS fetcher — works for any country/topic."""
    articles = []
    feed_url = f"https://news.google.com/rss/search?q={query.replace(' ', '+')}&hl=en&gl=US&ceid=US:en"

    try:
        headers = {'User-Agent': EUROPE_USER_AGENT}
        _t0 = time.time()
        response = requests.get(feed_url, headers=headers, timeout=15)

        if response.status_code != 200:
            print(f"[{source_label}] HTTP {response.status_code}")
            _rss_record(feed_url, source_label, http_status=response.status_code, t0=_t0)
            return []

        root = _lenient_root(response.content)
        items = root.findall('.//item')

        for item in items[:max_articles]:
            title_elem = item.find('title')
            link_elem = item.find('link')
            pubDate_elem = item.find('pubDate')

            if title_elem is not None and link_elem is not None:
                pub_date = pubDate_elem.text if pubDate_elem is not None else datetime.now(timezone.utc).isoformat()
                articles.append({
                    'title': title_elem.text or '',
                    'description': title_elem.text or '',
                    'url': link_elem.text or '',
                    'publishedAt': pub_date,
                    'source': {'name': source_label},
                    'content': title_elem.text or '',
                    'language': 'en'
                })

        print(f"[{source_label}] ✓ {len(articles)} articles")

        _rss_record(feed_url, source_label, items=len(articles), http_status=200, t0=_t0)

    except ET.ParseError as e:
        print(f"[{source_label}] XML parse error: {str(e)[:100]}")
        _rss_record(feed_url, source_label, error=e, t0=_t0)
    except Exception as e:
        print(f"[{source_label}] Error: {str(e)[:100]}")

    return articles


def fetch_daily_sabah_rss():
    """Fetch articles from Daily Sabah (Turkish English-language newspaper)."""
    articles = []
    # Dec 21 2026: Daily Sabah refuses the server (403); Defence Turkey covers the same beat
    feed_url = 'https://www.defenceturkey.com/rss.xml'

    try:
        print("[Europe v1.3] Defence Turkey: Fetching RSS...")
        headers = {'User-Agent': EUROPE_FEED_USER_AGENT}
        _t0 = time.time()
        response = requests.get(feed_url, headers=headers, timeout=15)

        if response.status_code != 200:
            print(f"[Europe v1.3] Defence Turkey: HTTP {response.status_code}")
            _rss_record(feed_url, 'Defence Turkey', http_status=response.status_code, t0=_t0)
            return []

        root = _lenient_root(response.content.lstrip(b'\xef\xbb\xbf'))
        items = root.findall('.//item')

        for item in items[:15]:
            title_elem = item.find('title')
            link_elem = item.find('link')
            pubDate_elem = item.find('pubDate')
            description_elem = item.find('description')

            if title_elem is not None and link_elem is not None:
                pub_date = pubDate_elem.text if pubDate_elem is not None else datetime.now(timezone.utc).isoformat()
                description = description_elem.text[:500] if description_elem is not None and description_elem.text else ''

                articles.append({
                    'title': title_elem.text or '',
                    'description': description,
                    'url': link_elem.text or '',
                    'publishedAt': pub_date,
                    'source': {'name': 'Defence Turkey'},
                    'content': description,
                    'language': 'en'
                })

        print(f"[Europe v1.3] Defence Turkey: ✓ {len(articles)} articles")

        _rss_record(feed_url, 'Defence Turkey', items=len(articles), http_status=200, t0=_t0)

    except Exception as e:
        print(f"[Europe v1.3] Defence Turkey error: {str(e)[:100]}")
        _rss_record(feed_url, 'Defence Turkey', error=e, t0=_t0)

    return articles


def fetch_ukrinform_rss():
    """Fetch articles from Ukrinform (Ukrainian state news agency, English)."""
    articles = []
    feed_url = 'https://www.ukrinform.net/rss/block-lastnews'

    try:
        print("[Europe v1.3] Ukrinform: Fetching RSS...")
        headers = {'User-Agent': EUROPE_FEED_USER_AGENT}
        _t0 = time.time()
        response = requests.get(feed_url, headers=headers, timeout=15)

        if response.status_code != 200:
            print(f"[Europe v1.3] Ukrinform: HTTP {response.status_code}")
            _rss_record(feed_url, 'Ukrinform', http_status=response.status_code, t0=_t0)
            return []

        root = _lenient_root(response.content)
        items = root.findall('.//item')

        for item in items[:20]:
            title_elem = item.find('title')
            link_elem = item.find('link')
            pubDate_elem = item.find('pubDate')
            description_elem = item.find('description')

            if title_elem is not None and link_elem is not None:
                pub_date = pubDate_elem.text if pubDate_elem is not None else datetime.now(timezone.utc).isoformat()
                description = description_elem.text[:500] if description_elem is not None and description_elem.text else ''

                articles.append({
                    'title': title_elem.text or '',
                    'description': description,
                    'url': link_elem.text or '',
                    'publishedAt': pub_date,
                    'source': {'name': 'Ukrinform'},
                    'content': description,
                    'language': 'en'
                })

        print(f"[Europe v1.3] Ukrinform: ✓ {len(articles)} articles")

        _rss_record(feed_url, 'Ukrinform', items=len(articles), http_status=200, t0=_t0)

    except Exception as e:
        print(f"[Europe v1.3] Ukrinform error: {str(e)[:100]}")
        _rss_record(feed_url, 'Ukrinform', error=e, t0=_t0)

    return articles


def fetch_moscow_times_rss():
    """Fetch articles from Moscow Times (independent Russian media, English)."""
    articles = []
    feed_url = 'https://www.themoscowtimes.com/rss/news'

    try:
        print("[Europe v1.3] Moscow Times: Fetching RSS...")
        headers = {'User-Agent': EUROPE_FEED_USER_AGENT}
        _t0 = time.time()
        response = requests.get(feed_url, headers=headers, timeout=15)

        if response.status_code != 200:
            print(f"[Europe v1.3] Moscow Times: HTTP {response.status_code}")
            _rss_record(feed_url, 'Moscow Times', http_status=response.status_code, t0=_t0)
            return []

        root = _lenient_root(response.content)
        items = root.findall('.//item')

        for item in items[:20]:
            title_elem = item.find('title')
            link_elem = item.find('link')
            pubDate_elem = item.find('pubDate')
            description_elem = item.find('description')

            if title_elem is not None and link_elem is not None:
                pub_date = pubDate_elem.text if pubDate_elem is not None else datetime.now(timezone.utc).isoformat()
                description = description_elem.text[:500] if description_elem is not None and description_elem.text else ''

                articles.append({
                    'title': title_elem.text or '',
                    'description': description,
                    'url': link_elem.text or '',
                    'publishedAt': pub_date,
                    'source': {'name': 'Moscow Times'},
                    'content': description,
                    'language': 'en'
                })

        print(f"[Europe v1.3] Moscow Times: ✓ {len(articles)} articles")

        _rss_record(feed_url, 'Moscow Times', items=len(articles), http_status=200, t0=_t0)

    except Exception as e:
        print(f"[Europe v1.3] Moscow Times error: {str(e)[:100]}")
        _rss_record(feed_url, 'Moscow Times', error=e, t0=_t0)

    return articles
  
# ========================================
# BELARUSIAN + UKRAINIAN NATIVE-LANGUAGE RSS FEEDS (v1.4.0)
# Belarusian: Nasha Niva, Zviazda, Euroradio, Radio Svaboda
# Ukrainian:  Ukrainska Pravda (UA), UNIAN (UA), ZN.UA
# Pattern matches existing RSS fetchers — graceful failures, language-tagged output.
# ========================================
def _fetch_native_rss(feed_url, source_name, language, log_prefix='[Europe v1.4]'):
    """Generic RSS fetcher that tags articles with their native language code."""
    articles = []
    try:
        print(f"{log_prefix} {source_name}: Fetching RSS...")
        headers = {'User-Agent': EUROPE_FEED_USER_AGENT}
        _t0 = time.time()
        response = requests.get(feed_url, headers=headers, timeout=15)

        if response.status_code != 200:
            print(f"{log_prefix} {source_name}: HTTP {response.status_code}")
            _rss_record(feed_url, source_name, http_status=response.status_code, t0=_t0)
            return []

        root = _lenient_root(response.content)
        items = root.findall('.//item')

        for item in items[:20]:
            title_elem = item.find('title')
            link_elem = item.find('link')
            pubDate_elem = item.find('pubDate')
            description_elem = item.find('description')

            if title_elem is not None and link_elem is not None:
                pub_date = pubDate_elem.text if pubDate_elem is not None else datetime.now(timezone.utc).isoformat()
                description = description_elem.text[:500] if description_elem is not None and description_elem.text else ''

                articles.append({
                    'title': title_elem.text or '',
                    'description': description,
                    'url': link_elem.text or '',
                    'publishedAt': pub_date,
                    'source': {'name': source_name},
                    'content': description,
                    'language': language,
                })

        print(f"{log_prefix} {source_name}: ✓ {len(articles)} articles ({language})")

        _rss_record(feed_url, source_name, items=len(articles), http_status=200, t0=_t0)

    except Exception as e:
        print(f"{log_prefix} {source_name} error: {str(e)[:100]}")
        _rss_record(feed_url, source_name, error=e, t0=_t0)

    return articles


# ── Belarusian-language native feeds ──
def fetch_nasha_niva_rss():
    """Nasha Niva — primary Belarusian-language opposition outlet (in exile, est. 1906)."""
    return _fetch_native_rss('https://news.google.com/rss/search?q=site:nashaniva.com&hl=ru&gl=BY&ceid=BY:ru', 'Nasha Niva', 'be')

def fetch_zviazda_rss():
    """Zviazda — oldest Belarusian-language publication (state-affiliated counter-narrative)."""
    return _fetch_native_rss('https://news.google.com/rss/search?q=site:zviazda.by&hl=ru&gl=BY&ceid=BY:ru', 'Zviazda', 'be')

def fetch_euroradio_be_rss():
    """Euroradio — independent Belarusian-language broadcaster."""
    return _fetch_native_rss('https://news.google.com/rss/search?q=site:euroradio.fm&hl=en&gl=US&ceid=US:en', 'Euroradio', 'be')   # census: 403

def fetch_svaboda_be_rss():
    """Radio Svaboda — RFE/RL Belarusian service."""
    return _fetch_native_rss('https://www.svaboda.org/api/epiqq', 'Radio Svaboda', 'be')


# ── Ukrainian-language native feeds ──
def fetch_ukrainska_pravda_uk_rss():
    """Ukrainska Pravda (Ukrainian-language) — flagship independent Ukrainian outlet, est. 2000."""
    return _fetch_native_rss('https://www.pravda.com.ua/rss/view_news/', 'Ukrainska Pravda (UA)', 'uk')

def fetch_unian_uk_rss():
    """UNIAN (Ukrainian-language) — first independent Ukrainian news agency, est. 1993."""
    return _fetch_native_rss('https://rss.unian.net/site/news_ukr.rss', 'UNIAN (UA)', 'uk')

def fetch_zn_ua_rss():
    """ZN.UA (Dzerkalo Tyzhnia) — political/economic analysis weekly, Ukrainian-language."""
    return _fetch_native_rss('https://zn.ua/rss/full.rss', 'ZN.UA', 'uk')


# ── Belarus — Russian-language and English-language opposition coverage (v1.4.0 full pass) ──
def fetch_belsat_ru_rss():
    """Belsat — Poland-based Belarusian channel, Russian-language edition. Declared 'extremist' by both Belarus and Russia (highest-signal opposition source)."""
    return _fetch_native_rss('https://news.google.com/rss/search?q=site:belsat.eu&hl=en&gl=US&ceid=US:en', 'Belsat (RU)', 'ru')   # census: connection refused

def fetch_nexta_en_rss():
    """NEXTA — Belarusian opposition Telegram-origin outlet, English RSS."""
    return _fetch_native_rss('https://news.google.com/rss/search?q=site:nexta.tv&hl=en&gl=US&ceid=US:en', 'NEXTA', 'en')   # census: 404

def fetch_rferl_belarus_en_rss():
    """RFE/RL Belarus Service — English-language RSS."""
    return _fetch_native_rss('https://news.google.com/rss/search?q=site:rferl.org+belarus&hl=en&gl=US&ceid=US:en', 'RFE/RL Belarus', 'en')   # census: empty body

def fetch_newsmaker_md_rss():
    # VERIFY-IN-LOGS: wordpress feed path assumed
    return _fetch_native_rss('https://newsmaker.md/feed/', 'NewsMaker', 'ru', '[Europe v1.5]')

def fetch_zdg_md_rss():
    # VERIFY-IN-LOGS: wordpress feed path assumed
    return _fetch_native_rss('https://www.zdg.md/feed/', 'Ziarul de Garda', 'ro', '[Europe v1.5]')

def fetch_viasna_en_rss():
    """Viasna Human Rights Centre — political prisoner tracking, English RSS. Key signal for crackdown intensity."""
    return _fetch_native_rss('https://news.google.com/rss/search?q=site:spring96.org&hl=en&gl=US&ceid=US:en', 'Viasna', 'en')   # census: 403


# ── Ukraine — Russian-language and additional English-language coverage (v1.4.0 full pass) ──
def fetch_ukrainska_pravda_ru_rss():
    """Ukrainska Pravda — Russian-language edition, for Russian-speaking Ukrainian audience coverage."""
    return _fetch_native_rss('https://www.pravda.com.ua/rus/rss/view_news/', 'Ukrainska Pravda (RU)', 'ru')

def fetch_euromaidan_press_rss():
    """Euromaidan Press — canonical English-language Ukrainian analytical outlet, est. 2014."""
    return _fetch_native_rss('https://news.google.com/rss/search?q=site:euromaidanpress.com&hl=en&gl=US&ceid=US:en', 'Euromaidan Press', 'en')   # census: 403


# ========================================
# CASUALTY TRACKING (for Ukraine/Russia)
# ========================================
CASUALTY_KEYWORDS = {
    'deaths': [
        'killed', 'dead', 'died', 'death toll', 'fatalities', 'deaths',
        'shot dead', 'killed by', 'killed in',
        'people have died', 'people have been killed',
        'убит', 'погиб', 'смерть',
        'загинув', 'загиблі', 'смерть'
    ],
    'injuries': [
        'injured', 'wounded', 'hurt', 'injuries', 'casualties',
        'hospitalized', 'critical condition', 'serious injuries',
        'ранен', 'поранен'
    ],
    'arrests': [
        'arrested', 'detained', 'detention', 'arrest', 'arrests',
        'taken into custody', 'custody', 'apprehended',
        'imprisoned', 'prisoner of war', 'POW',
        'задержан', 'арестован'
    ]
}


def parse_number_word(num_str):
    """Convert number words to integers"""
    num_str = num_str.lower().strip()

    try:
        return int(num_str)
    except ValueError:
        pass

    if ',' in num_str:
        try:
            return int(num_str.replace(',', ''))
        except ValueError:
            pass

    if 'hundred' in num_str or 'hundreds' in num_str:
        if any(word in num_str for word in ['several', 'few', 'many']):
            return 200
        return 100
    elif 'thousand' in num_str or 'thousands' in num_str:
        match = re.search(r'(\d+)\s*thousand', num_str)
        if match:
            return int(match.group(1)) * 1000
        return 1000
    elif 'dozen' in num_str or 'dozens' in num_str:
        return 12

    return 0


def extract_casualty_data(articles):
    """Extract casualty numbers from articles"""
    casualties = {
        'deaths': 0,
        'injuries': 0,
        'arrests': 0,
        'sources': set(),
        'details': [],
        'articles_without_numbers': []
    }

    number_patterns = [
        r'(\d+(?:,\d{3})*)\s+(?:people\s+)?.{0,20}?',
        r'(?:more than|over|at least)\s+(\d+(?:,\d{3})*)\s+(?:people\s+)?.{0,30}?',
        r'(\d+(?:,\d{3})*)\s+people\s+(?:have been|had been|have)\s+.{0,20}?',
        r'(hundreds?|thousands?|dozens?|several\s+(?:hundred|thousand|dozen)|many)\s+(?:people\s+)?.{0,20}?',
    ]

    for article in articles:
        title = article.get('title') or ''
        description = article.get('description') or ''
        content = article.get('content') or ''
        text = (title + ' ' + description + ' ' + content).lower()

        source = article.get('source', {}).get('name', 'Unknown')
        url = article.get('url', '')

        sentences = re.split(r'[.!?]\s+', text)

        for sentence in sentences:
            for casualty_type, keywords in CASUALTY_KEYWORDS.items():
                for keyword in keywords:
                    if keyword in sentence:
                        casualties['sources'].add(source)
                        for pattern in number_patterns:
                            match = re.search(pattern + re.escape(keyword), sentence, re.IGNORECASE)
                            if match:
                                num = parse_number_word(match.group(1))
                                if num > casualties[casualty_type]:
                                    casualties[casualty_type] = num
                                    casualties['details'].append({
                                        'type': casualty_type,
                                        'count': num,
                                        'source': source,
                                        'url': url
                                    })
                                break
                        break

    casualties['sources'] = list(casualties['sources'])

    print(f"[Europe v1.1] ✓ Deaths: {casualties['deaths']} detected")
    print(f"[Europe v1.1] ✓ Injuries: {casualties['injuries']} detected")
    print(f"[Europe v1.1] ✓ Arrests/POWs: {casualties['arrests']} detected")

    return casualties

# ========================================
# NOTAM SCANNING — FAA NOTAM Search (v1.4.0)
# Worldwide coverage, free, no API key required
# Replaces Autorouter (HTTP 401 — requires paid Eurocontrol license)
# ========================================









# ========================================
# FLIGHT DISRUPTION MONITORING — EUROPE
# ========================================
def scan_european_flight_disruptions(all_articles):
    """Extract European flight disruptions from aggregated articles"""
    disruptions = []

    european_airlines = [
        'Lufthansa', 'Air France', 'British Airways', 'KLM', 'Ryanair',
        'Wizz Air', 'EasyJet', 'LOT Polish', 'SAS', 'Finnair',
        'Norwegian Air', 'Aeroflot', 'Turkish Airlines', 'Swiss Air',
        'Austrian Airlines', 'Brussels Airlines', 'TAP Portugal',
        'Icelandair', 'Air Baltic', 'Condor', 'Pegasus Airlines',
        'Ukraine International', 'Belavia', 'Nordica', 'airBaltic',
        'Eurowings', 'Transavia', 'Volotea', 'Air Europa',
        'Cyprus Airways', 'Cobalt Air', 'TUS Airways',
        'SunExpress', 'AnadoluJet', 'Corendon Airlines'
    ]

    flight_keywords = [
        'cancel', 'cancelled', 'cancellation', 'cancellations',
        'suspend', 'suspended', 'suspension',
        'halt', 'halted', 'ground', 'grounded',
        'divert', 'diverted', 'diversion',
        'disruption', 'disrupted', 'disruptions',
        'delay', 'delayed', 'delays',
        'reroute', 'rerouted',
        'avoid airspace', 'avoiding airspace',
        'close airspace', 'closed airspace', 'airspace closed', 'airspace closure',
        'banned from', 'restricted', 'restriction',
        'no-fly zone', 'no fly zone',
        'flight ban', 'overflight ban',
        'stranded passengers', 'travel chaos',
        'flights affected', 'routes affected'
    ]

    generic_flight_patterns = [
        'flights to', 'flights from', 'flights over',
        'all flights', 'commercial flights', 'civilian flights',
        'international flights', 'domestic flights',
        'air traffic', 'air travel', 'aviation',
        'flight operations', 'airport closed', 'airport closure',
        'runway closed', 'terminal closed'
    ]

    for article in all_articles:
        title = (article.get('title') or '').lower()
        description = (article.get('description') or '').lower()
        text = f"{title} {description}"

        matched_airline = None
        matched_keyword = None

        for airline in european_airlines:
            if airline.lower() in text:
                for keyword in flight_keywords:
                    if keyword in text:
                        matched_airline = airline
                        matched_keyword = keyword
                        break
                if matched_airline:
                    break

        if not matched_airline:
            has_flight_context = any(pattern in text for pattern in generic_flight_patterns)
            has_disruption = any(keyword in text for keyword in flight_keywords)
            has_europe_context = any(loc.lower() in text for loc in [
                'ukraine', 'russia', 'poland', 'baltic', 'europe', 'european',
                'greenland', 'denmark', 'moldova', 'romania', 'belarus', 'bulgaria', 'finland',
                'kaliningrad', 'crimea', 'kyiv', 'moscow', 'warsaw',
                'nato', 'arctic',
                'turkey', 'istanbul', 'ankara', 'incirlik',
                'cyprus', 'nicosia', 'larnaca', 'akrotiri', 'paphos',
                'greece', 'athens', 'thessaloniki', 'aegean', 'crete', 'souda',
                'heathrow', 'gatwick', 'london', 'britain', 'united kingdom'
            ])

            if has_flight_context and has_disruption and has_europe_context:
                matched_airline = 'Multiple/Unspecified'
                matched_keyword = next((k for k in flight_keywords if k in text), 'disruption')

        if matched_airline and matched_keyword:
            status = 'suspended' if any(k in text for k in ['suspend', 'halt', 'cancel', 'ground', 'ban', 'closed']) else 'disrupted'
            disruptions.append({
                'airline': matched_airline,
                'status': status,
                'destination': extract_destination(text),
                'reason': extract_disruption_reason(text),
                'date': article.get('publishedAt', ''),
                'source': article.get('source', {}).get('name', 'Unknown'),
                'source_url': article.get('url', ''),
                'title': article.get('title', '')
            })

    seen = set()
    unique = []
    for d in disruptions:
        key = f"{d['airline']}_{d.get('destination', '')}"
        if key not in seen:
            seen.add(key)
            unique.append(d)

    print(f"[Europe v1.1] Flight disruptions detected: {len(unique)}")
    return unique


def extract_destination(text):
    """Extract destination from flight disruption text"""
    european_destinations = [
        'Ukraine', 'Russia', 'Moscow', 'Kyiv', 'Kiev', 'Warsaw',
        'Minsk', 'Belarus', 'Crimea', 'Moldova', 'Chisinau',
        'Kaliningrad', 'Greenland', 'Iceland', 'Arctic',
        'Baltic', 'Estonia', 'Latvia', 'Lithuania',
        'Romania', 'Bucharest', 'Poland', 'Helsinki',
        'Bulgaria', 'Varna', 'Burgas', 'Finland',
        'St. Petersburg', 'Saint Petersburg',
        'Turkey', 'Istanbul', 'Ankara', 'Antalya', 'Izmir',
        'Cyprus', 'Nicosia', 'Larnaca', 'Paphos', 'Limassol'
    ]

    for dest in european_destinations:
        if dest.lower() in text:
            return dest

    return 'Unspecified European route'


def extract_disruption_reason(text):
    """Extract reason for flight disruption"""
    if any(kw in text for kw in ['war', 'conflict', 'military', 'combat']):
        return 'Active conflict zone'
    elif any(kw in text for kw in ['airspace closed', 'airspace closure', 'no-fly']):
        return 'Airspace closure'
    elif any(kw in text for kw in ['drone', 'uav', 'unmanned']):
        return 'Drone activity'
    elif any(kw in text for kw in ['sanction', 'banned', 'restriction']):
        return 'Sanctions/restrictions'
    elif any(kw in text for kw in ['gps', 'jamming', 'interference']):
        return 'GPS interference'
    elif any(kw in text for kw in ['security', 'threat', 'safety']):
        return 'Security concerns'
    return 'Unspecified disruption'

# ========================================
# TRAVEL ADVISORY SCAN FUNCTION
# ========================================
def _run_travel_advisory_scan():
    """Fetch all travel advisories from State Dept and extract our targets."""
    print("[Europe v1.1] Travel Advisories: Fetching from State Dept API...")
    results = {}

    try:
        response = requests.get(TRAVEL_ADVISORY_API, timeout=20)
        if response.status_code != 200:
            print(f"[Europe v1.1] Travel Advisories: HTTP {response.status_code}")
            return {'success': False, 'error': f'HTTP {response.status_code}', 'advisories': {}}

        all_advisories = response.json()
        print(f"[Europe v1.1] Travel Advisories: Got {len(all_advisories)} total advisories")

        for target, codes in TRAVEL_ADVISORY_CODES.items():
            for advisory in all_advisories:
                cats = advisory.get('Category', [])
                if any(code in cats for code in codes):
                    title = advisory.get('Title', '')
                    level_match = re.search(r'Level\s+(\d)', title)
                    level = int(level_match.group(1)) if level_match else None
                    published = advisory.get('Published', '')
                    updated = advisory.get('Updated', '')
                    link = advisory.get('Link', '')
                    summary_html = advisory.get('Summary', '')

                    # Extract first paragraph as short summary
                    short_summary = ''
                    summary_match = re.search(r'<p[^>]*>(.*?)</p>', summary_html, re.DOTALL)
                    if summary_match:
                        short_summary = re.sub(r'<[^>]+>', '', summary_match.group(1)).strip()

                    # Detect if recently changed (within last 30 days)
                    recently_changed = False
                    change_description = ''
                    try:
                        updated_dt = datetime.fromisoformat(updated.replace('Z', '+00:00'))
                        age_days = (datetime.now(timezone.utc) - updated_dt).days
                        recently_changed = age_days <= 30

                        change_match = re.search(
                            r'(advisory level was (?:increased|decreased|raised|lowered|changed).*?\.)',
                            summary_html, re.IGNORECASE
                        )
                        if change_match:
                            change_description = re.sub(r'<[^>]+>', '', change_match.group(1)).strip()
                        elif recently_changed:
                            if 'no change' in summary_html.lower() or 'no changes to the advisory level' in summary_html.lower():
                                change_description = 'Updated (level unchanged)'
                            else:
                                change_description = f'Updated {age_days} day{"s" if age_days != 1 else ""} ago'
                    except Exception:
                        pass

                    level_info = TRAVEL_ADVISORY_LEVELS.get(level, {})

                    results[target] = {
                        'country_code': cats[0] if cats else '',
                        'title': title,
                        'level': level,
                        'level_label': level_info.get('label', 'Unknown'),
                        'level_short': level_info.get('short', 'Unknown'),
                        'level_color': level_info.get('color', '#6b7280'),
                        'published': published,
                        'updated': updated,
                        'recently_changed': recently_changed,
                        'change_description': change_description,
                        'short_summary': short_summary,
                        'link': link
                    }
                    print(f"[Europe v1.1] Travel Advisory: {target} -> Level {level} ({level_info.get('short', '?')})")
                    break

    except Exception as e:
        print(f"[Europe v1.1] Travel Advisories error: {e}")
        return {'success': False, 'error': str(e), 'advisories': {}}

    return {
        'success': True,
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'advisories': results,
        'version': f'{EUROPE_BACKEND_VERSION}-europe'
    }

# ========================================
# INTERNAL SCAN FUNCTIONS (used by both
# API endpoints and background refresh)
# ========================================
def _run_threat_scan(target, days=7):
    """
    Run a full threat scan for a target. Returns the complete response dict.
    Used by both the API endpoint and the background refresh thread.
    """
    query = ' OR '.join(TARGET_KEYWORDS[target]['keywords'][:8])

    # Fetch from all sources
    articles_en = fetch_newsapi_articles(query, days)
    articles_gdelt_en = fetch_gdelt_articles(query, days, 'eng')
    articles_gdelt_ru = fetch_gdelt_articles(query, days, 'rus')
    articles_gdelt_fr = fetch_gdelt_articles(query, days, 'fra')
    articles_gdelt_uk = []

    if target in ('ukraine', 'russia'):
        articles_gdelt_uk = fetch_gdelt_articles(query, days, 'ukr')

    # Moldova: Romanian-language GDELT pass (v1.5). The RO information space
    # carries the election/interference story; the RU pass above covers the
    # Transnistria/Gagauzia space, which is Russian-first.
    if target == 'moldova':
        try:
            articles_gdelt_uk.extend(fetch_gdelt_articles(
                'Moldova OR Transnistria OR Gagauzia OR alegeri OR Chisinau',
                days, 'ron'))
        except Exception as e:
            print(f"Moldova GDELT (ron) error: {e}")

    # Romania (Dec 23 2026): one Romanian-language GDELT pass, same lane as Moldova's.
    if target == 'romania':
        try:
            articles_gdelt_uk.extend(fetch_gdelt_articles(
                'Romania OR Constanta OR Tulcea OR drona OR "spatiul aerian"',
                days, 'ron'))
        except Exception as e:
            print(f"Romania GDELT (ron) error: {e}")

    # Bulgaria (Dec 23 2026): one Bulgarian-language GDELT pass ('bul').
    if target == 'bulgaria':
        try:
            articles_gdelt_uk.extend(fetch_gdelt_articles(
                'България OR Радев OR Варна OR Бургас OR "Черно море"',
                days, 'bul'))
        except Exception as e:
            print(f"Bulgaria GDELT (bul) error: {e}")

    # Finland (Dec 24 2026): one Finnish-language GDELT pass ('fin').
    if target == 'finland':
        try:
            articles_gdelt_uk.extend(fetch_gdelt_articles(
                'Suomi OR Venäjä OR itäraja OR drooni OR Suomenlahti',
                days, 'fin'))
        except Exception as e:
            print(f"Finland GDELT (fin) error: {e}")

    articles_reddit = fetch_social_lane(
        target,
        TARGET_KEYWORDS[target]['reddit_keywords'],
        days
    )

    # Fetch target-specific RSS
    rss_articles = []
    if target in ('ukraine', 'russia'):
        try:
            rss_articles.extend(fetch_kyiv_independent_rss())
        except Exception as e:
            print(f"Kyiv Independent RSS error: {e}")
        try:
            rss_articles.extend(fetch_meduza_rss())
        except Exception as e:
            print(f"Meduza RSS error: {e}")
        try:
            rss_articles.extend(fetch_isw_rss())
        except Exception as e:
            print(f"ISW RSS error: {e}")
        try:
            rss_articles.extend(fetch_ukrinform_rss())
        except Exception as e:
            print(f"Ukrinform RSS error: {e}")
        try:
            rss_articles.extend(fetch_moscow_times_rss())
        except Exception as e:
            print(f"Moscow Times RSS error: {e}")

    if target == 'ukraine':
        try:
            rss_articles.extend(fetch_google_news_rss('Ukraine war OR missile OR drone OR frontline OR offensive', 'Ukraine War News'))
        except Exception as e:
            print(f"Ukraine Google News error: {e}")

        # ── Ukrainian-language native RSS (v1.4.0) ──
        try:
            rss_articles.extend(fetch_ukrainska_pravda_uk_rss())
        except Exception as e:
            print(f"Ukrainska Pravda RSS error: {e}")
        try:
            rss_articles.extend(fetch_unian_uk_rss())
        except Exception as e:
            print(f"UNIAN RSS error: {e}")
        try:
            rss_articles.extend(fetch_zn_ua_rss())
        except Exception as e:
            print(f"ZN.UA RSS error: {e}")

        # ── Russian-language Ukraine coverage (v1.4.0 full pass) ──
        try:
            rss_articles.extend(fetch_ukrainska_pravda_ru_rss())
        except Exception as e:
            print(f"Ukrainska Pravda RU RSS error: {e}")

        # ── Additional English-language Ukraine coverage (v1.4.0 full pass) ──
        try:
            rss_articles.extend(fetch_euromaidan_press_rss())
        except Exception as e:
            print(f"Euromaidan Press RSS error: {e}")

    if target == 'russia':
        try:
            rss_articles.extend(fetch_google_news_rss('Russia military OR Ukraine OR nuclear OR mobilization OR sanctions', 'Russia News'))
        except Exception as e:
            print(f"Russia Google News error: {e}")

    if target == 'greenland':
        try:
            rss_articles.extend(fetch_arctic_today_rss())
        except Exception as e:
            print(f"Arctic Today RSS error: {e}")
        try:
            rss_articles.extend(fetch_google_news_rss('Greenland sovereignty OR arctic OR military OR NATO', 'Greenland News'))
        except Exception as e:
            print(f"Greenland Google News error: {e}")

    if target == 'poland':
        try:
            rss_articles.extend(fetch_google_news_rss('Poland military OR NATO OR border OR drone OR airspace', 'Poland News'))
        except Exception as e:
            print(f"Poland Google News error: {e}")

    if target == 'moldova':
        # Moldova native + aggregated feeds (v1.5, Jul 16 2026).
        # NewsMaker = RU-language Chisinau outlet (Transnistria/Gagauzia space);
        # Ziarul de Garda = RO-language investigative (Shor networks, vote-buying).
        # Feed URLs flagged VERIFY-IN-LOGS on first deploy -- if a fetcher logs
        # 0 articles across two scans, the URL needs correcting.
        try:
            rss_articles.extend(fetch_newsmaker_md_rss())
        except Exception as e:
            print(f"NewsMaker RSS error: {e}")
        try:
            rss_articles.extend(fetch_zdg_md_rss())
        except Exception as e:
            print(f"Ziarul de Garda RSS error: {e}")
        try:
            rss_articles.extend(fetch_google_news_rss('Moldova Transnistria OR Sandu OR election OR interference OR Gagauzia OR energy', 'Moldova News'))
        except Exception as e:
            print(f"Moldova Google News error: {e}")

    if target == 'turkey':
        # Turkey RSS feeds (v1.3.0)
        try:
            rss_articles.extend(fetch_daily_sabah_rss())
        except Exception as e:
            print(f"Daily Sabah RSS error: {e}")
        try:
            rss_articles.extend(fetch_google_news_rss('Turkey military OR Incirlik OR Erdogan OR missile OR intercept', 'Turkey News'))
        except Exception as e:
            print(f"Turkey Google News error: {e}")

        # Fetch Turkey-specific war GDELT queries
        turkey_war_queries = [
            ('Turkey intercept missile Iran', 'eng'),
            ('Incirlik base attack Iran', 'eng'),
            ('Turkey air defense Iran missile', 'eng'),
            ('Turkey NATO article 5 Iran', 'eng'),
            ('Turkey scramble jets intercept', 'eng'),
            ('türkiye askeri OR savaş OR İncirlik OR hava savunma', 'tur'),
            ('İncirlik üssü saldırı OR füze', 'tur'),
            ('Türkiye hava savunma İran', 'tur'),
        ]
        for query, lang in turkey_war_queries:
            try:
                articles = fetch_gdelt_articles(query, days, lang)
                rss_articles.extend(articles)
            except Exception as e:
                print(f"Turkey GDELT ({lang}) error: {e}")

    if target == 'cyprus':
        # Cyprus RSS feeds (v1.4.0 - broadened from the Iran-war framing to the full
        # stability picture: division/Green Line, EEZ/Turkey, the Estia evacuation
        # hub, the Greece-Cyprus axis, settlement track. Google News = no key/quota.)
        try:
            rss_articles.extend(fetch_google_news_rss(
                'Cyprus OR Nicosia OR "Green Line" OR UNFICYP OR Akrotiri OR "Cyprus EEZ" OR "Cyprus Turkey"',
                'Cyprus News'))
        except Exception as e:
            print(f"Cyprus Google News error: {e}")
        try:
            rss_articles.extend(fetch_google_news_rss(
                'Cyprus Estia evacuation OR Cyprus Lebanon evacuation OR Cyprus settlement talks OR Cyprus drilling Turkey OR Cyprus Greece Israel',
                'Cyprus Regional News'))
        except Exception as e:
            print(f"Cyprus Regional Google News error: {e}")

        # Cyprus stability GDELT queries - division, EEZ/Turkey, TRNC, the Estia
        # evacuation hub, the Greece-Cyprus axis, and the UK Sovereign Base Areas.
        cyprus_queries = [
            ('Cyprus Green Line UNFICYP buffer zone settlement talks', 'eng'),
            ('Cyprus Turkey EEZ gas drilling Eastern Mediterranean', 'eng'),
            ('Cyprus TRNC two-state Turkish occupation north', 'eng'),
            ('Cyprus Estia evacuation hub Lebanon Israel reception', 'eng'),
            ('Cyprus Greece Israel Egypt defense energy trilateral', 'eng'),
            ('Cyprus Akrotiri UK base Middle East operations', 'eng'),
        ]
        for query, lang in cyprus_queries:
            try:
                articles = fetch_gdelt_articles(query, days, lang)
                rss_articles.extend(articles)
            except Exception as e:
                print(f"Cyprus GDELT ({lang}) error: {e}")

    if target == 'greece':
        try:
            rss_articles.extend(fetch_google_news_rss('Greece military OR Aegean OR Hellenic OR Evros OR "Greece Turkey"', 'Greece News'))
        except Exception as e:
            print(f"Greece Google News error: {e}")
        greece_queries = [
            ('Greece Turkey Aegean tensions', 'eng'),
            ('Greek F-16 intercept Turkish jets Aegean', 'eng'),
            ('Greece Evros border militarization', 'eng'),
            ('Souda Bay Crete US Navy NATO', 'eng'),
            ('Greece Cyprus deployment Eastern Mediterranean', 'eng'),
        ]
        for query, lang in greece_queries:
            try:
                articles = fetch_gdelt_articles(query, days, lang)
                rss_articles.extend(articles)
            except Exception as e:
                print(f"Greece GDELT error: {e}")

    if target == 'hungary':
        try:
            rss_articles.extend(fetch_google_news_rss(
                'Hungary election Magyar Orban Tisza Fidesz democracy',
                'Hungary News'))
        except Exception as e:
            print(f"Hungary Google News error: {e}")

        # Hungary-specific GDELT queries — transition + Russian reaction
        hungary_queries = [
            ('Hungary Magyar Tisza election victory', 'eng'),
            ('Orban Fidesz concedes Hungary democracy', 'eng'),
            ('Hungary EU funds frozen democracy rule law', 'eng'),
            ('Hungary Russia Ukraine war policy change', 'eng'),
            ('Hungarian election interference Russia', 'eng'),
            ('Magyarország választás Tisza Fidesz', 'hun'),
            ('Magyar Péter kormány EU demokrácia', 'hun'),
        ]
        for query, lang in hungary_queries:
            try:
                articles = fetch_gdelt_articles(query, days, lang)
                rss_articles.extend(articles)
            except Exception as e:
                print(f"Hungary GDELT ({lang}) error: {e}")

    if target == 'romania':
        # Dec 23 2026 -- one Google News pass (free, keyless). The rhetoric
        # tracker runs its own wider set; this one only feeds the landing card.
        try:
            rss_articles.extend(fetch_google_news_rss(
                'Romania drone OR airspace OR "Black Sea" OR sabotage OR NATO OR Sulina', 'Romania News'))
        except Exception as e:
            print(f"Romania Google News error: {e}")

    if target in ('lithuania', 'latvia', 'estonia'):
        # Dec 23 2026 -- one Google News pass per Baltic card (free, keyless).
        # The Baltics rhetoric tracker runs its own wider set for the deep page.
        _baltic_q = {
            'lithuania': ('Lithuania drone OR Belarus OR balloons OR Kaliningrad OR "Suwalki"', 'Lithuania News'),
            'latvia':    ('Latvia drone OR Russia OR Belarus OR border OR sabotage', 'Latvia News'),
            'estonia':   ('Estonia Russia OR airspace OR Narva OR cable OR drone', 'Estonia News'),
        }[target]
        try:
            rss_articles.extend(fetch_google_news_rss(*_baltic_q))
        except Exception as e:
            print(f"{target.title()} Google News error: {e}")

    if target == 'bulgaria':
        # Dec 23 2026 -- one Google News pass (free, keyless). The rhetoric
        # tracker runs its own wider set; this one only feeds the landing card.
        try:
            rss_articles.extend(fetch_google_news_rss(
                'Bulgaria Russia OR "Black Sea" OR drone OR Radev OR TurkStream OR Lukoil', 'Bulgaria News'))
        except Exception as e:
            print(f"Bulgaria Google News error: {e}")

    if target == 'finland':
        # Dec 24 2026 -- one Google News pass (free, keyless). The rhetoric
        # tracker runs its own wider set; this one only feeds the landing card.
        try:
            rss_articles.extend(fetch_google_news_rss(
                'Finland Russia OR drone OR airspace OR border OR "Gulf of Finland" OR Lapland', 'Finland News'))
        except Exception as e:
            print(f"Finland Google News error: {e}")

    if target == 'uk':
        # v1.9.2 -- two Google News passes, one per City lens, plus one for the
        # territories edge. Google News is the free, keyless lane.
        uk_queries = [
            ('City of London sanctions OR oligarch OR "dirty money" OR OFSI', 'UK City Watch'),
            ('gilts OR "Bank of England" OR sterling OR Healey budget', 'UK Fiscal Watch'),
            ('Falklands OR Gibraltar OR Chagos OR "Diego Garcia" OR Akrotiri', 'UK Territories Watch'),
        ]
        for _q, _label in uk_queries:
            try:
                rss_articles.extend(fetch_google_news_rss(_q, _label))
            except Exception as e:
                print(f"UK Google News ({_label}) error: {e}")

    if target == 'belarus':
        try:
            rss_articles.extend(fetch_google_news_rss(
                'Belarus Lukashenko Russia nuclear NATO border opposition',
                'Belarus News'))
        except Exception as e:
            print(f"Belarus Google News error: {e}")

        # ── Belarusian-language native RSS (v1.4.0) ──
        try:
            rss_articles.extend(fetch_nasha_niva_rss())
        except Exception as e:
            print(f"Nasha Niva RSS error: {e}")
        try:
            rss_articles.extend(fetch_zviazda_rss())
        except Exception as e:
            print(f"Zviazda RSS error: {e}")
        try:
            rss_articles.extend(fetch_euroradio_be_rss())
        except Exception as e:
            print(f"Euroradio BE RSS error: {e}")
        try:
            rss_articles.extend(fetch_svaboda_be_rss())
        except Exception as e:
            print(f"Radio Svaboda BE RSS error: {e}")

        # ── Russian-language Belarus opposition (v1.4.0 full pass) ──
        try:
            rss_articles.extend(fetch_belsat_ru_rss())
        except Exception as e:
            print(f"Belsat RU RSS error: {e}")

        # ── English-language Belarus opposition coverage (v1.4.0 full pass) ──
        try:
            rss_articles.extend(fetch_nexta_en_rss())
        except Exception as e:
            print(f"NEXTA EN RSS error: {e}")
        try:
            rss_articles.extend(fetch_rferl_belarus_en_rss())
        except Exception as e:
            print(f"RFE/RL Belarus EN RSS error: {e}")
        try:
            rss_articles.extend(fetch_viasna_en_rss())
        except Exception as e:
            print(f"Viasna EN RSS error: {e}")

        # Belarus-specific GDELT queries — Russian client state, NATO border,
        # Iran cooperation (Apr 2026 trilateral), nuclear sharing, opposition
        belarus_queries = [
            # ── English ──
            ('Belarus Lukashenko Russia Putin nuclear', 'eng'),
            ('Belarus Iran defense cooperation Khrenin Talaei-Nik', 'eng'),
            ('Belarus Ukraine border troops military', 'eng'),
            ('Belarus Poland Lithuania border NATO Suwalki', 'eng'),
            ('Belarus Tikhanovskaya opposition political prisoners', 'eng'),
            ('Wagner Belarus Russian troops deployment', 'eng'),
            ('Belarus EU sanctions migrant border crisis', 'eng'),
            # ── Russian (rus) — Belarusian outlets publish heavily in Russian ──
            ('Беларусь Лукашенко Россия НАТО', 'rus'),
            ('Беларусь Украина граница войска', 'rus'),
            ('Беларусь Иран сотрудничество военное', 'rus'),
            ('Беларусь оппозиция Тихановская санкции', 'rus'),
            # ── Belarusian (bel) — native Cyrillic spellings (v1.4.0) ──
            ('Беларусь Лукашэнка Расія НАТО', 'bel'),
            ('Беларусь Польшча Літва мяжа', 'bel'),
            ('Беларусь апазіцыя Ціханоўская Вясна', 'bel'),
            ('Беларусь ядзерны Іскандэр Асіповічы', 'bel'),
        ]
        for query, lang in belarus_queries:
            try:
                articles = fetch_gdelt_articles(query, days, lang)
                rss_articles.extend(articles)
            except Exception as e:
                print(f"Belarus GDELT ({lang}) error: {e}")

    if target == 'azerbaijan':
        # Google News RSS (no key, no quota) - reliable English baseline.
        # Mirrors the Poland/Greece/Belarus pattern; guarantees the feed is
        # populated even when NewsAPI quota is spent or GDELT is rate-limited.
        try:
            rss_articles.extend(fetch_google_news_rss(
                'Azerbaijan OR Baku OR Aliyev OR Karabakh OR Zangezur OR Nakhchivan',
                'Azerbaijan News'))
        except Exception as e:
            print(f"Azerbaijan Google News error: {e}")
        try:
            rss_articles.extend(fetch_google_news_rss(
                'Azerbaijan energy OR SOCAR OR Shah Deniz OR "BTC pipeline" OR Azerbaijan Israel OR Azerbaijan Iran',
                'Azerbaijan Energy News'))
        except Exception as e:
            print(f"Azerbaijan Energy Google News error: {e}")

        # Azerbaijan-specific GDELT queries - peace process / TRIPP corridor,
        # Iran border, Israel defense, SOCAR energy spine, Karabakh.
        # English + Russian (South Caucasus coverage runs heavily in Russian).
        azerbaijan_queries = [
            ('Azerbaijan Armenia peace treaty TRIPP Zangezur corridor', 'eng'),
            ('Azerbaijan Iran border tension Nakhchivan', 'eng'),
            ('Azerbaijan Israel oil weapons defense', 'eng'),
            ('Azerbaijan SOCAR gas Shah Deniz Southern Gas Corridor', 'eng'),
            ('Azerbaijan Aliyev Karabakh reintegration', 'eng'),
            ('Азербайджан Армения мир Зангезур коридор', 'rus'),
            ('Азербайджан Иран граница Нахичевань', 'rus'),
            ('Азербайджан Алиев Карабах', 'rus'),
            ('Азербайджан газ SOCAR нефть', 'rus'),
        ]
        for query, lang in azerbaijan_queries:
            try:
                articles = fetch_gdelt_articles(query, days, lang)
                rss_articles.extend(articles)
            except Exception as e:
                print(f"Azerbaijan GDELT ({lang}) error: {e}")

    if target == 'armenia':
        # Google News RSS (no key, no quota) - reliable English baseline.
        # Same starvation fix as Azerbaijan; mirrors the Belarus pattern.
        try:
            rss_articles.extend(fetch_google_news_rss(
                'Armenia OR Yerevan OR Pashinyan OR Artsakh OR Syunik OR CSTO',
                'Armenia News'))
        except Exception as e:
            print(f"Armenia Google News error: {e}")
        try:
            rss_articles.extend(fetch_google_news_rss(
                'Armenia Azerbaijan peace OR Armenia Russia CSTO OR Armenia EU OR Armenia Iran OR Zangezur corridor',
                'Armenia Diplomacy News'))
        except Exception as e:
            print(f"Armenia Diplomacy Google News error: {e}")

        # Armenia-specific GDELT queries - peace process / TRIPP, the Russia/CSTO
        # -> EU/West pivot, Iran lifeline, Karabakh aftermath, domestic politics.
        # English + Russian (South Caucasus coverage runs heavily in Russian).
        armenia_queries = [
            ('Armenia Azerbaijan peace treaty TRIPP Zangezur Syunik', 'eng'),
            ('Armenia Russia CSTO withdrawal EU Western pivot', 'eng'),
            ('Armenia Iran border cooperation corridor', 'eng'),
            ('Armenia Pashinyan government opposition protest', 'eng'),
            ('Armenia Artsakh Karabakh refugees displaced', 'eng'),
            ('Армения Азербайджан мир Зангезур', 'rus'),
            ('Армения Россия ОДКБ ЕС', 'rus'),
            ('Армения Пашинян оппозиция', 'rus'),
            ('Армения Иран граница', 'rus'),
        ]
        for query, lang in armenia_queries:
            try:
                articles = fetch_gdelt_articles(query, days, lang)
                rss_articles.extend(articles)
            except Exception as e:
                print(f"Armenia GDELT ({lang}) error: {e}")

    telegram_articles = []
    if TELEGRAM_AVAILABLE:
        try:
            # Hungary uses its own curated channel list to avoid
            # war-heavy Europe channels bleeding into the score
            if target == 'hungary':
                from telegram_signals_europe import fetch_hungary_telegram_signals
                telegram_msgs = fetch_hungary_telegram_signals(hours_back=days*24)
            elif target == 'belarus':
                from telegram_signals_europe import fetch_belarus_telegram_signals
                telegram_msgs = fetch_belarus_telegram_signals(hours_back=days*24)
            elif target == 'greenland':
                from telegram_signals_europe import fetch_greenland_telegram_signals
                telegram_msgs = fetch_greenland_telegram_signals(hours_back=days*24)
            elif target == 'russia':
                from telegram_signals_europe import fetch_russia_telegram_signals
                telegram_msgs = fetch_russia_telegram_signals(hours_back=days*24)
            elif target == 'greece':
                from telegram_signals_europe import fetch_greece_telegram_signals
                telegram_msgs = fetch_greece_telegram_signals(hours_back=days*24)
            elif target == 'cyprus':
                from telegram_signals_europe import fetch_cyprus_telegram_signals
                telegram_msgs = fetch_cyprus_telegram_signals(hours_back=days*24)
            elif target == 'azerbaijan':
                from telegram_signals_europe import fetch_azerbaijan_telegram_signals
                telegram_msgs = fetch_azerbaijan_telegram_signals(hours_back=days*24)
            elif target == 'moldova':
                from telegram_signals_europe import fetch_moldova_telegram_signals
                telegram_msgs = fetch_moldova_telegram_signals(hours_back=days*24)
            elif target == 'uk':
                # v1.9.2: no UK Telegram channel set yet, and the generic
                # fallback matches 'uk' inside 'ukraine' -- skip, don't leak.
                telegram_msgs = []
            else:
                telegram_msgs = fetch_europe_telegram_signals(hours_back=days*24, include_extended=True)
            if telegram_msgs:
                target_kws = [kw.lower() for kw in TARGET_KEYWORDS.get(target, {}).get('keywords', [])]
                target_name = target.replace('_', ' ').lower()
                skipped = 0
                for msg in telegram_msgs:
                    msg_text = (msg.get('title', '') or '').lower()
                    relevant = target_name in msg_text or any(kw in msg_text for kw in target_kws[:15])
                    if relevant:
                        telegram_articles.append({
                            'title': msg.get('title', '')[:200],
                            'description': msg.get('title', '')[:500],
                            'url': msg.get('url', ''),
                            'publishedAt': msg.get('published', ''),
                            'source': {'name': msg.get('source', 'Telegram')},
                            'content': msg.get('title', '')[:500],
                            'language': 'multi'
                        })
                    else:
                        skipped += 1
                print(f"[Europe Scan] Telegram: {len(telegram_articles)} relevant / {skipped} skipped for {target}")
        except Exception as e:
            print(f"[Europe Scan] Telegram error: {str(e)[:100]}")


    # Bluesky — executive & government statement monitor (v1.0.0, April 2026)
    # Replaces deprecated Nitter path. Uses Bluesky's public API + govmirrors.com
    # mirrors of X accounts. Variable still named nitter_articles for
    # downstream compatibility (minimizes changes elsewhere).
    nitter_articles = []
    try:
        from bluesky_signals_europe import fetch_bluesky_for_target
        nitter_articles = fetch_bluesky_for_target(target, days=days)
    except Exception as e:
        print(f"[Europe Scan] Bluesky error: {str(e)[:100]}")

    all_articles = (articles_en + articles_gdelt_en + articles_gdelt_ru +
                   articles_gdelt_fr + articles_gdelt_uk + articles_reddit +
                   rss_articles + telegram_articles + nitter_articles)

    # Score
    # ── v1.5 (Jul 16 2026): DEDUP + RELEVANCE GATE ──
    # Two inflation sources fixed at once:
    # 1. NO DEDUP existed here (the URL dedup below belongs to the flights
    #    scanner) -- the same story arriving via NewsAPI + GDELT + Google News
    #    scored two or three times.
    # 2. NO RELEVANCE GATE existed -- whole-feed RSS pulls (Meduza's entire
    #    feed, broad Google News queries) contributed a full 1.0x score per
    #    article even with ZERO target-keyword match. Article volume was
    #    inflating pressure scores.
    # The gate keeps an article if it (a) matches ANY target keyword -- the
    # FULL curated list, not just the 8 the query uses, which finally puts the
    # other 90+ keywords per country to work -- or (b) trips a severity
    # keyword, or (c) trips a de-escalation keyword (negative signal must
    # survive the gate). Everything else is noise and is counted, not scored.
    _seen_keys = set()
    _deduped = []
    for _a in all_articles:
        _k = (_a.get('url') or '').strip() or (_a.get('title') or '').strip().lower()
        if _k and _k in _seen_keys:
            continue
        if _k:
            _seen_keys.add(_k)
        _deduped.append(_a)

    _kw_full = [k.lower() for k in TARGET_KEYWORDS[target]['keywords']]
    _gated, _noise_count = [], 0
    for _a in _deduped:
        _txt = f"{_a.get('title','')} {_a.get('description','')} {_a.get('content','')}".lower()
        if (any(_kw in _txt for _kw in _kw_full)
                or detect_keyword_severity(_txt) > 1.0
                or detect_deescalation(_txt)):
            _gated.append(_a)
        else:
            _noise_count += 1
    _dupes_removed = len(all_articles) - len(_deduped)
    print(f"[Europe v1.5] {target}: {len(all_articles)} fetched -> "
          f"{_dupes_removed} dupes removed, {_noise_count} filtered as noise, "
          f"{len(_gated)} scored")
    all_articles = _gated

    scoring_result = calculate_threat_probability(all_articles, days, target)
    probability = scoring_result['probability']
    momentum = scoring_result['momentum']
    breakdown = scoring_result['breakdown']

    # Timeline
    if probability < 30:
        timeline = "180+ Days (Low priority)"
    elif probability < 50:
        timeline = "91-180 Days"
    elif probability < 70:
        timeline = "31-90 Days"
    else:
        timeline = "0-30 Days (Elevated threat)"

    if momentum == 'increasing' and probability > 50:
        timeline = "0-30 Days (Elevated threat)"

    # Confidence
    unique_sources = len(set(a.get('source', {}).get('name', 'Unknown') for a in all_articles))
    if len(all_articles) >= 20 and unique_sources >= 8:
        confidence = "High"
    elif len(all_articles) >= 10 and unique_sources >= 5:
        confidence = "Medium"
    else:
        confidence = "Low"

    # Top articles
    top_articles = []
    top_contributors = scoring_result.get('top_contributors', [])

    for contributor in top_contributors:
        matching_article = None
        for article in all_articles:
            if article.get('source', {}).get('name', '') == contributor['source']:
                matching_article = article
                break

        if matching_article:
            top_articles.append({
                'title': matching_article.get('title', 'No title'),
                'source': contributor['source'],
                'url': matching_article.get('url', ''),
                'publishedAt': matching_article.get('publishedAt', ''),
                'contribution': contributor['contribution'],
                'contribution_percent': abs(contributor['contribution']) / max(abs(breakdown['weighted_score']), 1) * 100,
                'severity': contributor['severity'],
                'source_weight': contributor['source_weight'],
                'time_decay': contributor['time_decay'],
                'deescalation': contributor['deescalation']
            })

    # Casualty data for Ukraine/Russia
    casualties = None
    if target in ('ukraine', 'russia'):
        try:
            casualties = extract_casualty_data(all_articles)
        except Exception as e:
            print(f"Casualty extraction error: {e}")

    # Flight disruptions
    flight_disruptions = []
    try:
        flight_disruptions = scan_european_flight_disruptions(all_articles)
    except Exception as e:
        print(f"Flight disruption scan error: {e}")

    response_data = {
        'success': True,
        'target': target,
        'region': 'europe',
        'probability': probability,
        'timeline': timeline,
        'confidence': confidence,
        'momentum': momentum,
        'total_articles': len(all_articles),
        'recent_articles_48h': breakdown.get('recent_articles_48h', 0),
        'older_articles': breakdown.get('older_articles', 0),
        'deescalation_count': breakdown.get('deescalation_count', 0),
        'scoring_breakdown': breakdown,
        'top_scoring_articles': top_articles,
        'escalation_keywords': ESCALATION_KEYWORDS,
        'target_keywords': TARGET_KEYWORDS[target]['keywords'],
        'flight_disruptions': flight_disruptions,
        'articles_en': [a for a in all_articles if a.get('language') == 'en'][:20],
        'articles_ru': [a for a in all_articles if a.get('language') == 'ru'][:20],
        'articles_fr': [a for a in all_articles if a.get('language') == 'fr'][:20],
        'articles_uk': [a for a in all_articles if a.get('language') == 'uk'][:20],
        'articles_ro': [a for a in all_articles if a.get('language') == 'ro'][:20],
        'articles_bg': [a for a in all_articles if a.get('language') == 'bg'][:20],   # Dec 23 2026: Bulgaria
        'articles_fi': [a for a in all_articles if a.get('language') == 'fi'][:20],   # Dec 24 2026: Finland
        'articles_reddit': [a for a in all_articles if a.get('source', {}).get('name', '').startswith('r/')][:20],
        'days_analyzed': days,
        'version': f'{EUROPE_BACKEND_VERSION}-europe'
    }

    if casualties:
        response_data['casualties'] = {
            'deaths': casualties['deaths'],
            'injuries': casualties['injuries'],
            'arrests_pows': casualties['arrests'],
            'verified_sources': casualties['sources'],
            'details': casualties.get('details', [])
        }

    return response_data






# ========================================
# API ENDPOINTS
# ========================================

@app.after_request
def add_cors_headers(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type,Authorization'
    response.headers['Access-Control-Allow-Methods'] = 'GET,OPTIONS'
    return response


@app.route('/api/europe/threat/<target>', methods=['GET'])
def api_europe_threat(target):
    """
    Main threat assessment endpoint for European targets.
    Returns cached data by default. Pass ?force=true to trigger a fresh OSINT scan.

    v1.2.0 (Apr 29 2026) — ARCHITECTURAL FIX:
      Page-load calls (force=false) NEVER trigger fresh scans on cache miss.
      If both in-memory and Redis cache are empty, returns a placeholder
      response with pending_scan=True so the frontend can show a sensible
      loading state. The background refresh daemon will populate the cache
      asynchronously, and the manual Scan OSINT button (which sends force=true)
      remains the only path that triggers an inline fresh scan.

      Bug surfaced when Belarus was added with empty cache and per-target
      calls hung for 10 minutes during page load.
    """
    try:
        days = int(request.args.get('days', 7))
        # Dec 23 2026: the force gate is per country AND per window. It was per
        # country only, so after a 7-day scan the 24h / 48h / 30-day buttons were
        # refused for 15 minutes and the card showed an empty placeholder (0%).
        force = (request.args.get('force', 'false').lower() == 'true'
                 and _public_force_allowed(f"{request.path}/{days}d"))
        if target not in TARGET_KEYWORDS:
            return jsonify({
                'success': False,
                'error': f"Invalid target. Must be one of: {', '.join(TARGET_KEYWORDS.keys())}"
            }), 400
        cache_key = f'threat_{target}_{days}d'
        # Return cached data if available and not forced
        if not force:
            # Check in-memory first (fastest)
            cached = cache_get(cache_key)
            if cached:
                cached['cached'] = True
                cached['cache_source'] = 'memory'
                age = cache_age(cache_key)
                cached['cache_age_seconds'] = int(age) if age else 0
                cached['cache_age_human'] = f"{int(age / 60)}m ago" if age else 'unknown'
                return jsonify(cached)

            # Check Redis (survives deploys)
            is_fresh, redis_cached = is_threat_cache_fresh_redis(target, days)
            if redis_cached:
                # Dec 23 2026: serve the stored read even when it is past 4h
                # (the refresh runs every 12h) -- the card shows its date. The
                # dashboard already did this (v1.10.2); this endpoint did not,
                # so an expanded card went blank between refreshes.
                redis_cached['cached'] = True
                redis_cached['cache_source'] = 'redis'
                redis_cached['cache_age_human'] = 'from redis'
                redis_cached['stale'] = not is_fresh
                if is_fresh:
                    cache_set(cache_key, redis_cached)  # Warm in-memory
                return jsonify(redis_cached)

            # ── v1.2.0 FAST PATH ─────────────────────────────────────────
            # No cache anywhere. Page load must NOT block on a fresh scan.
            # Return placeholder so the frontend can render the card with a
            # graceful "Awaiting first scan" state. The background refresh
            # daemon will populate cache; user can click Scan OSINT to force.
            return jsonify({
                'success': True,
                'target': target,
                'days': days,
                'force_refused': request.args.get('force', 'false').lower() == 'true',
                'probability': None,
                'momentum': 'unknown',
                'timeline': 'Awaiting first scan',
                'confidence': 'No data',
                'total_articles': 0,
                'cached': False,
                'pending_scan': True,
                'cache_age_seconds': None,
                'cache_age_human': 'no cache yet',
                'message': 'Cache empty. Click Scan OSINT to trigger a fresh scan, or wait for the background refresh daemon.'
            }), 200
        # ── FORCE PATH ───────────────────────────────────────────────────
        # Manual Scan OSINT button. Run fresh scan inline as before.
        if not check_rate_limit():
            return jsonify({
                'success': False,
                'error': 'Hourly limit reached. Try again later.',
                'probability': 0,
                'timeline': 'Rate limited',
                'confidence': 'Low',
                'rate_limited': True
            }), 200
        # Run fresh scan
        response_data = _run_threat_scan(target, days)
        response_data['cached'] = False
        response_data['cache_age_seconds'] = 0
        response_data['cache_age_human'] = 'fresh scan'
        # Store in cache (memory + Redis)
        cache_set(cache_key, response_data)
        save_threat_cache_redis(target, response_data, days)
        return jsonify(response_data)
    except Exception as e:
        print(f"Error in /api/europe/threat/{target}: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e),
            'probability': 0,
            'timeline': 'Unknown',
            'confidence': 'Low'
        }), 500

@app.route('/api/europe/dashboard', methods=['GET'])
def api_europe_dashboard():
    """
    Single batch endpoint — returns all country scores in one response.
    Dramatically reduces frontend round trips.

    v1.2.0 (Apr 29 2026) — ARCHITECTURAL FIX:
      Page-load calls (force=false) NEVER trigger fresh scans on cache miss.
      Cache miss returns placeholder with cached=False; the background refresh
      daemon will populate the cache asynchronously. This restores the
      architectural rule: "Scan OSINT must be a deliberate user action, never
      a side effect of viewing the page." Bug surfaced when Belarus was added
      with empty cache and dashboard load took 10 minutes.

      Pass ?force=true to trigger fresh scans for missing entries (used by
      manual refresh / admin tooling, not page load).
    """
    try:
        force = (request.args.get('force', 'false').lower() == 'true' and _public_force_allowed(request.path))
        days = int(request.args.get('days', 7))
        targets = list(TARGET_KEYWORDS.keys())

        dashboard = {
            'success': True,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'version': f'{EUROPE_BACKEND_VERSION}-europe',
            'countries': {}
        }

        all_cached = True
        pending_scan_targets = []

        for target in targets:
            cache_key = f'threat_{target}_{days}d'
            cached = cache_get(cache_key)

            # ── v1.2.1 FIX (Apr 29 2026) ────────────────────────────────
            # If in-memory cache is empty, check Redis. In-memory cache resets
            # on every deploy/restart, so without this fallback, dashboard
            # returns pending_scan for ALL countries after each deploy until
            # each one is re-scanned. Mirrors per-target endpoint pattern
            # (lines 3340-3347 above).
            if not cached:
                is_fresh, redis_cached = is_threat_cache_fresh_redis(target, days)
                if is_fresh and redis_cached:
                    cache_set(cache_key, redis_cached)  # warm in-memory
                    cached = redis_cached
                elif redis_cached:
                    # v1.10.2: older than 4h but the 12h refresh hasn't run yet.
                    # Show the last read (with its date) -- not a blank card.
                    cached = redis_cached

            if cached:
                # Cache hit — return collapsed summary for dashboard
                dashboard['countries'][target] = {
                    'probability': cached.get('probability', 0),
                    'momentum': cached.get('momentum', 'stable'),
                    'timeline': cached.get('timeline', 'Unknown'),
                    'confidence': cached.get('confidence', 'Low'),
                    'total_articles': cached.get('total_articles', 0),
                    'flight_disruptions': len(cached.get('flight_disruptions', [])),
                    'cached': True,
                    'cached_at': cached.get('cached_at'),
                    'cache_age_seconds': int(cache_age(cache_key) or 0)
                }
                continue

            # Cache miss path
            all_cached = False
            pending_scan_targets.append(target)

            if not force:
                # FAST PATH (page load): return placeholder, do NOT scan inline.
                # Background refresh daemon will populate cache; user can also
                # trigger a manual scan via the per-card Scan OSINT button.
                dashboard['countries'][target] = {
                    'probability': None,
                    'momentum': 'unknown',
                    'timeline': 'Awaiting first scan',
                    'confidence': 'No data',
                    'total_articles': 0,
                    'flight_disruptions': 0,
                    'cached': False,
                    'cache_age_seconds': None,
                    'pending_scan': True
                }
                continue

            # FORCE PATH (manual refresh): run fresh scan inline as before.
            # This path is opt-in only — page loads never reach this branch.
            if not check_rate_limit():
                dashboard['countries'][target] = {
                    'probability': 0,
                    'error': 'Rate limited',
                    'cached': False
                }
                continue

            data = _run_threat_scan(target, days=days)
            cache_set(cache_key, data)

            dashboard['countries'][target] = {
                'probability': data.get('probability', 0),
                'momentum': data.get('momentum', 'stable'),
                'timeline': data.get('timeline', 'Unknown'),
                'confidence': data.get('confidence', 'Low'),
                'total_articles': data.get('total_articles', 0),
                'flight_disruptions': len(data.get('flight_disruptions', [])),
                'cached': False,
                'cache_age_seconds': 0
            }

        dashboard['all_cached'] = all_cached
        if pending_scan_targets and not force:
            dashboard['pending_scan_targets'] = pending_scan_targets

        return jsonify(dashboard)

    except Exception as e:
        print(f"Error in /api/europe/dashboard: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500





@app.route('/api/europe/travel-advisories', methods=['GET'])
def api_europe_travel_advisories():
    """U.S. State Dept Travel Advisories for European targets. Cached 24h."""
    try:
        force = (request.args.get('force', 'false').lower() == 'true' and _public_force_allowed(request.path))

        if not force:
            cached = cache_get('travel_advisories')
            if cached:
                cached['cached'] = True
                cached['cache_age_seconds'] = int(cache_age('travel_advisories') or 0)
                return jsonify(cached)
            # Redis fallback — survives cold starts
            redis_cached = load_threat_cache_redis('travel_advisories', days=1)
            if redis_cached:
                redis_cached['cached'] = True
                redis_cached['cache_source'] = 'redis'
                cache_set('travel_advisories', redis_cached)
                return jsonify(redis_cached)

        data = _run_travel_advisory_scan()
        data['cached'] = False
        if data.get('advisories'):
            cache_set('travel_advisories', data)
            save_threat_cache_redis('travel_advisories', data, days=1)

        return jsonify(data)

    except Exception as e:
        print(f"Error in /api/europe/travel-advisories: {e}")
        return jsonify({'success': False, 'error': str(e), 'advisories': {}}), 500

@app.route('/api/europe/articles/russia', methods=['GET'])
def api_europe_articles_russia():
    """Recent Russia articles for russia.html article feed."""
    try:
        cached = cache_get('threat_russia_7d')
        if cached:
            articles = cached.get('articles_en', [])[:20]
            return jsonify({'success': True, 'articles': articles})
        return jsonify({'success': False, 'articles': [], 'error': 'No cache yet'})
    except Exception as e:
        return jsonify({'success': False, 'articles': [], 'error': str(e)}), 500
      
@app.route('/api/europe/articles/hungary', methods=['GET'])
def api_europe_articles_hungary():
    """Recent Hungary articles for hungary.html article feed."""
    try:
        cached = cache_get('threat_hungary_7d')
        if cached:
            articles = cached.get('articles_en', [])[:20]
            return jsonify({'success': True, 'articles': articles})
        return jsonify({'success': False, 'articles': [], 'error': 'No cache yet'})
    except Exception as e:
        return jsonify({'success': False, 'articles': [], 'error': str(e)}), 500

@app.route('/api/europe/articles/belarus', methods=['GET'])
def api_europe_articles_belarus():
    """Recent Belarus articles for belarus-stability.html article feed.
    v1.0.0 (Apr 29 2026) — mirrors hungary endpoint pattern."""
    try:
        cached = cache_get('threat_belarus_7d')
        if cached:
            articles = cached.get('articles_en', [])[:20]
            return jsonify({'success': True, 'articles': articles})
        return jsonify({'success': False, 'articles': [], 'error': 'No cache yet'})
    except Exception as e:
        return jsonify({'success': False, 'articles': [], 'error': str(e)}), 500

@app.route('/debug/routes', methods=['GET'])
def debug_routes():
    """
    v1.0.0 (Apr 29 2026) — Diagnostic endpoint listing all registered Flask
    routes. Per project memory: 'Asia backend /debug/routes saved 2hr Taiwan
    405 debug after content-vs-filename mismatch'. Permanent canonical hygiene
    check across all Asifah backends.
    """
    routes = []
    for rule in app.url_map.iter_rules():
        routes.append({
            'endpoint': rule.endpoint,
            'methods':  sorted([m for m in rule.methods if m not in ('HEAD', 'OPTIONS')]),
            'rule':     str(rule),
        })
    routes.sort(key=lambda r: r['rule'])
    return jsonify({
        'success':       True,
        'route_count':   len(routes),
        'targets_known': sorted(list(TARGET_KEYWORDS.keys())),
        'routes':        routes,
    })

@app.route('/api/europe/cache-status', methods=['GET'])
def api_cache_status():
    """
    Diagnostic endpoint — shows what's in cache and how old it is.
    Useful for debugging and monitoring.
    """
    status = {}
    targets = list(TARGET_KEYWORDS.keys())

    for target in targets:
        age = cache_age(f'threat_{target}')
        status[target] = {
            'cached': age is not None,
            'age_seconds': int(age) if age else None,
            'age_human': f"{int(age / 60)}m ago" if age else 'empty',
            'fresh': age is not None and age < CACHE_TTL
        }

    for key in ['flights']:   # Nov 1 2026: NOTAMs moved to airspace_watch (/api/airspace/health)
        age = cache_age(key)
        status[key] = {
            'cached': age is not None,
            'age_seconds': int(age) if age else None,
            'age_human': f"{int(age / 60)}m ago" if age else 'empty',
            'fresh': age is not None and age < CACHE_TTL
        }

    status['cache_ttl_seconds'] = CACHE_TTL
    status['cache_ttl_human'] = f"{CACHE_TTL / 3600:.0f} hours"

    return jsonify(status)


@app.route('/rate-limit', methods=['GET'])
def rate_limit_status():
    """Rate limit status endpoint"""
    return jsonify(get_rate_limit_info())


@app.route('/robots.txt')
def robots():
    """Block all bots from crawling API endpoints."""
    return "User-agent: *\nDisallow: /\n", 200, {'Content-Type': 'text/plain'}


@app.route('/', methods=['GET'])
def home():
    """Root endpoint"""
    return jsonify({
        'status': 'Backend is running',
        'message': 'Asifah Analytics — Europe API v1.1.0',
        'version': '1.1.0',
        'region': 'europe',
        'features': [
            'In-memory response caching (4-hour TTL)',
            'Background refresh thread (auto-refreshes all caches)',
            'Single dashboard endpoint (/api/europe/dashboard)',
            'Force fresh scan with ?force=true'
        ],
        'targets': list(TARGET_KEYWORDS.keys()),
        'endpoints': {
            '/api/europe/threat/<target>': 'Get threat assessment (cached, ?force=true for fresh)',
            '/api/europe/dashboard': 'Get all 4 country scores in one call (cached)',
            '/api/europe/notams': 'Get European NOTAMs (cached, ?force=true for fresh)',
            '/api/europe/flights': 'Get European flight disruptions (cached, ?force=true for fresh)',
            '/api/europe/cache-status': 'See cache freshness for all endpoints',
            '/rate-limit': 'Get rate limit status',
            '/health': 'Health check'
        }
    })


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'version': f'{EUROPE_BACKEND_VERSION}-europe',
        'region': 'europe',
        'timestamp': datetime.now(timezone.utc).isoformat(),
        # v1.3.0 -- in-memory counters are wiped by every OOM restart, so say
        # WHEN this process started and report the Redis-backed record too.
        # "restarted 20 minutes ago" and "never ran" must not look alike.
        'process_started_at': PROCESS_STARTED_AT,
        'process_uptime_min': round(
            (datetime.now(timezone.utc)
             - datetime.fromisoformat(PROCESS_STARTED_AT)).total_seconds() / 60, 1),
        'peak_memory_mb': round(
            __import__('resource').getrusage(
                __import__('resource').RUSAGE_SELF).ru_maxrss / 1024.0, 1),
        'memory_ceiling_mb': 512,
        'feeds': get_feed_health_report(),
        'cache_entries_memory': len(_cache),
        'cache_entries': len(_cache),          # kept for anything already reading it
        'reddit_this_process': REDDIT_HEALTH,
        'reddit': (_load_reddit_health_redis() or
                   {'state': 'could_not_assess',
                    'reason': 'Redis unreachable or no scan recorded yet'}),
    })

# Register Ukraine humanitarian endpoints
if UKRAINE_HUMANITARIAN_AVAILABLE:
    register_ukraine_humanitarian_endpoints(app)

# Register Greenland rhetoric tracker
if GREENLAND_RHETORIC_AVAILABLE:
    register_greenland_rhetoric_routes(app)
    print("[Europe Backend] ✅ Greenland rhetoric routes registered")

# Register Cyprus rhetoric tracker (v1.0 -- Jun 25, 2026 -- Dial 2 inverted/vectored)
if CYPRUS_RHETORIC_AVAILABLE:
    register_cyprus_rhetoric_endpoints(app)
    print("[Europe Backend] ✅ Cyprus rhetoric routes registered + scan thread started")

# Register Azerbaijan rhetoric tracker (v1.0 -- Jun 28, 2026 -- four-wheel agent tracker)
if AZERBAIJAN_RHETORIC_AVAILABLE:
    register_azerbaijan_rhetoric_endpoints(app)
    print("[Europe Backend] ✅ Azerbaijan rhetoric routes registered + scan thread started")

# Register Greece rhetoric tracker (v1.0 -- Jun 28, 2026 -- 6-vector anchored-frontline spoke)
if GREECE_RHETORIC_AVAILABLE:
    register_greece_rhetoric_endpoints(app)
    print("[Europe Backend] ✅ Greece rhetoric routes registered + scan thread started")

# Register Greece migration sensor (v1.0 -- Jun 27, 2026 -- UNHCR ODP arrivals)
if GREECE_MIGRATION_AVAILABLE:
    register_greece_migration_endpoints(app)

# Register Poland refugee tracker (v1.0 -- Jul 11, 2026 -- UNHCR + Eurostat, 24h logical freshness)
if POLAND_REFUGEES_AVAILABLE:
    register_poland_refugee_endpoints(app)
    print("[Europe Backend] ✅ Poland refugee routes registered")

# Register Moldova refugee tracker (v1.0 -- Jul 16 2026 -- dual-read inflow/outflow)
if MOLDOVA_REFUGEES_AVAILABLE:
    register_moldova_refugee_endpoints(app)
    print("[Europe Backend] ✅ Moldova refugee routes registered")

# Register Russia rhetoric tracker
if RUSSIA_RHETORIC_AVAILABLE:
    register_russia_rhetoric_endpoints(app)
    _staggered_start(start_russia_rhetoric_refresh, 0, 'russia')
    print("[Europe Backend] ✅ Russia rhetoric routes registered")

# Register Belarus rhetoric tracker
if BELARUS_RHETORIC_AVAILABLE:
    register_belarus_rhetoric_endpoints(app)
    _staggered_start(start_belarus_rhetoric_refresh, 4, 'belarus')
    print("[Europe Backend] ✅ Belarus rhetoric routes registered + refresh started")

# Register Ukraine rhetoric tracker
if UKRAINE_RHETORIC_AVAILABLE:
    register_ukraine_rhetoric_endpoints(app)
    _staggered_start(start_ukraine_rhetoric_refresh, 8, 'ukraine')
    print("[Europe Backend] ✅ Ukraine rhetoric routes registered + refresh started")

# Register Armenia rhetoric tracker (v1.0 -- Jul 12, 2026)
if ARMENIA_RHETORIC_AVAILABLE:
    register_armenia_rhetoric_endpoints(app)
    _staggered_start(start_armenia_rhetoric_refresh, 12, 'armenia')
    print("[Europe Backend] ✅ Armenia rhetoric routes registered + refresh started")

# Register Poland financial pulse (v1.0 -- Jul 12, 2026)
if PL_FINANCIAL_AVAILABLE:
    register_poland_financial_endpoints(app)
    _staggered_start(start_pl_financial_refresh, 16, 'poland-financial')
    print("[Europe Backend] ✅ Poland financial routes registered + refresh started")

# Register Poland consensus tracker (v1.0 -- Jul 12, 2026)
if PL_RHETORIC_AVAILABLE:
    register_poland_rhetoric_endpoints(app)
    _staggered_start(start_poland_rhetoric_scanner, 20, 'poland-rhetoric')
    print("[Europe Backend] ✅ Poland rhetoric routes registered + scanner started")

# Register Kazakhstan financial pulse (v1.0 -- Jul 12, 2026)
if KZ_FINANCIAL_AVAILABLE:
    register_kazakhstan_financial_endpoints(app)
    _staggered_start(start_kz_financial_refresh, 24, 'kazakhstan-financial')
    print("[Europe Backend] ✅ Kazakhstan financial routes registered + refresh started")

# Register Kazakhstan multi-vector tracker (v1.0 -- Jul 12, 2026)
if KAZAKHSTAN_RHETORIC_AVAILABLE:
    register_kazakhstan_rhetoric_endpoints(app)
    _staggered_start(start_kazakhstan_rhetoric_refresh, 28, 'kazakhstan-rhetoric')
    print("[Europe Backend] ✅ Kazakhstan rhetoric routes registered + refresh started")

# Register Moldova capture-vs-anchor tracker (v1.0 -- Jul 16, 2026)
if MOLDOVA_RHETORIC_AVAILABLE:
    register_moldova_rhetoric_endpoints(app)
    _staggered_start(start_moldova_rhetoric_refresh, 32, 'moldova')
    print("[Europe Backend] ✅ Moldova rhetoric routes registered + refresh started")

# Register Turkey rhetoric tracker (v1.0 -- Jun 11, 2026)
if TURKEY_RHETORIC_AVAILABLE:
    register_turkey_rhetoric_endpoints(app)
    _staggered_start(start_turkey_rhetoric_refresh, 36, 'turkey')
    print("[Europe Backend] ✅ Turkey rhetoric routes registered + refresh started")

# Register Hungary rhetoric tracker (v1.0 -- May 17, 2026)
if HUNGARY_RHETORIC_AVAILABLE:
    register_hungary_rhetoric_endpoints(app)
    _staggered_start(start_hungary_rhetoric_refresh, 40, 'hungary')
    print("[Europe Backend] ✅ Hungary rhetoric routes registered + refresh started")

# Register Russia stability index
if RUSSIA_STABILITY_AVAILABLE:
    register_russia_stability_endpoints(app)
    print("[Europe Backend] ✅ Russia stability routes registered")

# Register Azerbaijan financial pulse
if AZERBAIJAN_PULSE_AVAILABLE:
    register_azerbaijan_financial_endpoints(app)
    print("[Europe Backend] ✅ Azerbaijan financial pulse routes registered")

# Register Greece financial pulse
if GREECE_PULSE_AVAILABLE:
    register_greece_financial_endpoints(app)
    print("[Europe Backend] ✅ Greece financial pulse routes registered")

# Register Hungary financial pulse (v1.9.0)
if HUNGARY_PULSE_AVAILABLE:
    register_hungary_financial_endpoints(app)
    print("[Europe Backend] ✅ Hungary financial pulse routes registered")


# Register UK rhetoric tracker (v1.10.0). The engine runs its own background
# loop (first scan ~5 min after boot, then every 12h); ?refresh is force-gated.
if UK_RHETORIC_AVAILABLE:
    register_uk_rhetoric_endpoints(app, force_gate=_public_force_allowed)
    print("[Europe Backend] ✅ UK rhetoric routes registered")

# Register Romania rhetoric tracker (Dec 23 2026). Same engine as the UK:
# first scan ~6 min after boot, then every 12h; ?refresh is force-gated.
if ROMANIA_RHETORIC_AVAILABLE:
    register_romania_rhetoric_endpoints(app, force_gate=_public_force_allowed)
    print("[Europe Backend] ✅ Romania rhetoric routes registered")

# Register Baltics rhetoric tracker (Dec 23 2026). One page, three Russia
# spokes (lithuania / latvia / estonia); first scan ~7 min after boot, then 12h.
if BALTICS_RHETORIC_AVAILABLE:
    register_baltics_rhetoric_endpoints(app, force_gate=_public_force_allowed)
    print("[Europe Backend] ✅ Baltics rhetoric routes registered")

# Register Bulgaria rhetoric tracker (Dec 23 2026). Same engine; first scan
# ~7 min after boot, then 12h; ?refresh is force-gated.
if BULGARIA_RHETORIC_AVAILABLE:
    register_bulgaria_rhetoric_endpoints(app, force_gate=_public_force_allowed)
    print("[Europe Backend] ✅ Bulgaria rhetoric routes registered")

# Register Finland rhetoric tracker (Dec 24 2026). Same engine; first scan
# ~8 min after boot, then 12h; ?refresh is force-gated.
if FINLAND_RHETORIC_AVAILABLE:
    register_finland_rhetoric_endpoints(app, force_gate=_public_force_allowed)
    print("[Europe Backend] ✅ Finland rhetoric routes registered")

# Register UK City pulse (v1.9.3)
if UK_CITY_AVAILABLE:
    register_uk_city_endpoints(app)
    print("[Europe Backend] ✅ UK City pulse routes registered")

# Register Europe Regional BLUF (synthesizes Russia + Greenland for GPI consumption)
if EUROPE_BLUF_AVAILABLE:
    register_europe_bluf_routes(app)
    print("[Europe Backend] ✅ Europe regional BLUF routes registered")

if EUROPE_MATRIX_AVAILABLE:
    try:
        register_europe_actor_matrix(app)
    except Exception as e:
        print(f"[Europe Backend] ⚠️ Europe actor matrix routes failed — {type(e).__name__}: {e}")

# Register Weather bundle endpoint + start background refresh
if WEATHER_BUNDLE_AVAILABLE:
    register_weather_endpoints(app)
    start_weather_refresh()
    print("[Europe Backend] ✅ Weather bundle routes registered + refresh started")

# Register Corridor registry + publish the static baseline to Redis.
# The publish is 5 idempotent SETs of structural data, so a second Render
# instance doing it too is harmless. It runs at boot because phase 2 (ME
# reading corridor state) needs the keys to EXIST before anything can read
# them -- and a missing key and an open corridor must never look the same.
# Wrapped: a Redis hiccup must not take the backend down over static data.
if CORRIDOR_REGISTRY_AVAILABLE:
    register_corridor_endpoints(app)
    try:
        _corr = publish_corridors()
        print(f"[Europe Backend] ✅ Corridor registry registered — {_corr['summary']}")
    except Exception as _e:
        print(f"[Europe Backend] ⚠️ Corridor publish failed (endpoints still live): {_e}")

# Register Commodity proxy + start 12hr background refresh
if COMMODITY_PROXY_AVAILABLE:
    register_commodity_proxy(app, start_background=True)
    print("[Europe Backend] ✅ Commodity proxy registered (12hr cache, background refresh)")

# ========================================
# MILITARY POSTURE PROXY (v1.0.0 — April 2026)
# ========================================
# Europe backend doesn't scan military posture itself — that's ME's job.
# This endpoint proxies requests to ME backend, which has military_tracker.py
# installed and runs the periodic scans. Benefits:
#   - Single source of truth for military_tracker.py (lives on ME only)
#   - No duplicate scans across backends
#   - No memory pressure on Europe from military scanning
#   - Frontend code is identical regardless of region (both hit Europe)
ME_BACKEND_URL = 'https://asifah-backend.onrender.com'
MILITARY_PROXY_TIMEOUT = 10  # seconds
MILITARY_PROXY_CACHE_TTL = 600  # cache ME responses locally for 10 min
_military_proxy_cache = {}  # {target: (timestamp, data)}


def _military_proxy_safe_default(error_msg=None):
    """Safe-default response when ME is unreachable — keeps frontend from breaking."""
    resp = {
        'alert_level': 'normal',
        'alert_label': 'Normal',
        'alert_color': 'green',
        'military_bonus': 0,
        'show_banner': False,
        'banner_text': '',
        'top_signals': [],
    }
    if error_msg:
        resp['_proxy_error'] = error_msg
    return resp


@app.route('/api/military-posture/<target>', methods=['GET', 'OPTIONS'])
@cross_origin()
def military_posture_proxy(target):
    """
    Proxy: forward military-posture requests to ME backend.
    ME is where military_tracker.py lives and runs scans.
    Europe caches ME's response briefly to reduce cross-backend traffic.
    """
    if request.method == 'OPTIONS':
        return '', 200

    # Check local proxy cache
    now = time.time()
    cached = _military_proxy_cache.get(target)
    if cached and (now - cached[0] < MILITARY_PROXY_CACHE_TTL):
        resp = dict(cached[1])
        resp['_proxy_cache'] = True
        resp['_proxy_cache_age_s'] = int(now - cached[0])
        return jsonify(resp)

    # Fetch from ME backend
    try:
        me_url = f'{ME_BACKEND_URL}/api/military-posture/{target}'
        r = requests.get(me_url, timeout=MILITARY_PROXY_TIMEOUT)
        if r.status_code != 200:
            print(f"[Military Proxy] {target}: ME returned HTTP {r.status_code}")
            return jsonify(_military_proxy_safe_default(f'ME backend returned {r.status_code}')), 200
        data = r.json()
        _military_proxy_cache[target] = (now, data)
        data['_proxy_cache'] = False
        return jsonify(data)
    except requests.exceptions.Timeout:
        print(f"[Military Proxy] {target}: ME backend timeout")
        return jsonify(_military_proxy_safe_default('ME backend timeout')), 200
    except Exception as e:
        print(f"[Military Proxy] {target}: {str(e)[:100]}")
        return jsonify(_military_proxy_safe_default(str(e)[:100])), 200


# ========================================
# START BACKGROUND REFRESH ON BOOT
# ========================================
# Start the background thread when the app boots.
# On Render with gunicorn, this runs once per worker.
start_background_refresh()



# ── Airspace Watch (shared module, Nov 1 2026) ─────────────────────────
# Replaces the old FAA NOTAM code (dead: FAA NOTAM website form, HTTP 403). Same file on all five
# backends; this backend sees only its own regions.
try:
    from airspace_watch import register_airspace_endpoints
    register_airspace_endpoints(app, 'europe', legacy_route='/api/europe/notams')
except Exception as _e:
    print(f"[Europe] ⚠️ Airspace Watch unavailable: {_e}")


# ── Flight Watch (shared module, Nov 1 2026) ───────────────────────────
# Live airline suspensions / cancellations / declared end dates / resumptions from
# Google News, leader-only every 6 h. Same file on all five backends; this backend
# sees only its own destinations. Requests only ever read the Redis cache.
try:
    from flight_watch import register_flight_endpoints
    register_flight_endpoints(app, 'europe', legacy_routes=['/api/europe/flights'])
except Exception as _e:
    print(f"[Europe] ⚠️ Flight Watch unavailable: {_e}")

# ── GDELT bulk files (Dec 21 2026) ──────────────────────────────────────
# GDELT's search refuses Render's and Cloudflare's shared addresses. This
# backend (one instance) downloads GDELT's 15-minute GKG files and answers
# /api/gdelt-bulk/search for all five backends' gateways. ONLY this backend
# collects; the other four ask it over HTTP. See gdelt_bulk.py.
try:
    from gdelt_bulk import start_collector, register_bulk_endpoints
    register_bulk_endpoints(app)
    start_collector()
except Exception as _e:
    print(f"[Europe] ⚠️ GDELT bulk collector unavailable: {_e}")


@app.route('/api/social-search-status', methods=['GET'])
def social_search_status():
    """Bluesky keyword search + Lemmy: what was read, per source and target."""
    from reddit_status import health_block as _rhb
    return jsonify({
        'reddit': _rhb(),
        'social_search': (social_search.get_status() if SOCIAL_SEARCH_AVAILABLE
                          else {'state': 'module_unavailable'}),
    })

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
