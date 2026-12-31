"""
Armenia Rhetoric Tracker v1.2.0 (Nov 3 2026)
==============================================

v1.2.0 (Nov 3 2026) -- FOUR WHEELS + EVIDENCE PASS
  1. Armenia now writes a spoke on every wheel that is actually pulling on it:
       spoke:russia:armenia   friction       (gas / rail / Gyumri / Metsamor levers)
       spoke:iran:armenia     conditional_buffer (TRIPP is the flip-meter)
       spoke:turkey:armenia   normalisation_track (unchanged schema, now 30h TTL)
       spoke:us:armenia       corridor_anchor (TRIPP)
     All 30h TTL. The Turkey key previously had NO expiry, so a dead scan
     left a reading on the wheel forever.
  2. Interpreter v1.1.0: red lines need two outlets; evidence on every line;
     top_indicator / thin_read; dated peace-gate and Russian-lever tracks.
  3. History LPUSH used the path form with a {'value': ...} body, which
     Upstash stores verbatim -- every entry was a wrapper. Command form now;
     the endpoint unwraps legacy entries and returns oldest -> newest.
  4. ?force=true rate-limited to one fresh scan per 10 minutes.
  5. Upstash env vars accept the *_REST_URL / *_REST_TOKEN spellings.

v1.1.0 (Oct 4 2026)

v1.1.0 (Oct 4 2026) -- SOURCE DISCIPLINE PASS
  1. GDELT routes through gdelt_gateway (was: direct calls, 5s read timeout,
     no circuit breaker -- twelve consecutive "Read timed out" lines from
     this file in one live scan).
  2. Reddit User-Agent is honest and descriptive. The old comment cited "the
     Ukraine v1.2 lesson: generic UAs get silently 403'd" and used a Chrome
     impersonation; in the Oct 4 log all four of these subreddits 403'd the
     spoof while app.py's descriptive AsifahAnalytics UA drew 429s and real
     posts from the same IP.
  3. RSS transport failures are visible (feedparser.parse(url) reported a
     403, a 404 and an empty feed identically).
  4. Absence-honest sensing block in the result payload.
Multi-vector hybrid tracker (Ukraine model): inbound pressure from three
directions (Russia, Iran, Azerbaijan-dyad) plus a domestic contest, layered
over a peace-implementation diplomatic track and the TRIPP corridor vector.

Calls armenia_signal_interpreter.interpret_signals() for the analytical layer.

EMISSIONS (emit once, consume many):
  rhetoric:armenia:latest              own payload (Europe BLUF, both pages)
  rhetoric:armenia:history             lpush trim 120
  crosstheater:armenia:fingerprint     canonical per-country spoke key --
                                       the Russia wheel's reader is already
                                       deployed and listening for this key.
                                       node_class = friction_drift (the
                                       "Friction / drift-away" taxonomy tier).
                                       SURFACE-ONLY: no polarity wired into
                                       any score. That is a wheel scoping
                                       decision, not plumbing.
  spoke:turkey:armenia                 Turkey-wheel periphery spoke. Schema
                                       from the GPI reader: level /
                                       relationship / top_signal. Polarity is
                                       DYNAMIC: friction baseline, alignment
                                       when the normalization vector warms.

READS (never re-scan):
  crosstheater:azerbaijan:fingerprint  the dyad read. Aliyev rhetoric is
                                       scored by the Azerbaijan tracker; here
                                       it is only READ (absence-honest), and
                                       the azerbaijan_counterparty actor card
                                       is weight 0.0 display-only so nothing
                                       double-counts into the Europe BLUF.

Iran-facing slice rides INSIDE the canonical fingerprint (conditional-buffer
posture + TRIPP flip meter); a shared-dict write is deferred until the Iran
friction-tier reader defines its schema.

Doctrine: convergence, not prediction. Sensors below, analyst above.
"""

import os
import json
import time
import threading
from datetime import datetime, timezone

import requests
import feedparser
import evidence_rules as _ER   # Dec 24 2026: fresh news, whole words, two outlets (shared rules)
from flask import request, jsonify

from armenia_signal_interpreter import interpret_signals

# ============================================================
# CONFIG
# ============================================================

UPSTASH_REDIS_URL    = (os.environ.get('UPSTASH_REDIS_URL')
                        or os.environ.get('UPSTASH_REDIS_REST_URL'))
UPSTASH_REDIS_TOKEN  = (os.environ.get('UPSTASH_REDIS_TOKEN')
                        or os.environ.get('UPSTASH_REDIS_REST_TOKEN'))
NEWSAPI_KEY          = os.environ.get('NEWSAPI_KEY')
BRAVE_API_KEY        = os.environ.get('BRAVE_API_KEY')

GDELT_BASE_URL       = 'https://api.gdeltproject.org/api/v2/doc/doc'
NEWSAPI_BASE_URL     = 'https://newsapi.org/v2/everything'
BRAVE_BASE_URL       = 'https://api.search.brave.com/res/v1/news/search'

REDIS_KEY_LATEST     = 'rhetoric:armenia:latest'
REDIS_KEY_HISTORY    = 'rhetoric:armenia:history'
SPOKE_KEY_CANONICAL  = 'crosstheater:armenia:fingerprint'
SPOKE_KEY_TURKEY     = 'spoke:turkey:armenia'
AZ_FINGERPRINT_KEY   = 'crosstheater:azerbaijan:fingerprint'
SCAN_LOCK_KEY        = 'lock:rhetoric:armenia:scan'
REFRESH_INTERVAL_SEC = 6 * 3600

TRACKER_VERSION = '1.3.0'   # Dec 24 2026: only this week's news; whole words without the publisher's name; volume alone stops at L2; border shooting on 2+ outlets lifts | 1.2.0

TRACKER_USER_AGENT = (f'AsifahAnalytics-Europe-Armenia/{TRACKER_VERSION} '
                      f'(OSINT monitoring tool; +https://asifahanalytics.com)')
REDDIT_USER_AGENT = TRACKER_USER_AGENT

try:
    from gdelt_gateway import gdelt_fetch_probed as _gw_fetch_probed
    GDELT_GATEWAY = True
except ImportError:
    GDELT_GATEWAY = False
    print('[Armenia GDELT] gdelt_gateway unavailable -- direct calls (unpaced)')

_scan_lock = threading.Lock()
_last_force = {'ts': 0.0}
FORCE_MIN_INTERVAL = 600      # seconds between public ?force=true fresh scans
SPOKE_TTL = 30 * 3600         # platform spoke convention
SPOKE_HUBS = ('russia', 'iran', 'turkey', 'us')


# ============================================================
# ACTORS
# azerbaijan_counterparty is DISPLAY-ONLY (score weight 0.0): the dyad is
# scored by the Azerbaijan tracker; double-scoring Aliyev into the Europe
# BLUF is the double-count trap. The card exists because Armenia-page
# readers need the counterparty read in one place.
# ============================================================

