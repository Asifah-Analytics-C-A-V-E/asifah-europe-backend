"""
europe_regional_bluf.py
Asifah Analytics -- Europe Backend Module
v3.9.0 -- Nov 5 2026: a click NEVER rebuilds. Serve the last BLUF, refresh behind it.
v3.8.1 -- Nov 4 2026 (night): UK rhetoric tracker read (rhetoric:uk:latest)
v3.8.0 -- Nov 4 2026 (UK City pulse: a market-credibility or City signal reaches the BLUF/GPI)
v3.7.0 -- Nov 2 2026 (Moldova read at last; 3h cache; get_theatre_level() for app.py)
v3.6.1 -- July 25, 2026 (two-axis rule: pressure != stability)

v3.7.0 (Nov 2 2026):
  * MOLDOVA WAS NEVER READ. rhetoric_tracker_moldova has written
    rhetoric:moldova:latest every cycle, but it was missing from TRACKER_KEYS,
    so Moldova never reached the regional BLUF or the GPI.
  * Cache 14h -> 3h. Nothing rebuilds this BLUF on a timer, so a tracker fix
    (or a real escalation) could take up to 14h to surface. A rebuild is ~13
    Redis reads; every 3h is cheap.
  * get_theatre_level(theatre): ONE translated level per theatre for app.py's
    card boost -- same platform translation (Greece rung 5 -> platform 4,
    alert words -> ints, peak-vector lift) the BLUF itself uses, so the card
    and the BLUF can never read the same tracker two different ways.

v3.9.0 (Nov 5 2026) -- SERVE OLD, REFRESH BEHIND
  * Before: once the cache passed 3h (30 min if any tracker was stale -- which
    is most of the time), the NEXT VISITOR paid for the rebuild: the page sat on
    "LOADING" and the GPI's 20s fetch could give up and mark Europe
    UNAVAILABLE (L0).
  * Now: the last BLUF is kept 48h in Redis. A visitor always gets it at once;
    if it is past its refresh time, a rebuild starts in the background (one at
    a time) and the next visitor gets the new one. 'refreshing': true says so.
  * A timer rebuilds every 2h whether anyone visits or not.
  * ?force=true still rebuilds while you wait (it never calls Claude).
  * Only an empty cache (first boot) makes a visitor wait.

Europe Regional BLUF (Bottom Line Up Front) Engine.

Reads from Europe rhetoric tracker Redis caches and synthesizes a single
analyst-prose BLUF paragraph + top-5 structured top-line signals.

Architecture mirrors me_regional_bluf.py v2.0 + asia_regional_bluf.py v2.1
+ wha_regional_bluf.py v1.0 (proven canonical pattern).

Currently active trackers:
  - Russia    (rhetoric:russia:latest)    -- 5-vector model + green/diplomatic
  - Greenland (rhetoric:greenland:latest) -- inverted-rhetoric arctic tracker
  - Ukraine   (rhetoric:ukraine:latest)   -- frontline + diplomatic track
  - Belarus   (rhetoric:belarus:latest)   -- pressure tracker
  - Hungary   (rhetoric:hungary:latest)   -- axis-reversal tracker
  - Turkey    (rhetoric:turkey:latest)    -- swing-state tracker (alignment divergence)

Roadmap (slot in via TRACKER_KEYS as they come online):
  - Poland
  - Baltic states (LT/LV/EE composite or separate)

v3.4.0 (Jun 2026) prose rewrite:
- BLUF prose now NAMES every live country, highest pressure first, pairing
  the dial reading (level + score) with the driver (lead signal in plain
  language) in estimative voice per platform analytical doctrine.
- Turkey is swing-state framed: alignment divergence is its indicator, so
  it is always named even at L0.
- New methodology_note payload field: plain-language explanation of what
  the scores measure (rhetoric-signal composites, not event counts, not
  probabilities). Frontends render it under the BLUF prose.

v1.0.0 design choices:
- Trackers use ME pattern: result['interpretation'] wraps so_what / red_lines.
  Compatibility shim normalizes that AND v2.0+ self-emitted top_signals[].
- Output emits canonical fields (top_signals, max_level, theatre_summary,
  region: 'europe') for direct GPI consumption.
- Top 5 signals per region (matches ME, Asia, WHA).
- Europe-specific cross-tracker signal: arctic_convergence (Russia arctic_level
  + Greenland sovereignty crisis simultaneously) + nuclear_signaling alert.
- Score derivation hierarchy: theatre_score → rhetoric_score → overall_score
  → threat_level × 20 fallback.

Author: RCGG / Asifah Analytics
"""

import os
import json
import threading
import time
import traceback
from datetime import datetime, timezone
import requests
import signal_line   # Dec 27 2026: one text per signal that says what happened

# ── Shared spoke-and-wheel reader (v1.0.0, Jul 24 2026) ──────────────
# Byte-identical across ALL backends -- gdelt_gateway.py pattern. Reads the
# spoke/wheel keyspace directly from shared Redis (no cross-backend HTTP).
# Optional import: if the file is absent the BLUF still builds, minus the
# convergence panel.
try:
    from spoke_wheel_reader import build_convergence_panel as _build_wheel_panel
    _WHEEL_READER = True
except ImportError:
    _WHEEL_READER = False
    print("[Europe BLUF] spoke_wheel_reader not available -- convergence panel disabled")


# ============================================================
# CONFIG
# ============================================================
UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL', '')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN', '')

# Source caches (written by respective trackers)
TRACKER_KEYS = {
    'russia':    'rhetoric:russia:latest',
    'greenland': 'rhetoric:greenland:latest',
    'ukraine':   'rhetoric:ukraine:latest',
    'belarus':   'rhetoric:belarus:latest',
    'hungary':   'rhetoric:hungary:latest',   # v1.0 May 17 2026 -- axis reversal tracker
    'turkey':    'rhetoric:turkey:latest',    # v1.0 Jun 11 2026 -- swing-state tracker (alignment divergence)
    'azerbaijan':'rhetoric:azerbaijan:latest', # v1.0 Jun 28 2026 -- four-wheel spoke tracker
    'cyprus':    'rhetoric:cyprus:latest',  # v1.0 Jun 28 2026 -- inverted single-hub spoke (pressured by Turkey)
    'greece':    'rhetoric:greece:latest',  # v1.0 Jun 28 2026 -- anchored frontline spoke (peer-rivalry w/ Turkey)
    'armenia':   'rhetoric:armenia:latest', # v1.0 Jul 12 2026 -- peace-implementation tracker (tenth rim spoke)
    'kazakhstan':'rhetoric:kazakhstan:latest', # v1.0 Jul 12 2026 -- multi-vector hedging-integrity tracker
    'poland':    'rhetoric:poland:latest',  # v1.0 Jul 12 2026 -- consensus-integrity tracker (inbound_target, NOT a drift spoke)
    'moldova':   'rhetoric:moldova:latest', # v3.7.0 Nov 2 2026 -- tracker has run for months; the BLUF never read it
    'uk':        'rhetoric:uk:latest',      # v3.8.1 Nov 4 2026 -- UK tracker (europe_rhetoric_engine)
    'romania':   'rhetoric:romania:latest', # Dec 23 2026 -- Russia-front tracker (europe_rhetoric_engine)
    'baltics':   'rhetoric:baltics:latest', # Dec 23 2026 -- Lithuania/Latvia/Estonia tracker (europe_rhetoric_engine)
    'bulgaria':  'rhetoric:bulgaria:latest', # Dec 23 2026 -- Russia-front tracker #3 (europe_rhetoric_engine)
    'finland':   'rhetoric:finland:latest',  # Dec 24 2026 -- Russia-front tracker #4 (europe_rhetoric_engine)
}

THEATRE_FLAGS = {
    'russia':    '\U0001f1f7\U0001f1fa',  # 🇷🇺
    'greenland': '\U0001f1ec\U0001f1f1',  # 🇬🇱
    'ukraine':   '\U0001f1fa\U0001f1e6',  # 🇺🇦
    'belarus':   '\U0001f1e7\U0001f1fe',  # 🇧🇾
    'hungary':   '\U0001f1ed\U0001f1fa',  # 🇭🇺
    'turkey':    '\U0001f1f9\U0001f1f7',  # 🇹🇷
    'azerbaijan':'\U0001f1e6\U0001f1ff',  # 🇦🇿
    'cyprus':    '\U0001f1e8\U0001f1fe',  # 🇨🇾
    'greece':    '\U0001f1ec\U0001f1f7',  # GR
    'armenia':   '\U0001f1e6\U0001f1f2',  # AM
    'kazakhstan':'\U0001f1f0\U0001f1ff',  # KZ
    'poland':    '\U0001f1f5\U0001f1f1',  # 🇵🇱
    'moldova':   '\U0001f1f2\U0001f1e9',  # MD
    'uk':        '\U0001f1ec\U0001f1e7',  # GB (v3.8.0 -- City pulse signals; rhetoric tracker to follow)
    'romania':   '\U0001f1f7\U0001f1f4',  # RO
    'baltics':   '\U0001f1f1\U0001f1f9\U0001f1f1\U0001f1fb\U0001f1ea\U0001f1ea',  # LT LV EE
    'bulgaria':  '\U0001f1e7\U0001f1ec',  # BG
    'finland':   '\U0001f1eb\U0001f1ee',  # FI
}

THEATRE_DISPLAY = {
    'russia':    'RUSSIA',
    'greenland': 'GREENLAND',
    'ukraine':   'UKRAINE',
    'belarus':   'BELARUS',
    'hungary':   'HUNGARY',
    'turkey':    'TURKEY',
    'azerbaijan':'AZERBAIJAN',
    'cyprus':    'CYPRUS',
    'greece':    'GREECE',
    'armenia':   'ARMENIA',
    'kazakhstan':'KAZAKHSTAN',
    'poland':    'POLAND',
    'moldova':   'MOLDOVA',
    'uk':        'UNITED KINGDOM',
    'romania':   'ROMANIA',
    'baltics':   'BALTIC STATES',
    'bulgaria':  'BULGARIA',
    'finland':   'FINLAND',
}

# Top-N signals emitted to GPI
TOP_SIGNALS_COUNT = 12      # v2.4.0 May 21 2026 — bumped from 5; supports per-theatre quota
MAX_PER_THEATRE   = 3       # v2.4.0 May 21 2026 — per-tracker quota during selection

# Synthesis cache
BLUF_CACHE_KEY    = 'rhetoric:europe:regional_bluf'
BLUF_CACHE_TTL    = 3 * 3600     # 3h (v3.7.0; was 14h -- no rebuild timer, so fixes and escalations waited up to 14h)
BLUF_LASTGOOD_TTL   = 7 * 24 * 3600   # 7d ceiling for held last-known-good tracker snapshots (C)
BLUF_INCOMPLETE_TTL = 30 * 60         # 30min cache when the picture is incomplete (A: don't freeze gaps)

def _lastgood_key(theatre):
    """Durable last-known-good snapshot key for a tracker (C)."""
    return 'rhetoric:' + str(theatre) + ':lastgood'


# ============================================================
# ESCALATION + INFLUENCE LABELS (canonical)
# ============================================================
# ── CANONICAL LADDER (Oct 3 2026) ────────────────────────────────────
# One vocabulary across all five regional BLUFs, the GPI and every page.
# Before this, L3 was "Direct Threat" here, "Confrontation" on Africa and
# the Asia/WHA pages, and "ELEVATED" on the GPI -- same scan, three words,
# depending which element you looked at.
#
# Every rung describes what the ACTOR is doing, except L0, which honestly
# describes what WE are doing: watching, with nothing above normal.
# "Baseline" would imply we assessed it as normal; "Monitoring" says the
# scan is running and found nothing -- which on a page that sits at L0 for
# months is the difference between reading dead and reading alive.
#
# This dict is CHIP language: it labels a pill sitting next to a legend.
# For PROSE use theatre_state.py, which is axis-aware -- a magnitude-9
# earthquake is a legitimate L5, and calling it "active conflict" is not
# imprecise, it is false.
#
# Mirrored in asifah-standard-shell.js (window.AsifahLadder), which the
# pages read. If you change a word here, change it there.
ESCALATION_LABELS = {
    0: 'Monitoring',
    1: 'Rhetoric',
    2: 'Warning',
    3: 'Confrontation',
    4: 'Coercion',
    5: 'Active Conflict',
}

