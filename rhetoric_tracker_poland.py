"""
═══════════════════════════════════════════════════════════════════════
  ASIFAH ANALYTICS — POLAND CONSENSUS TRACKER
  rhetoric_tracker_poland.py  ·  v1.2.0 (Nov 3 2026; v1.1.0 Oct 4 2026)  ·  Europe backend
  v1.2.0: hands the interpreter its sensing record + article count (thin-read
  honesty) and carries the co-occurrence report on the payload.
═══════════════════════════════════════════════════════════════════════

Poland has been in NATO since MARCH 1999. It is not a recent accession, it is
not a buffer, and it is not drifting. Nobody is flipping Poland and Moscow
knows it -- so Moscow is not trying.

Russia is trying to make Poland's support for Ukraine TOO EXPENSIVE TO SUSTAIN.
Below the threshold of war. Indefinitely. Defence24 calls it "Phase 0."

Poland is not the buffer. POLAND IS THE SPINE -- the main logistical hub for
aid to Kyiv since 2022, which is precisely when the hybrid-attack tempo spiked.
That is not a coincidence; that is a target set.

So this tracker does not ask "is Poland drifting." It asks:

    IS THE CONSENSUS HOLDING, AND AT WHAT RATE IS IT BEING SPENT?

Same instrument family as Kazakhstan's hedging-integrity index. Opposite
question. Node class on the Russia wheel: `inbound_target` -- and unlike
Kazakhstan's China spoke, THIS one has a reader already waiting.

WHAT IT READS (all server-side, all absence-honest)
  - Refugee tracker  -> /api/europe/refugees/poland. NOT a humanitarian sensor
    on this page: it is the AMMUNITION STOCKPILE for the wedge. ~1M Ukrainians
    hosted for four years without incident -- the count is inert. What matters
    is whether the RHETORIC ABOUT the count is heating up. The count is the
    dial; the rhetoric is the signal.
  - Financial pulse  -> the attrition tile (debt-financed defence spending).
  - Commodity proxy  -> the grain-blockade convergence, where the commodity IS
    the weapon: Ukrainian grain transits Poland, Polish farmers blockade over
    it, and the blockade severs the corridor AND widens the wedge in one motion.
  - Tempo baseline   -> mode='tape' (Russia never claims; measure the tape).

WHAT IT WRITES
  - rhetoric:poland:latest / :history
  - spoke:russia:poland              (v1.3.0, node_class: inbound_target, 30h TTL)
  - crosstheater:poland:fingerprint  (node_class: inbound_target)

v1.3.0 (Dec 23 2026) -- POLAND JOINS THE RUSSIA WHEEL
  Poland wrote only a hub-agnostic fingerprint with no Russia marker, so
  spoke_wheel_reader never put it on the Russia wheel and the GPI never saw
  it. Its `level` was also the 0-100 theatre score, which the reader clamps
  to 5: any busy week would have shown L5 on volume alone. Now:
    * spoke:russia:poland is written every scan by russia_front_spokes, with
      the house gate (volume tops out at L2; L3 needs drones/missiles on 2+
      outlets or two converging threads; cap L4), a sourced top_signal and a
      reader-facing `why`.
    * the fingerprint carries hub='russia' and the gated level, not the score.
    * new actor `airspace_strikes` and three GDELT queries for drones,
      missiles and Suwalki/Kaliningrad -- the tracker never read them, though
      three Kh-101 missiles came down in Poland on Nov 20 2026.
  - tempo:poland:counts:{date}       (attack / attribution / amplification)

v1.1.0 (Oct 4 2026) -- SOURCE DISCIPLINE PASS
  1. GDELT routes through gdelt_gateway, and is no longer run inside the
     thread pool. Seven GDELT queries were being fired in parallel from an
     8-worker pool alongside nine RSS fetches -- the stampede the gateway
     exists to prevent. The gateway serialises them anyway, so parallelism
     bought nothing and would have let blocked GDELT threads starve the RSS
     fetches of worker slots. RSS stays parallel, where it genuinely helps.
  2. The backend no longer calls ITSELF over its own public URL. The Oct 4
     log carried:
         [Poland Rhetoric] Financial read failed (non-fatal):
         HTTPSConnectionPool(host='asifa-europe-backend.onrender.com', ...)
     That is this process making an HTTPS round trip out to Render's edge and
     back to itself -- which cannot work during boot, before the port is
     bound, which is exactly when it was failing. Commodity now reads the
     proxy IN-PROCESS (the pattern Kazakhstan and Moldova already use); the
     refugee and financial reads go to loopback first and fall back to the
     public URL only if loopback is unavailable.
  3. Reddit User-Agent is honest and descriptive, and failures are COUNTED.
     The old code sent a Chrome 124 impersonation and did a bare `continue`
     on any non-200 -- no print, no counter. Reddit could have been refusing
     all five subreddits for months and the log would have read "0 posts".
  4. Absence-honest sensing block alongside the existing corpus_health.
"""

import os
import re
import json
import time
import threading
import requests
import feedparser
import evidence_rules as _ER   # Dec 24 2026: fresh news, whole words, two outlets (shared rules)
from europe_feeds import one_name   # Jan 1 2027: one outlet, one name
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

TRACKER_VERSION = '1.5.0'   # Jan 1 2027: Polsat News replaces BBC Europe; Polish headlines read; a refused feed is logged | 1.4.0 Dec 24 2026: only this week's news; whole words without the publisher's name; actor volume stops at L2 | 1.3.0 Dec 23 2026: joins the Russia wheel (spoke:russia:poland, gated level) + drones/missiles actor | 1.2.0 Nov 3 2026: co-occurrence matcher + thin-read honesty

TRACKER_USER_AGENT = (f'AsifahAnalytics-Europe-Poland/{TRACKER_VERSION} '
                      f'(OSINT monitoring tool; +https://asifahanalytics.com)')
REDDIT_USER_AGENT = TRACKER_USER_AGENT

try:
    from gdelt_gateway import gdelt_fetch_probed as _gw_fetch_probed
    GDELT_GATEWAY = True
except ImportError:
    GDELT_GATEWAY = False
    print('[Poland GDELT] gdelt_gateway unavailable -- direct calls (unpaced)')

# Commodity proxy, read IN-PROCESS -- same pattern as Kazakhstan and Moldova.
try:
    from commodity_proxy_europe import get_commodity_data as _get_commodity_data
    COMMODITY_PROXY_AVAILABLE = True
except ImportError:
    COMMODITY_PROXY_AVAILABLE = False
    _get_commodity_data = None
    print('[Poland Rhetoric] Commodity proxy unavailable -- will try HTTP fallback')

UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN')
NEWSAPI_KEY         = os.environ.get('NEWSAPI_KEY')
BRAVE_API_KEY       = os.environ.get('BRAVE_API_KEY')

EUROPE_BACKEND = 'https://asifa-europe-backend.onrender.com'
ME_BACKEND     = os.environ.get('ME_BACKEND_URL', 'https://asifah-backend.onrender.com')

# Loopback to our OWN process. Reaching our own endpoints via EUROPE_BACKEND
# meant a DNS lookup, a TLS handshake and a round trip out to Render's edge
# and back -- and it fails outright during boot, before the port is bound.
_LOCAL_BASE = f"http://127.0.0.1:{os.environ.get('PORT', '10000')}"


def _self_get(path, timeout=10):
    """GET one of our own endpoints: loopback first, public URL as fallback.

    Returns the parsed JSON or None. Never raises -- every caller treats a
    missing read as absence, not as an error worth failing a scan over.
    """
    for base, label in ((_LOCAL_BASE, 'loopback'), (EUROPE_BACKEND, 'public')):
        try:
            r = requests.get(f'{base}{path}', timeout=timeout,
                             headers={'User-Agent': TRACKER_USER_AGENT})
            if r.ok:
                return r.json()
            print(f'[Poland Rhetoric] {path} via {label}: HTTP {r.status_code}')
        except Exception as e:
            print(f'[Poland Rhetoric] {path} via {label} failed (non-fatal): '
                  f'{type(e).__name__}')
    return None

REDIS_KEY_LATEST  = 'rhetoric:poland:latest'
REDIS_KEY_HISTORY = 'rhetoric:poland:history'
CACHE_TTL         = 12 * 3600
SCAN_LOCK_KEY     = 'lock:poland:rhetoric:scan'

# ── Interpreter (soft import) ──
try:
    from poland_signal_interpreter import interpret_signals as _poland_interpret
    _INTERPRETER_AVAILABLE = True
    print('[Poland Rhetoric] ✅ Signal interpreter loaded')
except ImportError as e:
    _INTERPRETER_AVAILABLE = False
    _poland_interpret = None
    print(f'[Poland Rhetoric] ⚠️ Interpreter not available: {e}')

# ── Tempo baseline (soft import) ──
# mode='tape': Russia NEVER claims its hybrid operations in Poland. There is no
# claiming actor to fall silent, so "actor silence" would measure nothing. We
# measure the TAPE instead: attack tempo, Polish attribution tempo, and
# amplification tempo, each against its own baseline.
try:
    from tempo_baseline import emit_counts as _tempo_emit, read_baseline as _tempo_read
    TEMPO_AVAILABLE = True