ACTORS = {
    'armenian_government': {
        'name': 'Armenian Government',
        'flag': '\U0001f1e6\U0001f1f2',
        'icon': '\U0001f3db\ufe0f',
        'color': '#0ea5e9',
        'role': 'Pashinyan office, Civil Contract, MFA, National Assembly',
        'description': (
            'Pashinyan (third term, Jun 2026), Civil Contract majority (64 of '
            '105 -- short of the two-thirds needed to call the constitutional '
            'referendum from parliament), MFA (Mirzoyan), National Assembly. '
            'Watch for: referendum scheduling language, treaty-signature '
            'signals, "Real Armenia" framing, EU-accession milestones, '
            'prosecution of opposition figures.'
        ),
        'keywords': [
            'pashinyan', 'nikol pashinyan', 'civil contract', 'armenian government',
            'armenian mfa', 'mirzoyan', 'ararat mirzoyan', 'national assembly armenia',
            'armenian parliament', 'yerevan government', 'armenian presidency',
            'real armenia', 'pashinyan referendum', 'pashinyan treaty',
            'pashinyan constitution', 'armenia constitutional amendment',
            'пашинян', 'гражданский договор', 'правительство армении',
            '\u0583\u0561\u0577\u056b\u0576\u0575\u0561\u0576',  # Pashinyan (hy)
        ],
    },
    'opposition_bloc': {
        'name': 'Opposition Bloc',
        'flag': '\u2694\ufe0f',
        'icon': '\U0001f5f3\ufe0f',
        'color': '#f97316',
        'role': 'Karapetyan Strong Armenia, Kocharyan alliance, Tsarukyan, Dashnaks',
        'description': (
            'The pro-Russian parliamentary opposition after Jun 2026: Strong '
            'Armenia (Karapetyan, 23.3 percent), Armenia Alliance (Kocharyan), '
            'Prosperous Armenia (Tsarukyan), plus Dashnaktsutyun street '
            'presence. Watch for: "resistance" language, referendum-blocking '
            'posture, street mobilization calls, Moscow-alignment framing, '
            'contestation of the election result.'
        ),
        'keywords': [
            'karapetyan', 'samvel karapetyan', 'strong armenia', 'mother armenia',
            'kocharyan', 'robert kocharyan', 'armenia alliance', 'tsarukyan',
            'prosperous armenia', 'dashnak', 'dashnaktsutyun', 'arf armenia',
            'armenian opposition', 'opposition armenia protest',
            'political resistance armenia', 'contest election armenia',
            'кочарян', 'карапетян', 'армянская оппозиция', 'дашнакцутюн',
        ],
    },
    'church_state_axis': {
        'name': 'Church-State Axis',
        'flag': '\u26ea',
        'icon': '\U0001f54a\ufe0f',
        'color': '#a855f7',
        'role': 'Etchmiadzin, Catholicos Karekin II, politically active clergy',
        'description': (
            'The Armenian Apostolic Church as a political actor: Catholicos '
            'Karekin II, Etchmiadzin, archbishops with movement followings '
            '(Bagrat Galstanyan class), clergy arrests and coup-plot '
            'reporting. The church is a named channel in documented Russian '
            'influence work -- coverage tempo here is a meddling-adjacent '
            'sensor. Sensor, not referee.'
        ),
        'keywords': [
            'karekin', 'catholicos', 'etchmiadzin', 'echmiadzin',
            'armenian apostolic church', 'armenian church protest',
            'bagrat galstanyan', 'archbishop armenia', 'clergy arrested armenia',
            'church state conflict armenia', 'holy see armenia pashinyan',
            'католикос', 'эчмиадзин', 'армянская церковь',
        ],
    },
    'azerbaijan_counterparty': {
        'name': 'Azerbaijan (Treaty Counterparty)',
        'flag': '\U0001f1e6\U0001f1ff',
        'icon': '\U0001f91d',
        'color': '#22c55e',
        'role': 'Aliyev treaty-language vs threat-language, DISPLAY-ONLY card',
        'description': (
            'Baku as the peace counterparty: Aliyev treaty language ("learning '
            'to live in peace"), confidence-building steps (fuel shipments, '
            'transit, prisoner releases) versus any revival of corridor-by-'
            'force framing. DISPLAY-ONLY: this card carries zero weight in the '
            'Armenia theatre score -- Azerbaijan is scored by its own tracker, '
            'and the dyad read arrives via its cross-theater fingerprint.'
        ),
        'keywords': [
            'aliyev armenia', 'aliyev peace', 'azerbaijan armenia treaty',
            'baku yerevan', 'aliyev corridor', 'azerbaijan peace agreement',
            'aliyev pashinyan', 'azerbaijan transit armenia', 'baku fuel armenia',
            'azerbaijan prisoners armenia', 'aliyev zangezur',
            'алиев армения', 'баку ереван',
        ],
    },
    'russia_inbound': {
        'name': 'Russia (Inbound Pressure)',
        'flag': '\U0001f1f7\U0001f1fa',
        'icon': '\U0001f43b',
        'color': '#ef4444',
        'role': 'Kremlin statements on Armenia, interference reporting, levers',
        'description': (
            'Moscow toward Yerevan: Kremlin/MFA statements on Armenia, '
            'documented interference reporting (Kiriyenko portfolio, disinfo, '
            'imported voters), and the hard-lever inventory -- 102nd base '
            'Gyumri, FSB border guards, Russian Railways operating the '
            'network, Gazprom Armenia, Rosatom/Metsamor fuel. Reporting tempo '
            'is measured both directions; the sensor never adjudicates.'
        ),
        'keywords': [
            'russia armenia', 'kremlin armenia', 'lavrov armenia', 'peskov armenia',
            'kiriyenko armenia', 'russian interference armenia', 'moscow yerevan',
            'gyumri base', '102nd base', 'russian border guards armenia',
            'russian railways armenia', 'gazprom armenia', 'metsamor', 'rosatom armenia',
            'csto armenia', 'russia armenia relations',
            'россия армения', 'кремль армения', 'одкб армения', 'база в гюмри',
        ],
    },
    'iran_inbound': {
        'name': 'Iran (Conditional Buffer)',
        'flag': '\U0001f1ee\U0001f1f7',
        'icon': '\u2696\ufe0f',
        'color': '#eab308',
        'role': 'Tehran statements on Armenia, corridor redlines, cooperation',
        'description': (
            'Iran backed Armenia for years because Armenia blocked the pan-'
            'Turkic land bridge. TRIPP breaks that logic: a US consortium on '
            'the Iranian border, transit that bypasses both Russia and Iran. '
            'The slice is a CONDITIONAL BUFFER -- Iranian rhetoric intensity '
            'on Zangezur/TRIPP is itself the flip-meter from buffer toward '
            'friction. Cooperation channels: gas-for-electricity swap, '
            'North-South corridor, Meghri FTZ.'
        ),
        'keywords': [
            'iran armenia', 'tehran yerevan', 'iran zangezur', 'irgc armenia',
            'iran corridor armenia', 'iran trump route', 'araghchi armenia',
            'iran armenia gas', 'iran armenia trade', 'meghri', 'aras exercise',
            'iran red line corridor', 'iran syunik',
            'иран армения', 'тегеран ереван',
        ],
    },
    'turkey_normalization': {
        'name': 'Turkiye Normalization Track',
        'flag': '\U0001f1f9\U0001f1f7',
        'icon': '\U0001f54a\ufe0f',
        'color': '#38bdf8',
        'role': 'Border opening, visa steps, flights, Kars rail -- treaty-chained',
        'description': (
            'Normalization is explicitly chained to the Azerbaijan treaty: '
            'visa facilitation live since Jan 1 2026, Turkish Airlines Yerevan '
            'routes, Kars-Dilucu rail under construction to meet TRIPP. Border '
            'opening would be Armenia\'s biggest economic event since '
            'independence and a Russia-leverage reducer. Feeds the '
            'spoke:turkey:armenia relationship polarity.'
        ),
        'keywords': [
            'turkey armenia', 'armenia turkey normalization', 'ankara yerevan',
            'turkey armenia border', 'margara', 'alican', 'kars gyumri',
            'kars dilucu', 'turkish airlines yerevan', 'erdogan armenia',
            'fidan armenia', 'turkey armenia visa', 'special envoy armenia turkey',
            'турция армения', 'анкара ереван',
        ],
    },
    'us_eu_anchor': {
        'name': 'US / EU Anchor',
        'flag': '\U0001f1fa\U0001f1f8',
        'icon': '\u2693',
        'color': '#93c5fd',
        'role': 'TRIPP/TIF milestones, EU accession, EUMA, strategic partnership',
        'description': (
            'The western anchor: TRIPP Development Company milestones (74/26, '
            'Jan 2026 framework), US strategic partnership follow-through, EU '
            'accession process stages, EUMA monitoring mission, visa '
            'liberalization track. Progress here is the drift axis\'s hard '
            'evidence.'
        ),
        'keywords': [
            'tripp', 'trump route', 'tripp development company', 'us armenia',
            'state department armenia', 'us armenia strategic partnership',
            'eu armenia', 'eu accession armenia', 'eu membership armenia',
            'euma', 'eu monitoring mission armenia', 'visa liberalization armenia',
            'brussels yerevan', 'washington yerevan',
            'сша армения', 'ес армения',
        ],
    },
}


