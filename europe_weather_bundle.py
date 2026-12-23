"""
═══════════════════════════════════════════════════════════════════════
 ASIFAH ANALYTICS · EUROPE BACKEND · WEATHER BUNDLE MODULE v1.0.0
 April 2026
═══════════════════════════════════════════════════════════════════════

 PURPOSE
 -------
 Replaces 9 parallel external calls to api.open-meteo.com from the
 frontend with a single cached bundle call to the Europe backend.

 BEFORE:
   europe.html landing fires 9 calls → open-meteo.com (no caching)
   → every user eats 9 external round trips

 AFTER:
   europe.html landing fires 1 call → /api/europe/weather (Redis-cached)
   → 9 external calls happen once per hour, server-side
   → users eat a single sub-100ms Redis-backed response

 DESIGN NOTES
 ------------
 This module mirrors app.py's existing patterns:
   - Same Upstash REST style: json={"value": payload} for SET
   - Same age-based freshness check via `cached_at` timestamp
   - Same env var names (UPSTASH_REDIS_URL / UPSTASH_REDIS_TOKEN)
   - Same log prefix convention
   - register_*_endpoints(app) + start_*_refresh() pattern

═══════════════════════════════════════════════════════════════════════
"""

import json
import os
import threading
import time
from datetime import datetime, timezone

import requests
from flask import jsonify, request


# ═══════════════════════════════════════════════════════════════════════
# CONFIG
# ═══════════════════════════════════════════════════════════════════════

# 12 European/Central Asian capitals — MUST match WEATHER_CAPITALS in europe.html
WEATHER_CAPITALS = {
    'albania':      {'name': 'Tirana',    'lat': 41.33, 'lon':  19.82},
    'armenia':      {'name': 'Yerevan',   'lat': 40.19, 'lon':  44.52},
    'azerbaijan':   {'name': 'Baku',      'lat': 40.41, 'lon':  49.87},
    'belarus':      {'name': 'Minsk',     'lat': 53.90, 'lon':  27.57},
    'belgium':      {'name': 'Brussels',  'lat': 50.85, 'lon':   4.35},
    'cyprus':       {'name': 'Nicosia',   'lat': 35.17, 'lon':  33.36},
    'greenland':    {'name': 'Nuuk',      'lat': 64.17, 'lon': -51.74},
    'hungary':      {'name': 'Budapest',  'lat': 47.49, 'lon':  19.04},
    'kazakhstan':   {'name': 'Astana',    'lat': 51.17, 'lon':  71.45},
    'poland':       {'name': 'Warsaw',    'lat': 52.23, 'lon':  21.01},
    'russia':       {'name': 'Moscow',    'lat': 55.75, 'lon':  37.62},
    'turkey':       {'name': 'Ankara',    'lat': 39.93, 'lon':  32.86},
    'turkmenistan': {'name': 'Ashgabat',  'lat': 37.96, 'lon':  58.38},
    'ukraine':      {'name': 'Kyiv',      'lat': 50.45, 'lon':  30.52},
    # Dec 23 2026: the eight cards added since April had no weather here.
    'bulgaria':     {'name': 'Sofia',     'lat': 42.70, 'lon':  23.32},
    'estonia':      {'name': 'Tallinn',   'lat': 59.44, 'lon':  24.75},
    'greece':       {'name': 'Athens',    'lat': 37.98, 'lon':  23.73},
    'latvia':       {'name': 'Riga',      'lat': 56.95, 'lon':  24.11},
    'lithuania':    {'name': 'Vilnius',   'lat': 54.69, 'lon':  25.28},
    'moldova':      {'name': 'Chisinau',  'lat': 47.01, 'lon':  28.86},
    'romania':      {'name': 'Bucharest', 'lat': 44.43, 'lon':  26.10},
    'uk':           {'name': 'London',    'lat': 51.51, 'lon':  -0.13},
}