except ImportError:
    TEMPO_AVAILABLE = False
    _tempo_emit = None
    _tempo_read = None

# ── Telegram / Bluesky (soft imports) ──
try:
    from telegram_signals_europe import fetch_poland_telegram_signals
    TELEGRAM_AVAILABLE = True
except ImportError:
    TELEGRAM_AVAILABLE = False
    fetch_poland_telegram_signals = None

try:
    from bluesky_signals_europe import fetch_bluesky_for_target
    BLUESKY_AVAILABLE = True
except ImportError:
    BLUESKY_AVAILABLE = False
    fetch_bluesky_for_target = None


# ════════════════════════════════════════════════════════════
# SOURCES
# ════════════════════════════════════════════════════════════

RSS_FEEDS = [
    ('https://notesfrompoland.com/feed/',                     'Notes from Poland',  0.95),
    # Dec 21 2026: old /399/7975/Rss path dead; Polskie Radio's English 'News from Poland' feed
    ('https://polskieradio.pl/Podcast/101bcbbb-d367-428e-b3e5-29843580150e', 'Polskie Radio',      0.90),
    # Dec 21 2026: TVP World has no RSS since its relaunch; Google News lane instead
    ('https://news.google.com/rss/search?q=site:tvpworld.com&hl=en&gl=US&ceid=US:en', 'TVP World',          0.85),
    ('https://www.defence24.com/rss',                         'Defence24',          1.00),
    # Dec 21 2026: the politics section feed is gone; the main feed works from the server
    ('https://www.euractiv.com/feed/',                        'Euractiv',           0.85),
    ('https://www.osw.waw.pl/en/rss.xml',                     'OSW (Centre for Eastern Studies)', 1.00),
    ('https://news.google.com/rss/search?q=site:kyivindependent.com&hl=en&gl=US&ceid=US:en',                     'Kyiv Independent',   0.80),
    # Dec 21 2026: RFE/RL answers the server with 429/503 and the old feed id; Google News lane
    ('https://news.google.com/rss/search?q=site:rferl.org+poland&hl=en&gl=US&ceid=US:en', 'RFE/RL',             0.90),
    # Jan 1 2027: BBC Europe gave this page nothing after Nov 24. Polsat News is a
    # private Polish broadcaster; this is its Poland section, in Polish.
    ('https://www.polsatnews.pl/rss/polska.xml',              'Polsat News',        0.80),
]
# Feeds written in Polish: read deeper, keep only the subjects this page watches
# (_POLISH_TOPIC_RX), and file the stories under 'pol'.
POLISH_FEEDS = ('Polsat News',)
POLISH_FEED_ITEMS = 50
# In a Polish newsroom "wojsko" is Poland's own army and "granica" any border, so
# these stories light only the Russia threads whose words cannot mean home news.
POLISH_FEED_THREADS = ('kinetic', 'sabotage')

# GDELT: pol = Polish (sourcelang code)
GDELT_QUERIES = [
    ('Poland sabotage Russia',            'eng'),
    ('Poland hybrid attack',              'eng'),
    ('Poland Ukraine tensions',           'eng'),
    ('Poland Belarus border',             'eng'),
    ('Polska sabota\u017c Rosja',         'pol'),
    ('Polska Ukraina napi\u0119cia',      'pol'),
    ('Rosja dywersja Polska',             'pol'),
    # v1.3.0: the kinetic edge (one OR-query per language keeps the GDELT load small)
    ('(drone OR missile) Poland airspace Russia',          'eng'),
    ('(Suwalki OR Kaliningrad) Poland Russia',             'eng'),
    ('(dron OR rakieta) Polska przestrze\u0144 powietrzna', 'pol'),
]

REDDIT_SUBREDDITS = ['poland', 'europe', 'CredibleDefense', 'geopolitics', 'ukraine']


# ════════════════════════════════════════════════════════════
# ACTORS — 7
# ════════════════════════════════════════════════════════════

ACTORS = {
    'polish_government': {
        'name': 'Polish Government (Tusk)', 'flag': '\U0001f1f5\U0001f1f1', 'icon': '\U0001f3db\ufe0f',
        'color': '#0ea5e9', 'weight': 1.0,
        'role': 'Tusk cabinet, MFA (Sikorski), MoD, Siemoniak (special services)',
        'keywords': [
            'donald tusk', 'tusk government', 'polish prime minister',
            'radoslaw sikorski', 'sikorski', 'polish foreign ministry',
            'tomasz siemoniak', 'siemoniak', 'polish ministry of defence',
            'kosiniak-kamysz', 'polish cabinet', 'polish government says',
            'warsaw government', 'polish mfa',
            # Jan 1 2027: Polish headlines
            'donalda tuska', 'premier tusk', 'msz', 'sikorskiego',
        ],
    },
    'polish_presidency': {
        'name': 'Presidency (Nawrocki)', 'flag': '\U0001f1f5\U0001f1f1', 'icon': '\U0001f451',
        'color': '#f59e0b', 'weight': 1.0,
        'role': 'President Nawrocki — the cohabitation counterparty. THE OPENING.',
        'keywords': [
            'karol nawrocki', 'nawrocki', 'polish president', 'presidential veto poland',
            'president vetoes', 'presidential palace warsaw', 'nawrocki zelensky',
            'stripped honour zelensky', 'order of the white eagle',
            'prezydent nawrocki', 'nawrockiego',
        ],
    },
    'security_services': {
        'name': 'Security Services (ABW/SKW)', 'flag': '\U0001f6e1\ufe0f', 'icon': '\U0001f575\ufe0f',
        'color': '#22c55e', 'weight': 1.1,
        'role': 'ABW, SKW, Border Guard — the ATTRIBUTION voice. Naming Russia in public is resilience, not damage.',
        'keywords': [
            'abw', 'internal security agency poland', 'polish counterintelligence',
            'skw', 'polish border guard', 'straz graniczna', 'jacek dobrzynski',
            'polish special services', 'polish intelligence', 'saboteur arrested poland',
            'detained on suspicion of espionage poland', 'spy ring poland',
            'agencja bezpiecze\u0144stwa wewn\u0119trznego',
            'kontrwywiad', 'stra\u017c graniczna', 'stra\u017cy granicznej',
        ],
    },
    'russian_pressure': {
        'name': 'Russian Pressure (inbound)', 'flag': '\U0001f1f7\U0001f1fa', 'icon': '\u2694\ufe0f',
        'color': '#ef4444', 'weight': 1.2,
        'role': 'The campaign itself — sabotage, cyber, disinformation. Never claimed.',
        'keywords': [
            'russian sabotage poland', 'kremlin poland', 'gru poland',
            'russian intelligence poland', 'commissioned by russian services',
            'russian disinformation poland', 'doppelganger', 'matryoshka operation',
            'disposable agents', 'russia hybrid war poland', 'moscow poland',
            'russian trolls poland', 'kremlin-linked poland',
            'dzia\u0142ania rosji', 'rosyjskie s\u0142u\u017cby', 'rosyjskich s\u0142u\u017cb',
            'rosyjski sabota\u017c', 'rosyjska dywersja', 'wojna hybrydowa',
        ],
    },
    'belarus_vector': {
        'name': 'Belarus Vector', 'flag': '\U0001f1e7\U0001f1fe', 'icon': '\U0001f6a7',
        'color': '#f97316', 'weight': 1.0,
        'role': 'Lukashenko border lever — instrumentalized migration. The flow IS the weapon.',
        'keywords': [
            'lukashenko', 'belarus border poland', 'belarusian border', 'minsk poland',
            'migrant crisis belarus', 'border tunnel belarus', 'belarusian intelligence',
            'weaponized migration', 'instrumentalized migration',
            'granica z bia\u0142orusi\u0105', 'granicy z bia\u0142orusi\u0105', '\u0142ukaszenk',
        ],
    },
    'ukraine_relations': {
        'name': 'Ukraine Relations', 'flag': '\U0001f1fa\U0001f1e6', 'icon': '\U0001fa78',
        'color': '#a855f7', 'weight': 1.1,
        'role': 'The wedge. Volhynia memory, grain, refugees — the fracture line Moscow found.',
        'keywords': [
            'poland ukraine relations', 'volhynia', 'wolyn', 'upa', 'bandera',
            'ukrainian grain poland', 'farmers protest poland', 'border blockade poland',
            'ukrainian refugees poland', 'refugee benefits poland', 'zelensky poland',
            'polish ukrainian tensions', 'exhumation ukraine poland',
            'wo\u0142y\u0144',
        ],
    },
    # v1.3.0 Dec 23 2026: the kinetic edge of the campaign. Missiles and drones
    # straying (or sent) into Polish airspace, and the Suwalki / Kaliningrad /
    # Baltic flank. The tracker had no word for any of it.
    'airspace_strikes': {
        'name': 'Drones, Missiles & the Baltic Flank', 'flag': '\U0001f1f7\U0001f1fa', 'icon': '\U0001f6e9\ufe0f',
        'color': '#dc2626', 'weight': 1.2,
        'role': 'Russian drones and missiles in Polish airspace, jets scrambled, Suwalki and Kaliningrad pressure.',
        'keywords': [
            'drone poland', 'drones poland', 'polish airspace', 'airspace violation',
            'drone incursion', 'missile poland', 'kh-101', 'shahed', 'geran',
            'jets scrambled', 'scrambled jets', 'shot down over poland', 'fell in poland',
            'suwalki', 'suwa\u0142ki', 'kaliningrad', 'baltic flank',
            'naruszenie przestrzeni powietrznej', 'przestrze\u0144 powietrzn', 'dron', 'rakieta',
            'zestrzelenie', 'obwód kaliningradzki',
            'drona', 'drony', 'dronem', 'dron\u00f3w', 'rakiety', 'przestrzeni powietrznej',
        ],
    },
    'nato_anchor': {
        'name': 'NATO Anchor', 'flag': '\U0001f6e1\ufe0f', 'icon': '\U0001f91d',
        'color': '#38bdf8', 'weight': 0.9,
        'role': 'Allied posture, US presence, Article 5 credibility. The thing that is NOT drifting.',
        'keywords': [
            'nato poland', 'us troops poland', 'article 5', 'article 4 poland',
            'nato eastern flank', 'allied posture poland', 'nato consultations poland',
            'us forces poland', 'patriot poland', 'nato summit poland',
            'east shield', 'tarcza wschod',
        ],
    },
}