# ============================================================
# GDELT QUERIES (sourcelang codes VERIFIED against the live
# LOOKUP-LANGUAGES.TXT on Jul 12 2026: hye = Armenian, rus = Russian)
# ============================================================

GDELT_QUERIES = {
    'eng': [
        '"armenia" AND ("pashinyan" OR "yerevan")',
        '"armenia" AND ("peace treaty" OR "peace agreement" OR "referendum")',
        '"armenia" AND ("tripp" OR "trump route" OR "zangezur" OR "corridor")',
        '"armenia" AND ("russia" OR "kremlin" OR "csto" OR "gyumri")',
        '"armenia" AND ("iran" OR "tehran" OR "irgc")',
        '"armenia" AND ("turkey" OR "border opening" OR "normalization")',
        '"armenia" AND ("eu" OR "european union" OR "accession")',
        '"armenia" AND ("opposition" OR "protest" OR "church")',
    ],
    'hye': [
        '"\u0570\u0561\u0575\u0561\u057d\u057f\u0561\u0576"',
        '"\u0583\u0561\u0577\u056b\u0576\u0575\u0561\u0576" OR "\u0566\u0561\u0576\u0563\u0565\u0566\u0578\u0582\u0580"',
    ],
    'rus': [
        '"\u0430\u0440\u043c\u0435\u043d\u0438\u044f" AND ("\u043f\u0430\u0448\u0438\u043d\u044f\u043d" OR "\u0435\u0440\u0435\u0432\u0430\u043d")',
        '"\u0430\u0440\u043c\u0435\u043d\u0438\u044f" AND ("\u043a\u043e\u0440\u0438\u0434\u043e\u0440" OR "\u0440\u0435\u0444\u0435\u0440\u0435\u043d\u0434\u0443\u043c")',
    ],
}


# ============================================================
# TOPIC FILTER (Reddit gate)
# ============================================================

ARMENIA_TOPIC_KEYWORDS = [
    'armenia', 'armenian', 'yerevan', 'pashinyan', 'zangezur', 'syunik',
    'karabakh', 'nagorno', 'tripp', 'trump route', 'gyumri', 'etchmiadzin',
    'karapetyan', 'kocharyan', 'aliyev', 'caucasus',
    '\u0430\u0440\u043c\u0435\u043d\u0438\u044f', '\u0435\u0440\u0435\u0432\u0430\u043d',
    '\u0570\u0561\u0575\u0561\u057d\u057f\u0561\u0576',
]


# ============================================================
# RSS FEEDS (Badil precedent: per-feed soft-fail; verify in boot logs
# on first deploy and swap any dead URL)
# ============================================================

RSS_FEEDS = [
    {'url': 'https://oc-media.org/feed/',            'name': 'OC Media',        'weight': 0.90},
    {'url': 'https://eurasianet.org/rss',            'name': 'Eurasianet',      'weight': 0.90},
    {'url': 'https://evnreport.com/feed/',           'name': 'EVN Report',      'weight': 0.85},
    # Dec 21 2026: CivilNet (403, bot wall) and Armenpress (no feed on new site) replaced
    {'url': 'https://hetq.am/en/rss',                'name': 'Hetq EN',         'weight': 0.85},
    {'url': 'https://news.am/eng/rss/',              'name': 'News.am EN',      'weight': 0.80},
]


# ============================================================
# REDIS HELPERS (canonical pattern)
# ============================================================

def _redis_get(key):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return None
    try:
        r = requests.get(
            f'{UPSTASH_REDIS_URL}/get/{key}',
            headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
            timeout=5
        )
        d = r.json()
        if d.get('result'):
            return json.loads(d['result'])
    except Exception as e:
        print(f'[Armenia Rhetoric] Redis get error: {str(e)[:120]}')
    return None


def _redis_set(key, value):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    try:
        r = requests.post(
            UPSTASH_REDIS_URL,
            headers={
                'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}',
                'Content-Type': 'application/json',
            },
            json=['SET', key, json.dumps(value, default=str)],
            timeout=10
        )
        return r.status_code == 200
    except Exception as e:
        print(f'[Armenia Rhetoric] Redis set error: {str(e)[:120]}')
        return False


def _redis_lpush_trim(key, value, max_len=120):
    """Command form (v1.2.0). The old path form POSTed {'value': <json>} to
    /lpush/<key>, which Upstash stores as the BODY -- so every history entry was
    a {'value': '<json string>'} wrapper and the chart read nothing. The
    history endpoint unwraps legacy entries."""
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    try:
        headers = {'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'}
        requests.post(UPSTASH_REDIS_URL, headers=headers,
                      json=['LPUSH', key, json.dumps(value, default=str)], timeout=10)
        requests.post(UPSTASH_REDIS_URL, headers=headers,
                      json=['LTRIM', key, '0', str(max_len - 1)], timeout=5)
        return True
    except Exception as e:
        print(f'[Armenia Rhetoric] Redis lpush error: {str(e)[:120]}')
        return False


def _redis_set_ex(key, value, ttl_sec):
    """SET with expiry -- spoke keys go dark when a scan dies instead of
    lingering as a stale reading."""
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
                          json=['SET', key, json.dumps(value, default=str), 'EX', str(int(ttl_sec))],
                          timeout=10)
        return r.status_code == 200
    except Exception as e:
        print(f'[Armenia Rhetoric] Redis set-ex error: {str(e)[:120]}')
        return False