ESCALATION_COLORS = {
    0: '#6b7280',
    1: '#3b82f6',
    2: '#f59e0b',
    3: '#f97316',
    4: '#ef4444',
    5: '#991b1b',   # Nov 6 2026: site ladder palette (crimson; L4/L5 no longer blur)
    6: '#3b0764',   # red-line breached
}

# ── PLAIN-LANGUAGE STATE VOCABULARY (Oct 3 2026) ─────────────────────
# ESCALATION_LABELS above is CHIP language -- it labels a pill next to a
# legend. It is wrong for PROSE, where "peak escalation L4" tells a reader
# who has never seen this platform precisely nothing.
#
# theatre_state.py carries the axis-aware vocabulary (a magnitude-9
# earthquake is a legitimate L5, and calling it "active war footing" is not
# imprecise, it is false). Rule: the state phrase LEADS, the level follows
# in parentheses. Fails soft -- missing module keeps the old shape rather
# than blanking the page.
try:
    from theatre_state import state_with_level as _ts_level, named_state as _ts_named
except ImportError:
    def _ts_level(level, category=None, pressure_type=None, upper=False):
        return 'L%s' % level
    def _ts_named(name, level, category=None, pressure_type=None):
        return '%s (L%s)' % (name, level)



INFLUENCE_LABELS = {
    0: 'Standby',
    1: 'Engaged',
    2: 'Active',
    3: 'Mediation Engaged',
    4: 'High-Stakes Mediation',
    5: 'Crisis Mediation',
}

INFLUENCE_COLORS = {
    0: '#6b7280',
    1: '#a78bfa',
    2: '#8b5cf6',
    3: '#7c3aed',
    4: '#6d28d9',
    5: '#5b21b6',
}


# ============================================================
# REDIS HELPERS
# ============================================================
def _redis_get(key):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        resp = requests.get(
            f'{UPSTASH_REDIS_URL}/get/{key}',
            headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
            timeout=5
        )
        result = resp.json().get('result')
        return json.loads(result) if result else None
    except Exception as e:
        print(f'[Europe BLUF] Redis GET error ({key}): {e}')
        return None


def _redis_set(key, value, ttl=BLUF_CACHE_TTL):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return False
    try:
        payload = json.dumps(value, default=str)
        params = {'EX': ttl} if ttl else {}
        resp = requests.post(
            f'{UPSTASH_REDIS_URL}/set/{key}',
            headers={
                'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}',
                'Content-Type': 'application/json'
            },
            data=payload,
            params=params,
            timeout=5
        )
        return resp.json().get('result') == 'OK'
    except Exception as e:
        print(f'[Europe BLUF] Redis SET error ({key}): {e}')
        return False


# ============================================================
# SAFE-ACCESS HELPERS
# ============================================================
def _safe_dict(val):
    return val if isinstance(val, dict) else {}

def _safe_list(val):
    return val if isinstance(val, list) else []

def _safe_int(val, default=0):
    try:
        return int(val) if val is not None else default
    except (ValueError, TypeError):
        return default

def _safe_str(val, default=''):
    return str(val) if val is not None else default


# ============================================================
# COMPATIBILITY SHIM -- v1.0
# ============================================================
def _extract_article_count(raw):
    """Article count across every field name in the wild.

    Trackers disagree: Russia/Greenland emit `article_count`, Armenia emits
    `total_articles` plus an `articles_by_source` breakdown, others use
    `articles_analyzed`. Reading only one name renders "-- articles" on the
    hub page for every tracker that chose differently -- which looked like a
    Redis failure and was really a vocabulary mismatch.
    """
    if not isinstance(raw, dict):
        return 0
    for field in ('article_count', 'total_articles', 'articles_analyzed',
                  'articles_count', 'total_signals'):
        v = raw.get(field)
        if isinstance(v, int) and v > 0:
            return v
    abs_ = raw.get('articles_by_source')
    if isinstance(abs_, dict):
        tot = sum(v for v in abs_.values() if isinstance(v, int))
        if tot:
            return tot
    arts = raw.get('articles')
    if isinstance(arts, list):
        return len(arts)
    return 0


# Structural fields that look like vectors but are not -- excluded from the
# derived vector map so they never render as pills.
_NON_VECTOR_KEYS = {
    'so_what', 'red_lines', 'green_lines', 'diplomatic_track', 'delta',
    'interpretation', 'articles_by_source', 'actor_summaries', 'rumint',
    'dyad_read', 'cross_theater_fingerprints', 'contradiction_flags',
    'corpus_health', 'compound_layers', 'compound_convergence', 'levels',
    'spoke_reads', 'wheel_convergence', 'patron_subtags', 'raw',
    # Dec 23 2026: added by the shared level_gate.py / cadence block to every
    # tracker -- they carry a 'level' but are not vectors.
    'level_gate', 'level_explainer', 'scan_cadence',
}


# Band / posture / state vocabulary -> 0-5 ladder. Harvested from the live
# Armenia, Kazakhstan and Poland interpreters (Jul 25 2026). Unknown strings
# resolve to 0 rather than guessing -- add them here when a tracker coins one.
_BAND_TO_LEVEL = {
    # baseline
    'quiet': 0, 'off': 0, 'none': 0, 'dormant': 0, 'baseline': 0, 'normal': 0,
    'low': 0, 'stable': 0, 'anchored_west': 0, 'cooperative_buffer': 0,
    'holding': 0, 'alignment': 0, 'unknown': 0, 'inactive': 0,
    # watch
    'watch': 1, 'rhetorical': 1, 'tilting': 1, 'drifting': 1,
    'drifting_west': 1, 'friction': 1, 'moscow_pull': 1, 'approaching': 1,
    # tension
    'contested': 2, 'simmering': 2, 'elevated': 2, 'warning': 2,
    'strained': 2, 'strained_buffer': 2, 'flipping_friction': 2,
    # confrontation
    'high': 3, 'active': 3, 'fracturing': 3, 'eroding': 3,
    # incident
    'acute': 4, 'severe': 4, 'critical': 4, 'breached': 4, 'rupture': 4,
    # active conflict
    'surge': 5, 'conflict': 5, 'war': 5,
}

# Fields that can carry a vector's level, in descending confidence order.
_LEVEL_FIELDS_INT  = ('level', 'rung', 'threat_level', 'escalation_level')
_LEVEL_FIELDS_BAND = ('band', 'threat_band', 'posture', 'state', 'relationship',
                      'class', 'tier')
_LEVEL_FIELDS_STAGE = ('stage', 'chain_stage')


def _level_from_vector_obj(v):
    """Read a vector object's level across every dialect in the platform.

    Nine different field names carry this value in the wild:

        level / rung          int, direct
        band / threat_band    'quiet' | 'simmering' | 'contested' | ...
        posture / state       same vocabulary
        stage / chain_stage   'S1', '2/3', 2
        active                bool -- clock/window vectors that are on or off

    Reading only `level` surfaced exactly ONE of Armenia's six vectors
    (turkey_normalization, the only one that happens to use that name) and
    none of Poland's. Returns None when the object carries no level at all,
    so non-vector dicts are skipped rather than defaulted to 0.
    """
    if not isinstance(v, dict):
        return None
    for f in _LEVEL_FIELDS_INT:
        x = v.get(f)
        if isinstance(x, bool):
            continue
        if isinstance(x, (int, float)):
            return max(0, min(5, int(x)))
    # No explicit int. Take the MAX across every remaining dialect rather than
    # first-match: Armenia's TRIPP corridor carries stage 'S1' AND
    # threat_band 'quiet', and first-match on threat_band would report L0 for a
    # corridor that has visibly entered stage 1. A regional rollup should not
    # under-read a vector that is saying something on any of its channels.
    candidates = []
    for f in _LEVEL_FIELDS_BAND:
        x = v.get(f)
        if isinstance(x, str) and x.strip():
            mapped = _BAND_TO_LEVEL.get(x.strip().lower())
            if mapped is not None:
                candidates.append(mapped)
    for f in _LEVEL_FIELDS_STAGE:
        x = v.get(f)
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            candidates.append(max(0, min(5, int(x))))
        elif isinstance(x, str):
            digits = ''.join(c for c in x if c.isdigit())
            if digits:
                candidates.append(max(0, min(5, int(digits[0]))))
    # Clock / window / convergence vectors are simply on or off.
    act = v.get('active')
    if isinstance(act, bool):
        candidates.append(2 if act else 0)
    return max(candidates) if candidates else None


# ══════════════════════════════════════════════════════════════════════
# STABILITY BANDS  (canonical reference -- NOT applied in this file)
# ══════════════════════════════════════════════════════════════════════
# THE TWO-AXIS RULE (Jul 25 2026):
#
#   STABILITY  -- hard data. Economic, governance, humanitarian. Lives on the
#                 stability pages. Answers "how close is this state to failing?"
#                 These bands describe THAT number.
#
#   PRESSURE   -- signal interpretation. Rhetoric tempo, spoke/wheel reads,
#                 hub penetration. Lives on the rhetoric trackers and in this
#                 BLUF. Answers "what is being applied here, by whom, and what
#                 does the pattern suggest?"
#
# They are ORTHOGONAL and must never be folded into one number. A country can be
# economically sound and politically simmering; it can look entirely stable
# while a hub quietly operates inside it. Collapsing pressure into a stability
# score would erase precisely the early-warning value the spoke-and-wheel was
# built for -- the whole point is to read what is under the surface BEFORE it
# shows up in the hard data.
#
# The divergence is itself a finding: STABLE + PENETRATED is a distinct and
# arguably more interesting read than UNSTABLE + QUIET.
#
# Kept here as the canonical definition for the stability pages to adopt. It is
# deliberately NOT applied to any score in this file.
#
#     0-20    stable
#    21-40    occasional upheaval
#    41-60    simmering
#    61-80    nodes of instability
#   81-100    very unstable -- the closer to 100, the higher the likelihood
#             of government collapse / state failure
#
# NOTE FOR THE CROSS-PLATFORM PASS: these bands describe STABILITY, while most
# existing trackers compute a RHETORIC-PRESSURE composite. The two axes are not
# the same -- Russia currently scores 100 on rhetoric pressure and is nowhere
# near state failure. Reconciling them is a deliberate future exercise; this
# constant encodes the target semantics so the work has something to converge on.
STABILITY_BANDS = [
    (0,  20,  'stable',               '#22c55e'),
    (21, 40,  'occasional upheaval',  '#84cc16'),
    (41, 60,  'simmering',            '#f59e0b'),
    (61, 80,  'nodes of instability', '#f97316'),
    (81, 100, 'very unstable',        '#dc2626'),
]

# Retained for the stability pages, which may want a level<->band correspondence
# once stability scoring is formalised. NOT used on the pressure axis.
LEVEL_TO_SCORE_FLOOR = {0: 0, 1: 21, 2: 41, 3: 61, 4: 81, 5: 81}


def stability_band(score):
    """(label, color) for a 0-100 composite. Never raises."""
    try:
        s = max(0, min(100, int(score or 0)))
    except Exception:
        s = 0
    for lo, hi, label, color in STABILITY_BANDS:
        if lo <= s <= hi:
            return label, color
    return 'stable', '#22c55e'