# ════════════════════════════════════════════════════════════
# REDIS
# ════════════════════════════════════════════════════════════

def _redis_get(key):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return None
    try:
        r = requests.get(f'{UPSTASH_REDIS_URL}/get/{key}',
                         headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'}, timeout=6)
        d = r.json()
        if d.get('result'):
            return json.loads(d['result'])
    except Exception as e:
        print(f'[Poland Rhetoric] Redis get error: {str(e)[:90]}')
    return None


def _redis_set(key, value, ttl=CACHE_TTL):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}',
                                   'Content-Type': 'application/json'},
                          json=['SET', key, json.dumps(value, default=str), 'EX', ttl], timeout=10)
        return r.status_code == 200
    except Exception as e:
        print(f'[Poland Rhetoric] Redis set error: {str(e)[:90]}')
        return False


def _redis_lpush_trim(key, value, keep=60):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return
    try:
        h = {'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}', 'Content-Type': 'application/json'}
        requests.post(UPSTASH_REDIS_URL, headers=h,
                      json=['LPUSH', key, json.dumps(value, default=str)], timeout=8)
        requests.post(UPSTASH_REDIS_URL, headers=h,
                      json=['LTRIM', key, 0, keep - 1], timeout=8)
    except Exception as e:
        print(f'[Poland Rhetoric] History push error: {str(e)[:90]}')


def _acquire_scan_lock(ttl=1800):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return True
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}',
                                   'Content-Type': 'application/json'},
                          json=['SET', SCAN_LOCK_KEY, datetime.now(timezone.utc).isoformat(),
                                'NX', 'EX', ttl], timeout=8)
        return (r.json() or {}).get('result') == 'OK'
    except Exception:
        return True


# ════════════════════════════════════════════════════════════
# FETCHERS
# ════════════════════════════════════════════════════════════

# v1.1.0: was a Chrome 124 impersonation, used for RSS, GDELT and Reddit
# alike. In the Oct 4 log every Reddit subreddit answered this file with
# nothing, while app.py's descriptive AsifahAnalytics UA pulled real posts
# from the same IP. Identify honestly and descriptively.
_UA = {'User-Agent': TRACKER_USER_AGENT}

_POLAND_GATE = re.compile(
    r'\b(poland|polish|warsaw|polska|polski|rzeszow|nawrocki|tusk|wroclaw|krakow)\b', re.I)

# v1.3.0: the Russia-wheel spoke reads Polish inflections too (Polsce, Polską...)
_POLAND_SPOKE_RX = re.compile(
    r'\b(poland|polish|warsaw|warszaw\w*|polsk\w*|polsc\w*|rzesz[o\u00f3]w\w*|nawrocki|tusk|'
    r'\u043f\u043e\u043b\u044c\u0448\w*)', re.I)

# Dec 24 2026 (the shared evidence rule, the act path): ONE concrete event this
# week, carried by two different news outlets, earns Poland L3 by itself:
#   * sabotage stopped or answered by the state -- an arrest, a detention, a
#     charge, a foiled plot ("Poland says it foiled planned Russian arson
#     attack", "Polish authorities arrest four for alleged sabotage"); or
#   * a drone, missile or other object breaching Polish airspace.
# Read from the HEADLINE without the publisher's name (it must name Poland),
# with the description for the arrest or breach words. Talk ("warns of
# sabotage", "will expand drone detection") never counts. Counts of stories
# still stop at L2; this is the event path. Social posts are not outlets.
_POLAND_HEAD_RX = re.compile(r'\b(poland|polish|poles|warsaw|gdansk|gda\u0144sk|rzeszow|rzesz\u00f3w|polska|polsk\w*|polsc\w*)\b', re.I)
_SABOTAGE_RX = re.compile(r'\b(sabotage\w*|saboteurs?|arson\w*|sabota\w*|dywersj\w*|podpal\w*|'
                          r'diversion(?:ary)? act\w*)\b', re.I)
_STATE_ACTION_RX = re.compile(r'\b(arrest\w*|detain\w*|detention|charg(?:e|es|ed|ing)|indict\w*|foil\w*|'
                              r'thwart\w*|zatrzym\w*|areszt\w*|zarzut\w*|udaremni\w*)\b', re.I)
_AIR_OBJECT_RX = re.compile(r'\b(drones?|missiles?|rockets?|balloons?|aircraft|object|dron\w*|rakiet\w*|'
                            r'obiekt\w*|balon\w*|pocisk\w*|bezza\u0142ogow\w*)\b', re.I)
_AIR_BREACH_RX = re.compile(r'\b(violat\w* (?:polish )?airspace|airspace violation\w*|entered (?:polish )?airspace|'
                            r'into (?:polish )?airspace|incursion\w*|crossed into poland|shot down over poland|'
                            r'crashed in poland|fell (?:in|on) poland|landed in poland|naruszeni\w* przestrzeni|'
                            r'wlecia\w*)\b', re.I)
_WORDS_ONLY_RX = re.compile(r'\b(warns?|warning|threat\w*|could|would|may|might|plans? to|will|expand\w*|'
                            r'exercise\w*|drills?|'
                            # Jan 1 2027: the same in Polish
                            r'ostrzeg\w*|gro[z\u017a]\w*|mo\u017ce|mog\u0105|mog\u0142\w*|m\u00f3g\u0142\w*|'
                            r'\u0107wicze\w*|przeciwdron\w*|antydron\w*)\b', re.I)

# Jan 1 2027: a Polish newsroom seldom writes "Poland" in a headline about
# Poland. For its stories the event itself must name the place: POLISH airspace
# broken, or something that fell, flew in or exploded on Polish ground.
_POL_BREACH_RX = re.compile(
    r'(?:narusz\w* (?:\w+ ){0,2}?polsk\w* przestrze\w*|'
    r'narusz\w* (?:\w+ ){0,2}?przestrze\w* powietrzn\w* (?:polski|rp|rzeczypospolitej)\b|'
    r'(?:wlecia\w*|wtargn\w*|wdar\w*) (?:\w+ ){0,3}?(?:nad polsk\w*|do polski|(?:w|do) polsk\w* przestrze\w*)|'
    r'(?:spad\w*|rozbi\w*|eksplodowa\w*|wybuch\w*) (?:\w+ ){0,3}?'
    r'(?:w polsce|na (?:polsk\w* )?terytorium (?:polski|rp)|na teren\w* polski|nad polsk\w*))', re.I)

# Jan 1 2027: a denial is not an event. "Nie by\u0142o naruszenia polskiej przestrzeni
# powietrznej" and "no violation of Polish airspace" hold the same words as the real
# thing, and the Polish army puts out such notes often. The denied words are taken
# out, and the event must still be there in what is left: "Dron naruszy\u0142 polsk\u0105
# przestrze\u0144, nie odnaleziono szcz\u0105tk\u00f3w" keeps it. Only the small words listed
# here may stand between the "not" and the act, so "no damage after a drone entered"
# and "not the first drone to enter" are no denials.
_ACT_PL = (r'(?:narusz\w*|wlecia\w*|wlatywa\w*|wtargn\w*|wdar\w*|przekrocz\w*|spad[\u0142l]\w*|rozbi[\u0142l]\w*|'
           r'eksplodowa\w*|wybuch\w*|sabota\u017c\w*|dywersj\w*|podpale\w*)')
_ACT_EN = (r'(?:violat\w*|breach\w*|incursions?|intrusions?|enter(?:s|ed|ing)?|cross(?:es|ed|ing)?|'
           r'(?:fly|flies|flew|flown|stray\w*|come|came|go|went|gone) (?:into|over)|fell|fall(?:en)?|land(?:ed)?|'
           r'crash(?:ed)?|sabotage|arson)')