def _acquire_scan_lock(ttl_sec=900):
    """Cross-worker atomic lock (SET NX EX) for the BACKGROUND loop only.
    Request-driven force scans are not gated -- the operator is the operator.
    Returns True if this worker owns the scan window."""
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return True   # no Redis: single-worker fallback behavior
    try:
        r = requests.post(
            UPSTASH_REDIS_URL,
            headers={
                'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}',
                'Content-Type': 'application/json',
            },
            json=['SET', SCAN_LOCK_KEY,
                  datetime.now(timezone.utc).isoformat(), 'NX', 'EX', ttl_sec],
            timeout=8
        )
        return (r.json() or {}).get('result') == 'OK'
    except Exception as e:
        print(f'[Armenia Rhetoric] Scan lock error (proceeding): {str(e)[:120]}')
        return True


# ============================================================
# FETCHERS (canonical pattern)
# ============================================================

def _parse_pub_date(pub_str):
    if not pub_str:
        return None
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(pub_str).isoformat()
    except Exception:
        return pub_str


def _fetch_rss(url, source_name, weight=0.85, max_items=20):
    """Fetch over requests FIRST so transport failures are visible."""
    out = []
    try:
        r = requests.get(_ER.fresh_url(url), headers={'User-Agent': TRACKER_USER_AGENT}, timeout=12)
        if r.status_code != 200:
            print(f'[Armenia RSS] {source_name}: HTTP {r.status_code} -- feed not read')
            return out
        feed = feedparser.parse(r.content)
        if getattr(feed, 'bozo', 0) and not (feed.entries or []):
            print(f'[Armenia RSS] {source_name}: unparseable feed '
                  f'({str(getattr(feed, "bozo_exception", ""))[:90]})')
            return out
        for entry in (feed.entries or [])[:max_items]:
            out.append({
                'title':       entry.get('title', '')[:300],
                'description': (entry.get('summary') or entry.get('description') or '')[:600],
                'url':         entry.get('link', ''),
                'published':   _parse_pub_date(entry.get('published') or entry.get('updated')),
                'source':      source_name,
                'source_type': 'rss',
                'language':    'eng',
                'weight':      weight,
            })
        print(f'[Armenia RSS] {source_name}: {len(out)} items')
    except Exception as e:
        print(f'[Armenia RSS] {source_name}: {type(e).__name__}: {str(e)[:110]}')
    return out


def _shape_gdelt(raw, language):
    """Gateway article dicts -> this tracker's article shape. Fields unchanged."""
    out = []
    for a in raw or []:
        out.append({
            'title':       (a.get('title') or '')[:300],
            'description': '',
            'url':         a.get('url', ''),
            'published':   a.get('published') or a.get('seendate'),
            'source':      a.get('source') or a.get('domain') or 'gdelt',
            'source_type': 'gdelt',
            'language':    language,
            'weight':      0.80,
        })
    return out


def _fetch_gdelt(query, language='eng', days=7, max_records=25):
    """Returns (articles, sensed). sensed=False means GDELT never answered."""
    if GDELT_GATEWAY:
        raw, probe = _gw_fetch_probed(query, language=language,
                                      timespan=f'{days*24}h',
                                      maxrecords=max_records,
                                      label=f'armenia/{language}')
        return _shape_gdelt(raw, language), bool(probe.get('sensed'))

    params = {
        'query':      query,
        'mode':       'artlist',
        'maxrecords': max_records,
        'format':     'json',
        'sort':       'datedesc',
        'timespan':   f'{days*24}h',
        'sourcelang': language,
    }
    try:
        resp = requests.get(GDELT_BASE_URL, params=params, timeout=(10, 25))
        if resp.status_code == 429:
            print('[Armenia GDELT] Rate limited (429) -- backing off')
            return [], False
        if resp.status_code != 200:
            print(f'[Armenia GDELT] HTTP {resp.status_code}')
            return [], False
        return _shape_gdelt(resp.json().get('articles') or [], language), True
    except Exception as e:
        print(f'[Armenia GDELT] {str(e)[:120]}')
        return [], False


def _fetch_newsapi(query='armenia', max_records=40):
    if not NEWSAPI_KEY:
        return []
    params = {
        'q':        query,
        'pageSize': max_records,
        'language': 'en',
        'sortBy':   'publishedAt',
        'apiKey':   NEWSAPI_KEY,
    }
    try:
        r = requests.get(NEWSAPI_BASE_URL, params=params, timeout=10)
        if r.status_code != 200:
            print(f'[Armenia NewsAPI] HTTP {r.status_code}')
            return []
        out = []
        for a in (r.json().get('articles') or []):
            out.append({
                'title':       (a.get('title') or '')[:300],
                'description': (a.get('description') or '')[:600],
                'url':         a.get('url', ''),
                'published':   a.get('publishedAt'),
                'source':      (a.get('source') or {}).get('name', 'newsapi'),
                'source_type': 'newsapi',
                'language':    'eng',
                'weight':      0.85,
            })
        return out
    except Exception as e:
        print(f'[Armenia NewsAPI] {str(e)[:120]}')
        return []


def _fetch_brave(query='armenia azerbaijan peace', max_records=20):
    if not BRAVE_API_KEY:
        return []
    headers = {
        'Accept': 'application/json',
        'X-Subscription-Token': BRAVE_API_KEY,
    }
    params = {'q': query, 'count': max_records, 'freshness': 'pw'}
    try:
        r = requests.get(BRAVE_BASE_URL, headers=headers, params=params, timeout=10)
        if r.status_code != 200:
            print(f'[Armenia Brave] HTTP {r.status_code} -- not read')
            return []
        out = []
        for a in (r.json().get('results') or []):
            out.append({
                'title':       (a.get('title') or '')[:300],
                'description': (a.get('description') or '')[:600],
                'url':         a.get('url', ''),
                'published':   a.get('age'),
                'source':      (a.get('meta_url') or {}).get('hostname', 'brave'),
                'source_type': 'brave',
                'language':    'eng',
                'weight':      0.75,
            })
        return out
    except Exception as e:
        print(f'[Armenia Brave] {str(e)[:120]}')
        return []