# Calendar / clock / window vectors are MULTIPLIERS, never standalone signals
# (Black Swan master plan, canonical). They may render as pills so the reader
# sees the timing context, but they must NOT lift a theatre's level on their
# own -- an active election clock is not an escalation, it is a coefficient.
_MULTIPLIER_SUFFIXES = ('_clock', '_calendar', '_window', '_season')
_MULTIPLIER_NAMES = {'election_clock', 'referendum_clock', 'winter_calendar',
                     'volhynia_window', 'ramadan_calendar', 'anniversary_window'}


def _is_multiplier_vector(name):
    n = str(name).lower()
    return n in _MULTIPLIER_NAMES or n.endswith(_MULTIPLIER_SUFFIXES)


def _peak_signal_level(vector_levels):
    """Highest level among SIGNAL vectors, excluding calendar multipliers."""
    sig = {k: v for k, v in (vector_levels or {}).items()
           if not _is_multiplier_vector(k)}
    return max(sig.values()) if sig else 0


def _extract_vector_levels(raw):
    """Vector levels, derived from payload SHAPE when no dict is provided.

    Some trackers emit a tidy `vector_levels` map. Most multi-vector spokes
    instead emit each vector as its own top-level object -- with NO shared
    field name for the level. See _level_from_vector_obj.

    Deriving from shape rather than a per-country field list keeps this from
    becoming the hardcoded-roster problem one layer down: a tracker that adds
    a seventh vector gets it surfaced with no edit here.
    """
    if not isinstance(raw, dict):
        return {}
    vl = raw.get('vector_levels')
    if isinstance(vl, dict) and vl:
        # v3.8.1: engine trackers (europe_rhetoric_engine, UK first) publish
        # level NAMES ('low'..'surge'). Coerce to ints so peak arithmetic works.
        _names = {'low': 0, 'normal': 1, 'elevated': 2, 'high': 3, 'surge': 4}
        out = {}
        for k, v in vl.items():
            if isinstance(v, str):
                out[k] = _names.get(v.lower(), _BAND_TO_LEVEL.get(v.lower(), 0) if isinstance(_BAND_TO_LEVEL.get(v.lower(), 0), int) else 0)
            else:
                out[k] = _safe_int(v)
        return out
    derived = {}
    for k, v in raw.items():
        if k in _NON_VECTOR_KEYS or not isinstance(v, dict):
            continue
        lvl = _level_from_vector_obj(v)
        if lvl is not None:
            derived[k] = lvl
    return derived


def _normalize_tracker_data(theatre, raw_data):
    """
    Convert raw Europe tracker cache into canonical shape.
    Dual-pattern aware:
      - ME-pattern (Russia, Greenland): result['interpretation'] wraps interpreter output.
      - Top-level pattern (Belarus, Ukraine v1.0+): so_what/red_lines/top_signals
        emitted directly at root of result dict.
    """
    if not raw_data:
        return None

    flag = THEATRE_FLAGS.get(theatre, '')
    # Try interpretation wrapper first; fall back to top-level keys
    interp = _safe_dict(raw_data.get('interpretation'))
    so_what    = _safe_dict(interp.get('so_what')          or raw_data.get('so_what'))
    red_lines  = _safe_dict(interp.get('red_lines')        or raw_data.get('red_lines'))
    green_lines = _safe_dict(interp.get('green_lines')     or raw_data.get('green_lines'))
    diplomatic = _safe_dict(interp.get('diplomatic_track') or raw_data.get('diplomatic_track'))

    # ---- THREAT LEVEL ----
    # Belarus/Ukraine emit alert_level (string: normal/elevated/high/critical).
    # Convert to integer level using canonical map.
    ALERT_TO_LEVEL = {'normal': 0, 'elevated': 1, 'high': 2, 'critical': 4}
    alert_level_str = (raw_data.get('alert_level') or '').lower()
    # ════════════════════════════════════════════════════
    # v3.5.3 (Oct 6 2026) -- PREFER A TRACKER'S PLATFORM TRANSLATION.
    #
    # This function reads an integer off a tracker payload and then labels it
    # from ESCALATION_LABELS, where 5 = "Active Conflict". That assumes every
    # tracker's integers are rungs on THIS ladder. They are not.
    #
    # rhetoric_tracker_greece runs its own six-rung ladder whose 5 is RUPTURE --
    # "detente collapse, ambassadorial recall". On 6 Oct 2026 that 5 arrived
    # here, got labelled from this table, and the BLUF published
    # "Greece -- active war footing (L5)". Greece was not at war.
    #
    # A tracker that publishes `theatre_level_platform` has done the translation
    # itself, at the only place that knows what its own rungs mean. Read that
    # when it is offered. Trackers that do not publish one are unchanged, so
    # this is additive and no other tracker is touched.
    # ════════════════════════════════════════════════════
    _plat = raw_data.get('theatre_level_platform')
    if _plat is not None:
        threat = _safe_int(_plat)
    else:
        threat = _safe_int(raw_data.get('theatre_level',
                           raw_data.get('overall_level',
                           raw_data.get('threat_level', 0))))
    if threat == 0 and alert_level_str in ALERT_TO_LEVEL:
        threat = ALERT_TO_LEVEL[alert_level_str]

    # Multi-vector spokes emit a weighted composite theatre_level that can dilute
    # genuine multi-front L1 activity down to L0 -- several vectors at L1 weight to
    # a composite below the L1 threshold. Surface the hottest single vector so the
    # regional rollup does not under-read breadth. Two field names exist:
    # peak_wheel_level (four-wheel tracker, Azerbaijan) and peak_vector_level
    # (dual-panel spokes, Greece). Read both; absent -> 0 -> no-op.
    # v3.5.3 -- same rule for the peak: a published platform translation wins
    # over the native rung. `peak_vector_level_platform` is what Greece now
    # emits; everything else falls through to the native fields unchanged.
    _peak_plat = raw_data.get('peak_vector_level_platform')
    if _peak_plat is not None:
        peak = max(_safe_int(raw_data.get('peak_wheel_level', 0)),
                   _safe_int(_peak_plat))
    else:
        peak = max(_safe_int(raw_data.get('peak_wheel_level', 0)),
                   _safe_int(raw_data.get('peak_vector_level', 0)))

    # Most spokes never emit either field -- Kazakhstan does not, and its
    # composite read L0 while its domestic tripwire chain sat at 2/3 SIMMERING
    # with a commodity convergence ACTIVE. A weighted composite that dilutes a
    # live tripwire to baseline is under-reading the theatre, so derive the
    # peak from the vector map when the tracker does not publish one.
    if peak == 0:
        _vl = _extract_vector_levels(raw_data)
        if _vl:
            # Calendar multipliers excluded -- an active election clock is a
            # coefficient on other pressure, not pressure itself.
            peak = _peak_signal_level(_vl)

    # Dec 23 2026 level rule: when the tracker's level went through the
    # shared level gate, the peak cannot lift the theatre above what the gate
    # allowed (a single hot vector is one thread, which tops out at L2).
    _lg = raw_data.get('level_gate')
    if isinstance(_lg, dict) and isinstance(_lg.get('level'), int):
        peak = min(peak, max(_lg['level'], threat))

    _lifted_by_peak = peak > threat
    if _lifted_by_peak:
        threat = peak

    # ---- SCORE ----
    # Belarus/Ukraine emit theatre_score AND pressure_score (same value).
    # Russia + Greenland emit theatre_score.
    # Fallback: level × 20 if none present.
    score = _safe_int(raw_data.get('theatre_score',
                      raw_data.get('pressure_score',
                      raw_data.get('rhetoric_score',
                      raw_data.get('overall_score', 0)))))
    if score == 0 and threat:
        score = int(threat) * 20

    # NOTE (Jul 25 2026): an earlier build lifted this score to a STABILITY band
    # floor whenever a peak vector lifted the level. That was a category error
    # and has been reverted.
    #
    # This score is PRESSURE, not stability. Kazakhstan reading 8 with a
    # domestic tripwire at 2/3 is not incoherent -- it is the platform working:
    # a stable state carrying real external pressure. Restating that pressure as
    # an instability number would have destroyed exactly the signal the
    # spoke-and-wheel exists to surface, because a country whose hard-data
    # stability is fine while a hub has its fingers in the pie is the MOST
    # interesting case, not a contradiction to smooth over.
    #
    # The LEVEL still lifts (see above) because level is a pressure reading and
    # stays on the pressure axis. The score stays as the tracker computed it.

    # ---- INFLUENCE LEVEL (forward-ready) ----
    influence = raw_data.get('influence_level')

    # ---- DOMINANT AXIS ----
    threat_int    = int(threat or 0)
    influence_int = int(influence or 0)
    dominant_level = max(threat_int, influence_int)
    dominant_axis  = 'influence' if influence_int > threat_int else 'threat'

    # ---- TOP SIGNALS (v2.0+ self-emitted if present; else synthesize) ----
    if 'top_signals' in raw_data and isinstance(raw_data['top_signals'], list):
        # v3.3 (Jun 2026): country-tag self-emitted signals. Trackers write
        # short_text for their OWN page ("Diplomatic Track: ..."), but at the
        # regional altitude an untagged signal is ambiguous. Prefix
        # "{flag} {DISPLAY}: " unless the country name is already present
        # (copies, not mutation -- raw_data is re-embedded under 'raw').
        _disp = THEATRE_DISPLAY.get(theatre, theatre.upper())
        top_signals = []
        for _s in raw_data['top_signals']:
            if not isinstance(_s, dict):
                continue
            _c = dict(_s)
            _st = _c.get('short_text') or ''
            if _st and _disp not in _st.upper():
                _c['short_text'] = f"{flag} {_disp}: {_st}"
            top_signals.append(_c)
    else:
        top_signals = _synthesize_top_signals_legacy(
            theatre, raw_data, threat_int, score, so_what, red_lines, green_lines
        )

    # ALWAYS augment with BLUF-level diplomatic signals (v3.2.0 — mirrors ME pattern).
    # Diplomatic propagation is a BLUF-level concern, not per-tracker. v2.0 trackers
    # don't typically self-emit diplomatic signals (they emit kinetic/threat/anomaly),
    # so without this we'd lose them. Dedupe by category to avoid double-add for the
    # legacy path (where _synthesize_top_signals_legacy may also touch green_lines).
    diplomatic_sigs = _extract_diplomatic_signals(theatre, raw_data, threat_int)
    existing_categories = {s.get('category') for s in top_signals}
    for ds in diplomatic_sigs:
        if ds.get('category') not in existing_categories:
            top_signals.append(ds)

    return {
        'theatre':      theatre,
        'flag':         flag,
        'levels': {
            'threat':         threat_int,
            'influence':      influence_int if influence is not None else None,
            'green':          None,
            'dominant_axis':  dominant_axis,
            'dominant_level': dominant_level,
        },
        'score':        score,
        'so_what':      so_what,
        'red_lines':    red_lines,
        'green_lines':  green_lines,
        'diplomatic_track': diplomatic,
        'top_signals':  top_signals,
        'scanned_at':   _safe_str(raw_data.get('scanned_at') or raw_data.get('cached_at') or raw_data.get('timestamp', '')),
        'raw':          raw_data,
    }


# ============================================================
# PUBLIC: ONE TRANSLATED LEVEL PER THEATRE (v3.7.0, for app.py)
# ============================================================
THEATRE_LEVEL_STALE_HOURS = 48