_DENIED_RX = re.compile(
    # Polish: nie doszlo do / nie bylo / nie stwierdzono / nie ... naruszyl
    r'\bnie (?:(?:by\u0142\w*|dosz\u0142o|dochodzi\w*|ma|mia\u0142\w*|mieli\w*|stwierdz\w*|potwierdz\w*|odnotowa\w*|'
    r'zarejestrowa\w*|zanotowa\w*|zaobserwowa\w*|wykryto|wykry\u0142\w*|nast\u0105pi\u0142\w*|zosta\u0142\w*|jest|to|akt\w*|'
    r'mowy|to, \u017ce|dron\w*|dowod\w*|informacji|sygna\u0142\w*|\u017cadn\w*|do|o|na|w|si\u0119|\u017ceby|aby|by|polsk\w*|nasz\w*|przestrze\w*|'
    r'powietrzn\w*|granic\w*) ){0,6}?' + _ACT_PL + r'\b|'
    r'\b(?:brak|bez) (?:(?:potwierdze\w*|dowod\w*|sygna\u0142\w*|informacji|oznak|\u015blad\w*|o|na|\u017cadn\w*) ){0,3}?'
    + _ACT_PL + r'\b|'
    r'\b' + _ACT_PL + r'(?: (?:polsk\w*|nasz\w*|przestrze\w*|powietrzn\w*|granic\w*|rp|polski)){0,4} nie '
    r'(?:by\u0142o|dosz\u0142o|stwierdz\w*|potwierdz\w*|odnotowa\w*|zarejestrowa\w*|zanotowa\w*|wykryto|nast\u0105pi\u0142\w*|'
    r'zosta\u0142\w*|mia\u0142\w*)|'
    # English: no violation of / did not enter / no evidence that a drone entered
    r"\b(?:no|not|none|never|without|cannot|(?:did|has|have|had|was|were|is|does|do)n['\u2019]?t) "
    r'(?:(?:evidence|signs?|indications?|proof|confirmation|reports?)(?: of| that)? )?'
    r'(?:(?:any|an?|the|its|our|single|drones?|missiles?|objects?|russian|polish|airspace|was|were|been|has|have|had|'
    r'be|by|there|it|act|of|confirm\w*|detect\w*|record\w*|register\w*) ){0,6}?' + _ACT_EN + r'\b|'
    r'\b(?:airspace|violations?|incursions?|intrusions?)(?: (?:of|in|into|polish|polands?|poland|airspace)){0,3} '
    r'(?:was|were|is|has been|have been|had been)? ?not (?:been )?(?:violated|breached|entered|confirmed|found|recorded|detected)',
    re.I)
# "zaprzecza, ze dron naruszyl", "denies drone entered", "rules out sabotage"; but
# "nie wyklucza sabotazu" / "does not rule out" is the opposite of a denial.
_DENIES_RX = re.compile(
    r"(?<!\bnie )(?<!\bnot )(?<!n't )(?<!n\u2019t )(?<!without )\b"
    r'(?:zaprzecz\w*|z?dementuj\w*|zdementowa\w*|wyklucz\w*|nieprawd\w*|den(?:y|ies|ied|ying)|rul(?:es?|ed|ing) out|'
    r'dismiss(?:es|ed)?|refut(?:es?|ed))\b[^.!?;]{0,80}?\b(?:' + _ACT_PL + '|' + _ACT_EN + r')\b|'
    r'\b(?:reports?|claims?|rumou?rs?)\b[^.!?;]{0,60}?\b' + _ACT_EN + r'\b[^.!?;]{0,60}?'
    r'\b(?:is|are|was|were) (?:false|untrue|not true|fake|wrong)\b', re.I)
# the act is told as a fact inside the denial ("denies shooting down the drone
# that entered"), or the denial is itself rejected
_STILL_TRUE_RX = re.compile(r'(?:\b(?:that|which|kt\u00f3r\w*)(?: had| has)? \w+|\bafter\b.*|\bpo tym\b.*)$|'
                            r'\bdenials?\b|\bzaprzecze\w*', re.I)
# Moscow or Minsk saying "it was not there" settles nothing, so it is no denial here.
_ACCUSED = (r'(?:russia|moscow|kremlin|putin|peskov|lavrov|zakharova|belarus|minsk|lukashenko|'
            r'rosja|moskwa|kreml|pieskow|\u0142awrow|zacharowa|bia\u0142oru\u015b|mi\u0144sk|\u0142ukaszenk[aoi])')
_ACCUSED_BEFORE_RX = re.compile(r'\b' + _ACCUSED + r'\b(?![^.!?;]*\b(?:poland|polish|warsaw|wojsko|polska|army|tusk)\b)'
                                r'[^.!?;]{0,60}$', re.I)
_ACCUSED_AFTER_RX = re.compile(r'^[^.!?;]{0,70}?[,\u2013\u2014-]? ?\b(?:says?|said|claims?|insists?|twierdz\w*|m\u00f3wi\w*|'
                               r'przekonuj\w*|utrzymuj\w*)(?: the)? ' + _ACCUSED + r'\b', re.I)


def _without_denials(text):
    """(text without the acts it denies, True when it denied any)."""
    denied = [False]

    def cut(m):
        if (_ACCUSED_BEFORE_RX.search(text[:m.start()]) or _ACCUSED_AFTER_RX.search(text[m.end():])):
            return m.group(0)
        if m.re is _DENIES_RX and _STILL_TRUE_RX.search(m.group(0)):
            return m.group(0)
        denied[0] = True
        return ' \u2026 '
    for rx in (_DENIED_RX, _DENIES_RX):
        text = rx.sub(cut, text)
    return text, denied[0]


_HAPPENED_RX = re.compile(r'\b(crash\w*|hit|hits|fell|explod\w*|downed|shot down|wreckage|debris|spad\u0142\w*|rozbi\u0142\w*|'
                          r'eksplodowa\w*|szcz\u0105tk\w*|wrak\w*)\b(?! (?:in|on|over|na|w|nad) (?:ukrain|bia\u0142oru|belarus))', re.I)


def _only_denies(item):
    """True for a story that tells of no act, only that there was none. It lights
    no Russia thread either: that reader needs just the word "drone"."""
    head, was = _without_denials(_ER.headline_of(item))
    text, any_denied = _without_denials(_ER.match_text(item, fields=('description', 'summary', 'text')))
    if not (was or any_denied):
        return False
    if _AIR_BREACH_RX.search(head) or _POL_BREACH_RX.search(head) or _HAPPENED_RX.search(head):
        return False
    return was or not (_AIR_BREACH_RX.search(text) or _POL_BREACH_RX.search(text) or _HAPPENED_RX.search(text))


# An arson arrest in a Polish feed is usually plain crime. It is an event here
# only when the story names Russia, Belarus or a foreign service.
_EAST_RX = re.compile(r'\b(rosj\w*|rosyjsk\w*|bia\u0142oru\w*|kreml\w*|gru|obc\w* wywiad\w*)\b', re.I)

# What a Polish general-news feed must be about before this page keeps the story.
# Everyday crime, weather, lottery and party news stays out, so a busy feed
# cannot lift a count. Arson ("podpalenie") and "rakieta" alone are not enough:
# one is ordinary crime news, the other is also a tennis racket.
_POLISH_TOPIC_RX = re.compile(
    r'\b(rosj\w*|rosyjsk\w*|putin\w*|kreml\w*|moskw\w*|bia\u0142oru\w*|\u0142ukaszenk\w*|ukrai\w*|'
    r'ze\u0142ensk\w*|nato|dron\w*|przestrze\w* powietrzn\w*|sabota\u017c\w*|dywersj\w*|dywersant\w*|'
    r'szpieg\w*|szpiegostw\w*|kontrwywiad\w*|abw|skw|stra\u017c\w* graniczn\w*|kaliningrad\w*|'
    r'kr\u00f3lewieck\w*|suwalsk\w*|przesmyk\w*|wojsk\w*|\u017co\u0142nierz\w*|msz|mon|sikorsk\w*|'
    r'baz\w* usa|dezinformac\w*|hybrydow\w*|wo\u0142y\u0144\w*|wet[oa]|zawetowa\w*)\b', re.I)


def _poland_event(articles):
    """{'kind', 'outlets', 'evidence', 'reason'} for the strongest concrete event
    carried by two or more news outlets this week, or None."""
    found = {'sabotage': {}, 'airspace': {}}
    for a in articles or []:
        try:
            head = _ER.headline_of(a)
            text = _ER.match_text(a, fields=('description', 'summary'))
        except Exception:
            continue
        if not head or _WORDS_ONLY_RX.search(head) or _only_denies(a):
            continue
        text = _without_denials(text)[0]
        named = bool(_POLAND_HEAD_RX.search(head))
        # a Polish-language story may name Poland in the event, not the headline
        in_polish = a.get('lang') == 'pol' and bool(_POL_BREACH_RX.search(text))
        if not (named or in_polish or a.get('source') in POLISH_FEEDS):
            continue
        kind = None
        if (_SABOTAGE_RX.search(_without_denials(head)[0]) and _STATE_ACTION_RX.search(text)
                and (named or _EAST_RX.search(text))):
            kind = 'sabotage'
        elif _AIR_OBJECT_RX.search(head) and (in_polish or (named and _AIR_BREACH_RX.search(text))):
            kind = 'airspace'
        if not kind:
            continue
        outlet = _ER.outlet_of(a)
        if outlet == 'unknown' or outlet in found[kind]:
            continue
        found[kind][outlet] = {'title': head[:180], 'outlet': outlet,
                               'url': a.get('url') or a.get('link') or ''}
    for kind in ('airspace', 'sabotage'):
        if len(found[kind]) >= 2:
            ev = list(found[kind].values())[:4]
            reason = ('Poland is at L3, a confrontation posture. ' +
                      ('A drone or other object entered Polish airspace this week.' if kind == 'airspace' else
                       'Poland stopped a Russian sabotage plot this week and arrested or charged suspects.') +
                      ' Two or more news outlets report it.')
            return {'kind': kind, 'outlets': len(found[kind]), 'evidence': ev, 'reason': reason}
    return None