def _fetch_reddit():
    """Honest, DESCRIPTIVE UA. Returns (posts, probe).

    The old comment cited "the Ukraine v1.2 lesson: generic UAs get silently
    403'd" and answered it with a Chrome impersonation. The Oct 4 log says
    the spoof is what gets refused: all four subreddits here 403'd, while
    app.py's AsifahAnalytics-Europe/<ver> (OSINT monitoring tool; +url) UA
    drew ordinary 429s and real posts from the same IP in the same cycle.
    Note the shape that works is honest AND descriptive -- Turkey's bare
    'AsifahAnalytics/1.0' was refused too."""
    # v-Dec19-2026: Reddit closed its public feeds (see reddit_status.py).
    from reddit_status import reddit_off, closed_probe
    if reddit_off('Armenia Rhetoric'):
        return [], closed_probe()
    out = []
    subs = ['armenia', 'geopolitics', 'europe', 'CredibleDefense']
    ua = REDDIT_USER_AGENT
    probe = {'attempted': 0, 'ok': 0, 'blocked': 0, 'status': {}}
    found_total = 0
    for sub in subs:
        probe['attempted'] += 1
        try:
            url = f'https://www.reddit.com/r/{sub}/new.json?limit=25'
            r = requests.get(
                url,
                headers={'User-Agent': ua, 'Accept': 'application/json'},
                timeout=8
            )
            if r.status_code != 200:
                probe['blocked'] += 1
                probe['status'][sub] = r.status_code
                print(f'[Armenia Reddit] r/{sub}: HTTP {r.status_code}')
                continue
            probe['ok'] += 1
            sub_count = 0
            for child in (r.json().get('data', {}).get('children') or []):
                p = child.get('data', {})
                title = (p.get('title') or '').lower()
                if not any(kw in title for kw in ARMENIA_TOPIC_KEYWORDS):
                    continue
                out.append({
                    'title':       p.get('title', '')[:300],
                    'description': (p.get('selftext') or '')[:400],
                    'url':         f"https://reddit.com{p.get('permalink', '')}",
                    'published':   datetime.fromtimestamp(
                        p.get('created_utc', 0), tz=timezone.utc
                    ).isoformat() if p.get('created_utc') else None,
                    'source':      f'reddit-{sub}',
                    'source_type': 'reddit',
                    'language':    'eng',
                    'score':       p.get('score', 0),
                    'comments':    p.get('num_comments', 0),
                    'weight':      0.65,
                })
                sub_count += 1
            found_total += sub_count
        except Exception as e:
            probe['blocked'] += 1
            probe['status'][sub] = type(e).__name__
            print(f'[Armenia Reddit] r/{sub}: {str(e)[:120]}')
        time.sleep(0.3)
    if probe['ok'] == 0:
        print(f'[Armenia Reddit] NOT SENSED -- 0 of {probe["attempted"]} subreddits '
              f'answered ({probe["status"]}). Missing data, not an absent conversation.')
    else:
        print(f'[Armenia Reddit] Total: {found_total} posts from '
              f'{probe["ok"]}/{probe["attempted"]} subreddits')
    return out, probe


def _fetch_all_articles():
    """Returns (unique_articles, sensing)."""
    articles = []
    sensing = {
        'rss':     {'attempted': 0, 'ok': 0, 'empty': []},
        'gdelt':   {'attempted': 0, 'sensed': 0},
        'newsapi': {'attempted': 0, 'ok': 0},
        'brave':   {'attempted': 0, 'ok': 0},
    }

    for feed in RSS_FEEDS:
        sensing['rss']['attempted'] += 1
        got = _fetch_rss(feed['url'], feed['name'], feed['weight'])
        if got:
            sensing['rss']['ok'] += 1
        else:
            sensing['rss']['empty'].append(feed['name'])
        articles.extend(got)

    # No local sleep: the gateway paces every GDELT call process-wide.
    for lang, queries in GDELT_QUERIES.items():
        for q in queries:
            sensing['gdelt']['attempted'] += 1
            got, sensed = _fetch_gdelt(q, language=lang, days=7)
            if sensed:
                sensing['gdelt']['sensed'] += 1
            articles.extend(got)

    if len(articles) < 30:
        sensing['newsapi']['attempted'] += 1
        got = _fetch_newsapi('armenia', max_records=40)
        if got:
            sensing['newsapi']['ok'] += 1
        articles.extend(got)

    if len(articles) < 15:
        sensing['brave']['attempted'] += 1
        got = _fetch_brave('armenia azerbaijan peace', max_records=20)
        if got:
            sensing['brave']['ok'] += 1
        articles.extend(got)

    seen, unique = set(), []
    for a in articles:
        u = a.get('url')
        if u and u not in seen:
            seen.add(u)
            unique.append(a)
    # Dec 24 2026: old stories never set a level (recency_gate.py, shared with Africa and Asia).
    unique, sensing['recency'] = _ER.fresh(unique, 'Armenia Rhetoric')

    sensing['any_sensed'] = bool(
        sensing['rss']['ok'] or sensing['gdelt']['sensed']
        or sensing['newsapi']['ok'] or sensing['brave']['ok'])
    sensing['degraded'] = (
        sensing['gdelt']['attempted'] > 0
        and sensing['gdelt']['sensed'] == 0) or not sensing['any_sensed']
    return unique, sensing


# ============================================================
# CLASSIFICATION (co-crediting clone -- the Ukraine v1.1 lesson)
# ============================================================

def _score_article_for_actor(article, actor_def):
    # Dec 24 2026 (shared evidence rule): the headline without the publisher's
    # name plus the description and content, matched as whole words. The URL
    # slug is no longer read (its host carried outlet names).
    text = _ER.match_text(article, fields=('description', 'content')).lower()
    if not text.strip():
        return 0
    return sum(1 for kw in actor_def.get('keywords', []) if _ER.phrase_in(kw.lower(), text))


def _classify_articles(articles):
    """Multi-actor co-crediting: best-match actor gets PRIMARY credit
    (counts toward theatre score); any other actor matching >= 2 keywords
    gets a co-credit copy (visible on its card, excluded from score)."""
    CO_CREDIT_MIN = 2
    by_actor = {k: [] for k in ACTORS}
    for art in articles:
        scores = {}
        for actor_key, actor_def in ACTORS.items():
            s = _score_article_for_actor(art, actor_def)
            if s >= 1:
                scores[actor_key] = s
        if not scores:
            continue
        best_actor = max(scores, key=lambda k: scores[k])
        art_copy = dict(art)
        art_copy['actor_score'] = scores[best_actor]
        by_actor[best_actor].append(art_copy)
        for actor_key, s in scores.items():
            if actor_key != best_actor and s >= CO_CREDIT_MIN:
                cc = dict(art)
                cc['actor_score'] = s
                cc['co_credit'] = True
                by_actor[actor_key].append(cc)
    return by_actor


# ============================================================
# THEATRE SCORE + ALERT BANDS
# ============================================================

def _compute_theatre_score(by_actor, articles):
    """Armenia baseline +8: contested post-war implementation period --
    ambient pressure without a war floor.

    ABSENCE CAVEAT (v1.1.0): this is a volume metric. A blind scan scores
    BASELINE and bands 'normal'. The math is UNCHANGED so historical series
    stay comparable; the scan records result['sensing'] instead. azerbaijan_counterparty carries
    weight 0.0 (display-only; the dyad is the Azerbaijan tracker's score)."""
    BASELINE = 8
    actor_weights = {
        'armenian_government':     0.85,
        'opposition_bloc':         0.90,
        'church_state_axis':       0.75,
        'azerbaijan_counterparty': 0.00,   # DISPLAY-ONLY, never scores
        'russia_inbound':          1.00,
        'iran_inbound':            0.90,
        'turkey_normalization':    0.70,
        'us_eu_anchor':            0.75,
    }
    score = BASELINE
    for actor_key, articles_list in by_actor.items():
        weight = actor_weights.get(actor_key, 0.7)
        actor_contribution = min(25, sum(
            a.get('weight', 0.7) for a in articles_list
            if not a.get('co_credit')) * weight)
        score += actor_contribution
    return max(0, min(100, int(score)))


def _alert_level_from_score(score):
    """No war floor: Armenia reads the standard four-band enum."""
    if score >= 80:
        return 'critical'
    elif score >= 60:
        return 'high'
    elif score >= 40:
        return 'elevated'
    else:
        return 'normal'