def get_theatre_level(theatre):
    """(level, state) for one Europe theatre, read from its tracker cache and
    translated exactly as the BLUF translates it.

    state: 'read' | 'stale' (older than 48h -> level 0, not trusted) |
           'unread' (no cache / not a Europe tracker). Never raises.
    A stale or unread tracker returns 0 so it cannot boost a card -- and the
    caller gets the state so the card can say "unread", not "quiet".
    """
    key = TRACKER_KEYS.get(theatre)
    if not key:
        return 0, 'unread'
    try:
        raw = _redis_get(key)
        if not raw:
            return 0, 'unread'
        norm = _normalize_tracker_data(theatre, raw) or {}
        lvl = _safe_int(_safe_dict(norm.get('levels')).get('threat'))
        ts = norm.get('scanned_at') or ''
        if ts:
            try:
                _dt = datetime.fromisoformat(str(ts).replace('Z', '+00:00'))
                if _dt.tzinfo is None:
                    _dt = _dt.replace(tzinfo=timezone.utc)
                age = (datetime.now(timezone.utc) - _dt).total_seconds() / 3600
                if age > THEATRE_LEVEL_STALE_HOURS:
                    return 0, 'stale'
            except Exception:
                pass
        return max(0, min(5, lvl)), 'read'
    except Exception as e:
        print(f'[Europe BLUF] get_theatre_level({theatre}) error: {str(e)[:100]}')
        return 0, 'unread'


def page_level(theatre, raw):
    """The level this page and the GPI use, for one tracker answer. None when unknown.

    Dec 26 2026: six country pages worked out a level of their own from the alert word,
    so Poland's page read L0 while this page read L3. The country page now reads this."""
    if theatre not in TRACKER_KEYS or not isinstance(raw, dict) or raw.get('success') is False or raw.get('awaiting_scan'):
        return None
    try:
        norm = _normalize_tracker_data(theatre, dict(raw)) or {}
        return max(0, min(6, _safe_int(_safe_dict(norm.get('levels')).get('threat'))))
    except Exception as e:
        print(f'[Europe BLUF] page_level({theatre}) error: {str(e)[:100]}')
        return None


def _add_page_level(response, path):
    """Put page_level on the answer of /api/rhetoric/<tracker>. Every other answer passes unchanged."""
    slug = path[len('/api/rhetoric/'):] if path.startswith('/api/rhetoric/') else ''
    if slug not in TRACKER_KEYS or response.status_code != 200 or not response.is_json:
        return response
    try:
        body = response.get_json(silent=True)
        level = page_level(slug, body)
        if level is not None:
            body['page_level'] = level
            response.set_data(json.dumps(body))
    except Exception as e:
        print(f'[Europe BLUF] page_level on {slug} skipped: {str(e)[:100]}')
    return response


def _extract_diplomatic_signals(theatre, raw_data, threat_int):
    """
    BLUF-level diplomatic signal extractor (v3.2.0 — mirrors ME pattern).

    Reads diplomatic_track + green_lines from a tracker's interpretation block and
    emits diplomatic-axis signals. Runs for EVERY tracker regardless of whether the
    tracker is v2.0-self-emit or legacy-synthesized — diplomatic propagation is a
    BLUF-level architectural responsibility, not a per-tracker concern.

    Forward-compatible: when trackers don't emit diplomatic data, this function is
    a no-op. So adding it now means new trackers (Russia talks, Belarus mediation,
    Ukraine peace overtures) automatically surface to GPI's diplomatic axis with
    zero additional code.

    Returns list of signal dicts (possibly empty).
    """
    flag    = THEATRE_FLAGS.get(theatre, '')
    display = THEATRE_DISPLAY.get(theatre, theatre.upper())
    interp  = (raw_data.get('interpretation') or {}) if isinstance(raw_data.get('interpretation'), dict) else {}
    signals = []

    # Green lines / diplomatic de-escalation (UNGATED + dual-schema).
    # Dual-schema: handles both legacy {'count': N} (Russia, etc.) AND newer
    # {'active_count': N, 'signaled_count': M, 'triggered': [...]} (Lebanon Apr 2026+).
    green_lines = interp.get('green_lines') if interp else None
    if green_lines and isinstance(green_lines, dict):
        if 'count' in green_lines:
            gl_count = green_lines.get('count', 0)
        else:
            gl_count = green_lines.get('active_count', 0) + green_lines.get('signaled_count', 0)
        if gl_count >= 1:
            gl_priority = 6 + min(threat_int, 4)   # 6→10 sliding scale
            signals.append({
                'priority':       gl_priority,
                'category':       'green_line_active',
                'theatre':        theatre,
                'level':          min(threat_int, 4),
                'icon':           '✅',
                'color':          '#10b981',
                'pressure_type':  'diplomatic',
                'short_text':     f'{flag} {display}: De-escalation signals ({gl_count})',
                'long_text':      f'{flag} {display}: {gl_count} green-line de-escalation '
                                  f'trigger{"s" if gl_count != 1 else ""} active.',
            })

    # Diplomatic track — Witkoff mediation, Salalah talks, peace overtures, etc.
    diplomatic_track = interp.get('diplomatic_track') if interp else None
    if diplomatic_track and isinstance(diplomatic_track, dict):
        active_count   = diplomatic_track.get('active_count', 0)
        signaled_count = diplomatic_track.get('signaled_count', 0)
        scenario       = diplomatic_track.get('scenario', '')
        score          = diplomatic_track.get('score', 0)
        if active_count + signaled_count > 0:
            dt_priority = 7 + min(threat_int, 4)   # 7→11 sliding scale
            short_status = 'ACTIVE' if active_count > 0 else 'SIGNALED'
            signals.append({
                'priority':       dt_priority,
                'category':       'diplomatic_track_active',
                'theatre':        theatre,
                'level':          min(threat_int, 4),
                'icon':           '🕊️',
                'color':          '#0ea5e9',
                'pressure_type':  'diplomatic',
                'short_text':     f'{flag} {display}: Diplomatic track {short_status} ({scenario[:40]})',
                'long_text':      f'{flag} {display} diplomatic track: {active_count} active + '
                                  f'{signaled_count} signaled off-ramp triggers. '
                                  f'Scenario: {scenario}.',
                'diplomatic_active_count':   active_count,
                'diplomatic_signaled_count': signaled_count,
                'diplomatic_score':          score,
                'diplomatic_scenario':       scenario,
            })

    return signals


def _synthesize_top_signals_legacy(theatre, raw_data, threat_int, score, so_what, red_lines, green_lines):
    """
    Synthesize top_signals[] for trackers not yet upgraded to v2.0+ self-emit.
    """
    flag    = THEATRE_FLAGS.get(theatre, '')
    display = THEATRE_DISPLAY.get(theatre, theatre.upper())
    signals = []

    # Red lines breached (ME pattern: red_lines is a dict with 'triggered' key)
    rl_triggered = _safe_list(red_lines.get('triggered'))
    breached = [r for r in rl_triggered if isinstance(r, dict) and r.get('status') == 'BREACHED']

    for rl in breached[:2]:
        label = _safe_str(rl.get('label', 'Red line'))
        signals.append({
            'priority':   12,
            'category':   'red_line_breached',
            'theatre':    theatre,
            'level':      max(threat_int, 4),
            'icon':       rl.get('icon', '🚨'),
            'color':      '#dc2626',
            'short_text': f'{flag} {display}: BREACH — {label[:55]}',
            'long_text':  f'{flag} {display} red line breached at L{threat_int}: {label}',
        })

    # Theatre-high (L4+ — incident/active conflict tier)
    # L5 GATE (v1.1.0 — May 21 2026): Per platform L5 Reservation Contract,
    # L5 "Active Conflict" requires an explicit kinetic/humanitarian/economic/
    # diplomatic trigger. If tracker emits l5_gate dict, we honor its decision.
    # If tracker doesn't emit l5_gate (legacy trackers), we trust their level
    # as-is until they're upgraded per the weekend audit.
    # LABEL PRESERVATION: prefer tracker's own theatre_label + signal_text_short
    # if emitted. Falls back to ESCALATION_LABELS dict for legacy trackers.
    effective_level = threat_int
    l5_gate = raw_data.get('l5_gate')
    if threat_int >= 5 and isinstance(l5_gate, dict):
        # If tracker emits l5_gate, cap at L4 unless at least one axis gate is True
        if not any(l5_gate.get(axis) for axis in ('kinetic', 'humanitarian', 'economic', 'diplomatic')):
            effective_level = 4
            print(f"[Europe BLUF] L5 gate enforced: {theatre} capped at L4 "
                  f"(no l5_gate axes fired; tracker score {score})")

    if effective_level >= 4:
        # Prefer tracker's own label; fall back to canonical dict
        tracker_label = raw_data.get('theatre_label') or raw_data.get('theatre_escalation_label') or ESCALATION_LABELS.get(effective_level, '')
        signals.append({
            'priority':   9 + effective_level,
            'category':   'theatre_high',
            'theatre':    theatre,
            'level':      effective_level,
            'icon':       '🔴',
            'color':      ESCALATION_COLORS.get(effective_level, '#6b7280'),
            'short_text': raw_data.get('signal_text_short') or
                          f'{flag} {display} L{effective_level} — {tracker_label}',
            'long_text':  raw_data.get('signal_text_long') or
                          f'{flag} {display} at {_ts_level(effective_level)} -- {tracker_label}',
        })

    # Theatre-active (L1-L3 — rhetoric/warning/direct-threat tier) — v2.3.0 NEW
    # Previously L1-L3 trackers emitted no signals from legacy synth, leaving
    # them invisible to GPI's kinetic axis aggregation. Now they surface as
    # lower-priority signals that don't compete with L4+ for top slots but
    # still propagate to axis cards. Russia at L1 (Rhetoric, score 44) is an
    # analyst-relevant signal and should be visible.
    # LABEL PRESERVATION (v1.1.0 May 21 2026): prefer tracker's own theatre_label
    # and signal_text_short/long if emitted. Backward-compat fallback unchanged.
    elif threat_int >= 1:
        # Sliding priority: L1=5, L2=6, L3=7 — well below theatre_high range (13-14)
        tracker_label = raw_data.get('theatre_label') or raw_data.get('theatre_escalation_label') or ESCALATION_LABELS.get(threat_int, '')
        signals.append({
            'priority':   4 + threat_int,
            'category':   'theatre_active',
            'theatre':    theatre,
            'level':      threat_int,
            'icon':       '🟡' if threat_int <= 1 else ('🟠' if threat_int == 2 else '🔶'),
            'color':      ESCALATION_COLORS.get(threat_int, '#6b7280'),
            'short_text': raw_data.get('signal_text_short') or
                          f'{flag} {display} L{threat_int} — {tracker_label}',
            'long_text':  raw_data.get('signal_text_long') or
                          f'{flag} {display} at {_ts_level(threat_int)} -- {tracker_label}',
        })

    # Russia-specific legacy fallbacks
    if theatre == 'russia':
        nuclear = _safe_int(raw_data.get('nuclear_level'))
        if nuclear >= 3:
            signals.append({
                'priority':   10 + (nuclear - 3),
                'category':   'nuclear_signaling',
                'theatre':    'russia',
                'level':      nuclear,
                'icon':       '☢️',
                'color':      '#dc2626' if nuclear >= 4 else '#ef4444',
                'short_text': f'{flag} RUSSIA: Nuclear signaling L{nuclear}',
                'long_text':  f'RUSSIA nuclear signaling L{nuclear} — coercion threshold elevated.',
            })

    # Greenland-specific legacy fallbacks
    if theatre == 'greenland':
        us_level = _safe_int(raw_data.get('us_pressure_level'))
        if us_level >= 3:
            signals.append({
                'priority':   8,
                'category':   'us_pressure_high',
                'theatre':    'greenland',
                'level':      us_level,
                'icon':       '🦅',
                'color':      '#f97316' if us_level < 4 else '#dc2626',
                'short_text': f'{flag} GREENLAND: US pressure L{us_level}',
                'long_text':  f'GREENLAND inbound US sovereignty pressure L{us_level}.',
            })

    signals.sort(key=lambda s: s['priority'], reverse=True)
    return signals