try:
    from russia_front_spokes import build_spoke as _build_front_spoke, write_spoke as _write_front_spoke
    FRONT_SPOKES = True
except ImportError:
    FRONT_SPOKES = False
    print('[Poland Rhetoric] russia_front_spokes unavailable -- Russia spoke not written')

_POLAND_RELATIONSHIP = ('Inbound target: Russia is not trying to win Poland over, it is trying to '
                        'make Poland\'s role as Ukraine\'s supply hub too costly to keep.')
_POLAND_WHY = ('Poland is the main route for aid to Ukraine, so Russian sabotage, drones and '
               'missiles over the border, and pressure through Belarus aim to wear down its support.')


def _write_russia_spoke(result, articles, telegram, bluesky):
    """v1.3.0: spoke:russia:poland with the gated level. Returns the spoke or {}."""
    if not FRONT_SPOKES:
        return {}
    try:
        casualty = result.get('casualty_tripwire') or {}
        # Jan 1 2027: a story that only denies an incursion still counts as news, but lights no thread
        items = [dict(i, threads_only=()) if isinstance(i, dict) and _only_denies(i) else i
                 for i in list(articles or []) + list(telegram or []) + list(bluesky or [])]
        spoke = _build_front_spoke(
            'poland', 'Poland', items,
            _POLAND_SPOKE_RX, 'inbound_target', _POLAND_RELATIONSHIP, _POLAND_WHY,
            black_swan=bool(casualty.get('black_swan')),
            thin_read=not result.get('any_source_sensed', True),
            source='rhetoric_tracker_poland', version=TRACKER_VERSION,
            # Dec 24 2026: only a story whose HEADLINE names Poland lights a
            # thread (the L3+ path), read without the publisher's name
            # (russia_front_spokes opt-in, as for Belarus).
            headline_rule=True)
        _write_front_spoke(spoke)
        return spoke
    except Exception as e:
        print(f'[Poland Rhetoric] Russia spoke error: {str(e)[:110]}')
        return {}


# The answer code of each feed's last read, for feed_health. Until Jan 1 2027 a
# refusal was dropped here without a word, so a refused feed, a dead one and one
# with no Poland story all looked the same.
_RSS_HTTP = {}


def _fetch_rss(url, source, weight=0.85, max_items=20):
    out = []
    polish = source in POLISH_FEEDS
    if polish:
        max_items = POLISH_FEED_ITEMS
    _RSS_HTTP.pop(url, None)
    try:
        r = requests.get(_ER.fresh_url(url), timeout=12, headers=_UA)
        _RSS_HTTP[url] = r.status_code
        if r.status_code != 200:
            print(f'[Poland RSS] {source}: HTTP {r.status_code} -- feed not read')
            return out
        feed = feedparser.parse(r.content)
        cutoff = datetime.now(timezone.utc) - timedelta(days=7)
        for e in feed.entries[:max_items]:
            title = (e.get('title') or '').strip()
            desc = (e.get('summary') or e.get('description') or '')[:600]
            if not title:
                continue
            # Gate broad feeds (RFE/RL, Euractiv) to Poland content
            if source in ('RFE/RL', 'Euractiv', 'Kyiv Independent'):
                if not _POLAND_GATE.search(title + ' ' + desc):
                    continue
            if polish and not _POLISH_TOPIC_RX.search(title + ' ' + desc):
                continue
            pub = None
            try:
                if e.get('published_parsed'):
                    pub = datetime(*e.published_parsed[:6], tzinfo=timezone.utc)
                    if pub < cutoff:
                        continue
            except Exception:
                pass
            out.append({
                'title': title, 'description': desc, 'url': e.get('link', ''),
                'source': source, 'source_type': 'rss', 'weight': weight,
                'published': pub.isoformat() if pub else None,
            })
            if polish:
                # ' - ' inside a headline would be read as the publisher's name
                out[-1].update(lang='pol', threads_only=POLISH_FEED_THREADS,
                               title=title.replace(' - ', ' \u2013 '))
        print(f'[Poland RSS] {source}: {len(out)} kept of {len(feed.entries)}')
    except Exception as e:
        print(f'[Poland RSS] {source}: {str(e)[:70]}')
    return out


def _shape_gdelt(raw, language):
    """Gateway article dicts -> this tracker's article shape. Note `lang`,
    not `language`: the scan's language buckets key off it."""
    out = []
    for a in raw or []:
        out.append({
            'title': a.get('title', ''), 'description': '',
            'url': a.get('url', ''),
            'source': a.get('source') or a.get('domain') or 'GDELT',
            'source_type': 'gdelt', 'weight': 0.75,
            'published': a.get('published') or a.get('seendate'),
            'lang': language,
        })
    return out


def _fetch_gdelt(query, language='eng', days=7, max_records=25):
    """Returns (articles, sensed).

    The direct path appended `sourcelang:<lang>` to the query STRING; the
    gateway passes sourcelang as a request PARAMETER, which is how the GDELT
    doc API documents it and avoids specifying the language twice.
    """
    if GDELT_GATEWAY:
        raw, probe = _gw_fetch_probed(query, language=language,
                                      timespan=f'{days * 24}h',
                                      maxrecords=max_records,
                                      label=f'poland/{language}')
        return _shape_gdelt(raw, language), bool(probe.get('sensed'))

    try:
        r = requests.get('https://api.gdeltproject.org/api/v2/doc/doc', params={
            'query': f'{query} sourcelang:{language}', 'mode': 'ArtList',
            'maxrecords': max_records, 'format': 'json',
            'timespan': f'{days * 24}h',
        }, timeout=(10, 25), headers=_UA)
        if r.status_code != 200:
            print(f'[Poland GDELT] {query[:28]} ({language}): HTTP {r.status_code}')
            return [], False
        return _shape_gdelt(r.json().get('articles') or [], language), True
    except Exception as e:
        print(f'[Poland GDELT] {query[:28]} ({language}): {str(e)[:60]}')
        return [], False


def _fetch_reddit():
    """Returns (posts, probe).

    v1.1.0: the old body did a bare `continue` on any non-200 -- no print, no
    counter. In the Oct 4 log this printed "[Poland Reddit] 0 posts across 5
    subs", which is exactly what a quiet weekend looks like and exactly what a
    total block looks like.
    """
    # v-Dec19-2026: Reddit closed its public feeds (see reddit_status.py).
    from reddit_status import reddit_off, closed_probe
    if reddit_off('Poland Rhetoric'):
        return [], closed_probe()
    out = []
    probe = {'attempted': 0, 'ok': 0, 'blocked': 0, 'status': {}}
    for sub in REDDIT_SUBREDDITS:
        probe['attempted'] += 1
        try:
            r = requests.get(f'https://www.reddit.com/r/{sub}/new.json?limit=25',
                             timeout=10, headers=dict(_UA, Accept='application/json'))
            if r.status_code != 200:
                probe['blocked'] += 1
                probe['status'][sub] = r.status_code
                print(f'[Poland Reddit] r/{sub}: HTTP {r.status_code}')
                continue
            probe['ok'] += 1
            for c in (r.json().get('data', {}).get('children') or []):
                p = c.get('data', {})
                title = p.get('title', '')
                body = (p.get('selftext') or '')[:400]
                if sub != 'poland' and not _POLAND_GATE.search(title + ' ' + body):
                    continue
                out.append({
                    'title': title, 'text': title + ' ' + body,
                    'url': f"https://reddit.com{p.get('permalink', '')}",
                    'source': f'reddit-{sub}', 'source_type': 'reddit', 'weight': 0.4,
                    'score': p.get('score', 0),
                })
        except Exception as e:
            probe['blocked'] += 1
            probe['status'][sub] = type(e).__name__
            print(f'[Poland Reddit] r/{sub}: {type(e).__name__}')
            continue
    if probe['ok'] == 0:
        print(f'[Poland Reddit] NOT SENSED -- 0 of {probe["attempted"]} subreddits '
              f'answered ({probe["status"]}). Missing data, not an absent conversation.')
    else:
        print(f'[Poland Reddit] {len(out)} posts from '
              f'{probe["ok"]}/{probe["attempted"]} subs')
    return out, probe


# ════════════════════════════════════════════════════════════
# SERVER-SIDE READS (absence-honest, never blocking the scan)
# ════════════════════════════════════════════════════════════