WEATHER_REDIS_KEY  = 'europe_weather_bundle'
# Dec 23 2026: a 7-day forecast does not need hourly refreshes. 3h keeps it
# current and is 1/4 of the old call volume.
WEATHER_CACHE_TTL  = 3 * 60 * 60 + 30 * 60  # 3.5 hours (age check)
REFRESH_INTERVAL   = 3 * 60 * 60            # Refresh every 3 hours
BOOT_DELAY         = 90                   # Defer first scan 90s after boot
OPEN_METEO_TIMEOUT = (5, 15)              # (connect, read) seconds
INTER_CALL_PAUSE   = 0.2                  # Polite pause between open-meteo calls

# Env vars — same names as app.py
UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN')


# ═══════════════════════════════════════════════════════════════════════
# REDIS HELPERS — mirrors app.py's load_X_cache_redis / save_X_cache_redis style
# ═══════════════════════════════════════════════════════════════════════

def _unwrap(raw):
    """Dec 23 2026: the old save stored the text {"value": "<bundle>"} (see
    app.py upstash_unwrap). Read that shape and the plain one."""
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


def _redis_cmd(cmd, timeout=10):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return None
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}",
                                   "Content-Type": "application/json"},
                          json=cmd, timeout=timeout)
        return r
    except Exception as e:
        print(f"[Weather Bundle] Redis {cmd[0]} error: {e}", flush=True)
        return None


def _lock(key, ttl):
    """SET NX EX -- True if this worker may do the work (or Redis is down)."""
    r = _redis_cmd(['SET', key, '1', 'NX', 'EX', str(int(ttl))], timeout=5)
    if r is None:
        return True
    try:
        return r.json().get('result') == 'OK'
    except Exception:
        return True


def load_weather_cache_redis():
    """Load weather bundle from Upstash Redis. Returns dict or None."""
    if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
        try:
            resp = requests.get(
                f"{UPSTASH_REDIS_URL}/get/{WEATHER_REDIS_KEY}",
                headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
                timeout=5
            )
            data = resp.json()
            if data.get("result"):
                return _unwrap(data["result"])
        except Exception as e:
            print(f"[Weather Bundle] Redis load error: {e}", flush=True)
    return None


def save_weather_cache_redis(data):
    """Save weather bundle to Upstash Redis."""
    data['cached_at'] = datetime.now(timezone.utc).isoformat()
    if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
        try:
            payload = json.dumps(data, default=str)
            resp = _redis_cmd(['SET', WEATHER_REDIS_KEY, payload])
            if resp is not None and resp.status_code == 200:
                print(f"[Weather Bundle] ✅ Saved bundle to Redis ({data.get('ok_count','?')}/{data.get('total_count','?')} capitals)", flush=True)
            else:
                print(f"[Weather Bundle] Redis save failed ({getattr(resp, 'status_code', 'no response')})", flush=True)
        except Exception as e:
            print(f"[Weather Bundle] Redis save error: {e}", flush=True)


def is_weather_cache_fresh():
    """Check if Redis cache exists and is under TTL. Returns (fresh_bool, cache_or_None).
    Note: returns stale cache as fallback — caller can use it or force rebuild."""
    cached = load_weather_cache_redis()
    if not cached or 'cached_at' not in cached:
        return False, None
    try:
        cached_at = datetime.fromisoformat(cached['cached_at'])
        age = (datetime.now(timezone.utc) - cached_at).total_seconds()
        # Dec 23 2026: a bundle missing any current capital (an empty one, or
        # one saved before a country was added) is not fresh -- rebuild it now
        # instead of serving gaps until the next 3-hour tick.
        caps = cached.get('capitals') or {}
        complete = all(caps.get(t) for t in WEATHER_CAPITALS)
        if age < WEATHER_CACHE_TTL and complete:
            return True, cached
        if not complete:
            print(f"[Weather Bundle] Cache incomplete ({sum(1 for t in WEATHER_CAPITALS if caps.get(t))}/{len(WEATHER_CAPITALS)} capitals)", flush=True)
            return False, cached
        print(f"[Weather Bundle] Cache stale ({age/60:.0f}min old)", flush=True)
    except Exception as e:
        print(f"[Weather Bundle] Freshness check error: {e}", flush=True)
    return False, cached  # Return stale cache as fallback


# ═══════════════════════════════════════════════════════════════════════
# OPEN-METEO FETCH
# ═══════════════════════════════════════════════════════════════════════