# ============================================================
# TRACKER READERS
# ============================================================
def _no_reading(raw):
    """True when a country has had no healthy scan for 48 hours (scan_health.py,
    Dec 24 2026). It has no reading then. It is not calm, and it is not L0."""
    try:
        import scan_health
        return scan_health.no_reading(raw)
    except Exception:
        return False


def _read_all_trackers():
    """Read all Europe tracker caches and normalize via shim.

    Cold-start resilience (Jun 13 2026 -- A/B/C):
      C: when a tracker's live cache is missing, fall back to a durable
         last-known-good snapshot (rhetoric:<x>:lastgood, 7d ceiling) so the
         country is HELD in the rollup rather than silently dropped.
      B: report which trackers are live / stale-fallback / fully absent.
    Returns (trackers, missing, stale).
    """
    trackers = {}
    missing  = []   # no live AND no last-known-good -> truly absent (honest)
    stale    = []   # served from last-known-good fallback
    for theatre, redis_key in TRACKER_KEYS.items():
        raw = _redis_get(redis_key)
        if _no_reading(raw):
            missing.append(theatre)
            print('[Europe BLUF] %s: no healthy scan for 48 hours, so no reading' % theatre)
            continue
        # DIAGNOSTIC: dump what BLUF actually reads for Belarus + Ukraine + Turkey
        # Widened Jul 25 2026 to cover the trackers that read as blank on the hub
        # page. Set BLUF_DIAG_THEATRES to override (comma-separated).
        _diag = [t.strip() for t in os.environ.get(
            'BLUF_DIAG_THEATRES',
            'belarus,ukraine,turkey,armenia,kazakhstan,poland').split(',') if t.strip()]
        if theatre in _diag:
            if raw:
                top_keys = list(raw.keys())[:15] if isinstance(raw, dict) else 'NOT A DICT'
                print(f'[Europe BLUF DIAG] {theatre} raw type={type(raw).__name__} top_keys={top_keys}')
                if isinstance(raw, dict):
                    print(f'[Europe BLUF DIAG] {theatre} theatre_score={raw.get("theatre_score")!r} '
                          f'alert_level={raw.get("alert_level")!r} '
                          f'articles={_extract_article_count(raw)} '
                          f'vectors={list(_extract_vector_levels(raw).items())[:6]}')
            else:
                print(f'[Europe BLUF DIAG] {theatre} raw is None/empty')
        if raw:
            normalized = _normalize_tracker_data(theatre, raw)
            if normalized:
                normalized['freshness'] = 'live'
                trackers[theatre] = normalized
                # C: refresh durable last-known-good snapshot
                _redis_set(_lastgood_key(theatre), raw, ttl=BLUF_LASTGOOD_TTL)
                lvls = normalized['levels']
                axis_str = (f"T{lvls['threat']}" +
                            (f"/I{lvls['influence']}" if lvls['influence'] is not None else ''))
                print(f'[Europe BLUF] {theatre}: loaded ({axis_str}, score={normalized["score"]})')
                continue
        # Live cache missing/unparseable -> last-known-good fallback (C)
        lg = _redis_get(_lastgood_key(theatre))
        if lg:
            normalized = _normalize_tracker_data(theatre, lg)
            if normalized:
                normalized['freshness'] = 'stale'
                trackers[theatre] = normalized
                stale.append(theatre)
                print(f'[Europe BLUF] {theatre}: STALE fallback (last-known-good held)')
                continue
        # Truly absent: no live, no last-known-good
        missing.append(theatre)
        print(f'[Europe BLUF] {theatre}: no cache available (absent from rollup)')
    return trackers, missing, stale


# ============================================================
# REGIONAL POSTURE
# ============================================================
def _determine_regional_posture(trackers):
    """Roll up posture across all Europe trackers."""
    if not trackers:
        return {
            'label':              'BASELINE',
            'color':              '#6b7280',
            'peak_level':         0,
            'breached_count':     0,
            'theatres_at_l3plus': 0,
            'nuclear_elevated':   False,
            'arctic_elevated':    False,
        }

    levels = [t['levels']['threat'] for t in trackers.values()]
    max_level = max(levels) if levels else 0

    # Count breached red lines (ME pattern: red_lines is dict with triggered list)
    total_breached = 0
    for data in trackers.values():
        rl = data.get('red_lines', {}) or {}
        for r in rl.get('triggered', []) or []:
            if isinstance(r, dict) and r.get('status') == 'BREACHED':
                total_breached += 1

    theatres_at_l3plus = sum(1 for l in levels if l >= 3)

    # Russia-specific elevated flags
    russia_data = trackers.get('russia', {})
    russia_so_what = russia_data.get('so_what', {}) or {}
    nuclear_elevated = bool(russia_so_what.get('nuclear_elevated', False))
    arctic_elevated  = bool(russia_so_what.get('arctic_elevated', False))

    # Posture ladder
    #
    # LABEL NAMES THE CONDITION THAT ACTUALLY FIRED (Sep 2026). This rung was a
    # fixed string listing THREE possible causes -- "MULTI-BREACH OR NUCLEAR
    # SIGNALING" -- with no indication which one applied. On 5 Sep it read
    # NUCLEAR SIGNALING while nuclear_elevated was False: the trigger was
    # Greece at L5. A reader saw a nuclear warning on a cycle with no nuclear
    # signal anywhere in Europe.
    #
    # Naming the live cause costs nothing and is the difference between a
    # posture label and a menu of things that might be true.
    if total_breached >= 2 or max_level >= 5 or nuclear_elevated:
        _causes = []
        if nuclear_elevated:
            _causes.append('NUCLEAR SIGNALING')
        if total_breached >= 2:
            _causes.append('MULTI-BREACH (%d)' % total_breached)
        if max_level >= 5:
            _causes.append('L5 THEATRE')
        label = 'CRITICAL -- ' + ' + '.join(_causes) if _causes else 'CRITICAL'
        color = '#dc2626'
    elif total_breached >= 1 or max_level >= 4:
        label, color = 'ELEVATED -- INCIDENT OR RED LINE', '#ef4444'
    elif theatres_at_l3plus >= 2:
        label, color = 'ELEVATED -- MULTI-COUNTRY WARNING', '#f97316'
    elif max_level >= 3:
        label, color = 'WARNING -- DIRECT THREAT', '#f59e0b'
    elif max_level >= 2:
        label, color = 'MONITORING -- WARNING', '#fbbf24'
    elif max_level >= 1:
        label, color = 'MONITORING -- RHETORIC', '#3b82f6'
    else:
        label, color = 'BASELINE', '#6b7280'

    return {
        'label':              label,
        'color':              color,
        'peak_level':         max_level,
        'breached_count':     total_breached,
        'theatres_at_l3plus': theatres_at_l3plus,
        'nuclear_elevated':   nuclear_elevated,
        'arctic_elevated':    arctic_elevated,
    }


# ============================================================
# BLUF PROSE
# ============================================================
def _build_bluf_prose(posture, trackers, reasons=None):
    """
    Generate the regional prose paragraph -- country-named, estimative voice.

    Dec 24 2026: `reasons` ({theatre: level_reasons.build(...)}) says why each
    country is at its level in plain words. Where a country has one, it takes
    the place of the lead signal, the vector list and the estimative tail.

    v3.4.0 prose rewrite (Jun 2026):
      - Every live tracker is NAMED, highest pressure first. Countries at
        true baseline roll into one closing sentence to keep it readable.
      - Each country sentence pairs the dial reading (level + score) with
        the driver (that country's lead signal, in plain language) so the
        reader knows WHY the dial reads what it reads.
      - Estimative voice per platform analytical doctrine: 'consistent
        with', 'historically precedes', 'likely indicates'. Never
        probabilities, never dates, never 'will'.
      - Turkey is swing-state framed: its indicator is alignment
        divergence, not the threat ladder, so it is always named even
        at L0.
    """
    date_str = datetime.now(timezone.utc).strftime('%b %d, %Y')
    parts = [f"Europe Rhetoric Monitor ({date_str}):"]

    n_live = len(trackers)
    parts.append(
        f"Regional posture {posture['label']} -- peak theatre at "
        f"{_ts_level(posture['peak_level'])} "
        f"across {n_live} live tracker{'s' if n_live != 1 else ''}."
    )

    def _display_name(theatre):
        return THEATRE_DISPLAY.get(theatre, theatre.upper()).title()

    def _lead_signal_plain(theatre, data):
        """First top signal, stripped of its own country prefix."""
        sigs = data.get('top_signals') or []
        if not sigs or not isinstance(sigs[0], dict):
            return ''
        text = (sigs[0].get('short_text') or '').strip()
        if not text:
            return ''
        disp = THEATRE_DISPLAY.get(theatre, theatre.upper())
        # The shim prefixes signals with '{flag} {DISPLAY}: ' at this
        # altitude -- redundant inside a sentence that already names the
        # country, so strip it back out for prose use.
        if ':' in text:
            head, tail = text.split(':', 1)
            if disp in head.upper():
                text = tail.strip()
        return text

    # Estimative tail by level: what this band has meant historically.
    # Plain language -- says what the reading is consistent with, never
    # what 'will' happen. The reader completes the inference.
    estimative_tails = {
        5: 'a reading consistent with active-conflict dynamics',
        4: 'a reading consistent with incident-driven escalation',
        3: 'language of a kind that has historically preceded escalatory cycles',
        2: 'sustained friction language -- elevated, not yet escalatory',
    }

    # Order countries highest dominant level first; collect true-baseline
    # countries for a single closing roll-up sentence.
    ordered = sorted(
        trackers.items(),
        key=lambda kv: kv[1]['levels'].get('dominant_level', 0),
        reverse=True,
    )
    baseline_names = []

    reasons = reasons or {}
    for theatre, data in ordered:
        threat = data['levels'].get('threat', 0)
        score  = data.get('score', 0)
        label  = ESCALATION_LABELS.get(threat, 'Monitoring')
        name   = _display_name(theatre)
        lead   = _lead_signal_plain(theatre, data)
        raw    = data.get('raw', {}) or {}
        why    = ((reasons.get(theatre) or {}).get('reason') or '').strip().rstrip('.')
        if why and threat >= 1 and theatre != 'turkey':
            parts.append(f"{name} -- {_ts_level(threat)} -- {why}.")
            continue

        # ---- Turkey: swing-state framing, always named ----
        if theatre == 'turkey':
            sentence = (
                f"Turkey (swing-state watch) at {_ts_level(threat)}"
            )
            if why:
                sentence += f" -- {why}"
            elif lead:
                sentence += f" -- lead signal: {lead}"
            sentence += (
                ". The indicator that matters here is alignment divergence -- "
                "the spread between NATO-anchor and strategic-autonomy "
                "signaling -- rather than the threat ladder; a widening "
                "spread has historically preceded hedging behavior, not "
                "necessarily confrontation."
            )
            parts.append(sentence)
            continue

        # ---- Russia: vector-enriched callout (preserved from v1.0) ----
        if theatre == 'russia':
            nuclear = _safe_int(raw.get('nuclear_level'))
            ground  = _safe_int(raw.get('ground_ops_level'))
            nato    = _safe_int(raw.get('nato_flank_level'))
            arctic  = _safe_int(raw.get('arctic_level'))
            if threat >= 1 or nuclear >= 3 or nato >= 3:
                sentence = f"Russia composite {_ts_level(threat)}"
                vector_phrases = []
                if nuclear >= 3:
                    vector_phrases.append(f"nuclear signaling at {_ts_level(nuclear)}")
                if ground >= 3:
                    vector_phrases.append(f"ground operations at {_ts_level(ground)}")
                if nato >= 3:
                    vector_phrases.append(f"NATO-flank pressure at {_ts_level(nato)}")
                if arctic >= 3:
                    vector_phrases.append(f"Arctic posture at {_ts_level(arctic)}")
                if vector_phrases:
                    sentence += " -- driven by " + ", ".join(vector_phrases)
                elif lead:
                    sentence += f" -- lead signal: {lead}"
                tail = estimative_tails.get(threat)
                if tail:
                    sentence += f"; {tail}"
                parts.append(sentence + ".")
            else:
                baseline_names.append(name)
            continue

        # ---- Greenland: inbound-pressure framing (preserved) ----
        if theatre == 'greenland':
            us_lvl = _safe_int(raw.get('us_pressure_level'))
            if threat >= 1 or us_lvl >= 3:
                sentence = f"Greenland sovereignty {_ts_level(threat)}"
                if us_lvl >= 3:
                    sentence += (
                        f" -- inbound US pressure L{us_lvl}, a pattern "
                        f"consistent with alliance-cohesion stress on the "
                        f"Denmark track"
                    )
                elif lead:
                    sentence += f" -- lead signal: {lead}"
                parts.append(sentence + ".")
            else:
                baseline_names.append(name)
            continue

        # ---- Generic named sentence (Ukraine, Belarus, Hungary, future) ----
        if threat >= 1:
            sentence = f"{name} -- {_ts_level(threat)}"
            if lead:
                sentence += f" -- lead signal: {lead}"
            # If the LEAD signal is diplomatic, the escalation tail would
            # read as calling peace talks a war indicator. Swap in a
            # diplomatic-appropriate estimative read instead.
            sigs = data.get('top_signals') or []
            lead_is_diplomatic = bool(
                sigs and isinstance(sigs[0], dict) and (
                    sigs[0].get('pressure_type') == 'diplomatic'
                    or 'diplomatic' in (sigs[0].get('category') or '')
                )
            )
            if lead_is_diplomatic:
                sentence += (
                    "; an active off-ramp track that tempers the "
                    "escalation read at this level"
                )
            else:
                tail = estimative_tails.get(threat)
                if tail:
                    sentence += f"; {tail}"
            parts.append(sentence + ".")
        else:
            baseline_names.append(name)

    if baseline_names:
        if len(baseline_names) == 1:
            parts.append(f"{baseline_names[0]} reads baseline this cycle.")
        else:
            parts.append("At baseline this cycle: " + ", ".join(baseline_names) + ".")

    # Cross-theater convergence (Russia arctic + Greenland sovereignty)
    russia_data    = trackers.get('russia')
    greenland_data = trackers.get('greenland')
    if russia_data and greenland_data:
        russia_arctic    = _safe_int(russia_data.get('raw', {}).get('arctic_level'))
        greenland_threat = greenland_data['levels']['threat']
        if russia_arctic >= 3 and greenland_threat >= 3:
            parts.append(
                f"Arctic convergence: Russia Arctic posture at {_ts_level(russia_arctic)} "
                f"simultaneous with Greenland sovereignty at {_ts_level(greenland_threat)} -- "
                f"a pairing consistent with Russia exploiting US-Denmark "
                f"friction in the GIUK approaches."
            )

    if posture['nuclear_elevated']:
        parts.append(
            "Russian nuclear signaling is at the coercion threshold -- the "
            "highest-stakes signal in theater; doctrinal language shifts are "
            "the lead indicator to watch."
        )

    return ' '.join(parts)