def _read_refugee_data():
    """The wedge's AMMUNITION DIAL — not a humanitarian sensor on this page.

    ~1M Ukrainians have been hosted in Poland for four years without incident.
    The count itself is analytically inert. What matters is whether the RHETORIC
    ABOUT the count is heating up. The count is the dial; the rhetoric is the
    signal. The interpreter reads them together."""
    d = _self_get('/api/europe/refugees/poland')
    if d is None:
        return None
    try:
        total = d.get('total') or d.get('current_total') or d.get('refugees_total')
        if not total:
            return None
        return {
            'total': total,
            'trend': d.get('trend') or d.get('direction'),
            'stale': bool(d.get('stale')),
            'as_of': d.get('data_as_of') or d.get('last_updated'),
        }
    except Exception as e:
        print(f'[Poland Rhetoric] Refugee read failed (non-fatal): {str(e)[:70]}')
        return None


def _read_financial_data():
    """The attrition tile — debt-financed defence spending, priced live.

    v1.1.0: reads via _self_get (loopback first). The public-URL round trip
    this replaces is the one that produced
    "Financial read failed (non-fatal): HTTPSConnectionPool(host=
    'asifa-europe-backend.onrender.com'...)" during boot on Oct 4.
    """
    return _self_get('/api/europe/financial/poland')


def _read_commodity_data():
    """Grain-blockade convergence. Poland is the world's #2 silver producer and
    the primary overland grain-transit corridor out of the war zone -- and THAT
    is the point: Ukrainian grain transits Poland, Polish farmers blockade over
    it, and the blockade severs the corridor AND widens the Poland-Ukraine wedge
    in a single motion, at no cost to Moscow. The commodity IS the weapon."""
    # IN-PROCESS first (the Kazakhstan / Moldova pattern). The proxy owns the
    # absence-honest cascade, so we inherit it for free and pay no round trip.
    if COMMODITY_PROXY_AVAILABLE and _get_commodity_data:
        try:
            d = _get_commodity_data('poland')
            if isinstance(d, dict):
                return {
                    'present': True,
                    'pressure': d.get('commodity_pressure') or d.get('pressure_score')
                                or d.get('pressure'),
                    'alert': d.get('alert_level') or d.get('alert'),
                    'commodities': [(c.get('commodity') or c.get('name'))
                                    for c in (d.get('commodity_summaries')
                                              or d.get('commodities') or [])][:6],
                    'stale': d.get('stale', False),
                    'source': 'in_process',
                }
        except Exception as e:
            print(f'[Poland Rhetoric] In-process commodity read failed: {str(e)[:70]}')

    d = _self_get('/api/europe/commodity/poland')
    if not isinstance(d, dict):
        return None
    return {
        'present': True,
        'pressure': d.get('pressure_score') or d.get('pressure'),
        'alert': d.get('alert_level') or d.get('alert'),
        'commodities': [c.get('commodity') for c in (d.get('commodities') or [])][:6],
        'source': 'http',
    }


# ════════════════════════════════════════════════════════════
# CLASSIFY
# ════════════════════════════════════════════════════════════

def _classify(articles, telegram, bluesky, reddit):
    summaries = {}
    for aid, cfg in ACTORS.items():
        summaries[aid] = {
            'id': aid, 'name': cfg['name'], 'flag': cfg['flag'], 'icon': cfg['icon'],
            'color': cfg['color'], 'role': cfg['role'], 'weight': cfg['weight'],
            'statement_count': 0, 'level': 0, 'articles': [],
        }

    # Dec 24 2026 (shared evidence rule): headline without the publisher's
    # name plus the description, whole words.
    pool = []
    for a in articles:
        pool.append((a, _ER.match_text(a).lower()))
    for s in (telegram or []) + (bluesky or []) + (reddit or []):
        pool.append((s, (s.get('text') or s.get('title') or '').lower()))

    for item, text in pool:
        if not text.strip():
            continue
        for aid, cfg in ACTORS.items():
            if any(_ER.phrase_in(kw.lower(), text) for kw in cfg['keywords']):
                summaries[aid]['statement_count'] += 1
                if len(summaries[aid]['articles']) < 8:
                    summaries[aid]['articles'].append({
                        'title': item.get('title', '')[:180],
                        'url': item.get('url', ''),
                        'source': item.get('source', ''),
                    })

    # Actor level from statement volume — a SENSOR reading, not a judgment.
    # Dec 24 2026, the shared evidence rule: volume alone stops at L2. The
    # uncapped count reading is kept as volume_level.
    for aid, s in summaries.items():
        n = s['statement_count']
        s['volume_level'] = (5 if n >= 25 else 4 if n >= 15 else 3 if n >= 8
                             else 2 if n >= 4 else 1 if n >= 1 else 0)
        s['level'] = min(2, s['volume_level'])
    return summaries


# ════════════════════════════════════════════════════════════
# CROSS-THEATER FINGERPRINT — node_class: inbound_target
# Unlike Kazakhstan's China spoke (written-but-unread), the Russia wheel
# ALREADY has an inbound_target reader waiting for this.
# ════════════════════════════════════════════════════════════

def _write_crosstheater_fingerprint(result, interp):
    try:
        fp = interp.get('cross_theater_fingerprints') or {}
        consensus = fp.get('consensus_integrity') or {}
        hybrid    = fp.get('hybrid_tempo') or {}
        casualty  = fp.get('casualty_tripwire') or {}
        wedge     = fp.get('ukraine_wedge') or {}
        spine     = fp.get('logistics_spine') or {}
        migration = fp.get('instrumentalized_migration') or {}

        fingerprint = {
            'ts':         datetime.now(timezone.utc).isoformat(),
            'theatre':    'poland',
            'hub':        'russia',      # v1.3.0: names its wheel (was inferable from nothing)
            'node_class': 'inbound_target',
            # v1.3.0: the GATED spoke level (0-4). Was theatre_score (0-100),
            # which spoke_wheel_reader clamps to 5 -- L5 on volume alone.
            'level':      int((result.get('russia_spoke') or {}).get('level') or 0),
            'score':      result.get('theatre_score', 0),
            'alert':      result.get('alert_level', 'normal'),
            'top_signal': (result.get('russia_spoke') or {}).get('top_signal', ''),
            'why':        (result.get('russia_spoke') or {}).get('why', ''),

            # The instrument
            'consensus_integrity': consensus.get('integrity'),
            'consensus_state':     consensus.get('state'),

            # Domain-split hybrid campaign — kinetic/cyber/cognitive kept SEPARATE
            'hybrid_band':      hybrid.get('band'),
            'dominant_domain':  hybrid.get('dominant_domain'),
            'kinetic_rung':     hybrid.get('kinetic_rung'),
            'domains':          hybrid.get('domains', {}),

            # The Black Swan
            'casualty_tripwire': casualty.get('state'),
            'black_swan':        casualty.get('black_swan', False),

            # The vector Moscow is actively working
            'wedge_band':       wedge.get('band'),
            'wedge_axes':       wedge.get('axes', []),
            'wedge_multi_axis': wedge.get('multi_axis', False),

            # Corridor family members #3 and #4 (opposite polarity)
            'corridors': {
                'military_logistics': {
                    'name': spine.get('corridor_name'), 'stage': spine.get('stage'),
                    'threat_band': spine.get('threat_band'),
                    'blocker_actors': spine.get('blocker_actors', []),
                },
                'instrumentalized_migration': {
                    'name': migration.get('corridor_name'), 'polarity': 'inverted',
                    'band': migration.get('band'),
                },
            },

            'note': ('Poland is an INBOUND TARGET, not a drift spoke. Russia is not trying to '
                     'flip Poland -- it is trying to make Poland\'s support for Ukraine too '
                     'expensive to sustain. Read consensus_integrity, not alignment.'),
        }
        _redis_set('crosstheater:poland:fingerprint', fingerprint, ttl=30 * 3600)
        print(f"[Poland Rhetoric] ✅ Crosstheater fingerprint written "
              f"(inbound_target, consensus {consensus.get('integrity')}/100)")
    except Exception as e:
        print(f'[Poland Rhetoric] Fingerprint write error: {str(e)[:110]}')


# ════════════════════════════════════════════════════════════
# THE SCAN
# ════════════════════════════════════════════════════════════