def _fetch_single_capital(target, cap):
    """
    Fetch 7-day forecast for a single capital from open-meteo.
    Returns the raw open-meteo JSON (shape europe.html's renderer expects)
    or None on failure.
    """
    url = 'https://api.open-meteo.com/v1/forecast'
    params = {
        'latitude':      cap['lat'],
        'longitude':     cap['lon'],
        'daily':         'weather_code,temperature_2m_max,temperature_2m_min',
        'timezone':      'auto',
        'forecast_days': 7,
    }
    try:
        resp = requests.get(url, params=params, timeout=OPEN_METEO_TIMEOUT)
        if resp.status_code == 200:
            return resp.json()
        print(f"[Weather Bundle] Open-Meteo {target} returned HTTP {resp.status_code}", flush=True)
    except Exception as e:
        print(f"[Weather Bundle] Open-Meteo {target} fetch error: {e}", flush=True)
    return None


def _fetch_all_capitals():
    """Dec 23 2026: ONE Open-Meteo request for every capital (comma-separated
    coordinates; Open-Meteo answers with a list in the same order). The old
    loop made one request per capital, and because the cache could not be read
    back (see _unwrap) every page view rebuilt the bundle -- Open-Meteo began
    answering HTTP 429 to the whole list. Returns {target: payload or None}."""
    names = list(WEATHER_CAPITALS.keys())
    params = {
        'latitude':      ','.join(str(WEATHER_CAPITALS[t]['lat']) for t in names),
        'longitude':     ','.join(str(WEATHER_CAPITALS[t]['lon']) for t in names),
        'daily':         'weather_code,temperature_2m_max,temperature_2m_min',
        'timezone':      'auto',
        'forecast_days': 7,
    }
    try:
        resp = requests.get('https://api.open-meteo.com/v1/forecast', params=params,
                            timeout=OPEN_METEO_TIMEOUT)
        if resp.status_code == 200:
            body = resp.json()
            if isinstance(body, dict):      # a single location comes back as one object
                body = [body]
            if isinstance(body, list) and len(body) == len(names):
                return {t: (body[i] if isinstance(body[i], dict) and body[i].get('daily') else None)
                        for i, t in enumerate(names)}
            print(f"[Weather Bundle] Open-Meteo batch: unexpected shape ({type(body).__name__})", flush=True)
        else:
            print(f"[Weather Bundle] Open-Meteo batch returned HTTP {resp.status_code}", flush=True)
    except Exception as e:
        print(f"[Weather Bundle] Open-Meteo batch error: {e}", flush=True)
    return {t: None for t in names}


# ═══════════════════════════════════════════════════════════════════════
# BUNDLE ORCHESTRATION
# ═══════════════════════════════════════════════════════════════════════

def build_fresh_bundle():
    """Fetch fresh weather for all capitals and save to Redis."""
    print("[Weather Bundle] Refreshing fresh bundle from open-meteo...", flush=True)
    start = time.time()
    capitals = _fetch_all_capitals()
    elapsed = round(time.time() - start, 2)

    ok_count = sum(1 for v in capitals.values() if v is not None)
    print(f"[Weather Bundle] Fresh bundle: {ok_count}/{len(WEATHER_CAPITALS)} capitals OK in {elapsed}s", flush=True)

    bundle = {
        'success':       True,
        'capitals':      capitals,
        'scan_seconds':  elapsed,
        'ok_count':      ok_count,
        'total_count':   len(WEATHER_CAPITALS),
    }
    # Dec 23 2026: a failed refresh never replaces a good forecast. Keep the
    # last bundle's capitals for anything this pass could not fetch.
    if ok_count < len(WEATHER_CAPITALS):
        prev = load_weather_cache_redis()
        prev_caps = (prev or {}).get('capitals') or {}
        kept = 0
        for t, v in capitals.items():
            if v is None and prev_caps.get(t):
                capitals[t] = prev_caps[t]
                kept += 1
        if kept:
            bundle['ok_count'] = sum(1 for v in capitals.values() if v is not None)
            bundle['kept_from_last_bundle'] = kept
            if ok_count == 0 and prev:
                # Nothing new at all: leave the stored bundle (and its date) alone.
                print("[Weather Bundle] Refresh got nothing; keeping the last bundle", flush=True)
                return prev
    save_weather_cache_redis(bundle)
    return bundle