# ============================================================
# TOP SIGNALS COLLECTOR
# ============================================================
def _fetch_commodity_pressure_via_proxy(commodity_id):
    """
    Look up a commodity's GLOBAL pressure state via the Europe backend's
    commodity_proxy_europe module. The proxy fetches from ME backend
    (where commodity_tracker actually lives) and caches in Europe Redis.

    Strategy: pull any country exposure (using ukraine as canonical anchor —
    it's a major wheat producer so always present in commodity_summaries),
    then read the GLOBAL alert state from that country's commodity entry.
    The global_alert_level / global_signal_count / global_total_score fields
    were added yesterday specifically so country pages can know global state
    without a second API call. We piggyback on that here.

    Returns dict with alert_level, signal_count, pressure_score — or None on failure.
    """
    try:
        from commodity_proxy_europe import get_commodity_data
        # Ukraine always has wheat exposure mapped — using it as the anchor target
        # to pull global wheat state. For other commodities (oil, gas) other anchors
        # may need to be selected, but each commodity has an obvious source country
        # we can use as anchor.
        ANCHOR_TARGETS = {
            'wheat':  'ukraine',
            'oil':    'russia',
            'gas':    'russia',
            'nickel': 'russia',
            # v3.5.2 (Oct 6 2026) -- two anchors that were missing, each of
            # which made a live registry entry report commodity_unreadable
            # every cycle rather than firing.
            #
            # uranium -> kazakhstan. Kazakhstan is the #1 global producer
            # (~40% of supply) and commodity_tracker lists it first in
            # uranium's top_producers, so the anchor resolves to a country
            # whose summaries genuinely carry uranium.
            #
            # diamonds -> russia. Alrosa. Without this,
            # diamonds_sanctions_regime has been reporting
            # commodity_unreadable on this backend since the registry landed.
            'uranium':  'kazakhstan',
            'diamonds': 'russia',
            # Add more anchors as new convergences land. An anchor MUST be a
            # country whose commodity_summaries actually contain the
            # commodity -- a wrong anchor reads as unreadable, not as quiet,
            # but it still never fires.
        }
        anchor = ANCHOR_TARGETS.get(commodity_id)
        if not anchor:
            return None

        country_data = get_commodity_data(anchor)
        if not country_data or not country_data.get('success', True):
            return None

        commodity_summaries = country_data.get('commodity_summaries', []) or []
        # Look for the requested commodity in this country's summaries
        for cs in commodity_summaries:
            if cs.get('commodity') == commodity_id:
                return {
                    'alert_level':     cs.get('global_alert_level', 'normal'),
                    'pressure_score':  cs.get('global_total_score', 0),
                    'signal_count':    cs.get('global_signal_count', 0),
                }
        return None
    except ImportError:
        # commodity_proxy_europe not deployed — silent no-op
        return None
    except Exception as e:
        print(f'[Europe BLUF] Commodity pressure proxy fetch failed for {commodity_id}: {e}')
        return None


# ══════════════════════════════════════════════════════════════════════
# v3.5.1 (Oct 6 2026) -- CROSS-REGIONAL FALLBACK: HOW FRESH IS A BACKUP READ?
#
# Freshness decides GPI tier: fresh -> topline, stale -> watch. The Europe
# stamp is a BACKUP read of a convergence whose primary sensor is ME's. The
# old code stamped no is_fresh at all, so the GPI's
# `state.get('is_fresh', True)` promoted every side-door detection straight to
# topline on a rise nobody measured.
#
# False is the conservative, honest default: when Europe is the one carrying
# the flag, ME is dark, and "we are reading this through the side door" is
# watch-tier news, not a topline claim. The card still renders, still says
# detected_via=europe, and nothing is hidden.
#
# Flip this to True ONLY after deciding that a fallback detection deserves the
# same altitude as a primary one. It is one line, deliberately.
# ══════════════════════════════════════════════════════════════════════
CROSS_REGIONAL_FALLBACK_FRESH = False


def _apply_convergence_enrichments_europe(signals):
    """
    Layer 2 for Europe. Stamps {convergence_id}_active + convergence_states onto
    published Europe signals so the GPI's Layer 1 can detect a convergence.

    v3.5.1 (Oct 6 2026). TWO JOBS, AND THEY ARE NOT THE SAME JOB.

    JOB 1 -- OWN-REGION (new; this is what was broken)
    --------------------------------------------------
    Fire the entries whose trigger_region is 'europe'. Europe has exactly one,
    `arms_trade_realignment`, and it is regime-axis: its commodity is None. The
    old implementation opened with

        commodity_id = entry.get('commodity')
        if not commodity_id:
            continue

    so it skipped that entry every cycle since May without a word in the log.
    Job 1 is now the shared `convergence_layer2`, deployed byte-identical to the
    ME, Asia and Europe backends: commodity threshold where the entry names a
    commodity, trigger-signal level where it does not.

    JOB 2 -- CROSS-REGIONAL FALLBACK (restored, hardened)
    -----------------------------------------------------
    Stamp OTHER regions' convergences onto a Europe signal, so the GPI can still
    detect them when the primary region's BLUF is stale or missing. The GPI's
    Layer 1 walks [trigger_region] + regions[] and takes the first region
    carrying the flag, so this is a genuine second door, not a duplicate.

    THIS PATH IS LIVE AND HAS BEEN SINCE THE REGISTRY LANDED ON THIS BACKEND.
    The Oct 6 05:51 build stamped wheat_lebanon onto Ukraine's `commodity`
    signal. An earlier draft of this file removed it on the strength of a stale
    `# not deployed yet` comment left in the source in May. The comment was
    five months old; the log was current. The path stays.

    THREE THINGS IT NOW DOES THAT IT DID NOT DO BEFORE
    --------------------------------------------------
      1. STAMPS is_fresh EXPLICITLY. It stamped no freshness at all, and the
         GPI's `state.get('is_fresh', True)` promoted every side-door detection
         to topline. See CROSS_REGIONAL_FALLBACK_FRESH above.
      2. RECORDS THE CARRIER CHOICE. "Prefer Ukraine, else the first
         commodity-tagged signal" is a heuristic, and which branch it took is
         now in the report rather than inferred from a print.
      3. REPORTS EVERY ENTRY IT DID NOT STAMP, with a reason. A commodity that
         could not be read is UNREADABLE, not quiet.

    Mutates `signals` in place. Returns the Layer 2 report (or None), which
    build_regional_bluf publishes on the payload -- because Render has been
    observed dropping prints emitted in the same millisecond, and a diagnostic
    you cannot rely on reading is not a diagnostic.
    """
    try:
        from convergence_layer2 import enrich_signals, log_report
    except ImportError:
        print('[Europe BLUF] convergence_layer2 not deployed -- own-region '
              'convergences cannot fire this cycle. Falling back to the '
              'cross-regional stamp alone.')
        enrich_signals = log_report = None

    report = None
    try:
        if enrich_signals:
            report = enrich_signals(
                signals, 'europe',
                commodity_fetch=_fetch_commodity_pressure_via_proxy,
                redis_get=_redis_get, redis_set=_redis_set,
            )
            log_report(report, 'Europe BLUF Layer2')
    except Exception as _l2_err:
        print('[Europe BLUF] Layer 2 own-region error (non-fatal): %s'
              % str(_l2_err)[:200])
        report = None

    # Job 2 runs whether or not Job 1 could, because it predates it and the GPI
    # depends on it today.
    try:
        xreg = _stamp_cross_regional_europe(signals)
    except Exception as _x_err:
        print('[Europe BLUF] cross-regional stamp error (non-fatal): %s'
              % str(_x_err)[:200])
        xreg = []

    stamped = [r for r in xreg if r['status'] == 'stamped']
    print('[Europe BLUF Layer2] cross-regional: %d/%d stamped'
          % (len(stamped), len(xreg)))
    for r in xreg:
        print('[Europe BLUF Layer2]   xreg %-7s %-34s %s'
              % (r['status'], r['id'], r.get('reason') or r.get('carrier', '')))

    if isinstance(report, dict):
        report['cross_regional'] = xreg
        report['cross_regional_stamped'] = [r['id'] for r in stamped]
    return report


