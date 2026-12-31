"""
Moldova Rhetoric Tracker (sensor) -- v1.2.0 -- November 3, 2026
Asifah Analytics -- Europe backend

v1.2.0 (Nov 3 2026) -- BREADTH, HONESTY, THE RUSSIA SPOKE
  1. TOPIC FILTER on the regional feeds. bne IntelliNews, Balkan Insight and
     Emerging Europe cover twenty countries; their Serbia and Kazakhstan stories
     were counted as Moldova's corpus. Now only Moldova items pass.
  2. GOOGLE NEWS (EN / RO / RU) for breadth while GDELT is dark. The publisher is
     read per item, so the interpreter's 2-outlet rule counts real outlets.
  3. TELEGRAM, finally wired. fetch_moldova_telegram_signals() has existed since
     Jul 16 (NewsMaker, Nokta, TV8, ZdG -- the Gagauzia and Shor stories break
     there first) but this tracker never called it.
  4. Interpreter v1.1.0: evidence-based red lines, the new AIRSPACE line (Russian
     drones over Moldova), THIN READ honesty, canonical top_signals (the BLUF
     printed Moldova's top signal blank), actor levels, top_indicator.
  5. spoke:russia:moldova (node 'inbound_target', 30h TTL). The canonical
     fingerprint's level came from the VOLUME band, so a blind scan read "L1".
     The spoke carries the strongest corroborated lever instead.

v1.1.0 (Oct 4 2026) -- SOURCE DISCIPLINE PASS
  1. GDELT routes through gdelt_gateway (was: direct, 5s read timeout, no
     circuit breaker -- thirteen consecutive "Read timed out" lines from this
     file in one live scan, retrieving nothing).
  2. Reddit User-Agent is honest and descriptive; blocks are counted.
  3. RSS transport failures are visible.
  4. Absence-honest sensing block in the result payload. This tracker already
     emits a tempo corpus denominator for exactly this reason -- the sensing
     block is the same idea applied to the fetch layer itself.

THE NAMED QUESTION (drives the whole sensor):
  "Is Moldova being pulled out of the Western orbit faster than it is being
   anchored in -- and by what means?"

This is a CONTEST OF TEMPO, not a binary drift read. Russia will not invade
Moldova; it will try to CAPTURE IT FROM WITHIN before EU accession locks it in.
The tracker measures the race between Russian hybrid pressure (energy blackmail,
election interference, the Transnistria/Gagauzia frozen levers) and Western
integration momentum (EU accession). It is a TWO-SIDED tracker by design: the
eu_accession actor is a genuine de-escalatory / ANCHORING signal, not just a
pressure axis. The read is the BALANCE between capture-pressure and anchor.

Node class on the Russia wheel: INBOUND-TARGET (a place Russia acts UPON, same
taxonomy tier as Greenland/Arctic ring and the US influence slice). The spoke
measures "how hard is Russia pressing / is the target holding."

EMISSIONS (emit once, consume many):
  - rhetoric:moldova:latest / :history        (page + BLUF)
  - crosstheater:moldova:fingerprint          (Russia wheel reader; node_class=inbound_target)

Uses moldova_signal_interpreter.interpret_signals() for the analytical layer.

Absence-honesty throughout: per-feed soft-fail, commodity read is convergence-
gated (energy is structural, never scores alone), red-line band floors re-band
a genuine breach but never invent signal.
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
try:
    import direct_feeds                 # Dec 30 2026: outlets' own feeds, read only when Google refuses a search
except Exception:
    direct_feeds = None

from moldova_signal_interpreter import interpret_signals

# Commodity proxy -- soft import so a missing proxy degrades the commodity
# vector to absence-honest rather than crashing the whole tracker.
try:
    from commodity_proxy_europe import get_commodity_data
    COMMODITY_PROXY_AVAILABLE = True
except ImportError:
    COMMODITY_PROXY_AVAILABLE = False
    print('[Moldova Tracker] Commodity proxy unavailable -- commodity vector '
          'will read absence-honest')

# Tempo baseline engine -- soft import (standing review rule: every new rhetoric
# tracker emits a corpus-health denominator so the engine suppresses quiet calls
# when a feed dies instead of hallucinating menace from its own outage).
try:
    from tempo_baseline import emit_tempo_sample
    TEMPO_AVAILABLE = True
except ImportError:
    TEMPO_AVAILABLE = False
    print('[Moldova Tracker] Tempo baseline unavailable -- skipping tempo emit')


# ============================================================
# CONFIG
# ============================================================

UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN')
NEWSAPI_KEY         = os.environ.get('NEWSAPI_KEY')
BRAVE_API_KEY       = os.environ.get('BRAVE_API_KEY')

GDELT_BASE_URL   = 'https://api.gdeltproject.org/api/v2/doc/doc'
NEWSAPI_BASE_URL = 'https://newsapi.org/v2/everything'
BRAVE_BASE_URL   = 'https://api.search.brave.com/res/v1/news/search'

REDIS_KEY_LATEST    = 'rhetoric:moldova:latest'
REDIS_KEY_HISTORY   = 'rhetoric:moldova:history'
SPOKE_KEY_CANONICAL = 'crosstheater:moldova:fingerprint'
SCAN_LOCK_KEY       = 'lock:rhetoric:moldova:scan'
REFRESH_INTERVAL_SEC = 6 * 3600

TRACKER_VERSION = '1.4.0'   # Dec 24 2026: only this week's news; whole words without the publisher's name; volume alone stops at L2; one-outlet lever reads L2 | 1.3.0 Dec 23 2026: Transnistria's new leader (Neagu, sworn in Dec 18) + reader-facing why on the Russia spoke
SPOKE_TTL = 30 * 3600

TRACKER_USER_AGENT = (f'AsifahAnalytics-Europe-Moldova/{TRACKER_VERSION} '
                      f'(OSINT monitoring tool; +https://asifahanalytics.com)')
REDDIT_USER_AGENT = TRACKER_USER_AGENT

try:
    from gdelt_gateway import gdelt_fetch_probed as _gw_fetch_probed
    GDELT_GATEWAY = True
except ImportError:
    GDELT_GATEWAY = False
    print('[Moldova GDELT] gdelt_gateway unavailable -- direct calls (unpaced)')

_scan_lock = threading.Lock()


# ============================================================
# ACTORS
# ============================================================
# Mode discipline (per the scoping note):
#   Russia/interference dimensions = deniable actors -> measure attack/
#   attribution/amplification TEMPO (tape-like). Transnistria/Gagauzia have
#   claiming actors -> silence is itself a signal (actor-like). eu_accession is
#   the ANCHOR (inverted polarity -- good news de-escalates). energy_complex is
#   DISPLAY-ONLY (structural; scores only through the interpreter convergence
#   gate, like Kazakhstan's commodity_complex).

ACTORS = {
    'moldovan_government': {
        'name': 'Moldovan Government',
        'flag': '\U0001f1f2\U0001f1e9',
        'icon': '\U0001f3db\ufe0f',
        'color': '#0ea5e9',
        'role': 'Sandu, PAS, MFA, the EU-accession drive',
        'description': (
            'President Maia Sandu and the pro-Western PAS government. The '
            'incumbent anchor of the Western trajectory -- pursuing EU accession '
            '(candidate since June 2022, negotiations opened 2024) while managing '
            'a pro-Russian opposition, a frozen conflict, and recurring energy '
            'shocks. Watch: government messaging discipline under pressure, '
            'coalition stability, reform-package cadence, MFA statements on '
            'Transnistria and Russia. This is the actor whose resilience the '
            'whole contest measures.'
        ),
        'keywords': [
            'maia sandu', 'sandu', 'moldova government', 'moldovan government',
            'pas party', 'action and solidarity', 'moldova president',
            'moldova mfa', 'moldova foreign ministry', 'recean', 'dorin recean',
            'moldova reform', 'moldova pro-western', 'moldova cabinet',
            '\u043c\u0430\u0439\u044f \u0441\u0430\u043d\u0434\u0443',
            '\u043f\u0440\u0430\u0432\u0438\u0442\u0435\u043b\u044c\u0441\u0442\u0432\u043e \u043c\u043e\u043b\u0434\u043e\u0432\u044b',
            'guvernul moldovei', 'presedintele moldovei',
        ],
    },
    'russia_inbound': {
        'name': 'Russia (Inbound Levers)',
        'flag': '\U0001f1f7\U0001f1fa',
        'icon': '\U0001f43b',
        'color': '#ef4444',
        'role': 'Gazprom/Moldovagaz, FSB influence ops, hybrid pressure',
        'description': (
            'Moscow toward Chisinau, operating through DENIABLE levers rather than '
            'open force -- energy, money, information, and the frozen conflict. '
            'The dependency IS the leverage: the Cuciurgan plant in Transnistria '
            'ran on Russian gas and powered the pro-Western right bank until the '
            'Jan 1 2025 end of Ukraine transit. Add FSB-linked influence networks, '
            'Moldovagaz debt disputes, and coordinated disinformation. Tempo is '
            'measured in ATTACK / ATTRIBUTION / AMPLIFICATION -- the sensor never '
            'adjudicates a specific claim, it measures the tempo of the pressure.'
        ),
        'keywords': [
            'russia moldova', 'moscow chisinau', 'putin moldova', 'gazprom moldova',
            'moldovagaz', 'russian gas moldova', 'russia interference moldova',
            'russian influence moldova', 'fsb moldova', 'russia hybrid moldova',
            'kremlin moldova', 'russia destabilize moldova', 'russia pressure moldova',
            'moldova energy blackmail', 'russia disinformation moldova',
            '\u0440\u043e\u0441\u0441\u0438\u044f \u043c\u043e\u043b\u0434\u043e\u0432\u0430',
            '\u0432\u043c\u0435\u0448\u0430\u0442\u0435\u043b\u044c\u0441\u0442\u0432\u043e \u0440\u043e\u0441\u0441\u0438\u0438',
            'ingerinta rusa', 'santaj energetic',
        ],
    },
    'transnistria': {
        'name': 'Transnistria (Frozen Lever)',
        'flag': '\U0001f7e5',
        'icon': '\u2744\ufe0f',
        'color': '#f97316',
        'role': 'OGRF garrison, Cobasna depot, left-bank gas, pretext watch',
        'description': (
            'The breakaway region east of the Dniester -- the frozen conflict that '
            'could unfreeze. Hosts the Russian Operational Group of Forces (~1,500 '
            'troops) and the Cobasna ammunition depot (~20,000 tons of Soviet-era '
            'munitions, a few km from the Ukrainian border in a region bordering Odesa oblast -- a standing flank '
            'threat to Ukraine\'s most important remaining port). This is the '
            'classic CONFLICT-TRACKER read: watch for escalation language, '
            '"peacekeeper" framing, left-bank gas status, troop-activity reports, '
            'and above all a MANUFACTURED PRETEXT. Silence here is itself a '
            'signal -- claiming actors go quiet before they move.'
        ),
        'keywords': [
            'transnistria', 'transdniestria', 'tiraspol', 'pridnestrovie',
            'operational group of russian forces', 'ogrf', 'cobasna', 'colbasna',
            'russian peacekeepers moldova', 'russian troops transnistria',
            'transnistria escalation', 'transnistria gas', 'cuciurgan', 'mgres',
            'transnistria mobilization', 'security zone dniester', 'dniester',
            '\u043f\u0440\u0438\u0434\u043d\u0435\u0441\u0442\u0440\u043e\u0432\u044c\u0435',
            '\u0442\u0438\u0440\u0430\u0441\u043f\u043e\u043b\u044c',
            '\u043a\u043e\u0431\u0430\u0441\u043d\u0430',
            # v1.3.0 Dec 23 2026: Vitali Neagu won the Dec 13 vote (Chisinau does
            # not recognise it) and was sworn in Dec 18, replacing Krasnoselsky.
            'neagu', 'vitali neagu', 'vitaly neagu', 'transnistrian leader',
            'transnistrian president', '5+2', 'tryapitsyn',
            '\u043d\u044f\u0433\u0443',
        ],
    },
    'gagauzia': {
        'name': 'Gagauzia (Second Front)',
        'flag': '\U0001f7e8',
        'icon': '\U0001f3f4',
        'color': '#eab308',
        'role': 'Comrat, Gutul, autonomy pressure, pro-Russian south',
        'description': (
            'The autonomous, pro-Russian, Turkic-Christian region in the south -- '
            'a second internal pressure point Moscow cultivates. Governor Evghenia '
            'Gutul (Shor-aligned) is a recurring flashpoint between Comrat and '
            'Chisinau. Watch: autonomy-expansion demands, Gutul legal/political '
            'moves, Comrat-Chisinau confrontation, pro-Russian mobilization framing. '
            'A live Gagauzia crisis lets Moscow open a second front without '
            'touching Transnistria.'
        ),
        'keywords': [
            'gagauzia', 'gagauz', 'comrat', 'evghenia gutul', 'gutul', 'gutsul',
            'gagauzia autonomy', 'gagauzia moldova', 'gagauz protest',
            'gagauzia russia', 'gagauzia referendum', 'bashkan',
            '\u0433\u0430\u0433\u0430\u0443\u0437\u0438\u044f',
            '\u043a\u043e\u043c\u0440\u0430\u0442', '\u0433\u0443\u0446\u0443\u043b',
        ],
    },
    'interference_shor': {
        'name': 'Interference (Shor Network)',
        'flag': '\U0001f5f3\ufe0f',
        'icon': '\U0001f4b0',
        'color': '#a855f7',
        'role': 'Shor network, vote-buying, disinformation, electoral capture',
        'description': (
            'The industrial-scale election-interference machine -- the frontline of '
            'capture-from-within. Fugitive oligarch Ilan Shor\'s network ran '
            'large-scale vote-buying and disinformation in the 2024 presidential '
            'race and EU referendum. This dimension measures INTERFERENCE TEMPO '
            'against the electoral/accession calendar: vote-buying reporting, '
            'disinformation surges, banned-party reconstitution, illicit-finance '
            'flows. Deniable actor -- the sensor measures the tempo of reported '
            'interference, never adjudicates a specific ballot.'
        ),
        'keywords': [
            'ilan shor', 'shor network', 'shor party', 'vote buying moldova',
            'moldova disinformation', 'moldova election interference',
            'moldova electoral fraud', 'victory bloc', 'pobeda moldova',
            'moldova vote rigging', 'moldova illicit finance', 'moldova propaganda',
            'moldova fake news', 'moldova influence operation',
            '\u0438\u043b\u0430\u043d \u0448\u043e\u0440', '\u0448\u043e\u0440',
            '\u043f\u043e\u0431\u0435\u0434\u0430',
            'cumparare voturi', 'dezinformare moldova',
        ],
    },
    'eu_accession': {
        'name': 'EU Accession (The Anchor)',
        'flag': '\U0001f1ea\U0001f1fa',
        'icon': '\u2693',
        'color': '#22c55e',
        'role': 'Accession milestones, EU support -- the anchoring green-line',
        'description': (
            'The ANCHORING side of the contest -- the one dimension where good news '
            'genuinely stabilizes. Moldova is an EU candidate (June 2022) with '
            'negotiations opened; each accession milestone is integration momentum '
            'that offsets capture-pressure, and each is also a trigger for Russian '
            'counter-pressure. INVERTED polarity: accession progress reads as '
            'DE-ESCALATION. Watch: cluster openings, EU financial/energy support, '
            'reform benchmarks met, membership-timeline signals, Romania/EU '
            'solidarity.'
        ),
        'keywords': [
            'moldova eu accession', 'moldova european union', 'moldova eu candidate',
            'moldova eu membership', 'moldova accession negotiations',
            'moldova eu reform', 'moldova eu support', 'moldova brussels',
            'moldova eu funding', 'moldova enlargement', 'moldova eu cluster',
            'moldova romania eu', 'moldova european integration',
            'aderare ue moldova', 'integrare europeana moldova',
            '\u0435\u0432\u0440\u043e\u0438\u043d\u0442\u0435\u0433\u0440\u0430\u0446\u0438\u044f \u043c\u043e\u043b\u0434\u043e\u0432\u0430',
        ],
    },
    'energy_complex': {
        'name': 'Energy Complex (Display)',
        'flag': '\u26a1',
        'icon': '\U0001f6e2\ufe0f',
        'color': '#64748b',
        'role': 'Gas/electricity dependency -- DISPLAY-ONLY, convergence-gated',
        'description': (
            'The energy dependency that is Moldova\'s most reliable destabilizer -- '
            'the tariff->inflation->protest transmission belt. DISPLAY-ONLY here: '
            'like Kazakhstan\'s commodity complex, energy pressure is structural '
            '(Moldova is an acute importer every day of the year), so it never '
            'scores alone. Its analytical weight arrives through the interpreter\'s '
            'CONVERGENCE GATE -- energy stress counts only when it co-occurs with a '
            'live pressure vector (a Transnistria move, an interference spike, an '
            'accession milestone under attack).'
        ),
        'keywords': [
            'moldova energy', 'moldova gas', 'moldova electricity', 'moldova blackout',
            'moldova tariff', 'moldova power', 'moldova heating', 'moldova winter',
            'moldova energy crisis', 'moldova gas price', 'moldova energy security',
            'moldova romania electricity', 'moldova energy diversification',
            'criza energetica moldova', 'tarife moldova',
        ],
    },
}


# ============================================================
# GDELT QUERIES
# ============================================================

GDELT_QUERIES = {
    'eng': [
        '"moldova" AND ("sandu" OR "chisinau" OR "government")',
        '"moldova" AND ("russia" OR "gazprom" OR "interference")',
        '"moldova" AND ("transnistria" OR "tiraspol" OR "cobasna")',
        '"moldova" AND ("gagauzia" OR "comrat" OR "gutul")',
        '"moldova" AND ("shor" OR "vote buying" OR "disinformation")',
        '"moldova" AND ("eu accession" OR "european union" OR "candidate")',
        '"moldova" AND ("energy" OR "gas" OR "electricity" OR "blackout")',
        '"moldova" AND ("election" OR "referendum" OR "protest")',
    ],
    'rus': [
        '"\u043c\u043e\u043b\u0434\u043e\u0432\u0430" AND ("\u0441\u0430\u043d\u0434\u0443" OR "\u043a\u0438\u0448\u0438\u043d\u0451\u0432")',
        '"\u043c\u043e\u043b\u0434\u043e\u0432\u0430" AND ("\u043f\u0440\u0438\u0434\u043d\u0435\u0441\u0442\u0440\u043e\u0432\u044c\u0435" OR "\u0433\u0430\u0433\u0430\u0443\u0437\u0438\u044f")',
        '"\u043c\u043e\u043b\u0434\u043e\u0432\u0430" AND ("\u0440\u043e\u0441\u0441\u0438\u044f" OR "\u0448\u043e\u0440" OR "\u0433\u0430\u0437")',
    ],
    'ron': [
        '"moldova" AND ("sandu" OR "aderare" OR "transnistria")',
        '"moldova" AND ("ingerinta" OR "gagauzia" OR "energetic")',
    ],
}


# ============================================================
# TOPIC FILTER (Reddit gate)
# ============================================================

MOLDOVA_TOPIC_KEYWORDS = [
    'moldova', 'moldovan', 'chisinau', 'sandu', 'transnistria', 'tiraspol',
    'gagauzia', 'comrat', 'shor', 'gutul', 'cobasna', 'moldovagaz',
    'pridnestrovie', 'dniester', 'cuciurgan', 'moldovagaz', 'tiraspol', 'gagauz', 'giurgiulesti',
    'moldavia', 'moldovei', 'moldovan', 'r. moldova', 'молдав', 'приднестр',
    '\u043c\u043e\u043b\u0434\u043e\u0432\u0430', '\u043a\u0438\u0448\u0438\u043d\u0451\u0432',
    '\u043f\u0440\u0438\u0434\u043d\u0435\u0441\u0442\u0440\u043e\u0432\u044c\u0435',
]


# ============================================================
# RSS FEEDS (per-feed soft-fail; verify in boot logs on first deploy)
# ============================================================
# VERIFY-IN-LOGS: any feed logging 0 items across two scans needs its URL fixed.

RSS_FEEDS = [
    # v1.2.0: regional feeds are TOPIC-FILTERED -- only Moldova items pass.
    {'url': 'https://www.intellinews.com/feed',          'name': 'bne IntelliNews',   'weight': 0.85, 'topic_filter': True},
    {'url': 'https://balkaninsight.com/feed/',           'name': 'Balkan Insight',    'weight': 0.85, 'topic_filter': True},
    {'url': 'https://emerging-europe.com/feed/',         'name': 'Emerging Europe',   'weight': 0.80, 'topic_filter': True},
    # Dec 21 2026: RFE/RL's Moldova service now publishes as Europa Libera (Romanian); old feed returned 0 items
    {'url': 'https://news.google.com/rss/search?q=site:europalibera.md&hl=ro&gl=MD&ceid=MD:ro', 'name': 'RFE/RL Moldova', 'weight': 0.85},
    {'url': 'https://newsmaker.md/feed/',                'name': 'NewsMaker',         'weight': 0.80},
    {'url': 'https://www.zdg.md/feed/',                  'name': 'Ziarul de Garda',   'weight': 0.80},
]

# v1.2.0: Google News search feeds (publisher read per item).
GNEWS_QUERIES = [
    ('moldova', 'en'), ('transnistria', 'en'), ('moldova russia', 'en'),
    ('moldova drone', 'en'), ('gagauzia', 'en'), ('moldova EU accession', 'en'),
    ('Moldova Transnistria', 'ro'), ('Молдова Приднестровье', 'ru'),
    # Dec 26 2026: the Russian drone that came down at Soroca (Dec 23) with a
    # 90 kg thermobaric warhead was reported by Liga.net, European Pravda
    # (Eurointegration) and informat.ro, none of which our feeds read, so the
    # tracker saw one outlet and the drone line read L2. These three queries
    # add those outlets, and drone news in Romanian and Russian.
    ('moldova (site:news.liga.net OR site:eurointegration.com.ua OR site:informat.ro)', 'en'),
    ('Moldova dronă', 'ro'), ('Молдова беспилотник', 'ru'),
]
GNEWS_MAX_ITEMS = 20

try:
    from telegram_signals_europe import fetch_moldova_telegram_signals
    TELEGRAM_AVAILABLE = True
except ImportError:
    TELEGRAM_AVAILABLE = False
    print('[Moldova Tracker] Telegram signals unavailable')

# v1.3.0 Dec 23 2026: Bluesky, gated to Moldova topics (the accounts are broad:
# EUvsDisinfo and RFI Romania post on all of Europe).
try:
    from bluesky_signals_europe import fetch_bluesky_for_target
    BLUESKY_AVAILABLE = True
except ImportError:
    BLUESKY_AVAILABLE = False
    print('[Moldova Tracker] Bluesky signals unavailable')


# ============================================================
# REDIS HELPERS
# ============================================================

def _redis_get(key):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return None
    try:
        r = requests.get(f'{UPSTASH_REDIS_URL}/get/{key}',
                         headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
                         timeout=5)
        d = r.json()
        if d.get('result'):
            return json.loads(d['result'])
    except Exception as e:
        print(f'[Moldova Tracker] Redis get error: {str(e)[:120]}')
    return None


def _redis_set(key, value):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}',
                                   'Content-Type': 'application/json'},
                          json=['SET', key, json.dumps(value, default=str)],
                          timeout=10)
        return r.status_code == 200
    except Exception as e:
        print(f'[Moldova Tracker] Redis set error: {str(e)[:120]}')
        return False


def _redis_lpush_trim(key, value, max_len=120):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    try:
        requests.post(f'{UPSTASH_REDIS_URL}/lpush/{key}',
                      headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}',
                               'Content-Type': 'application/json'},
                      json={'value': json.dumps(value, default=str)}, timeout=10)
        requests.post(f'{UPSTASH_REDIS_URL}/ltrim/{key}/0/{max_len-1}',
                      headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'}, timeout=5)
        return True
    except Exception as e:
        print(f'[Moldova Tracker] Redis lpush error: {str(e)[:120]}')
        return False


def _acquire_scan_lock(ttl_sec=900):
    """Cross-worker atomic lock (SET NX EX) for the BACKGROUND loop only."""
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return True
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}',
                                   'Content-Type': 'application/json'},
                          json=['SET', SCAN_LOCK_KEY,
                                datetime.now(timezone.utc).isoformat(), 'NX', 'EX', ttl_sec],
                          timeout=8)
        return (r.json() or {}).get('result') == 'OK'
    except Exception as e:
        print(f'[Moldova Tracker] Scan lock error (proceeding): {str(e)[:120]}')
        return True


# ============================================================
# FETCHERS
# ============================================================

def _parse_pub_date(pub_str):
    if not pub_str:
        return None
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(pub_str).isoformat()
    except Exception:
        return pub_str


def _topical(text):
    t = text.lower()
    return any(kw in t for kw in MOLDOVA_TOPIC_KEYWORDS)


def _fetch_rss(url, source_name, weight=0.85, max_items=20, topic_filter=False):
    """Fetch over requests FIRST so transport failures are visible.

    The VERIFY-IN-LOGS note on RSS_FEEDS says any feed logging 0 items across
    two scans needs its URL fixed -- but feedparser.parse(url) reported a 403,
    a 404 and a genuinely empty feed all as 0 items, so the note could not be
    acted on. Now the status code is in the log.
    """
    out = []
    try:
        r = requests.get(_ER.fresh_url(url), headers={'User-Agent': TRACKER_USER_AGENT}, timeout=12)
        if r.status_code != 200:
            print(f'[Moldova RSS] {source_name}: HTTP {r.status_code} -- feed not read')
            return out
        feed = feedparser.parse(r.content)
        if getattr(feed, 'bozo', 0) and not (feed.entries or []):
            print(f'[Moldova RSS] {source_name}: unparseable feed '
                  f'({str(getattr(feed, "bozo_exception", ""))[:90]})')
            return out
        dropped = 0
        for entry in (feed.entries or [])[:max(max_items, 40 if topic_filter else max_items)]:
            title = entry.get('title', '')[:300]
            desc = (entry.get('summary') or entry.get('description') or '')[:600]
            if topic_filter and not _topical(title + ' ' + desc + ' ' + entry.get('link', '')):
                dropped += 1
                continue
            out.append({
                'title':       title,
                'description': desc,
                'url':         entry.get('link', ''),
                'published':   _parse_pub_date(entry.get('published') or entry.get('updated')),
                'source':      source_name,
                'source_type': 'rss',
                'feed':        'rss',
                'language':    'eng',
                'weight':      weight,
            })
        print(f'[Moldova RSS] {source_name}: {len(out)} items'
              + (f' ({dropped} off-topic dropped)' if dropped else ''))
    except Exception as e:
        print(f'[Moldova RSS] {source_name}: {str(e)[:120]}')
    return out


def _fetch_gnews(query, lang='en', max_items=GNEWS_MAX_ITEMS):
    """Google News search RSS; publisher from <source> or the ' - Outlet' suffix.
    Returns (items, ok)."""
    from urllib.parse import quote_plus
    region = {'en': ('en-US', 'US', 'US:en'), 'ro': ('ro', 'RO', 'RO:ro'),
              'ru': ('ru', 'RU', 'RU:ru')}.get(lang, ('en-US', 'US', 'US:en'))
    url = (f'https://news.google.com/rss/search?q={quote_plus(query + " when:7d")}'
           f'&hl={region[0]}&gl={region[1]}&ceid={region[2]}')
    out = []
    try:
        r = requests.get(url, headers={'User-Agent': TRACKER_USER_AGENT}, timeout=12)
        if r.status_code != 200:
            print(f'[Moldova GNews] "{query}": HTTP {r.status_code}')
            return out, False
        feed = feedparser.parse(r.content)
        for e in (feed.entries or [])[:max_items]:
            title = (e.get('title') or '')[:300]
            src = e['source'].get('title', '') if isinstance(e.get('source'), dict) else ''
            if not src and ' - ' in title:
                src = title.rsplit(' - ', 1)[1].strip()
            out.append({
                'title': title, 'description': '', 'url': e.get('link', ''),
                'published': _parse_pub_date(e.get('published')),
                'source': src or 'unknown', 'source_type': 'gnews', 'feed': 'gnews',
                'language': {'en': 'eng', 'ro': 'ron', 'ru': 'rus'}.get(lang, 'eng'),
                'weight': 0.80,
            })
        return out, True
    except Exception as e:
        print(f'[Moldova GNews] "{query}": {type(e).__name__}: {str(e)[:100]}')
        return out, False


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
    """Returns (articles, sensed). sensed=False means GDELT never answered --
    the caller must not read the empty list as Moldova being quiet, which on
    an inbound-target tracker would read as the capture pressure easing."""
    if GDELT_GATEWAY:
        raw, probe = _gw_fetch_probed(query, language=language,
                                      timespan=f'{days*24}h',
                                      maxrecords=max_records,
                                      label=f'moldova/{language}')
        return _shape_gdelt(raw, language), bool(probe.get('sensed'))

    params = {'query': query, 'mode': 'artlist', 'maxrecords': max_records,
              'format': 'json', 'sort': 'datedesc', 'timespan': f'{days*24}h',
              'sourcelang': language}
    try:
        resp = requests.get(GDELT_BASE_URL, params=params, timeout=(10, 25))
        if resp.status_code == 429:
            print('[Moldova GDELT] Rate limited (429) -- backing off')
            return [], False
        if resp.status_code != 200:
            print(f'[Moldova GDELT] HTTP {resp.status_code}')
            return [], False
        return _shape_gdelt(resp.json().get('articles') or [], language), True
    except Exception as e:
        print(f'[Moldova GDELT] {str(e)[:120]}')
        return [], False


def _fetch_newsapi(query='moldova', max_records=40):
    if not NEWSAPI_KEY:
        return []
    try:
        r = requests.get(NEWSAPI_BASE_URL,
                         params={'q': query, 'pageSize': max_records, 'language': 'en',
                                 'sortBy': 'publishedAt', 'apiKey': NEWSAPI_KEY},
                         timeout=10)
        if r.status_code != 200:
            print(f'[Moldova NewsAPI] HTTP {r.status_code}')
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
        print(f'[Moldova NewsAPI] {str(e)[:120]}')
        return []


def _fetch_brave(query='moldova russia transnistria', max_records=20):
    if not BRAVE_API_KEY:
        return []
    try:
        r = requests.get(BRAVE_BASE_URL,
                         headers={'Accept': 'application/json',
                                  'X-Subscription-Token': BRAVE_API_KEY},
                         params={'q': query, 'count': max_records, 'freshness': 'pw'},
                         timeout=10)
        if r.status_code != 200:
            print(f'[Moldova Brave] HTTP {r.status_code} -- not read')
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
        print(f'[Moldova Brave] {str(e)[:120]}')
        return []


def _fetch_reddit():
    """Honest, DESCRIPTIVE UA. Returns (posts, probe).

    The old comment -- "generic UAs get silently 403'd by Reddit" -- was
    answered with a Chrome impersonation, and in the Oct 4 log all five of
    these subreddits 403'd it. app.py's descriptive AsifahAnalytics UA drew
    429s and real posts from the same IP in the same cycle. Honest AND
    descriptive is the shape that works; Turkey's bare 'AsifahAnalytics/1.0'
    was refused too.
    """
    # v-Dec19-2026: Reddit closed its public feeds (see reddit_status.py).
    from reddit_status import reddit_off, closed_probe
    if reddit_off('Moldova Rhetoric'):
        return [], closed_probe()
    out = []
    subs = ['moldova', 'europe', 'geopolitics', 'worldnews', 'CredibleDefense']
    ua = REDDIT_USER_AGENT
    probe = {'attempted': 0, 'ok': 0, 'blocked': 0, 'status': {}}
    total = 0
    for sub in subs:
        probe['attempted'] += 1
        try:
            r = requests.get(f'https://www.reddit.com/r/{sub}/new.json?limit=25',
                             headers={'User-Agent': ua, 'Accept': 'application/json'},
                             timeout=8)
            if r.status_code != 200:
                probe['blocked'] += 1
                probe['status'][sub] = r.status_code
                print(f'[Moldova Reddit] r/{sub}: HTTP {r.status_code}')
                continue
            probe['ok'] += 1
            for child in (r.json().get('data', {}).get('children') or []):
                p = child.get('data', {})
                title = (p.get('title') or '').lower()
                if not any(kw in title for kw in MOLDOVA_TOPIC_KEYWORDS):
                    continue
                out.append({
                    'title':       p.get('title', '')[:300],
                    'description': (p.get('selftext') or '')[:400],
                    'url':         f"https://reddit.com{p.get('permalink', '')}",
                    'published':   datetime.fromtimestamp(
                        p.get('created_utc', 0), tz=timezone.utc).isoformat()
                        if p.get('created_utc') else None,
                    'source':      f'reddit-{sub}',
                    'source_type': 'reddit',
                    'language':    'eng',
                    'score':       p.get('score', 0),
                    'comments':    p.get('num_comments', 0),
                    'weight':      0.65,
                })
                total += 1
        except Exception as e:
            probe['blocked'] += 1
            probe['status'][sub] = type(e).__name__
            print(f'[Moldova Reddit] r/{sub}: {str(e)[:120]}')
        time.sleep(0.3)
    if probe['ok'] == 0:
        print(f'[Moldova Reddit] NOT SENSED -- 0 of {probe["attempted"]} subreddits '
              f'answered ({probe["status"]}). Missing data, not an absent conversation.')
    else:
        print(f'[Moldova Reddit] Total: {total} posts from '
              f'{probe["ok"]}/{probe["attempted"]} subreddits')
    return out, probe


def _fetch_all_articles():
    """Returns (unique_articles, sensing)."""
    articles = []
    sensing = {
        'rss':     {'attempted': 0, 'ok': 0, 'empty': []},
        'gnews':   {'attempted': 0, 'ok': 0, 'items': 0},
        'gdelt':   {'attempted': 0, 'sensed': 0},
        'newsapi': {'attempted': 0, 'ok': 0},
        'brave':   {'attempted': 0, 'ok': 0},
    }

    for feed in RSS_FEEDS:
        sensing['rss']['attempted'] += 1
        got = _fetch_rss(feed['url'], feed['name'], feed['weight'],
                         topic_filter=feed.get('topic_filter', False))
        if got:
            sensing['rss']['ok'] += 1
        else:
            sensing['rss']['empty'].append(feed['name'])
        articles.extend(got)

    for q, lang in GNEWS_QUERIES:
        sensing['gnews']['attempted'] += 1
        got, ok = _fetch_gnews(q, lang)
        if ok:
            sensing['gnews']['ok'] += 1
        sensing['gnews']['items'] += len(got)
        articles.extend(got)
        time.sleep(0.4)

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
        got = _fetch_newsapi('moldova', max_records=40)
        if got:
            sensing['newsapi']['ok'] += 1
        articles.extend(got)

    if len(articles) < 15:
        sensing['brave']['attempted'] += 1
        got = _fetch_brave('moldova russia transnistria', max_records=20)
        if got:
            sensing['brave']['ok'] += 1
        articles.extend(got)

    # Dec 30 2026: when Google refused a search of this scan, the country's own outlets
    # stand in for it (direct_feeds.py). A scan with no refused search is unchanged.
    if direct_feeds:
        for a in direct_feeds.fill('moldova', articles, 7):
            articles.append(dict(a, source_type='direct',
                                 language={'en': 'eng', 'ro': 'ron'}.get(a.get('language'), 'eng')))

    seen, unique = set(), []
    for a in articles:
        u = a.get('url')
        if u and u not in seen:
            seen.add(u)
            unique.append(a)
    # Dec 24 2026: old stories never set a level (recency_gate.py, shared with Africa and Asia).
    unique, sensing['recency'] = _ER.fresh(unique, 'Moldova Rhetoric')

    sensing['any_sensed'] = bool(
        sensing['rss']['ok'] or sensing['gdelt']['sensed'] or sensing['gnews']['ok']
        or sensing['newsapi']['ok'] or sensing['brave']['ok'])
    sensing['degraded'] = (
        sensing['gdelt']['attempted'] > 0
        and sensing['gdelt']['sensed'] == 0) or not sensing['any_sensed']
    return unique, sensing


# ============================================================
# COMMODITY READ (server-side, in-process -- never an HTTP self-call)
# ============================================================

def _read_commodity():
    """Read the commodity proxy IN-PROCESS. The proxy owns the absence-honest
    cascade; we inherit it. The interpreter CONVERGENCE-GATES this -- Moldova's
    energy pressure is structural (acute importer every day), so it never feeds
    the score alone, only when it co-occurs with a live pressure vector."""
    if not COMMODITY_PROXY_AVAILABLE:
        return None
    try:
        data = get_commodity_data('moldova')
        if not isinstance(data, dict):
            return None
        print(f"[Moldova Tracker] Commodity: pressure="
              f"{data.get('commodity_pressure', 0)} alert={data.get('alert_level')} "
              f"commodities={len(data.get('commodity_summaries') or [])} "
              f"stale={data.get('stale', False)}")
        return data
    except Exception as e:
        print(f'[Moldova Tracker] Commodity read failed: {str(e)[:120]}')
        return None


# ============================================================
# CLASSIFICATION (co-crediting)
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
    """Best-match actor gets PRIMARY credit (counts toward score); any other
    actor matching >= 2 keywords gets a co-credit copy (visible, not scored)."""
    CO_CREDIT_MIN = 2
    by_actor = {k: [] for k in ACTORS}
    for art in articles:
        scores = {}
        for key, defn in ACTORS.items():
            s = _score_article_for_actor(art, defn)
            if s >= 1:
                scores[key] = s
        if not scores:
            continue
        best = max(scores, key=lambda k: scores[k])
        cp = dict(art)
        cp['actor_score'] = scores[best]
        by_actor[best].append(cp)
        for key, s in scores.items():
            if key != best and s >= CO_CREDIT_MIN:
                cc = dict(art)
                cc['actor_score'] = s
                cc['co_credit'] = True
                by_actor[key].append(cc)
    return by_actor


# ============================================================
# THEATRE SCORE + BANDS
# ============================================================

def _compute_theatre_score(by_actor, articles):
    """Baseline +8: an inbound-target state under sustained hybrid pressure, not
    a hot war theatre.

    ABSENCE CAVEAT (v1.1.0): this is a volume metric. A blind scan scores
    BASELINE and bands 'normal' -- which on a capture-vs-anchor tracker reads
    as the pressure easing. The math is UNCHANGED so historical series stay
    comparable; the scan records result['sensing'] instead. energy_complex carries weight 0.0 -- DISPLAY-ONLY, scored
    only through the interpreter convergence gate (Moldova is an acute energy
    importer every day of the year; scoring it directly would pin the theatre
    permanently high). eu_accession is the ANCHOR: its articles are counted for
    visibility but weighted low -- accession momentum is measured as a
    de-escalatory read by the interpreter, not as theatre pressure."""
    BASELINE = 8
    actor_weights = {
        'moldovan_government': 0.60,
        'russia_inbound':      0.95,
        'transnistria':        1.00,   # the unfreeze risk carries the most weight
        'gagauzia':            0.70,
        'interference_shor':   0.90,
        'eu_accession':        0.30,   # anchor -- low theatre weight (de-esc read lives in interpreter)
        'energy_complex':      0.00,   # DISPLAY-ONLY -- see convergence gate
    }
    score = BASELINE
    for key, arts in by_actor.items():
        w = actor_weights.get(key, 0.7)
        score += min(25, sum(a.get('weight', 0.7) for a in arts
                             if not a.get('co_credit')) * w)
    return max(0, min(100, int(score)))


def _alert_level_from_score(score):
    if score >= 80:
        return 'critical'
    if score >= 60:
        return 'high'
    if score >= 40:
        return 'elevated'
    return 'normal'


# ============================================================
# SPOKE EMISSION
# ============================================================

_SPOKE_LEVEL_BY_ALERT = {'normal': 1, 'elevated': 2, 'high': 3, 'critical': 4}


def _redis_post_setex(key, value, ttl):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}',
                                   'Content-Type': 'application/json'},
                          json=['SET', key, json.dumps(value, default=str), 'EX', int(ttl)], timeout=10)
        return r.status_code == 200
    except Exception as e:
        print(f'[Moldova Tracker] Redis setex error: {str(e)[:120]}')
        return False


def _write_canonical_spoke_fingerprint(result, fingerprints):
    """crosstheater:moldova:fingerprint -- the Russia wheel's reader is deployed
    and listening. node_class = inbound_target (Russia acts UPON Moldova; same
    taxonomy tier as Greenland/Arctic ring and the US influence slice).

    SURFACE-ONLY: node_class documents the taxonomy tier; no polarity is wired
    into any score. That remains a wheel scoping decision, not plumbing. The
    spoke carries the pressure-vs-anchor balance so the GPI Russia recompute can
    read Moldova as an inbound-target data point in the network read."""
    alert = result.get('alert_level', 'normal')
    _rp = result.get('russia_pressure') or {}
    fp = {
        'ts':          datetime.now(timezone.utc).isoformat(),
        'country':     'moldova',
        'node_class':  'inbound_target',
        # v1.2.0: the strongest corroborated lever, not the volume band
        'level':       int(_rp.get('level') or 0),
        'thin_read':   bool(result.get('thin_read')),
        'airspace_watch':        fingerprints.get('airspace_watch', {}),
        'score':       result.get('theatre_score', 0),
        'alert_level': alert,
        # Moldova-specific slices (the pressure-vs-anchor balance)
        'energy_lever':          fingerprints.get('energy_lever', {}),
        'interference_tempo':    fingerprints.get('interference_tempo', {}),
        'transnistria_watch':    fingerprints.get('transnistria_watch', {}),
        'gagauzia_watch':        fingerprints.get('gagauzia_watch', {}),
        'accession_momentum':    fingerprints.get('accession_momentum', {}),
        'commodity_convergence': fingerprints.get('commodity_convergence', {}),
    }
    try:
        _redis_post_setex('spoke:russia:moldova', {
            'ts': fp['ts'], 'spoke': 'moldova', 'hub': 'russia', 'node_class': 'inbound_target',
            'level': fp['level'], 'thin_read': fp['thin_read'],
            'relationship': ('Capture from within: Transnistria garrison and Cobasna depot, energy, '
                             'interference networks, Gagauzia -- and now drones crossing from the Odesa strikes.'),
            'lever': _rp.get('lever'), 'top_signal': _rp.get('top_signal', ''),
            # v1.3.0: reader-facing line for the wheel panel (was falling back to `relationship`)
            'why': ('Russia keeps about 1,500 troops and a large ammunition depot in breakaway '
                    'Transnistria, next to Ukraine\'s Odesa region, and uses gas and political '
                    'networks to pull Moldova back from the EU.'),
            'capture_vs_anchor': (result.get('capture_vs_anchor') or {}).get('tilt'),
            'source': 'rhetoric_tracker_moldova', 'version': TRACKER_VERSION,
        }, SPOKE_TTL)
        _redis_set(SPOKE_KEY_CANONICAL, fp)
        print('[Moldova Tracker] Canonical spoke fingerprint written '
              '(crosstheater:moldova:fingerprint, node_class=inbound_target)')
    except Exception as e:
        print(f'[Moldova Tracker] Canonical fingerprint write failed: {e}')


# ============================================================
# MAIN SCAN
# ============================================================

def run_moldova_rhetoric_scan(force=False):
    if not force:
        cached = _redis_get(REDIS_KEY_LATEST)
        if cached and cached.get('cached_at'):
            try:
                age = (datetime.now(timezone.utc)
                       - datetime.fromisoformat(cached['cached_at'])).total_seconds()
                if age < REFRESH_INTERVAL_SEC:
                    cached['cache_status'] = 'hit'
                    return cached
            except Exception:
                pass

    print('[Moldova Tracker] Starting fresh scan...')
    started = time.time()

    articles, sensing = _fetch_all_articles()
    # Dec 24 2026: the US line, from the articles above (us_spokes.py, shared). No fetch of its own.
    try:
        import us_spoke_countries
        us_spoke_countries.run('moldova', articles)
    except Exception as _us_err:
        print(f"[US spokes] moldova skipped: {str(_us_err)[:80]}")
    print(f'[Moldova Tracker] Articles: {len(articles)} '
          f'(RSS {sensing["rss"]["ok"]}/{sensing["rss"]["attempted"]}, '
          f'GNews {sensing["gnews"]["ok"]}/{sensing["gnews"]["attempted"]} ({sensing["gnews"]["items"]} items), '
          f'GDELT {sensing["gdelt"]["sensed"]}/{sensing["gdelt"]["attempted"]} sensed)')
    if sensing['rss']['empty']:
        print(f'[Moldova Tracker] Feeds returning nothing: '
              f'{", ".join(sensing["rss"]["empty"])}')
    if not sensing['any_sensed']:
        print('[Moldova Tracker] BLIND -- no source family answered. The score '
              'below is the BASELINE FLOOR, not a measurement of easing pressure.')
    elif sensing['degraded']:
        print('[Moldova Tracker] DEGRADED -- GDELT contributed nothing this scan.')
    reddit_signals, reddit_probe = _fetch_reddit()
    sensing['reddit'] = reddit_probe
    telegram_messages = []
    if TELEGRAM_AVAILABLE:
        try:
            telegram_messages = fetch_moldova_telegram_signals() or []
            print(f'[Moldova Tracker] Telegram: {len(telegram_messages)} messages')
        except Exception as e:
            print(f'[Moldova Tracker] Telegram fetch error: {str(e)[:120]}')
    sensing['telegram'] = {'messages': len(telegram_messages)}
    bluesky_signals = []
    if BLUESKY_AVAILABLE:
        try:
            raw = fetch_bluesky_for_target('moldova') or []
            bluesky_signals = [b for b in raw
                               if _topical('%s %s' % (b.get('title', ''), b.get('description', '')))]
            print(f'[Moldova Tracker] Bluesky: {len(bluesky_signals)} on-topic of {len(raw)} posts')
        except Exception as e:
            print(f'[Moldova Tracker] Bluesky fetch error: {str(e)[:120]}')
    sensing['bluesky'] = {'posts': len(bluesky_signals)}
    commodity_data = _read_commodity()

    by_actor = _classify_articles(articles)
    actor_summaries = {}
    for key, arts in by_actor.items():
        d = ACTORS[key]
        actor_summaries[key] = {
            'name': d['name'], 'flag': d['flag'], 'icon': d['icon'],
            'color': d['color'], 'role': d['role'], 'description': d['description'],
            'article_count': len(arts), 'top_articles': arts[:5],
            'display_only': key == 'energy_complex',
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
    # Telegram joins the classification pass (RU-first, where Gagauzia/Shor stories break)
    for _k, _arts in _classify_articles(telegram_messages + bluesky_signals).items():
        by_actor[_k].extend(_arts)
        actor_summaries[_k]['article_count'] += len(_arts)
    articles_ru = [a for a in articles if a.get('language') == 'rus']
    articles_ro = [a for a in articles if a.get('language') == 'ron']

    scan_data = {
        'articles_en':     articles_en,
        'articles_ru':     articles_ru,
        'articles_ro':     articles_ro,
        'reddit_signals':  reddit_signals,
        'telegram_messages': telegram_messages,
        'bluesky_signals': bluesky_signals,
        'sensing':         sensing,
        'by_actor':        by_actor,
        'actor_summaries': actor_summaries,
        'theatre_score':   score,
        'alert_level':     alert,
        'commodity_data':  commodity_data,
    }

    interpretation = interpret_signals(scan_data)

    # v1.2.0: per-actor levels (breadth + red lines, capped L4)
    for _k, _lv in (interpretation.get('actor_levels') or {}).items():
        if _k in actor_summaries:
            actor_summaries[_k]['level'] = _lv['level']
            actor_summaries[_k]['outlet_count'] = _lv['outlet_count']

    # -- Structural-breach band floor. theatre_score is article VOLUME, so a
    #    BREACHED Transnistria/energy-cutoff/interference line can sit at
    #    'normal' on volume alone and get buried in the GPI rollup. Floor the
    #    band so a genuine breach reads at least 'high' ('critical' when two or
    #    more stack). Floors only, never lowers.
    _rl = (interpretation.get('red_lines') or {}).get('triggered') or []
    _structural = sum(1 for r in _rl if r.get('status') == 'BREACHED'
                      and r.get('id') in ('transnistria_mobilization', 'energy_cutoff',
                                          'election_capture', 'gagauzia_escalation'))
    _RANK = {'normal': 0, 'elevated': 1, 'high': 2, 'critical': 3}
    if _structural >= 2:
        score = max(score, 70)
        if _RANK['critical'] > _RANK.get(alert, 0):
            alert = 'critical'
    elif _structural >= 1:
        score = max(score, 55)
        if _RANK['high'] > _RANK.get(alert, 0):
            alert = 'high'
    if _structural:
        print(f'[Moldova Tracker] Structural-breach floor applied: '
              f'{_structural} breach(es) -> band {alert}, score {score}')

    # -- Off-ramp / anchoring maturity (shared schema with Iran/Ukraine/Armenia/
    #    Kazakhstan). For Moldova the "green lines" are ACCESSION ANCHORING
    #    momentum -- the de-escalatory side of the contest.
    _green = interpretation.get('green_lines') or {}
    _green_active = _green.get('active_count', 0)
    _offramp = ('signed' if _green_active >= 3
                else 'framework' if _green_active >= 1 else 'none')

    elapsed = round(time.time() - started, 1)
    result = {
        'theatre':           'moldova',
        'flag':              '\U0001f1f2\U0001f1e9',
        'display_name':      'Moldova',
        'tracker_name':      'Moldova Capture-vs-Anchor Tracker',
        'theatre_score':     score,
        'alert_level':       alert,
        'pressure_score':    score,
        'tracker_version':   TRACKER_VERSION,
        'scanned_at':        datetime.now(timezone.utc).isoformat(),
        'top_indicator':     interpretation.get('top_indicator'),
        'thin_read':         bool(interpretation.get('thin_read')),
        'corpus_health':     interpretation.get('corpus_health'),
        'russia_pressure':   interpretation.get('russia_pressure'),
        'airspace_watch':    interpretation.get('airspace_watch'),
        'telegram_count':    len(telegram_messages),
        'bluesky_count':     len(bluesky_signals),
        # Absence-honest sensing record. any_sensed=False means nothing
        # answered, and theatre_score is then the baseline floor.
        'sensing':           sensing,
        'sensing_degraded':  bool(sensing.get('degraded')),
        'any_source_sensed': bool(sensing.get('any_sensed')),
        'cached_at':         datetime.now(timezone.utc).isoformat(),
        'scan_duration_sec': elapsed,
        'cache_status':      'fresh',
        'total_articles':    len(articles),
        'articles_by_source': {
            'rss':     sum(1 for a in articles if a.get('source_type') == 'rss'),
            'gnews':   sum(1 for a in articles if a.get('source_type') == 'gnews'),
            'gdelt':   sum(1 for a in articles if a.get('source_type') == 'gdelt'),
            'newsapi': sum(1 for a in articles if a.get('source_type') == 'newsapi'),
            'brave':   sum(1 for a in articles if a.get('source_type') == 'brave'),
        },
        'reddit_count':    len(reddit_signals),
        'articles_en':     articles_en,
        'articles_ru':     articles_ru,
        'articles_ro':     articles_ro,
        'actor_summaries': actor_summaries,
        'so_what':         interpretation.get('so_what'),
        'top_signals':     interpretation.get('top_signals') or [],
        'red_lines':       interpretation.get('red_lines'),
        'green_lines':     interpretation.get('green_lines'),
        # -- Moldova vector payloads --
        'energy_lever':          interpretation.get('energy_lever'),
        'interference_tempo':    interpretation.get('interference_tempo'),
        'transnistria_watch':    interpretation.get('transnistria_watch'),
        'gagauzia_watch':        interpretation.get('gagauzia_watch'),
        'accession_momentum':    interpretation.get('accession_momentum'),
        'capture_vs_anchor':     interpretation.get('capture_vs_anchor'),
        'commodity_convergence': interpretation.get('commodity_convergence'),
        'election_clock':        interpretation.get('election_clock'),
        # -- commodity passthrough for the page card (display) --
        'commodity_snapshot': ({
            'pressure':    (commodity_data or {}).get('commodity_pressure', 0),
            'alert':       (commodity_data or {}).get('alert_level'),
            'commodities': [(c.get('commodity') or c.get('name'))
                            for c in ((commodity_data or {}).get('commodity_summaries') or [])][:6],
            'stale':       (commodity_data or {}).get('stale', False),
            'present':     commodity_data is not None,
        }),
        'de_escalation_maturity': _offramp,
        'cross_theater_fingerprints': interpretation.get('cross_theater_fingerprints'),
        'composite_modifier':  interpretation.get('composite_modifier', 0),
        'interpreter_version': interpretation.get('interpreter_version'),
        'disclaimer':          interpretation.get('disclaimer'),
    }

    result['alert_level_volume'] = alert_volume   # Dec 24 2026: the uncapped volume word, for the record
    # Dec 23 2026: numeric platform level (L0-L6) and the shared level rule
    # (level_gate.py), before the cache and fingerprint writes. Word -> number
    # uses this tracker's own _SPOKE_LEVEL_BY_ALERT; the stronger integer read
    # (russia_pressure.level, the corroborated lever) wins when higher. The word
    # then follows the gated number so the page, the Europe BLUF and the number
    # agree. (The Russia spoke and canonical fingerprint keep carrying
    # russia_pressure.level, an independent lever read.)
    _rp_lv = (result.get('russia_pressure') or {}).get('level')
    result['theatre_level'] = max(_SPOKE_LEVEL_BY_ALERT.get(result['alert_level'], 1),
                                  _rp_lv if isinstance(_rp_lv, int) and not isinstance(_rp_lv, bool) else 0)
    try:
        import level_gate
        result['theatre_label'] = level_gate.PLATFORM_LADDER[min(6, result['theatre_level'])][0]
        _platform = {k: {'label': v[0]} for k, v in level_gate.PLATFORM_LADDER.items()}
        result = level_gate.apply(result, 'moldova', ladder=_platform, articles=articles)
        _lv = int(result['theatre_level'])
        if _lv != _SPOKE_LEVEL_BY_ALERT.get(result['alert_level']):
            result['alert_level'] = ('critical' if _lv >= 4 else 'high' if _lv == 3
                                     else 'elevated' if _lv == 2 else 'normal')
        alert = result['alert_level']
    except Exception as _lg_err:
        print(f'[Moldova Tracker] level gate skipped: {str(_lg_err)[:80]}')

    _redis_set(REDIS_KEY_LATEST, result)
    fps = interpretation.get('cross_theater_fingerprints') or {}
    _write_canonical_spoke_fingerprint(result, fps)   # Russia wheel

    # Tempo emit (corpus-health denominator so the engine suppresses quiet calls
    # when feeds die instead of hallucinating menace from an outage).
    if TEMPO_AVAILABLE:
        try:
            emit_tempo_sample('moldova', corpus_size=len(articles),
                              signal_count=len(result['top_signals']))
        except Exception as e:
            print(f'[Moldova Tracker] Tempo emit failed: {str(e)[:100]}')

    _redis_lpush_trim(REDIS_KEY_HISTORY, {
        'cached_at':     result['cached_at'],
        'theatre_score': result['theatre_score'],
        'alert_level':   result['alert_level'],
        'top_signals':   result['top_signals'][:5],
        'top_indicator': result.get('top_indicator'),
        'thin_read':     result.get('thin_read'),
        'russia_level':  (result.get('russia_pressure') or {}).get('level'),
    })

    print(f'[Moldova Tracker] Scan complete: score={score}, alert={alert}, '
          f'articles={len(articles)}, elapsed={elapsed}s')
    return result


# ============================================================
# BACKGROUND REFRESH
# ============================================================

def _background_refresh():
    time.sleep(210)
    while True:
        try:
            import scan_turn                 # Dec 31 2026: a taken lock no longer skips a cycle
            def _scan():
                with _scan_lock:
                    run_moldova_rhetoric_scan(force=True)
            scan_turn.run('rhetoric_tracker_moldova', _scan)
        except Exception as e:
            print(f'[Moldova Tracker] Background error: {str(e)[:120]}')
        time.sleep(REFRESH_INTERVAL_SEC)


def start_background_refresh():
    t = threading.Thread(target=_background_refresh, daemon=True)
    t.start()
    print('[Moldova Tracker] Background refresh thread started '
          '(6h cycle, cross-worker lock)')


# ============================================================
# ENDPOINTS
# ============================================================

def register_moldova_rhetoric_endpoints(app):

    @app.route('/api/rhetoric/moldova', methods=['GET'])
    def api_rhetoric_moldova():
        try:
            force = request.args.get('force', 'false').lower() == 'true'
            return jsonify(run_moldova_rhetoric_scan(force=force))
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)[:200],
                            'theatre': 'moldova'}), 500

    @app.route('/api/rhetoric/moldova/summary', methods=['GET'])
    def api_rhetoric_moldova_summary():
        try:
            d = run_moldova_rhetoric_scan(force=False)
            return jsonify({
                'success':          True,
                'theatre':          'moldova',
                'flag':             '\U0001f1f2\U0001f1e9',
                'display_name':     'Moldova',
                'theatre_score':    d.get('theatre_score', 0),
                'alert_level':      d.get('alert_level', 'normal'),
                'top_signals':      (d.get('top_signals') or [])[:3],
                'so_what_scenario': (d.get('so_what') or {}).get('scenario'),
                'capture_vs_anchor': (d.get('capture_vs_anchor') or {}).get('balance'),
                'top_indicator':    d.get('top_indicator'),
                'thin_read':        d.get('thin_read'),
                'cached_at':        d.get('cached_at'),
            })
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)[:200]}), 500

    @app.route('/api/rhetoric/moldova/history', methods=['GET'])
    def api_rhetoric_moldova_history():
        if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
            return jsonify({'success': False, 'error': 'Redis not configured', 'history': []})
        try:
            limit = min(int(request.args.get('limit', 30)), 120)
            r = requests.get(
                f'{UPSTASH_REDIS_URL}/lrange/{REDIS_KEY_HISTORY}/0/{limit-1}',
                headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'}, timeout=8)
            raw = (r.json().get('result') or []) if r.status_code == 200 else []
            history = []
            for item in raw:
                try:
                    history.append(json.loads(item))
                except Exception:
                    pass
            return jsonify({'success': True, 'theatre': 'moldova',
                            'count': len(history), 'history': history})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)[:200], 'history': []}), 500

    print('[Moldova Tracker] Endpoints registered: /api/rhetoric/moldova, '
          '/summary, /history')