def run_poland_rhetoric_scan(force=False):
    started = time.time()
    print('[Poland Rhetoric] Starting scan...')

    articles = []
    sensing = {
        'rss':   {'attempted': len(RSS_FEEDS), 'ok': 0},
        'gdelt': {'attempted': 0, 'sensed': 0},
    }

    # RSS stays PARALLEL -- nine independent hosts, real wall-clock win.
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(_fetch_rss, u, s, w) for u, s, w in RSS_FEEDS]
        for f in as_completed(futs):
            try:
                got = f.result() or []
            except Exception:
                continue
            if got:
                sensing['rss']['ok'] += 1
            articles.extend(got)

    # GDELT runs SEQUENTIALLY. The gateway holds a process-wide semaphore, so
    # parallel submission bought nothing -- and seven threads blocked on that
    # semaphore inside an 8-worker pool could starve the RSS fetches of slots.
    for q, lang in GDELT_QUERIES:
        sensing['gdelt']['attempted'] += 1
        got, sensed = _fetch_gdelt(q, lang)
        if sensed:
            sensing['gdelt']['sensed'] += 1
        articles.extend(got)

    sensing['any_sensed'] = bool(sensing['rss']['ok'] or sensing['gdelt']['sensed'])
    sensing['degraded'] = (sensing['gdelt']['sensed'] == 0) or not sensing['any_sensed']

    # Dedupe by URL
    seen, deduped = set(), []
    for a in articles:
        u = (a.get('url') or '').strip()
        if u and u in seen:
            continue
        if u:
            seen.add(u)
        deduped.append(a)
    articles = deduped
    # Dec 24 2026: old stories never set a level (recency_gate.py, shared with
    # Africa and Asia). The RSS date check above already did this for RSS.
    articles = one_name(articles)
    articles, sensing['recency'] = _ER.fresh(articles, 'Poland Rhetoric')
    # Dec 24 2026: the US line, from the articles above (us_spokes.py, shared). No fetch of its own.
    try:
        import us_spoke_countries
        us_spoke_countries.run('poland', articles)
        import hub_spoke_countries
        hub_spoke_countries.run('china', 'poland', articles)
    except Exception as _us_err:
        print(f"[US spokes] poland skipped: {str(_us_err)[:80]}")
    print(f'[Poland Rhetoric] Articles: {len(articles)} '
          f'(RSS {sensing["rss"]["ok"]}/{sensing["rss"]["attempted"]}, '
          f'GDELT {sensing["gdelt"]["sensed"]}/{sensing["gdelt"]["attempted"]} sensed)')
    if not sensing['any_sensed']:
        print('[Poland Rhetoric] BLIND -- no source family answered. Consensus '
              'integrity below is computed on an empty corpus, not on calm.')
    elif sensing['degraded']:
        print('[Poland Rhetoric] DEGRADED -- GDELT contributed nothing this scan.')

    telegram = []
    if TELEGRAM_AVAILABLE and fetch_poland_telegram_signals:
        try:
            telegram = fetch_poland_telegram_signals() or []
        except Exception as e:
            print(f'[Poland Rhetoric] Telegram failed: {str(e)[:70]}')

    bluesky = []
    if BLUESKY_AVAILABLE and fetch_bluesky_for_target:
        try:
            bluesky = fetch_bluesky_for_target('poland') or []
        except Exception as e:
            print(f'[Poland Rhetoric] Bluesky failed: {str(e)[:70]}')

    reddit, reddit_probe = _fetch_reddit()
    sensing['reddit'] = reddit_probe
    print(f'[Poland Rhetoric] Telegram: {len(telegram)} · Bluesky: {len(bluesky)} · '
          f'Reddit: {len(reddit)}')

    # ── Server-side reads ──
    refugee_data   = _read_refugee_data()
    financial_data = _read_financial_data()
    commodity_data = _read_commodity_data()

    # ── Tempo baseline (mode='tape') ──
    # CORPUS HEALTH: the denominator that lets the engine tell "the tape went
    # quiet" apart from "our fetchers died." Without it we would hallucinate
    # menace from our own RSS outage.
    sources_live = len({a.get('source') for a in articles if a.get('source')})
    live_corpus = {'articles': len(articles), 'sources_live': sources_live,
                   'sources_total': len(RSS_FEEDS)}
    tempo_baseline = None
    if TEMPO_AVAILABLE and _tempo_read:
        try:
            tempo_baseline = _tempo_read('poland', live_corpus=live_corpus)
        except Exception as e:
            print(f'[Poland Rhetoric] Tempo read failed (non-fatal): {str(e)[:70]}')

    # ── Language buckets ──
    articles_en = [a for a in articles if a.get('lang') != 'pol']
    articles_pl = [a for a in articles if a.get('lang') == 'pol']

    actor_summaries = _classify(articles, telegram, bluesky, reddit)

    scan_data = {
        'articles_en': articles_en, 'articles_pl': articles_pl, 'articles_ru': [],
        'reddit_signals': reddit, 'telegram_messages': telegram,
        'bluesky_signals': bluesky, 'actor_summaries': actor_summaries,
        'refugee_data': refugee_data, 'financial_data': financial_data,
        'commodity_data': commodity_data, 'tempo_baseline': tempo_baseline,
        # v1.2.0: the interpreter needs to know how blind this scan was
        'sensing': sensing, 'total_articles': len(articles),
    }

    interp = {}
    if _INTERPRETER_AVAILABLE and _poland_interpret:
        try:
            interp = _poland_interpret(scan_data) or {}
        except Exception as e:
            print(f'[Poland Rhetoric] Interpreter error: {str(e)[:110]}')

    # Score = consensus pressure. Lower integrity == higher pressure.
    consensus = interp.get('consensus_integrity') or {}
    score = interp.get('composite_modifier', 0)
    casualty = interp.get('casualty_tripwire') or {}

    if casualty.get('black_swan'):
        alert = 'critical'
    elif score >= 30 or consensus.get('state') in ('fracturing', 'contested'):
        alert = 'high'
    elif score >= 15 or consensus.get('state') == 'strained':
        alert = 'elevated'
    else:
        alert = 'normal'

    elapsed = round(time.time() - started, 1)
    result = {
        'theatre':           'poland',
        'flag':              '\U0001f1f5\U0001f1f1',
        'display_name':      'Poland',
        'theatre_score':     score,
        'alert_level':       alert,
        'pressure_score':    score,
        'tracker_version':   TRACKER_VERSION,
        'cached_at':         datetime.now(timezone.utc).isoformat(),
        'scan_duration_sec': elapsed,
        'cache_status':      'fresh',
        'total_articles':    len(articles),
        'articles_by_source': {
            'rss':   sum(1 for a in articles if a.get('source_type') == 'rss'),
            'gdelt': sum(1 for a in articles if a.get('source_type') == 'gdelt'),
        },
        'telegram_count':    len(telegram),
        'bluesky_count':     len(bluesky),
        'reddit_count':      len(reddit),
        'articles_en':       articles_en[:60],
        'articles_pl':       articles_pl[:40],
        'actor_summaries':   actor_summaries,

        # ── The instrument ──
        'consensus_integrity': consensus,

        # ── Vectors ──
        'hybrid_tempo':               interp.get('hybrid_tempo'),
        'casualty_tripwire':          casualty,
        'ukraine_wedge':              interp.get('ukraine_wedge'),
        'logistics_spine':            interp.get('logistics_spine'),
        'instrumentalized_migration': interp.get('instrumentalized_migration'),
        'cohabitation':               interp.get('cohabitation'),
        'defence_attrition':          interp.get('defence_attrition'),
        'election_clock':             interp.get('election_clock'),
        'volhynia_window':            interp.get('volhynia_window'),

        # ── Server-side reads (absence-honest) ──
        'refugee_snapshot':   refugee_data,
        'commodity_snapshot': commodity_data,
        'tempo_baseline':     tempo_baseline,
        'corpus_health':      live_corpus,
        # Absence-honest sensing record, alongside corpus_health. corpus_health
        # counts what arrived; sensing records whether anyone ANSWERED.
        'sensing':            sensing,
        'sensing_degraded':   bool(sensing.get('degraded')),
        'any_source_sensed':  bool(sensing.get('any_sensed')),

        'so_what':           interp.get('so_what'),
        'top_signals':       interp.get('top_signals') or [],
        'cross_theater_fingerprints': interp.get('cross_theater_fingerprints'),
        'cooccurrence':      interp.get('cooccurrence'),
        'composite_modifier': score,
        'interpreter_version': interp.get('interpreter_version'),
        'disclaimer': ('This composite is a CONVERGENCE indicator, NOT a probability of '
                       'action.'),
    }

    # Dec 24 2026, the shared evidence rule. Poland has no shared level gate;
    # the Europe BLUF reads each vector's band word as a level ('high',
    # 'fracturing' = L3), and those bands are counts of stories -- volume. Each
    # count vector now carries an explicit 'level' (which the BLUF reads first)
    # held at L2; the band word stays for the page, the uncapped reading is
    # kept as level_volume. The event paths are unchanged: a casualty-rung
    # kinetic event on two outlets (hybrid tempo L3), the black swan
    # (alert 'critical'), and the gated Russia spoke.
    _BAND_LV = {'quiet': 0, 'holding': 0, 'simmering': 2, 'elevated': 2, 'contested': 2, 'strained': 2,
                'high': 3, 'active': 3, 'fracturing': 3, 'eroding': 3}
    for _vk in ('hybrid_tempo', 'ukraine_wedge', 'instrumentalized_migration', 'cohabitation',
                'defence_attrition', 'consensus_integrity'):
        _v = result.get(_vk)
        if not isinstance(_v, dict) or isinstance(_v.get('level'), int):
            continue
        _raw = _BAND_LV.get(str(_v.get('band') or _v.get('state') or '').lower(), 0)
        _cap = 2
        if _vk == 'hybrid_tempo' and int(((_v.get('domains') or {}).get('kinetic') or {}).get('rung') or 0) >= 3:
            _cap = 3     # casualty rung: needs two outlets in the interpreter
        _v['level_volume'] = _raw
        _v['level'] = min(_raw, _cap)
        # Dec 24 2026, the act path: one concrete event on two news outlets this
        # week (sabotage with an arrest, charge or foiled plot; an airspace
        # breach) earns L3 by itself, whatever the story count says.
        if _vk == 'hybrid_tempo':
            try:
                _event = _poland_event(articles)
            except Exception as _ev_err:
                _event = None
                print(f"[Poland Rhetoric] event check skipped: {str(_ev_err)[:80]}")
            if _event:
                _v['level'] = max(_v['level'], 3)
                _v['event'] = _event
                result['level_reason'] = _event['reason']

    # v1.3.0: Russia-wheel spoke first, so the payload and fingerprint carry it
    result['russia_spoke'] = _write_russia_spoke(result, articles, telegram, bluesky)

    # Dec 24 2026: a failed scan keeps the last good level (scan_health.py).
    try:
        import scan_health
        import europe_regional_bluf as _erb
        scan_health.keep_words(result, 'poland', _erb._normalize_tracker_data('poland', result)['levels']['threat'])
        alert, score = result['alert_level'], result['theatre_score']
    except Exception as e:
        print(f'[Poland Rhetoric] scan health skipped: {str(e)[:80]}')

    _redis_set(REDIS_KEY_LATEST, result)
    _write_crosstheater_fingerprint(result, interp)
    _redis_lpush_trim(REDIS_KEY_HISTORY, {
        'cached_at': result['cached_at'], 'theatre_score': score,
        'alert_level': alert,
        'consensus_integrity': consensus.get('integrity'),
        'top_signals': result['top_signals'][:5],
    })

    # ── TEMPO EMITTER (mode='tape') ──
    # Three streams, because Russia never claims: attack tempo, Polish
    # attribution tempo, amplification tempo. Each carries the corpus denominator.
    if TEMPO_AVAILABLE and _tempo_emit:
        try:
            h = interp.get('hybrid_tempo') or {}
            doms = h.get('domains') or {}
            attack = ((doms.get('kinetic') or {}).get('signals', 0)
                      + (doms.get('cyber') or {}).get('signals', 0))
            amplification = ((doms.get('cognitive') or {}).get('signals', 0)
                             + ((interp.get('ukraine_wedge') or {}).get('amplification', 0)))
            _tempo_emit('poland',
                        streams={'attack': attack,
                                 'attribution': h.get('attribution_signals', 0),
                                 'amplification': amplification},
                        corpus=live_corpus)
        except Exception as e:
            print(f'[Poland Rhetoric] Tempo emit failed (non-fatal): {str(e)[:90]}')

    print(f"[Poland Rhetoric] ✅ Scan complete in {elapsed}s — "
          f"consensus {consensus.get('integrity', '--')}/100 "
          f"({consensus.get('state', '--')}), alert {alert}, "
          f"{len(result['top_signals'])} top_signals")
    return result