# ============================================================
# DYAD READ (read, never re-scan)
# ============================================================

def _read_azerbaijan_dyad():
    """Absence-honest read of crosstheater:azerbaijan:fingerprint.
    24h freshness gate. Never invents a dyad read from a cold key."""
    fp = _redis_get(AZ_FINGERPRINT_KEY)
    if not isinstance(fp, dict):
        return {'present': False, 'note': 'Azerbaijan fingerprint not present in Redis'}
    try:
        age_h = (datetime.now(timezone.utc)
                 - datetime.fromisoformat(fp['ts'])).total_seconds() / 3600.0
        if age_h > 24:
            return {'present': False,
                    'note': f'Azerbaijan fingerprint stale ({age_h:.0f}h old)'}
    except Exception:
        return {'present': False, 'note': 'Azerbaijan fingerprint missing timestamp'}
    return {
        'present':     True,
        'level':       fp.get('level', 0),
        'alert_level': fp.get('alert_level', 'unknown'),
        'node_class':  fp.get('node_class', ''),
        'ts':          fp.get('ts'),
        'note':        'Dyad read via Azerbaijan tracker fingerprint (never re-scanned here)',
    }


# ============================================================
# CANONICAL SPOKE EMISSIONS
# ============================================================

# Armenia alert enum -> canonical 0-5 level. No war floor: a contested
# post-war state at baseline reads L1 (ambient contest, not silence).
_SPOKE_LEVEL_BY_ALERT = {
    'normal':   1,
    'elevated': 2,
    'high':     3,
    'critical': 4,
}


def _write_canonical_spoke_fingerprint(result, fingerprints):
    """Emit crosstheater:armenia:fingerprint (hub-agnostic per-country
    schema). Consumed by the Russia wheel's _read_spoke_fingerprints (already
    deployed and listening -- this write is the rim's tenth spoke), the
    Europe BLUF, and future recompute narratives.

    SURFACE-ONLY: no polarity wired into any score. node_class documents the
    taxonomy tier; wiring polarity into scores is a wheel scoping decision.
    Harmonize the node_class string with Azerbaijan's emission if they
    differ (one-line change)."""
    alert = result.get('alert_level', 'normal')
    level = _SPOKE_LEVEL_BY_ALERT.get(alert, 1)
    dt = result.get('diplomatic_track') or {}
    fingerprint = {
        'ts':          datetime.now(timezone.utc).isoformat(),
        'country':     'armenia',
        'node_class':  'friction_drift',   # Russia-wheel taxonomy: Friction / drift-away tier
        'level':       level,
        'score':       result.get('theatre_score', 0),
        'alert_level': alert,

        # -- Diplomatic slice (Ukraine off-ramp schema, treaty edition) --
        'diplomatic': {
            'off_ramp_maturity':    result.get('de_escalation_maturity', 'none'),
            'green_lines_active':   (result.get('green_lines') or {}).get('active_count', 0),
            'contradiction_active': result.get('contradiction_active', False),
            'diplomatic_max_raw':   dt.get('score', 0),
        },

        # -- Armenia-specific slices (interpreter-supplied) --
        'westward_drift': fingerprints.get('westward_drift', {}),
        'tripp_corridor': fingerprints.get('tripp_corridor', {}),
        'iran_facing':    fingerprints.get('iran_facing', {}),
        'russia_pressure': fingerprints.get('russia_pressure', {}),
    }
    try:
        _redis_set(SPOKE_KEY_CANONICAL, fingerprint)
        print('[Armenia Rhetoric] Canonical spoke fingerprint written '
              '(crosstheater:armenia:fingerprint) -- the rim gains its tenth spoke')
    except Exception as e:
        print(f'[Armenia Rhetoric] Canonical fingerprint write failed: {e}')


def _write_turkey_spoke(fingerprints):
    """Emit spoke:turkey:armenia for the Turkey wheel's GPI recompute.
    Schema from the reader: level / relationship / top_signal. The
    relationship polarity is DYNAMIC (friction baseline, alignment when the
    normalization vector warms) -- the read lives in the polarity."""
    ts = fingerprints.get('turkey_spoke') or {}
    if not ts:
        return
    payload = {
        'ts':           datetime.now(timezone.utc).isoformat(),
        'country':      'armenia',
        'level':        ts.get('level', 0),
        'relationship': ts.get('relationship', 'friction'),
        'top_signal':   ts.get('top_signal', ''),
    }
    try:
        _redis_set_ex(SPOKE_KEY_TURKEY, payload, SPOKE_TTL)
        print(f"[Armenia Rhetoric] Turkey spoke written (spoke:turkey:armenia, "
              f"relationship={payload['relationship']})")
    except Exception as e:
        print(f'[Armenia Rhetoric] Turkey spoke write failed: {e}')


def _write_hub_spokes(result):
    """v1.2.0 -- spoke:{hub}:armenia for Russia, Iran and the US (Turkey keeps
    its own writer above for schema continuity). 30h TTL."""
    now_iso = datetime.now(timezone.utc).isoformat()
    for hub, sp in (result.get('spokes') or {}).items():
        if hub in ('turkey', 'us') or hub not in SPOKE_HUBS:  # the US line is written at the top of the scan (us_spoke_countries.py)
            continue
        payload = dict(sp)
        payload.update({'ts': now_iso, 'spoke': 'armenia', 'country': 'armenia', 'hub': hub,
                        'thin_read': bool(result.get('thin_read')),
                        'top_indicator': result.get('top_indicator', ''),
                        'source': 'rhetoric_tracker_armenia', 'version': TRACKER_VERSION})
        if _redis_set_ex(f'spoke:{hub}:armenia', payload, SPOKE_TTL):
            print(f"[Armenia Rhetoric] spoke:{hub}:armenia L{payload.get('level', 0)}")


# ============================================================
# MAIN SCAN
# ============================================================