def _stamp_cross_regional_europe(signals):
    """Stamp other regions' convergences onto a Europe carrier signal.

    Returns a row per candidate entry: what happened and why. Rows are the
    record -- the GPI reads the flags, a human reads these.
    """
    rows = []
    try:
        from convergence_registry import (CONVERGENCE_REGISTRY,
                                          alert_meets_threshold,
                                          format_enrichment_text)
    except ImportError:
        print('[Europe BLUF] convergence_registry not deployed -- NO convergence '
              'flags of any kind set this cycle.')
        return rows

    # Pick the carrier ONCE, for every entry, so the choice is reported once and
    # cannot differ between entries in the same build.
    carrier, carrier_basis = None, 'none'
    for sig in (signals or []):
        if not isinstance(sig, dict):
            continue
        if 'commodity' not in (sig.get('category') or '').lower():
            continue
        if sig.get('theatre') == 'ukraine':
            carrier, carrier_basis = sig, 'ukraine_commodity_signal'
            break
        if carrier is None:
            carrier, carrier_basis = sig, 'first_commodity_signal'

    for entry in CONVERGENCE_REGISTRY:
        if entry.get('trigger_region') == 'europe':
            continue                     # own-region: Job 1 owns it
        if 'europe' not in (entry.get('regions') or []):
            continue
        eid = entry.get('id') or '?'
        primary = entry.get('trigger_region')

        commodity_id = entry.get('commodity')
        if not commodity_id:
            rows.append({'id': eid, 'status': 'dark',
                         'reason': 'regime_axis_no_europe_proxy',
                         'primary_region': primary,
                         'note': ('Regime-axis entry. Its trigger category is '
                                  'published in %s and there is no Europe-side '
                                  'proxy for it, so Europe cannot act as a '
                                  'second door for this one.' % primary)})
            continue

        # Guarded PER ENTRY. The proxy has its own try/except today, but if it
        # ever raises, one unreadable commodity must not darken the other eight
        # -- the caller would catch it and lose every cross-regional stamp in
        # the same breath, which is the failure this whole file is about.
        try:
            cs = _fetch_commodity_pressure_via_proxy(commodity_id)
        except Exception as _pe:
            rows.append({'id': eid, 'status': 'dark',
                         'reason': 'commodity_unreadable',
                         'commodity': commodity_id, 'primary_region': primary,
                         'error': str(_pe)[:120],
                         'note': 'Commodity proxy raised. UNREAD, not normal.'})
            continue
        if not cs:
            rows.append({'id': eid, 'status': 'dark',
                         'reason': 'commodity_unreadable',
                         'commodity': commodity_id, 'primary_region': primary,
                         'note': ('Commodity pressure could not be read through '
                                  'the proxy. UNREAD, not normal -- this entry '
                                  'is not reported as quiet.')})
            continue

        actual = cs.get('alert_level', 'normal')
        threshold = entry.get('commodity_threshold') or 'elevated'
        if not alert_meets_threshold(actual, threshold):
            rows.append({'id': eid, 'status': 'dark',
                         'reason': 'commodity_below_threshold',
                         'commodity': commodity_id, 'actual': actual,
                         'required': threshold, 'primary_region': primary})
            continue

        if carrier is None:
            rows.append({'id': eid, 'status': 'dark',
                         'reason': 'no_europe_carrier',
                         'commodity': commodity_id, 'primary_region': primary,
                         'note': ('The commodity is at threshold but Europe '
                                  'published no commodity-tagged signal this '
                                  'cycle to carry the flag. The gate passed and '
                                  'the carrier is missing -- a different fact '
                                  'from the gate failing.')})
            continue

        count = cs.get('signal_count', 0)
        carrier[f'{eid}_active'] = True
        carrier.setdefault('convergence_states', {})[eid] = {
            'alert_level':   actual,
            'signal_count':  count,
            # v3.5.1 -- EXPLICIT. The GPI defaults a missing is_fresh to True,
            # which sent every side-door detection to topline on a rise nobody
            # measured.
            'is_fresh':      CROSS_REGIONAL_FALLBACK_FRESH,
            'commodity':     commodity_id,
            'gate':          {'kind': 'commodity_fallback',
                              'commodity': commodity_id,
                              'alert_level': actual,
                              'required': threshold,
                              'signal_count': count},
            # So a reader can tell a second-door detection from a primary one.
            'fallback':        True,
            'primary_region':  primary,
            'carrier_basis':   carrier_basis,
            'layer2_version':  '3.5.1-europe-xreg',
        }

        try:
            if entry.get('enrichment_text_template'):
                enrichment = format_enrichment_text(entry, actual, count)
                existing = carrier.get('long_text') or carrier.get('short_text') or ''
                carrier['long_text'] = (existing + ' ' + enrichment).strip()
        except Exception:
            pass

        rows.append({'id': eid, 'status': 'stamped',
                     'commodity': commodity_id, 'alert_level': actual,
                     'required': threshold, 'signal_count': count,
                     'primary_region': primary,
                     'carrier': carrier.get('category'),
                     'carrier_theatre': carrier.get('theatre'),
                     'carrier_basis': carrier_basis,
                     'is_fresh': CROSS_REGIONAL_FALLBACK_FRESH})

    return rows


UK_CITY_KEY = 'stability:uk:city_pulse'
UK_CITY_STALE_HOURS = 30


def _uk_city_signals():
    """0-2 signals from uk_city_pulse.py. Never raises; stale or missing = none."""
    try:
        d = _redis_get(UK_CITY_KEY)
        if not d:
            return []
        ts = d.get('scanned_at')
        if ts:
            age_h = (datetime.now(timezone.utc) - datetime.fromisoformat(ts.replace('Z', '+00:00'))).total_seconds() / 3600
            if age_h > UK_CITY_STALE_HOURS:
                return []
        out = []
        cred = d.get('credibility_check') or {}
        if cred.get('state') == 'credibility_stress':
            out.append({
                'priority': 11, 'category': 'uk_credibility', 'theatre': 'uk', 'level': 3,
                'countries': ['united_kingdom'], 'icon': '\U0001f4c9', 'color': '#f97316',
                'short_text': 'UK: gilts up and the pound down together -- the 2022 credibility signature',
                'long_text': 'UNITED KINGDOM -- ' + str(cred.get('text', '')),
            })
        for lid, lens in (d.get('lenses') or {}).items():
            if (lens or {}).get('level', 0) >= 3:
                out.append({
                    'priority': 9, 'category': 'uk_city_' + lid, 'theatre': 'uk', 'level': 3,
                    'countries': ['united_kingdom'], 'icon': '\U0001f3e6', 'color': '#f59e0b',
                    'short_text': 'UK / City of London: ' + str(lens.get('title', lid)),
                    'long_text': 'UNITED KINGDOM -- ' + str(lens.get('sentence', '')),
                })
        return out[:3]
    except Exception as e:
        print(f"[Europe BLUF] UK City read failed (non-fatal): {str(e)[:100]}")
        return []


def _build_signals(posture, trackers):
    """Collect, dedupe, and rank top_signals across Europe trackers."""
    all_signals = []
    for theatre, data in trackers.items():
        for sig in data.get('top_signals', []) or []:
            sig.setdefault('priority', 5)
            sig.setdefault('category', 'unknown')
            sig.setdefault('theatre', theatre)
            sig.setdefault('icon', '•')
            sig.setdefault('color', '#6b7280')
            sig.setdefault('short_text', '')
            sig.setdefault('long_text', sig.get('short_text', ''))
            all_signals.append(signal_line.add(sig))

    # Cross-tracker: Arctic convergence (Russia arctic + Greenland sovereignty crisis)
    russia_data = trackers.get('russia')
    greenland_data = trackers.get('greenland')
    if russia_data and greenland_data:
        russia_arctic = _safe_int(russia_data.get('raw', {}).get('arctic_level'))
        greenland_threat = greenland_data['levels']['threat']
        if russia_arctic >= 3 and greenland_threat >= 3:
            all_signals.append({
                'priority':   13,
                'category':   'arctic_convergence',
                'theatre':    'regional',
                'level':      max(russia_arctic, greenland_threat),
                'icon':       '🧊',
                'color':      '#dc2626',
                'short_text': f'EUROPE: Arctic convergence (RU L{russia_arctic} + GL L{greenland_threat})',
                'long_text':  f'EUROPE Arctic convergence — Russia Northern Fleet posture L{russia_arctic} '
                              f'simultaneous with Greenland sovereignty crisis L{greenland_threat}. '
                              f'Russia exploiting US-Denmark friction; classic GIUK pressure window.',
            })

    # v3.8.0 (Nov 4 2026) -- UK City pulse. No UK rhetoric tracker yet, so the
    # UK reaches the BLUF only through money: the gilt/pound credibility check,
    # or a CORROBORATED (2+ outlet) City lane. Volume alone never surfaces here.
    all_signals.extend(_uk_city_signals())

    # v3.5.1 (Oct 6 2026) -- LAYER 2 MOVED OUT OF THIS FUNCTION.
    # It ran HERE, before the sort/dedupe/quota below. The Oct 6 05:51 build
    # stamped wheat_lebanon onto a theatre=ukraine signal -- and Ukraine is a
    # busy tracker, so that carrier could then be culled by the
    # MAX_PER_THEATRE quota a few lines down, taking the flag with it. The GPI
    # would be hunting a flag on a signal that was never published. Layer 2 now
    # runs in build_regional_bluf against the list this function RETURNS, so
    # what gets stamped is what gets published.

    # Sort + dedupe with per-theatre quota (v2.4.0 May 21 2026)
    # Per-tracker quota: max MAX_PER_THEATRE signals per country tracker.
    # Cross-tracker signals (theatre='regional') bypass the quota — they're
    # platform-level convergence signals, not per-country emissions.
    all_signals.sort(key=lambda x: x.get('priority', 0), reverse=True)
    seen           = set()
    theatre_counts = {}
    deduped        = []
    for s in all_signals:
        theatre = s.get('theatre', '')
        key     = f'{theatre}:{s.get("category", "")}'
        if key in seen:
            continue
        if theatre != 'regional' and theatre_counts.get(theatre, 0) >= MAX_PER_THEATRE:
            continue
        seen.add(key)
        theatre_counts[theatre] = theatre_counts.get(theatre, 0) + 1
        deduped.append(s)

    if not deduped:
        deduped.append({
            'priority':   1,
            'category':   'baseline',
            'theatre':    'regional',
            'level':      0,
            'icon':       '🌍',
            'color':      '#6b7280',
            'short_text': 'Europe at baseline',
            'long_text':  'All Europe theaters at baseline — monitoring for escalation.',
        })

    return deduped     # v2.3.0: full deduped pool (caller caps for display)


# ============================================================
# MAIN BUILD FUNCTION
# ============================================================
# ============================================================
# CONVERGENCE PANEL  (spoke & wheel -- bidirectional)
# ============================================================
# Europe HOSTS two hubs: Russia and Turkey. Their rims are read INBOUND --
# spokes wherever they physically sit, including countries on other backends
# (Syria on ME, Libya on ME, Cuba/Venezuela on WHA), because Upstash is shared.
#
# Europe's own countries also feed FOREIGN hubs -- Baku touches Iran and
# Israel, Kazakhstan touches China. Those EMANATE outward and belong to the
# global read, not the local one.
#
# NOTHING here is a hardcoded country list. `local_countries` is derived from
# TRACKER_KEYS, so a new Europe tracker joins the emanating scan the moment
# it is registered. Spokes and entire wheels are discovered by Redis SCAN in
# the reader. Adding a country requires no edit here and none in the frontend.
RESIDENT_HUBS = ['russia', 'turkey']


def _build_convergence_panel():
    """Bidirectional wheel read for the Europe payload. Never raises."""
    if not _WHEEL_READER:
        return None
    try:
        return _build_wheel_panel(
            resident_hubs=RESIDENT_HUBS,
            local_countries=list(TRACKER_KEYS.keys()),
            region='europe',
        )
    except Exception as e:
        print(f"[Europe BLUF] Convergence panel failed (non-fatal): {str(e)[:140]}")
        return None