# ════════════════════════════════════════════════════════════
# BACKGROUND
# ════════════════════════════════════════════════════════════

def _bg_scan():
    time.sleep(150)
    while True:
        try:
            import scan_turn                 # Dec 31 2026: a taken lock no longer skips a cycle
            def _scan():
                run_poland_rhetoric_scan()
            scan_turn.run('rhetoric_tracker_poland', _scan)
        except Exception as e:
            print(f'[Poland Rhetoric] Background scan error: {str(e)[:110]}')
        time.sleep(12 * 3600)


def start_poland_rhetoric_scanner():
    threading.Thread(target=_bg_scan, daemon=True).start()
    print('[Poland Rhetoric] Background scanner started (12h, cross-worker lock)')


# ════════════════════════════════════════════════════════════
# ENDPOINTS
# ════════════════════════════════════════════════════════════

def register_poland_rhetoric_endpoints(app):
    from flask import jsonify, request

    @app.route('/api/rhetoric/poland', methods=['GET'])
    def api_rhetoric_poland():
        force = request.args.get('force', 'false').lower() == 'true'
        if not force:
            cached = _redis_get(REDIS_KEY_LATEST)
            if cached:
                cached['cache_status'] = 'cached'
                return jsonify(cached)
        return jsonify(run_poland_rhetoric_scan(force=True))

    @app.route('/api/rhetoric/poland/summary', methods=['GET'])
    def api_rhetoric_poland_summary():
        d = _redis_get(REDIS_KEY_LATEST) or {}
        c = d.get('consensus_integrity') or {}
        return jsonify({
            'theatre': 'poland', 'flag': '\U0001f1f5\U0001f1f1',
            'theatre_score': d.get('theatre_score', 0),
            'alert_level': d.get('alert_level', 'normal'),
            'consensus_integrity': c.get('integrity'),
            'consensus_state': c.get('state'),
            'casualty_tripwire': (d.get('casualty_tripwire') or {}).get('state'),
            'top_signals': (d.get('top_signals') or [])[:3],
            'russia_spoke': {k: (d.get('russia_spoke') or {}).get(k)
                             for k in ('level', 'basis', 'top_signal', 'why', 'live_threads')},
            'cached_at': d.get('cached_at'),
        })

    @app.route('/api/rhetoric/poland/history', methods=['GET'])
    def api_rhetoric_poland_history():
        try:
            r = requests.get(f'{UPSTASH_REDIS_URL}/lrange/{REDIS_KEY_HISTORY}/0/59',
                             headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
                             timeout=8)
            raw = (r.json() or {}).get('result') or []
            entries = []
            for item in raw:
                try:
                    e = json.loads(item)
                    entries.append({'date': e.get('cached_at'),
                                    'score': e.get('theatre_score', 0),
                                    'alert': e.get('alert_level'),
                                    'consensus_integrity': e.get('consensus_integrity')})
                except Exception:
                    continue
            entries.reverse()
            return jsonify({'theatre': 'poland', 'entries': entries})
        except Exception as e:
            return jsonify({'theatre': 'poland', 'entries': [], 'error': str(e)[:120]})

    @app.route('/debug/poland-rhetoric', methods=['GET'])
    def debug_poland_rhetoric():
        d = _redis_get(REDIS_KEY_LATEST) or {}
        return jsonify({
            'tracker_version':      TRACKER_VERSION,
            'interpreter_available': _INTERPRETER_AVAILABLE,
            'tempo_available':      TEMPO_AVAILABLE,
            'telegram_available':   TELEGRAM_AVAILABLE,
            'bluesky_available':    BLUESKY_AVAILABLE,
            'cached':               bool(d),
            'cached_at':            d.get('cached_at'),
            'total_articles':       d.get('total_articles'),
            'corpus_health':        d.get('corpus_health'),
            'consensus_integrity':  d.get('consensus_integrity'),
            'refugee_snapshot':     d.get('refugee_snapshot'),
            'commodity_snapshot':   d.get('commodity_snapshot'),
            'tempo_baseline_ready': (d.get('tempo_baseline') or {}).get('ready'),
            'top_signals_count':    len(d.get('top_signals') or []),
            'rss_feeds':            len(RSS_FEEDS),
            'actors':               list(ACTORS.keys()),
        })

    print('[Poland Rhetoric] ✅ Endpoints registered: /api/rhetoric/poland, '
          '/summary, /history, /debug/poland-rhetoric')


# ── Nov 5 2026 (URL sweep): every fetch here now reports to feed_health, so the
# /api/census link can see these feeds. Before, they could die silently: a dark
# feed makes a country look quiet when it is only unread. Never raises.
# Reports each feed at most once every 2h per process (2 Upstash commands per
# report): enough to tell healthy from dead, without multiplying Redis traffic.
try:
    from feed_health import record_fetch as _fh_record
    _fh_inner__fetch_rss = _fetch_rss
    _fh_last__fetch_rss = {}

    def _fetch_rss(*a, **k):
        _t0 = time.time()
        try:
            _url, _label = a[0], a[1]
        except Exception:
            _url, _label = None, None
        if _url and time.time() - _fh_last__fetch_rss.get(_url, 0) < 7200:
            _url = None                                    # reported recently: skip
        elif _url:
            _fh_last__fetch_rss[_url] = time.time()
        try:
            _out = _fh_inner__fetch_rss(*a, **k)
        except Exception as _e:
            try:
                if _url:
                    _fh_record('europe', _url, error=_e, label=_label,
                               duration_ms=(time.time() - _t0) * 1000)
            except Exception:
                pass
            raise
        try:
            if _url:
                _n = len(_out) if isinstance(_out, (list, tuple)) else (
                    len(_out.get('articles') or []) if isinstance(_out, dict) else (1 if _out else 0))
                if _n:
                    _fh_record('europe', _url, items=_n, http_status=200, label=_label,
                               duration_ms=(time.time() - _t0) * 1000)
                else:
                    # Nov 6 2026: an empty result is "reached, nothing kept" -- many
                    # trackers drop off-topic or >7-day-old items on purpose. A feed
                    # that never delivers anything still surfaces as never_worked.
                    # Jan 1 2027: the answer code goes with it, so a refusal shows
                    # as a refusal and not as a quiet feed.
                    _fh_record('europe', _url, items=0, label=_label,
                               http_status=_RSS_HTTP.get(_url),
                               duration_ms=(time.time() - _t0) * 1000)
        except Exception:
            pass
        return _out
except ImportError:
    pass