def run_armenia_rhetoric_scan(force=False):
    if force and time.time() - _last_force['ts'] < FORCE_MIN_INTERVAL:
        force = False          # rate limit: serve the cache instead of a new scan
    if force:
        _last_force['ts'] = time.time()
    if not force:
        cached = _redis_get(REDIS_KEY_LATEST)
        if cached and cached.get('cached_at'):
            try:
                cached_at = datetime.fromisoformat(cached['cached_at'])
                age = (datetime.now(timezone.utc) - cached_at).total_seconds()
                if age < REFRESH_INTERVAL_SEC:
                    cached['cache_status'] = 'hit'
                    return cached
            except Exception:
                pass

    print('[Armenia Rhetoric] Starting fresh scan...')
    started = time.time()

    articles, sensing = _fetch_all_articles()
    # Dec 24 2026: the US line, from the articles above (us_spokes.py, shared). No fetch of its own.
    try:
        import us_spoke_countries
        us_spoke_countries.run('armenia', articles)
    except Exception as _us_err:
        print(f"[US spokes] armenia skipped: {str(_us_err)[:80]}")
    print(f'[Armenia Rhetoric] Articles: {len(articles)} '
          f'(RSS {sensing["rss"]["ok"]}/{sensing["rss"]["attempted"]}, '
          f'GDELT {sensing["gdelt"]["sensed"]}/{sensing["gdelt"]["attempted"]} sensed)')
    if sensing['rss']['empty']:
        print(f'[Armenia Rhetoric] Feeds returning nothing: '
              f'{", ".join(sensing["rss"]["empty"])}')
    if not sensing['any_sensed']:
        print('[Armenia Rhetoric] BLIND -- no source family answered. The score '
              'below is the BASELINE FLOOR, not a measurement of a calm Caucasus.')
    elif sensing['degraded']:
        print('[Armenia Rhetoric] DEGRADED -- GDELT contributed nothing this scan.')

    reddit_signals, reddit_probe = _fetch_reddit()
    sensing['reddit'] = reddit_probe

    by_actor = _classify_articles(articles)
    actor_summaries = {}
    for actor_key, actor_articles in by_actor.items():
        actor_def = ACTORS[actor_key]
        actor_summaries[actor_key] = {
            'name':          actor_def['name'],
            'flag':          actor_def['flag'],
            'icon':          actor_def['icon'],
            'color':         actor_def['color'],
            'role':          actor_def['role'],
            'description':   actor_def['description'],
            'article_count': len(actor_articles),
            'top_articles':  actor_articles[:5],
            'display_only':  actor_key == 'azerbaijan_counterparty',
        }

    score = _compute_theatre_score(by_actor, articles)
    alert = _alert_level_from_score(score)
    # Dec 24 2026, the shared evidence rule: theatre_score is article volume,
    # and volume alone stops at L2 ('elevated'). 'high' and 'critical' now come
    # only from the structural-breach floor below (a red line BREACHED on 2+
    # outlets this week) or the shared level gate. The volume word is kept.
    alert_volume = alert
    if alert in ('high', 'critical'):
        alert = 'elevated'

    articles_en = [a for a in articles if a.get('language', 'eng') in ('eng', None)]
    articles_hy = [a for a in articles if a.get('language') == 'hye']
    articles_ru = [a for a in articles if a.get('language') == 'rus']

    scan_data = {
        'articles_en':    articles_en,
        'articles_hy':    articles_hy,
        'articles_ru':    articles_ru,
        'reddit_signals': reddit_signals,
        'by_actor':       by_actor,
        'actor_summaries': actor_summaries,
        'theatre_score':  score,
        'alert_level':    alert,
        'sensing':        sensing,
    }

    interpretation = interpret_signals(scan_data)

    # -- Constitutional-crisis band floor (port of the Ukraine strategic-
    #    strike floor, Jun 18 2026 pattern). theatre_score is pure article
    #    volume, so a BREACHED Treaty Collapse or Constitutional Crisis red
    #    line can sit at 'normal' on volume alone -- which buries it in the
    #    GPI rollup. Floor the band so a genuine breach reads at least
    #    'high' ('critical' when two or more stack). Floors only, never
    #    lowers. Convergence-safe: re-bands an already-breached red line,
    #    invents no signal.
    _rl_triggered = (interpretation.get('red_lines') or {}).get('triggered') or []
    _structural_breaches = sum(
        1 for _rl in _rl_triggered
        if _rl.get('status') == 'BREACHED'
        and _rl.get('id') in ('treaty_collapse', 'constitutional_crisis',
                              'corridor_by_force',
                              # Dec 24 2026: shooting on the border, BREACHED
                              # on 2+ outlets this week, is the kinetic path
                              # to L3+ now that volume alone stops at L2.
                              'border_kinetic')
    )
    _BAND_RANK = {'normal': 0, 'elevated': 1, 'high': 2, 'critical': 3}
    if _structural_breaches >= 2:
        score = max(score, 70)
        if _BAND_RANK['critical'] > _BAND_RANK.get(alert, 0):
            alert = 'critical'
    elif _structural_breaches >= 1:
        score = max(score, 55)
        if _BAND_RANK['high'] > _BAND_RANK.get(alert, 0):
            alert = 'high'
    if _structural_breaches >= 1:
        print(f'[Armenia Rhetoric] Structural-breach floor applied: '
              f'{_structural_breaches} breach(es) -> band {alert}, score {score}')

    # -- Off-ramp maturity (Ukraine Slice-4 schema, treaty edition) so the
    #    conflict-repricing detector and the GPI read Armenia the same way
    #    they read Iran and Ukraine. Convergence framing: reports that a
    #    treaty track is present and how mature -- never predicts signature.
    _dt = interpretation.get('diplomatic_track') or {}
    _scenario = _dt.get('scenario', 'No Active Track')
    _MATURITY_BY_SCENARIO = {
        'No Active Track':             'none',
        'Track Contested':             'none',
        'Tentative Treaty Signals':    'framework',
        'Active Treaty Track':         'framework',
        'Signature Window Conditions': 'signed',
    }
    _offramp_maturity = _MATURITY_BY_SCENARIO.get(_scenario, 'none')
    _negator_hits = _dt.get('negator_hits', 0)
    _contradiction_flags = []
    if _offramp_maturity != 'none':
        if _structural_breaches >= 1:
            _contradiction_flags.append('structural_breach_during_track')
        if _negator_hits >= 1:
            _contradiction_flags.append('treaty_rejected_language')
    _contradiction_active = bool(_contradiction_flags)

    dyad_read = _read_azerbaijan_dyad()

    elapsed = round(time.time() - started, 1)
    result = {
        'theatre':           'armenia',
        'flag':              '\U0001f1e6\U0001f1f2',
        'display_name':      'Armenia',
        'theatre_score':     score,
        'alert_level':       alert,
        'pressure_score':    score,
        'tracker_version':   TRACKER_VERSION,
        # Absence-honest sensing record. any_sensed=False means nothing
        # answered, and theatre_score is then the baseline floor, not an
        # observation.
        'sensing':           sensing,
        'sensing_degraded':  bool(sensing.get('degraded')),
        'any_source_sensed': bool(sensing.get('any_sensed')),
        'cached_at':         datetime.now(timezone.utc).isoformat(),
        'scan_duration_sec': elapsed,
        'cache_status':      'fresh',
        'total_articles':    len(articles),
        'articles_by_source': {
            'rss':     sum(1 for a in articles if a.get('source_type') == 'rss'),
            'gdelt':   sum(1 for a in articles if a.get('source_type') == 'gdelt'),
            'newsapi': sum(1 for a in articles if a.get('source_type') == 'newsapi'),
            'brave':   sum(1 for a in articles if a.get('source_type') == 'brave'),
        },
        'reddit_count':      len(reddit_signals),
        'articles_en':       articles_en,
        'articles_hy':       articles_hy,
        'articles_ru':       articles_ru,
        'actor_summaries':   actor_summaries,
        'so_what':           interpretation.get('so_what'),
        'top_signals':       interpretation.get('top_signals') or [],
        'red_lines':         interpretation.get('red_lines'),
        'green_lines':       interpretation.get('green_lines'),
        'diplomatic_track':  interpretation.get('diplomatic_track'),
        # -- Armenia vector payloads --
        'tripp_corridor':       interpretation.get('tripp_corridor'),
        'russia_pressure':      interpretation.get('russia_pressure'),
        'westward_drift':       interpretation.get('westward_drift'),
        'iran_buffer':          interpretation.get('iran_buffer'),
        'turkey_normalization': interpretation.get('turkey_normalization'),
        'referendum_clock':     interpretation.get('referendum_clock'),
        'rumint':               interpretation.get('rumint'),
        'dyad_read':            dyad_read,
        # -- v1.2.0: the one line, the under-read flag, tracks and the four wheels --
        'top_indicator':        interpretation.get('top_indicator'),
        'thin_read':            interpretation.get('thin_read'),
        'corpus_health':        interpretation.get('corpus_health'),
        'peace_track':          interpretation.get('peace_track'),
        'lever_track':          interpretation.get('lever_track'),
        'spokes':               interpretation.get('spokes'),
        # -- Off-ramp fingerprint (Iran/Ukraine schema) --
        'de_escalation_maturity': _offramp_maturity,
        'contradiction_active':   _contradiction_active,
        'contradiction_flags':    _contradiction_flags,
        'diplomatic_max_raw':     _dt.get('score', 0),
        'cross_theater_fingerprints': interpretation.get('cross_theater_fingerprints'),
        'composite_modifier':  interpretation.get('composite_modifier', 0),
        'interpreter_version': interpretation.get('interpreter_version'),
        'disclaimer':          interpretation.get('disclaimer'),
    }

    result['alert_level_volume'] = alert_volume   # Dec 24 2026: the uncapped volume word, for the record
    # Dec 23 2026: numeric platform level (L0-L6) and the shared level rule
    # (level_gate.py), before the cache and fingerprint writes. The word ->
    # number map is this tracker's own _SPOKE_LEVEL_BY_ALERT, so the number
    # matches what crosstheater:armenia:fingerprint already publishes. If the
    # gate holds the level, the word follows it (the fingerprint reads the word).
    result['theatre_level'] = _SPOKE_LEVEL_BY_ALERT.get(result['alert_level'], 1)
    try:
        import level_gate
        result['theatre_label'] = level_gate.PLATFORM_LADDER[result['theatre_level']][0]
        _platform = {k: {'label': v[0]} for k, v in level_gate.PLATFORM_LADDER.items()}
        result = level_gate.apply(result, 'armenia', ladder=_platform, articles=articles)
        _lv = int(result['theatre_level'])
        if _lv != _SPOKE_LEVEL_BY_ALERT.get(result['alert_level']):
            result['alert_level'] = ('critical' if _lv >= 4 else 'high' if _lv == 3
                                     else 'elevated' if _lv == 2 else 'normal')
        alert = result['alert_level']
    except Exception as _lg_err:
        print(f'[Armenia Rhetoric] level gate skipped: {str(_lg_err)[:80]}')

    _redis_set(REDIS_KEY_LATEST, result)
    fps = interpretation.get('cross_theater_fingerprints') or {}
    _write_canonical_spoke_fingerprint(result, fps)   # Russia wheel: tenth spoke
    _write_turkey_spoke(fps)                          # Turkey wheel: periphery join
    _write_hub_spokes(result)                         # v1.2.0: Russia / Iran / US wheels
    _redis_lpush_trim(REDIS_KEY_HISTORY, {
        'cached_at':     result['cached_at'],
        'theatre_score': result['theatre_score'],
        'alert_level':   result['alert_level'],
        'top_signals':   result['top_signals'][:5],
        'top_indicator': result.get('top_indicator'),
        'spoke_levels':  {h: (s or {}).get('level', 0) for h, s in (result.get('spokes') or {}).items()},
    })

    print(f'[Armenia Rhetoric] Scan complete: score={score}, alert={alert}, '
          f'articles={len(articles)}, elapsed={elapsed}s')
    return result