def get_weather_bundle(force=False):
    """
    Return the cached weather bundle.
    - force=True  → rebuild unconditionally
    - force=False → use fresh cache if available; rebuild only if missing/stale
    """
    if not force:
        fresh, cached = is_weather_cache_fresh()
        if fresh and cached:
            return cached
    return build_fresh_bundle()


# ═══════════════════════════════════════════════════════════════════════
# BACKGROUND REFRESH DAEMON
# ═══════════════════════════════════════════════════════════════════════

_refresh_started = False
_refresh_lock    = threading.Lock()


def _refresh_loop():
    """Daemon thread: refreshes the cache every REFRESH_INTERVAL seconds."""
    time.sleep(BOOT_DELAY)  # Let app.py's existing boot sequence run first
    while True:
        try:
            # Two gunicorn workers each run this loop; only one refreshes.
            fresh, _ = is_weather_cache_fresh()
            if not fresh and _lock('refresh_lock:europe:weather', 30 * 60):
                build_fresh_bundle()
        except Exception as e:
            print(f"[Weather Bundle] Refresh loop error: {e}", flush=True)
        # Check every 30 min; a complete, fresh bundle is only rebuilt once it
        # is 3.5h old, so a good day is still one Open-Meteo call per 3h.
        time.sleep(30 * 60)


def start_weather_refresh():
    """Kick off the background refresh thread (idempotent)."""
    global _refresh_started
    with _refresh_lock:
        if _refresh_started:
            return
        _refresh_started = True
    t = threading.Thread(target=_refresh_loop, name='europe-weather-refresh', daemon=True)
    t.start()
    print(f"[Weather Bundle] Background refresh started ({BOOT_DELAY}s boot delay, {REFRESH_INTERVAL//60}min interval)", flush=True)


# ═══════════════════════════════════════════════════════════════════════
# FLASK ENDPOINT REGISTRATION
# ═══════════════════════════════════════════════════════════════════════

def register_weather_endpoints(app):
    """
    Register /api/europe/weather on the provided Flask app.

    Usage in app.py:
        from europe_weather_bundle import register_weather_endpoints
        register_weather_endpoints(app)
    """
    from flask_cors import cross_origin  # same decorator used throughout app.py

    @app.route('/api/europe/weather', methods=['GET', 'OPTIONS'])
    @cross_origin()
    def europe_weather_bundle_endpoint():
        """Return cached weather for all 9 European capitals in one call."""
        if request.method == 'OPTIONS':
            return '', 200

        # Dec 23 2026: a page view never rebuilds the bundle while ANY bundle
        # is stored -- fresh or not, it is served and the 3-hourly loop
        # refreshes it. Only an empty cache (first boot) builds one here, and
        # only one worker at a time. ?force is no longer public.
        fresh, cached = is_weather_cache_fresh()
        if cached:
            resp = jsonify(cached)
            resp.headers['Cache-Control'] = 'public, max-age=600'
            return resp
        if not _lock('refresh_lock:europe:weather', 10 * 60):
            return jsonify({'success': False, 'capitals': {}, 'ok_count': 0,
                            'total_count': len(WEATHER_CAPITALS), 'building': True})
        bundle = build_fresh_bundle()
        resp = jsonify(bundle)
        resp.headers['Cache-Control'] = 'public, max-age=600'
        return resp

    print("[Weather Bundle] ✅ Endpoint registered: GET /api/europe/weather", flush=True)


# ═══════════════════════════════════════════════════════════════════════
# STANDALONE TEST
# ═══════════════════════════════════════════════════════════════════════

if __name__ == '__main__':
    print("[Weather Bundle] Test run — fetching all capitals...")
    bundle = build_fresh_bundle()
    print(json.dumps({
        'ok_count':   bundle['ok_count'],
        'total':      bundle['total_count'],
        'elapsed_s':  bundle['scan_seconds'],
        'sample':     list(bundle['capitals'].keys())[:3],
    }, indent=2))