BLUF_KEEP_TTL = 48 * 3600          # v3.9.0: how long Redis KEEPS the last BLUF
BLUF_TIMER_SEC = 2 * 3600          # v3.9.0: background rebuild cadence
AFTER_RESTART_SEC = 25 * 60       # Europe's last scan ends about 23 minutes after a restart
_rebuild_lock = threading.Lock()
_timer_started = {'v': False}


def _rebuild_in_background():
    if not _rebuild_lock.acquire(blocking=False):
        return                      # one already running
    def run():
        try:
            _build_fresh()
        except Exception as e:
            print(f"[Europe BLUF] background rebuild failed: {str(e)[:120]}")
        finally:
            _rebuild_lock.release()
    threading.Thread(target=run, daemon=True).start()


def _start_timer():
    if _timer_started['v']:
        return
    _timer_started['v'] = True
    def loop():
        # Dec 27 2026: the first summary after a restart reads scans that are not in yet. It
        # is built again once the last tracker has scanned, not two hours later.
        first = True
        time.sleep(90)              # let the trackers' first scans land
        while True:
            _rebuild_in_background()
            time.sleep(AFTER_RESTART_SEC if first else BLUF_TIMER_SEC)
            first = False
    threading.Thread(target=loop, daemon=True).start()
    print('[Europe BLUF] background rebuild every %dh' % (BLUF_TIMER_SEC // 3600))
    try:                                  # Dec 28 2026: and after a scan that moved a level
        import summary_refresh
        summary_refresh.start('Europe BLUF', lambda: _redis_get(BLUF_CACHE_KEY), _rebuild_in_background)
    except ImportError:
        pass


def build_regional_bluf(force=False):
    """The Europe regional BLUF. A visitor never waits for a rebuild (v3.9.0)."""
    if force:
        with _rebuild_lock:
            return _build_fresh()
    cached = _redis_get(BLUF_CACHE_KEY)
    if cached and cached.get('generated_at') and cached.get('success', True) is not False:
        try:
            age = (datetime.now(timezone.utc) -
                   datetime.fromisoformat(cached['generated_at'])).total_seconds()
        except Exception:
            age = None
        due = cached.get('refresh_after_sec') or BLUF_CACHE_TTL
        cached['from_cache'] = True
        cached['age_minutes'] = round(age / 60) if age is not None else None
        if age is None or age >= due:
            _rebuild_in_background()
            cached['refreshing'] = True
        return cached
    with _rebuild_lock:             # first boot only: nothing to serve yet
        return _build_fresh()


def _level_reasons(trackers):
    """{theatre: reason} -- why each country is at the level this summary shows,
    in plain words (level_reasons.py, Dec 24 2026). Reads only the saved
    tracker results. Never raises; a missing reason leaves the old wording."""
    try:
        import level_reasons
        entries = {t: (d.get('raw') or {}, (d.get('levels') or {}).get('threat', 0), None)
                   for t, d in (trackers or {}).items()}
        out = {t: r for t, r in level_reasons.build_region(entries).items() if r}
        try:            # Russia rests at L4 while its war goes on: then the war is the reason (war_floor.py)
            import war_floor
            out = {t: war_floor.on_reason(r, entries[t][0], entries[t][1]) for t, r in out.items()}
        except Exception as _wf_err:
            print(f"[Europe BLUF] war line skipped: {str(_wf_err)[:80]}")
        return out
    except Exception as e:
        print(f"[Europe BLUF] level reasons unavailable: {str(e)[:160]}")
        return {}


def _build_fresh():
    """Build the Europe regional BLUF from the tracker caches (the old body)."""
    print('[Europe BLUF v3.5.1] Building regional BLUF from all Europe tracker caches...')

    try:
        trackers, trackers_missing, trackers_stale = _read_all_trackers()

        if not trackers:
            return {
                'success': False,
                'error':   'No tracker data available',
                'bluf':    'BLUF unavailable -- no Europe tracker caches loaded.',
                'signals': [],
                'top_signals': [],
                'posture_label': 'UNAVAILABLE',
                'posture_color': '#6b7280',
            }

        posture     = _determine_regional_posture(trackers)
        # Dec 24 2026: why each country is at its level, in plain words. The map
        # panel and the country cards read theatre_summary[t]['level_reason'].
        level_reasons_by_theatre = _level_reasons(trackers)
        bluf        = _build_bluf_prose(posture, trackers, reasons=level_reasons_by_theatre)
        all_signals = _build_signals(posture, trackers)            # v2.3.0: full pool

        # ── LAYER 2 (v3.5.1 Oct 6 2026) ──────────────────────────────────
        # Runs on the published pool, AFTER the per-theatre quota inside
        # _build_signals and BEFORE the display cap -- so a convergence can be
        # triggered by a signal that does not make the top twelve, but never by
        # one the quota already dropped.
        # Mutates all_signals in place and hands back the report.
        _l2 = _apply_convergence_enrichments_europe(all_signals)

        top_signals = all_signals[:TOP_SIGNALS_COUNT]                # v2.3.0: capped for display

        trackers_live = len(trackers)

        # Per-theatre summary
        theatre_summary = {}
        for t, data in trackers.items():
            lvls       = data.get('levels', {}) or {}
            threat_lvl = lvls.get('threat', 0)
            infl_lvl   = lvls.get('influence')
            theatre_summary[t] = {
                'level':            threat_lvl,
                'label':            ESCALATION_LABELS.get(threat_lvl, 'Unknown'),
                'color':            ESCALATION_COLORS.get(threat_lvl, '#6b7280'),
                'score':            data.get('score', 0),
                'flag':             data.get('flag', THEATRE_FLAGS.get(t, '')),
                'timestamp':        data.get('scanned_at', ''),
                'threat_level':     threat_lvl,
                'influence_level':  infl_lvl,
                'green_level':      lvls.get('green'),
                'dominant_axis':    lvls.get('dominant_axis', 'threat'),
                'dominant_level':   lvls.get('dominant_level', threat_lvl),
                'is_dual_axis':     infl_lvl is not None,
                'influence_label':  INFLUENCE_LABELS.get(infl_lvl, '') if infl_lvl is not None else None,
                'influence_color':  INFLUENCE_COLORS.get(infl_lvl, '#6b7280') if infl_lvl is not None else None,
                # v3.5.1 Jul 25 2026 -- enough for the hub page to render a
                # tracker banner WITHOUT calling that tracker's own /summary
                # endpoint. Newly shipped trackers frequently do not expose one
                # yet, which is why Armenia/Kazakhstan/Poland rendered blank.
                'display':          THEATRE_DISPLAY.get(t, t.replace('_', ' ').title()),
                # NO stability_band here on purpose -- see STABILITY_BANDS.
                # This payload's `score` is pressure; labelling it with
                # stability vocabulary would assert something it cannot know.
                'article_count':    _extract_article_count(data.get('raw', {}) or {}),
                'vector_levels':    _extract_vector_levels(data.get('raw', {}) or {}),
                'level_reason':     level_reasons_by_theatre.get(t),
            }

        scores = [t.get('score', 0) for t in theatre_summary.values()]
        avg_score = round(sum(scores) / len(scores), 1) if scores else 0

        result = {
            'success':            True,
            'from_cache':         False,
            'bluf':               bluf,
            'signals':            all_signals,               # v2.3.0: FULL signal pool — for GPI axis aggregation
            'top_signals':        top_signals,                # v2.3.0: capped — for display + prose synthesis
            'posture_label':      posture['label'],
            'posture_color':      posture['color'],
            'peak_level':         posture['peak_level'],      # legacy alias
            'max_level':          posture['peak_level'],      # canonical
            'avg_score':          avg_score,
            'red_lines_breached': posture['breached_count'],
            'nuclear_elevated':   posture['nuclear_elevated'],
            'arctic_elevated':    posture['arctic_elevated'],
            'trackers_live':      trackers_live,
            'theatres_live':      trackers_live,
            'theatres_at_l3plus': posture['theatres_at_l3plus'],
            'trackers_total':     len(TRACKER_KEYS),
            'trackers_stale':     trackers_stale,    # B: served from last-known-good
            'trackers_missing':   trackers_missing,  # B: no live AND no last-known-good
            'picture_complete':   (len(trackers_missing) == 0),
            'convergence_panel':  _build_convergence_panel(),
            # v3.5.1 -- the Layer 2 report rides the payload, not just stdout.
            # Render has been observed dropping prints emitted in the same
            # millisecond (the Oct 6 05:51 build logged one cross-regional
            # stamp where three were expected). A diagnostic you cannot rely on
            # reading is not a diagnostic.
            'layer2':             _l2,
            'theatre_summary':    theatre_summary,
            'generated_at':       datetime.now(timezone.utc).isoformat(),
            'version':            '3.9.0',
            'methodology_note':   (
                'How to read this: country scores are rhetoric-signal '
                'composites -- weighted volume and severity of classified '
                'statements from officials, state media, and OSINT channels '
                '-- not battlefield event counts and not probabilities of '
                'action. Convergence, not prediction.'
            ),
            'region':             'europe',
            'top_signals_count':  len(top_signals),
        }

        _bluf_ttl = BLUF_INCOMPLETE_TTL if (trackers_missing or trackers_stale) else BLUF_CACHE_TTL
        result['refresh_after_sec'] = _bluf_ttl
        _redis_set(BLUF_CACHE_KEY, result, ttl=BLUF_KEEP_TTL)
        print(f"[Europe BLUF v3.5.3] Built: posture={posture['label']}, "
              f"max_level=L{posture['peak_level']}, "
              f"breached={posture['breached_count']}, "
              f"signals={len(top_signals)}, "
              f"theaters_live={trackers_live}, "
              f"nuclear={posture['nuclear_elevated']}")
        return result

    except Exception as e:
        print(f"[Europe BLUF] SYNTHESIS EXCEPTION: {e}")
        print(f"[Europe BLUF] Traceback follows:")
        print(traceback.format_exc())
        return {
            'success': False,
            'error':   f'{type(e).__name__}: {str(e)[:300]}',
            'bluf':    'BLUF synthesis failed -- check backend logs for traceback.',
            'signals': [],
            'top_signals': [],
            'convergence_panel': None,
            'posture_label': 'ERROR',
            'posture_color': '#6b7280',
        }


# ============================================================
# ROUTE REGISTRATION
# ============================================================
def register_europe_bluf_routes(app):
    """Register Europe BLUF endpoints on the given Flask app."""
    from flask import jsonify, request as flask_request
    _start_timer()

    @app.after_request
    def _page_level(response):
        return _add_page_level(response, flask_request.path)

    @app.route('/api/rhetoric/europe/bluf', methods=['GET'])
    def get_europe_bluf():
        force = flask_request.args.get('force', 'false').lower() == 'true'
        result = build_regional_bluf(force=force)
        return jsonify(result)

    @app.route('/api/rhetoric/europe/bluf/debug', methods=['GET'])
    def get_europe_bluf_debug():
        cached = _redis_get(BLUF_CACHE_KEY)
        return jsonify({
            'cache_present': cached is not None,
            'cache_data':    cached,
        })

    print('[Europe BLUF] Routes registered: /api/rhetoric/europe/bluf, /bluf/debug')


# ============================================================
# STANDALONE TEST
# ============================================================
if __name__ == '__main__':
    print("Europe Regional BLUF Engine -- standalone test")
    print("(Requires Redis env vars to actually read tracker caches)")
    print()
    result = build_regional_bluf(force=True)
    print('BLUF:')
    print(result.get('bluf', '(no BLUF)'))
    print()
    print('TOP SIGNALS:')
    for s in result.get('top_signals', []):
        print(f'  {s.get("icon", "•")} {s.get("short_text", "")}')
    print()
    print(f'POSTURE: {result.get("posture_label", "")}')
    print(f'MAX LEVEL: L{result.get("max_level", 0)}')
    print(f'TRACKERS LIVE: {result.get("trackers_live", 0)}/{result.get("trackers_total", 0)}')