# ============================================================
# BACKGROUND REFRESH (cross-worker Redis lock: only the lock-owning
# worker scans; the other sleeps and retries next cycle)
# ============================================================

def _background_refresh():
    time.sleep(150)
    while True:
        try:
            import scan_turn                 # Dec 31 2026: a taken lock no longer skips a cycle
            def _scan():
                with _scan_lock:
                    run_armenia_rhetoric_scan(force=True)
            scan_turn.run('rhetoric_tracker_armenia', _scan)
        except Exception as e:
            print(f'[Armenia Rhetoric] Background error: {str(e)[:120]}')
        time.sleep(REFRESH_INTERVAL_SEC)


def start_background_refresh():
    t = threading.Thread(target=_background_refresh, daemon=True)
    t.start()
    print('[Armenia Rhetoric] Background refresh thread started (6h cycle, cross-worker lock)')


# ============================================================
# ENDPOINT REGISTRATION
# ============================================================

def register_armenia_rhetoric_endpoints(app):
    @app.route('/api/rhetoric/armenia', methods=['GET'])
    def api_rhetoric_armenia():
        try:
            force = request.args.get('force', 'false').lower() == 'true'
            data = run_armenia_rhetoric_scan(force=force)
            return jsonify(data)
        except Exception as e:
            return jsonify({
                'success': False,
                'error':   str(e)[:200],
                'theatre': 'armenia',
            }), 500

    @app.route('/api/rhetoric/armenia/summary', methods=['GET'])
    def api_rhetoric_armenia_summary():
        try:
            d = run_armenia_rhetoric_scan(force=False)
            return jsonify({
                'theatre':          'armenia',
                'flag':             '\U0001f1e6\U0001f1f2',
                'display_name':     'Armenia',
                'theatre_score':    d.get('theatre_score', 0),
                'alert_level':      d.get('alert_level', 'normal'),
                'top_signals':      (d.get('top_signals') or [])[:3],
                'so_what_scenario': (d.get('so_what') or {}).get('scenario'),
                'top_indicator':    d.get('top_indicator'),
                'thin_read':        d.get('thin_read'),
                'peace_track':      (d.get('peace_track') or {}).get('status'),
                'lever_track':      (d.get('lever_track') or {}).get('status'),
                'spokes':           {h: {'level': s.get('level', 0), 'node_class': s.get('node_class'),
                                         'top_signal': s.get('top_signal', '')}
                                     for h, s in (d.get('spokes') or {}).items()},
                'tracker_version':  d.get('tracker_version'),
                'cached_at':        d.get('cached_at'),
            })
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)[:200]}), 500

    @app.route('/api/rhetoric/armenia/history', methods=['GET'])
    def api_rhetoric_armenia_history():
        if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
            return jsonify({'success': False, 'error': 'Redis not configured', 'history': []})
        try:
            limit = min(int(request.args.get('limit', 30)), 120)
            r = requests.get(
                f'{UPSTASH_REDIS_URL}/lrange/{REDIS_KEY_HISTORY}/0/{limit-1}',
                headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
                timeout=8
            )
            raw = (r.json().get('result') or []) if r.status_code == 200 else []
            history = []
            for item in raw:
                try:
                    e = json.loads(item)
                    if isinstance(e, dict) and set(e) == {'value'} and isinstance(e['value'], str):
                        e = json.loads(e['value'])     # legacy path-form wrapper
                    history.append(e)
                except Exception:
                    pass
            history.reverse()        # LPUSH stores newest first; charts want oldest -> newest
            return jsonify({
                'success': True,
                'theatre': 'armenia',
                'count':   len(history),
                'history': history,
            })
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)[:200], 'history': []}), 500

    print('[Armenia Rhetoric] Endpoints registered: /api/rhetoric/armenia, /summary, /history')
