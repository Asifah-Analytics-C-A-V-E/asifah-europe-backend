"""
=======================================================================
  ASIFAH ANALYTICS -- TURKEY RHETORIC TRACKER
  v1.5.0 (Nov 3 2026)
=======================================================================

v1.5.0 (Nov 3 2026) -- THE HUB LISTENS
  1. HUB READ. Turkey is the platform's busiest wheel, but this tracker only
     ever WROTE: Greece, Cyprus, Azerbaijan, Armenia and Kazakhstan publish
     spoke:turkey:<c> every scan and nothing here read them back (the GPI on
     the ME backend did; Turkey's own page did not). The scan now reads the
     wheel through spoke_wheel_reader.read_wheel('turkey'), joins it with the
     projection footprints (Libya / Syria / Iraq / West Bank) and this scan's
     own Israel and Lebanon reads, and publishes result['hub_read'] and
     result['spoke_reads']. Same convergence gate as the GPI, so the page
     and the GPI cannot disagree.
  2. Turkey now WRITES its Israel spoke: spoke:israel:turkey (node_class
     friction, 30h TTL). The Israel wheel registry has listed Turkey as a
     friction node since July; nothing was emitting it.
  3. Interpreter v1.1 -- red lines need two outlets (europe_evidence), every
     line carries its evidence, and the buffer-zone phrases are Turkey-
     anchored. top_indicator / thin_read / corpus_health on the result.
  4. Google News (EN + TR) added: publisher-attributed breadth, so a story
     carried by Reuters and Hurriyet counts as two outlets, not one feed.
  5. Evidence cap on the alert band: with no red line APPROACHING the band
     cannot exceed 'elevated'; with none BREACHED it cannot exceed 'high'.
     theatre_score is UNCHANGED (history stays comparable); the raw band is
     kept as alert_level_raw.
  6. The crosstheater dict carries lebanon_vector_stage capped at 4 (the L5
     assertion rule -- presence is not hostilities); the raw rung is
     lebanon_vector_rung.
  7. ?force=true is rate-limited to one fresh scan per 10 minutes.
  8. Upstash env vars accept the *_REST_URL / *_REST_TOKEN spellings.

v1.4.0 (Oct 4 2026)

v1.4.0 (Oct 4 2026) -- SOURCE DISCIPLINE PASS
  1. GDELT routes through gdelt_gateway, replacing this file's private
     circuit breaker. The private breaker WORKED -- in the Oct 4 log Turkey
     finished in 11.5s while Hungary, with no breaker, took 474.87s on the
     same outage. That is precisely why it should be shared rather than
     reimplemented per file: one breaker that every tracker trips and reads,
     instead of nine that each learn the outage separately.
  2. Reddit User-Agent is now descriptive, not bare. IMPORTANT NUANCE: this
     file was ALREADY honest -- it sent 'AsifahAnalytics/1.0' -- and all
     seven subreddits still returned 403. So the dividing line is not simply
     honest-vs-spoofed. app.py's working UA carries a product, a version AND
     a descriptive parenthetical with a contact URL; both the Chrome spoof
     (other trackers) and the bare token (this one) were refused. The UA
     below matches the shape that is actually getting answered.
  3. RSS transport failures are visible; nine feeds were being read through
     feedparser.parse(url), which reports a 403, a 404 and an empty feed
     identically.
  4. Absence-honest sensing block in the result payload.

The platform's first SWING-STATE tracker. Multi-actor rhetoric tracker
for Turkey, aggregating signals across:
  - RSS: Turkish state-adjacent press AS ACTOR SOURCES (Daily Sabah,
    Hurriyet DN, TRT World, Anadolu), opposition (Duvar English), and
    inbound/analyst layer (JPost, Times of Israel, Al-Monitor, MEE)
  - GDELT multi-language queries (English + Turkish + Russian)
  - NewsAPI fallback, Brave Search tertiary fallback
  - Telegram (Turkey subset of Europe channels -- ClashReport is
    Turkish-origin OSINT, already in the roster)
  - Bluesky (generic per-target fetch; handles tagged 'turkey' or '*')
  - Reddit (/r/Turkey, /r/lebanon, /r/syriancivilwar, /r/Israel,
    /r/geopolitics) -- the Lebanon vector surfaces in r/lebanon before
    it makes wire copy

Calls turkey_signal_interpreter.interpret_signals() for the analytical
layer: dual alignment indices (NATO-anchor vs strategic-autonomy),
Lebanon-vector playbook ladder, mirror-imaging friction index,
constitutional-clock multiplier.

Writes Redis cache key 'rhetoric:turkey:latest'.
Writes cross-theater fingerprints fingerprint:turkey:* (shared Redis,
read by Lebanon / Israel / Syria trackers on the ME backend + both
ME and Europe regional BLUFs -- Hungary dual-theater precedent).

ACTOR FRAMEWORK (7 actors):
  - turkish_presidency           (Erdogan, palace, comms directorate)
  - turkish_mfa_defense          (Fidan/MFA + MSB/TSK)
  - turkish_state_media          (TRT/Anadolu/Sabah -- the actor's voice)
  - turkish_opposition           (CHP/Imamoglu, domestic pressure)
  - israel_on_turkey             (INBOUND -- mirror-imaging input)
  - nato_western_track           (Alliance cooperation signals)
  - east_alignment_track         (Russia/Iran/SCO coordination signals)

ENDPOINTS:
  GET /api/rhetoric/turkey
  GET /api/rhetoric/turkey/summary
  GET /api/rhetoric/turkey/history
=======================================================================
"""

import os
import json
import time
import threading
import re
import requests
import feedparser
import evidence_rules as _ER   # Dec 24 2026: fresh news, whole words, two outlets (shared rules)
import black_sea_mines as _BSM   # Jan 1 2027: sea mines, from the headline
from datetime import datetime, timezone
from flask import jsonify, request

try:
    from telegram_signals_europe import fetch_turkey_telegram_signals
    TELEGRAM_AVAILABLE = True
except ImportError:
    TELEGRAM_AVAILABLE = False
    print('[Turkey Rhetoric] Telegram signals not available')

try:
    from bluesky_signals_europe import fetch_bluesky_for_target
    BLUESKY_AVAILABLE = True
except ImportError:
    BLUESKY_AVAILABLE = False
    print('[Turkey Rhetoric] Bluesky signals not available')

from turkey_signal_interpreter import interpret_signals, build_hub_read, spoke_reads_from_hub

try:
    from europe_feeds import gnews_url, fetch_rss_items
    FEEDS_AVAILABLE = True
except ImportError:
    FEEDS_AVAILABLE = False
    print('[Turkey Rhetoric] europe_feeds not available -- Google News skipped')

try:
    from spoke_wheel_reader import read_wheel
    WHEEL_AVAILABLE = True
except ImportError:
    WHEEL_AVAILABLE = False
    print('[Turkey Rhetoric] spoke_wheel_reader not available -- hub read skipped')

# ============================================================
# CONFIGURATION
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

REDIS_KEY_LATEST     = 'rhetoric:turkey:latest'
REDIS_KEY_HISTORY    = 'rhetoric:turkey:history'
REFRESH_INTERVAL_SEC = 6 * 3600

TRACKER_VERSION = '1.10.0'   # Jan 1 2027 (1.10.0): sea mines, from the headline, on the Black Sea lane | Dec 24 2026 (1.9.1): no publisher names; red lines read headlines that name Turkey | 1.9.0 Dec 24 2026: only this week's news sets a level; whole words; L3 needs two outlets | 1.8.0 Dec 23 2026: Black Sea & Straits lane (ship strikes, shadow fleet, Montreux; EN/TR queries; black_sea block on the payload, not scored) | 1.7.0 Dec 19 2026: Kurdish-language sources (GDELT Kurmanji + Sorani; Rudaw and Kurdistan24 via Google News; Turkish-language Kurdish-file query) | 1.6.0 Nov 21 2026: spoke:turkey:lebanon (Lebanon joins the Turkey wheel); Lebanon-Turkey news queries

TRACKER_USER_AGENT = (f'AsifahAnalytics-Europe-Turkey/{TRACKER_VERSION} '
                      f'(OSINT monitoring tool; +https://asifahanalytics.com)')
REDDIT_USER_AGENT = TRACKER_USER_AGENT

try:
    from gdelt_gateway import gdelt_fetch_probed as _gw_fetch_probed
    GDELT_GATEWAY = True
except ImportError:
    GDELT_GATEWAY = False
    print('[Turkey GDELT] gdelt_gateway unavailable -- direct calls (local breaker)')

_scan_lock = threading.Lock()
_last_force = {'ts': 0.0}
FORCE_MIN_INTERVAL = 600      # seconds between public ?force=true fresh scans

SPOKE_KEY_ISRAEL = 'spoke:israel:turkey'
SPOKE_KEY_LEBANON = 'spoke:turkey:lebanon'   # v1.6.0
SPOKE_TTL        = 30 * 3600  # platform spoke convention

# ============================================================
# RSS FEEDS
# Verify on first deploy via articles_by_source counts (the Badil
# lesson): any feed returning zero gets its URL researched, not trusted.
# ============================================================

RSS_FEEDS = [
    # -- Turkish state-adjacent press: ACTOR SOURCES, not just coverage --
    # Dec 21 2026: Daily Sabah refuses the server (403) and no other feed URL works; Anadolu world desk added
    {'name': 'Anadolu Agency World',   'url': 'https://www.aa.com.tr/en/rss/default?cat=world',          'weight': 0.85},
    {'name': 'Hurriyet Daily News',    'url': 'https://www.hurriyetdailynews.com/rss/news',              'weight': 0.85},  # Dec 21 2026: /rss is an empty template
    # Dec 21 2026: TRT World's relaunched site has no RSS; Google News lane (its Telegram lane still works)
    {'name': 'TRT World',              'url': 'https://news.google.com/rss/search?q=site:trtworld.com&hl=en&gl=US&ceid=US:en', 'weight': 0.85},
    {'name': 'Anadolu Agency',         'url': 'https://www.aa.com.tr/en/rss/default?cat=guncel',         'weight': 0.90},
    # -- Turkish opposition / independent --
    # Dec 21 2026: Duvar English closed in March 2025. Two independent English outlets instead.
    {'name': 'Turkish Minute',         'url': 'https://www.turkishminute.com/feed/',                     'weight': 0.80},
    {'name': 'bianet English',         'url': 'https://bianet.org/english.rss',                          'weight': 0.80},
    # Dec 21 2026: Kurdish-language (Kurmanji) coverage; the only working Kurdish RSS from Turkey found
    {'name': 'bianet Kurdi',           'url': 'https://bianet.org/kurdi.rss',                            'weight': 0.80},
    # -- Inbound (Israeli) + analyst layer --
    {'name': 'Jerusalem Post ME',      'url': 'https://www.jpost.com/rss/rssfeedsmiddleeastnews.aspx',   'weight': 0.85},
    {'name': 'Times of Israel',        'url': 'https://news.google.com/rss/search?q=site:timesofisrael.com&hl=en&gl=US&ceid=US:en',                     'weight': 0.85},
    {'name': 'Al-Monitor',             'url': 'https://www.al-monitor.com/rss',                          'weight': 0.90},
    {'name': 'Middle East Eye',        'url': 'https://www.middleeasteye.net/rss',                       'weight': 0.75},
]

# ============================================================
# ACTORS
# ============================================================

ACTORS = {
    'turkish_presidency': {
        'name': 'Turkish Presidency',
        'flag': '\U0001f1f9\U0001f1f7',
        'icon': '\U0001f3db\ufe0f',
        'color': '#e11d48',
        'role': 'Erdogan, Presidential Palace, Communications Directorate',
        'description': (
            'Erdogan statements, palace communiques, Altun/Communications '
            'Directorate framing, Kalin-successor NSC voice. Watch for: '
            'threat-perimeter extension ("threatens Turkey too"), '
            'Ottoman-heritage framing, protector-of-Sunnis/Jerusalem '
            'language, constitutional-clock signals, jawboning of CBRT.'
        ),
        'keywords': [
            'erdogan', 'recep tayyip erdogan', 'turkish president',
            'turkish presidency', 'presidential palace ankara',
            'erdogan says', 'erdogan warns', 'erdogan statement',
            'erdogan speech', 'fahrettin altun', 'communications directorate',
            'erdogan announces', 'erdogan threatens', 'erdogan vows',
            # threat-perimeter / Levant framing
            'threaten turkey too', 'threatens turkey too',
            'erdogan israel', 'erdogan lebanon', 'erdogan syria',
            'erdogan jerusalem', 'erdogan muslim world', 'erdogan ummah',
            # domestic clock
            'erdogan constitution', 'erdogan 2028', 'erdogan re-election',
            # Turkish-language
            'cumhurbaskani erdogan', 'erdogan aciklama',
            # ----- Ottoman-expansionist doctrine (EN) -----
            'neo-ottoman', 'neo ottoman', 'neo-ottomanism', 'ottomanism',
            'ottoman revival', 'restore the ottoman', 'ottoman empire',
            'ottoman heritage', 'mavi vatan', 'blue homeland',
            'misak-i milli', 'national pact', 'erdogan caliphate', 'caliphate',
            'ummah leader', 'leader of the muslim world', 'leader of islamic world',
            'protector of jerusalem', 'guardian of jerusalem', 'defender of al-quds',
            'protector of palestinians', 'protector of sunnis',
            'turkish sphere of influence', 'turkish expansionism',
            'turkey expansionism', 'turkey regional power', 'turkey imperial',
            # ----- Erdogan Levant / Gaza rhetoric (EN) -----
            'erdogan gaza', 'erdogan palestine', 'erdogan rafah',
            'erdogan al-aqsa', 'erdogan al aqsa', 'erdogan netanyahu',
            'erdogan zionist', 'erdogan genocide', 'erdogan massacre',
            'turkey aleppo', 'turkey idlib', 'turkey mosul', 'turkey kirkuk',
            # ----- Turkish (ASCII-folded + diacritic forms) -----
            'osmanli', 'osmanlı', 'yeni osmanli', 'yeni osmanlı',
            'osmanli torunu', 'osmanlı torunu', 'osmanli mirasi',
            'misak-i milli', 'misak-ı millî',
            'kudus', 'kudüs', 'mescid-i aksa', 'filistin', 'gazze',
            'halifelik', 'hilafet', 'ummet', 'ümmet', 'islam dunyasi',
            'erdogan israil', 'erdoğan israil', 'erdogan filistin',
            'erdogan gazze', 'erdogan suriye', 'erdogan lubnan', 'lübnan',
            'soykirim', 'soykırım', 'siyonist', 'isgal', 'işgal',
            'turkiye', 'türkiye',
            # ----- Hebrew -----
            'ארדואן',                          # Erdogan
            'טורקיה',                          # Turkey
            'נאו-עות׳מאני',  # neo-Ottoman
            'עות׳מאני',              # Ottoman
            'ח׳ליפות',                    # caliphate
            'ארדואן לבנון',  # Erdogan Lebanon
            'ארדואן סוריה',  # Erdogan Syria
            'ארדואן ישראל',  # Erdogan Israel
            'התפשטות טורקית',  # Turkish expansion
            'איום טורקי',        # Turkish threat
            # ----- Arabic -----
            'اردوغان',                    # Erdogan
            'أردوغان',                    # Erdogan (hamza)
            'تركيا',                                # Turkey
            'العثمانية الجديدة',  # neo-Ottomanism
            'عثماني',                          # Ottoman
            'الخلافة',                    # caliphate
            'الوطن الأزرق',  # Blue Homeland
            'حامي القدس',        # protector of Jerusalem
            'الأقصى',                          # Al-Aqsa
            'اردوغان لبنان',  # Erdogan Lebanon
            'اردوغان سوريا',  # Erdogan Syria
            'اردوغان اسرائيل',  # Erdogan Israel
            'التوسع التركي',  # Turkish expansion
            'النفوذ التركي',  # Turkish influence
            'حلب',                                            # Aleppo
            'الموصل',                          # Mosul
        ],
    },
    'turkish_mfa_defense': {
        'name': 'Turkish MFA & Defense',
        'flag': '\U0001f1f9\U0001f1f7',
        'icon': '\u2694\ufe0f',
        'color': '#b91c1c',
        'role': 'Fidan/MFA, MSB (Defense Ministry), TSK General Staff',
        'description': (
            'Hakan Fidan MFA statements, MSB/Guler defense communiques, '
            'TSK operational language. Watch for: "buffer zone"/"safe '
            'zone" framing (the signature pre-operation tell), operation '
            'naming patterns, SDF ultimatums, deconfliction language re '
            'Israel in Syria, Montreux/straits signaling.'
        ),
        'keywords': [
            'hakan fidan', 'turkish foreign minister', 'turkish mfa',
            'turkey foreign ministry', 'yasar guler', 'turkish defense minister',
            'turkish defense ministry', 'msb', 'turkish armed forces',
            'tsk', 'turkish general staff', 'turkish military',
            'turkish operation', 'turkish forces', 'turkish troops',
            'buffer zone', 'safe zone', 'guvenli bolge', 'tampon bolge',
            'turkey montreux', 'turkish straits', 'bosphorus transit',
            'turkey deconfliction', 'fidan says', 'fidan warns',
            'disisleri bakanligi', 'milli savunma bakanligi',
        ],
    },
    'turkish_state_media': {
        'name': 'Turkish State Media',
        'flag': '\U0001f4fa',
        'icon': '\U0001f4e1',
        'color': '#f97316',
        'role': 'TRT, Anadolu Agency, Daily Sabah editorial line',
        'description': (
            'State-adjacent editorial framing -- the regime voice between '
            'official statements. Watch for: escalation-language drift, '
            'narrative pivots (solidarity -> deterrence -> inevitability), '
            'anti-Israel campaign intensity, neo-Ottoman heritage content, '
            'synchronized framing with Iranian/Russian state media.'
        ),
        'keywords': [
            'trt world', 'anadolu agency', 'daily sabah', 'sabah editorial',
            'turkish state media', 'trt report', 'anadolu reports',
            'aksam', 'yeni safak', 'star gazetesi', 'turkish press',
            'turkish media campaign', 'sabah column',
            # neo-Ottoman heritage framing (the regime narrative voice)
            'neo-ottoman', 'ottoman heritage', 'ottoman revival',
            'ertugrul', 'fetih', 'ecdat', 'osmanli mirasi', 'conquest spirit',
        ],
    },
    'turkish_opposition': {
        'name': 'Turkish Opposition & Domestic',
        'flag': '\U0001f5f3\ufe0f',
        'icon': '\u2696\ufe0f',
        'color': '#0ea5e9',
        'role': 'CHP, Imamoglu case, protest movements, lira/economy stress',
        'description': (
            'CHP leadership, Imamoglu legal saga, DEM/Kurdish politics, '
            'street mobilization, lira and CBRT stress. Watch for: mass '
            'protest waves, opposition leadership arrests, early-election '
            'maneuvering, capital-flight signals. Domestic pressure '
            'transmits to foreign-policy risk appetite in both directions.'
        ),
        'keywords': [
            'imamoglu', 'ekrem imamoglu', 'chp', 'republican peoples party',
            'ozgur ozel', 'turkish opposition', 'istanbul mayor',
            'turkey protests', 'protests istanbul', 'protests ankara',
            'turkish lira', 'lira crisis', 'cbrt', 'turkish central bank',
            'turkey inflation', 'dem party', 'turkey early elections',
            'turkey snap election', 'turkish election', 'turkey detains',
            'turkey arrests opposition', 'turkish journalists arrested',
        ],
    },
    'israel_on_turkey': {
        'name': 'Israel on Turkey (Inbound)',
        'flag': '\U0001f1ee\U0001f1f1',
        'icon': '\U0001f50d',
        'color': '#3b82f6',
        'role': 'Israeli government/military/analyst claims about Turkey',
        'description': (
            'INBOUND vector -- the mirror-imaging input. Israeli official '
            'statements, IDF assessments, and Israeli-press analysis '
            'framing Turkey as expansionist threat ("Turkish takeover of '
            'Lebanon," neo-Ottoman warnings, Hamas-hosting accusations). '
            'Tracked with attribution, scored against Turkey-claims-'
            'Israel for the friction index. Both directions read; the '
            'reader completes the inference.'
        ),
        'keywords': [
            'israel warns turkey', 'israel turkey threat', 'israeli officials turkey',
            'netanyahu turkey', 'netanyahu erdogan', 'idf turkey',
            'turkish takeover', 'turkey takeover lebanon', 'israel accuses turkey',
            'israel turkey lebanon', 'israel turkey syria', 'mossad turkey',
            'israeli intelligence turkey', 'turkey hamas israel',
            'israel neo-ottoman', 'katz turkey', 'israeli minister turkey',
            'jerusalem post turkey', 'israel concerned turkey',
        ],
    },
    'nato_western_track': {
        'name': 'NATO / Western Track',
        'flag': '\U0001f6e1\ufe0f',
        'icon': '\u2693',
        'color': '#10b981',
        'role': 'Alliance cooperation: NATO, US, EU defense relationship',
        'description': (
            'The NATO-anchor index feed: exercises, F-35/F-16 program '
            'movement, EU SAFE participation, Incirlik status, CAATSA '
            'relief talks, Sweden-accession-style bargains, Article 5 '
            'language. Volume here holds the anchor index up against '
            'autonomy drift.'
        ),
        'keywords': [
            'turkey nato', 'nato turkey', 'turkey f-35', 'turkey f-16',
            'incirlik', 'turkey us relations', 'turkey pentagon',
            'turkey eu defense', 'turkey safe program', 'caatsa turkey',
            'turkey nato exercise', 'turkey patriot', 'stoltenberg turkey',
            'rutte turkey', 'turkey washington', 'turkey state department',
            'turkey arms ukraine', 'bayraktar ukraine',
        ],
    },
    'east_alignment_track': {
        'name': 'East Alignment Track',
        'flag': '\U0001f9ed',
        'icon': '\U0001f0cf',
        'color': '#9333ea',
        'role': 'Russia/Iran/SCO-BRICS coordination signals',
        'description': (
            'The strategic-autonomy index feed: Putin-Erdogan channel, '
            'TurkStream/Akkuyu energy entanglement, S-400 file, Iran '
            'coordination, SCO/BRICS courtship, sanctions-defiance '
            'posture, Hamas hosting. Volume here against a falling '
            'NATO-track is the decoupling signal.'
        ),
        'keywords': [
            'erdogan putin', 'turkey russia', 'turkstream', 'akkuyu',
            'turkey rosatom', 's-400', 'turkey iran', 'ankara tehran',
            'turkey sco', 'turkey brics', 'turkey china', 'erdogan xi',
            'turkey sanctions defiance', 'turkey russia trade',
            'turkey russia gas', 'turkey hosts hamas', 'erdogan hamas',
            'turkey gazprom', 'putin ankara', 'lavrov turkey',
        ],
    },
    # v1.8.0 Dec 23 2026: the Black Sea and the Straits. Russia's strikes on
    # merchant ships (Turkish-owned among them), Ukraine's strikes on the shadow
    # fleet off Turkey, and Ankara's Montreux gatekeeping. A LANE the page reads,
    # weighted 0 in the theatre score so Turkey's score series stays comparable.
    'black_sea_straits': {
        'name': 'Black Sea & the Straits',
        'flag': '\U0001f30a',
        'icon': '\u2693',
        'color': '#0e7490',
        'role': 'Ship strikes, shadow-fleet tankers, Bosphorus and Montreux',
        'description': (
            'Russia and Ukraine are fighting over Black Sea shipping: drones and '
            'missiles hitting merchant ships (some Turkish-owned) and tankers off '
            'Turkey\'s coast. Turkey controls the Bosphorus under the Montreux '
            'Convention, so every strike puts Ankara between the two.'
        ),
        'keywords': [
            'black sea shipping', 'black sea ship', 'black sea vessel', 'black sea tanker',
            'merchant ship black sea', 'cargo ship black sea', 'turkish-owned vessel',
            'turkish-owned ship', 'turkish ship struck', 'shadow fleet', 'sea drone',
            'naval drone', 'tanker struck', 'tanker attack', 'grain corridor',
            'bosphorus', 'dardanelles', 'montreux', 'turkish straits', 'kerch',
            'karadeniz', 'bogazlar', 'bo\u011fazlar', 'gemi saldir', 'tanker saldir',
            '\u0447\u0435\u0440\u043d\u043e\u0435 \u043c\u043e\u0440\u0435',
            '\u0431\u043e\u0441\u0444\u043e\u0440',
        ],
    },
}

# ============================================================
# GDELT QUERIES (multi-language)
# ============================================================

GDELT_QUERIES = [
    {'query': 'Turkey Erdogan',           'language': 'eng'},
    {'query': 'Turkey Lebanon influence', 'language': 'eng'},
    {'query': 'Turkey Israel',            'language': 'eng'},
    {'query': 'Turkey Syria operation',   'language': 'eng'},
    {'query': 'Turkey NATO',              'language': 'eng'},
    {'query': 'Erdogan Lubnan',           'language': 'tur'},
    {'query': 'Turkiye Suriye',           'language': 'tur'},
    {'query': 'Turtsiya Erdogan',         'language': 'rus'},
    {'query': 'Erdogan Israil',           'language': 'tur'},
    {'query': 'Mavi Vatan',               'language': 'tur'},
    # v1.8.0 Dec 23 2026: Black Sea & the Straits (one query per language)
    {'query': 'Black Sea (shipping OR tanker OR vessel) Turkey', 'language': 'eng'},
    {'query': 'Karadeniz (gemi OR tanker OR mayin) (saldiri OR mayin)', 'language': 'tur'},   # Jan 1 2027: mines too
    {'query': 'اردوغان لبنان', 'language': 'ara'},   # Erdogan Lebanon
    {'query': 'اردوغان سوريا', 'language': 'ara'},   # Erdogan Syria
    {'query': 'تركيا اسرائيل', 'language': 'ara'},   # Turkey Israel
    {'query': 'ארדואן טורקיה', 'language': 'heb'},     # Erdogan Turkey
    {'query': 'ארדואן לבנון', 'language': 'heb'},           # Erdogan Lebanon
    # v1.7.0 (Dec 19 2026): Kurdish-language press, Kurmanji (Latin) and Sorani
    {'query': 'Tirkiye PKK',                'language': 'kur'},   # Kurmanji: Turkey PKK
    {'query': 'Ocalan aştî',                'language': 'kur'},   # Kurmanji: Ocalan peace
    {'query': 'تورکیا پەکەکە',              'language': 'kur'},   # Sorani: Turkey PKK
]

# Google News (v1.5.0): publisher-attributed. Each item's source is the
# PUBLISHER, so corroboration counts outlets rather than feeds.
GNEWS_QUERIES = [
    ('Turkey Erdogan', 'en'),
    ('Turkey Israel Syria', 'en'),
    ('Turkey Lebanon', 'en'),
    ('Turkey Lebanon UNIFIL force', 'en'),   # v1.6.0: the post-UNIFIL offer
    ('Türkiye Lübnan', 'tr'),                # v1.6.0: Turkish-side coverage of the Lebanon track
    ('Turkey NATO', 'en'),
    ('PKK peace process Turkey', 'en'),
    ('Erdoğan', 'tr'),
    ('Türkiye İsrail Suriye', 'tr'),
    ('terörsüz Türkiye süreç', 'tr'),
    # v1.7.0 (Dec 19 2026): the Kurdish file from Kurdish outlets and Turkish-language coverage
    ('DEM Parti Öcalan İmralı süreç', 'tr'),
    ('site:rudaw.net Turkey PKK', 'en'),
    ('site:kurdistan24.net Turkey PKK', 'en'),
    # v1.8.0 Dec 23 2026: Black Sea & the Straits
    ('(Black Sea shipping Bosphorus Russia Ukraine) OR "Black Sea mine"', 'en'),   # Jan 1 2027: mines too
]

# Topic gate: NewsAPI/Brave noise filter -- an article must touch Turkey
TURKEY_TOPIC_KEYWORDS = [
    'turkey', 'turkish', 'turkiye', 'erdogan', 'ankara', 'istanbul',
    'bosphorus', 'incirlik', 'fidan', 'tsk', 'anatolia', 'anatolian',
    'ottoman', 'neo-ottoman', 'caliphate', 'mavi vatan',  # Ottoman-framing concept-seeding
    'türkiye', 'erdoğan',                       # Turkish diacritic
    'tirkiye', 'tirkîye', 'تورکیا',             # v1.7.0: Kurdish (Kurmanji, Sorani): Turkey
    'pkk', 'ocalan', 'öcalan', 'dem parti',     # v1.7.0: Kurdish-file stories that name no country
    'טורקיה', 'ארדואן',  # Hebrew: Turkey, Erdogan
    'تركيا', 'اردوغان', 'أردوغان',  # Arabic: Turkey, Erdogan x2
]

# ============================================================
# EMPLACEMENT PRECURSOR TRIGGERS  (v1.3.0, Aug 2026)
# ============================================================
# THE PATTERN, reconstructed from Abu al-Duhur (18 Aug 2026):
#
#   1. DORMANT-FACILITY REACTIVATION -- a war monitor reports a hub
#      rehabilitating an airfield out of service for years. Satellite-visible,
#      OSINT-reported, WEEKS ahead.
#   2. TECHNICAL DELEGATION -- officers visit; framed as "training and the
#      exchange of expertise".
#   3. CAPABILITY NAMING -- reporting stops saying "presence" and starts
#      naming systems: radar, air-defence battery, troops.
#   4. RIVAL RED-LINE RESTATEMENT -- the objecting hub publicly restates a
#      red line, invoking an agreed "status quo", naming a SITE not a country.
#   5. DENIAL by the emplacing hub, concurrently with 4.
#
#   Stages 4 + 5 co-occurring is the configuration that preceded action -- and
#   the action struck the INFRASTRUCTURE (runway) before capability arrived,
#   not the personnel. Denial before emplacement.
#
# WHY THIS IS NOT TURKEY-SPECIFIC: it is the generic shape of any hub placing
# capability in a third country. Russia at Tobruk, Iran in Iraq, China at a
# port. The vocabulary below is deliberately hub-agnostic apart from the
# actor names, so cloning to another tracker is a keyword swap.
#
# DOCTRINE: these are PRECURSOR signals, not predictions. The output is a
# TASKING TRIGGER -- stage 4 tempo rising means "go ask your sources about
# this site", never "a strike is coming". An OSINT layer cannot see what an
# intelligence service knows, and must not pretend the gap is not there.
#
# Levels follow the tracker's 1-5 convention: 5 = emplacement confirmed /
# capability named at a site, 1 = generic basing chatter.

EMPLACEMENT_PRECURSOR_TRIGGERS = {
    5: [  # Capability named at a specific site, or emplacement under way
        'radar deployment syria', 'air defense system syria',
        'air defence system syria', 'turkish troops deploy syria',
        'turkish forces deploy airbase', 'turkish radar syria',
        'deploy air defense syria', 'station troops airbase',
        # Broadened Aug 2026 after a functional test against the real
        # pre-strike corpus: the phrase-specific forms above missed
        # "Turkey sought to place a radar and an air defense system manned by
        # Turkish troops" and "planned Turkish troop, radar presence". Short
        # capability stems are safe here because the corpus is already
        # Turkey-scoped upstream.
        'radar presence', 'place a radar', 'station a radar',
        'dispatch a radar', 'dispatch radar', 'radar and air defense',
        'radar and an air defense', 'air defense system', 'air defence system',
        'air defense battery', 'troops, radar', 'radar, troops',
        'planned turkish troop', 'turkish troop presence',
        'troops and air defense', 'manned by turkish troops',
        'نشر رادار', 'منظومة دفاع جوي',        # AR: radar deployment, air-defence system
        'استقدام قوات تركية',                    # AR: bringing in Turkish forces
        'פריסת כוחות טורקיים',                   # HE: Turkish force deployment
        'מכ"ם טורקי',                            # HE: Turkish radar
    ],
    4: [  # Technical delegation / basing agreement / host consent
        'turkish military delegation', 'turkish officers visited',
        'turkish delegation airbase', 'military cooperation agreement syria',
        'joint defense agreement syria', 'defense pact syria',
        'basing rights', 'base agreement syria', 'training mission syria',
        'exchange of expertise', 'turkish engineers syria',
        'damascus permits', 'syria allows turkish', 'grants access airbase',
        'وفد عسكري تركي',                        # AR: Turkish military delegation
        'اتفاق دفاعي',                           # AR: defence agreement
        'تدريب وتبادل الخبرات',                   # AR: training and exchange of expertise
        'משלחת צבאית טורקית',                    # HE: Turkish military delegation
        'הסכם הגנה סוריה',                       # HE: Syria defence agreement
    ],
    3: [  # Facility reactivation -- the earliest OSINT-visible stage
        'rehabilitating airbase', 'rehabilitation of airfield',
        'restoring airbase', 'reopening airbase', 'airfield reconstruction',
        'runway repair', 'airbase out of service', 'disused airbase',
        'refurbish air base', 'upgrade airbase syria',
        # Broadened Aug 2026 -- the SOHR line that was the EARLIEST public
        # signal ("had been rehabilitating the airfield, which had sat out of
        # service for years") matched none of the above. This is the stage
        # worth catching most: it ran weeks ahead of everything else.
        'rehabilitating the airfield', 'rehabilitating airfield',
        'rehabilitating the base', 'rehabilitation of the airfield',
        'rehabilitating an airfield', 'out of service for years',
        'sat out of service', 'bringing the airfield back',
        'repairing the runway', 'runway repairs',
        'abu al-duhur', 'abu duhur', 'abu al duhur',   # the reference site
        'تأهيل المطار', 'إعادة تأهيل قاعدة',      # AR: airport rehabilitation, base rehabilitation
        'مطار أبو الضهور',                        # AR: Abu al-Duhur airport
        'שיקום בסיס אווירי',                      # HE: airbase rehabilitation
    ],
    2: [  # Intent signalling / footprint expansion talk
        'turkish military presence syria', 'turkish footprint syria',
        'expand military presence', 'permanent presence syria',
        'turkey military buildup syria', 'turkish base syria',
        'وجود عسكري تركي',                        # AR: Turkish military presence
        'قاعدة تركية',                            # AR: Turkish base
        'נוכחות צבאית טורקית',                    # HE: Turkish military presence
    ],
    1: [  # Background basing chatter
        'military cooperation', 'defense cooperation', 'joint exercise',
        'security agreement', 'military advisors',
        'تعاون عسكري', 'שיתוף פעולה צבאי',
    ],
}

# Stage 5 of the pattern. A DENIAL is not an absence of signal -- when it runs
# concurrently with a rival's restated red line, the pair IS the signal. Turkey
# is a deniable actor here (mode='tape' in TEMPO_REGISTRY), so this stream is
# measured as tempo, never read as a settled fact either way.
EMPLACEMENT_DENIAL_TRIGGERS = [
    'denies deployment', 'denies troop presence', 'no turkish presence',
    'rejects claims', 'no military delegation', 'denied any plans',
    'inventing pretexts', 'baseless claims',
    'ينفي', 'لا وجود لقوات', 'يرفض المزاعم',      # AR: denies, no forces present, rejects claims
    'מכחישה', 'אין נוכחות',                        # HE: denies, no presence
]

# Stage 4 as seen from the OBJECTING hub. Turkey's tracker carries these so a
# restated red line about Turkish activity is visible on THIS wheel too --
# the rival's warning is evidence about Turkey's footprint, not only about the
# rival. Israel's own tracker measures the same stream in mode='actor'.
RIVAL_REDLINE_TRIGGERS = [
    'red line', 'redline', 'will not allow', 'will not permit',
    'status quo in security', 'security status quo', 'breach the status quo',
    'repeatedly warned', 'warned damascus', 'warned against deployment',
    'ignored our warnings', 'unacceptable deployment',
    'خط أحمر', 'لن نسمح', 'حذرنا مرارا',           # AR: red line, we will not allow, we warned repeatedly
    'קו אדום', 'לא נאפשר', 'הזהרנו',                # HE: red line, we will not allow, we warned
]

# ============================================================
# REDIS HELPERS
# ============================================================

def _redis_get(key):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return None
    try:
        r = requests.get(
            f'{UPSTASH_REDIS_URL}/get/{key}',
            headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
            timeout=8
        )
        if r.status_code == 200:
            result = r.json().get('result')
            if result:
                return json.loads(result)
    except Exception as e:
        print(f'[Turkey Rhetoric] Redis GET error: {str(e)[:80]}')
    return None


def _redis_set(key, value):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    try:
        r = requests.post(
            UPSTASH_REDIS_URL,
            headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
            json=['SET', key, json.dumps(value)],
            timeout=10
        )
        return r.status_code == 200
    except Exception as e:
        print(f'[Turkey Rhetoric] Redis SET error: {str(e)[:80]}')
        return False


def _redis_lpush_trim(key, value, max_len=120):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    try:
        headers = {'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'}
        requests.post(UPSTASH_REDIS_URL, headers=headers,
                      json=['LPUSH', key, json.dumps(value)], timeout=10)
        requests.post(UPSTASH_REDIS_URL, headers=headers,
                      json=['LTRIM', key, '0', str(max_len - 1)], timeout=10)
        return True
    except Exception as e:
        print(f'[Turkey Rhetoric] Redis LPUSH error: {str(e)[:80]}')
        return False


# ============================================================
# ARTICLE FETCHERS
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
    """Fetch over requests FIRST so transport failures are visible.

    The RSS_FEEDS comment above says "any feed returning zero gets its URL
    researched, not trusted" -- but feedparser.parse(url) reported a 403, a
    404 and a genuinely empty feed all as zero, so there was nothing to
    research FROM. Now the status code is in the log.
    """
    articles = []
    try:
        r = requests.get(_ER.fresh_url(url), headers={'User-Agent': TRACKER_USER_AGENT}, timeout=12)
        if r.status_code != 200:
            print(f'[Turkey RSS] {source_name}: HTTP {r.status_code} -- feed not read')
            return articles
        feed = feedparser.parse(r.content)
        if getattr(feed, 'bozo', 0) and not (feed.entries or []):
            print(f'[Turkey RSS] {source_name}: unparseable feed '
                  f'({str(getattr(feed, "bozo_exception", ""))[:90]})')
            return articles
        for entry in (feed.entries or [])[:max_items]:
            articles.append({
                'title':       entry.get('title', ''),
                'description': entry.get('summary', '')[:400],
                'url':         entry.get('link', ''),
                'source':      source_name,
                'source_type': 'rss',
                'weight':      weight,
                'language':    'eng',
                'published':   _parse_pub_date(entry.get('published')),
            })
        print(f'[Turkey RSS] {source_name}: {len(articles)} items')
    except Exception as e:
        print(f'[Turkey RSS] {source_name}: {type(e).__name__}: {str(e)[:110]}')
    return articles


# Local GDELT circuit breaker -- RETAINED as the fallback path only.
# This breaker is why Turkey finished in 11.5s on Oct 4 while Hungary took
# 474.87s on the same outage. The shared gateway now does the same job for
# every tracker at once, so a breaker tripped by Ukraine also protects Turkey.
_GDELT_BREAKER = {'tripped_at': 0.0}
_GDELT_BREAKER_COOLDOWN_SEC = 600


def _shape_gdelt(raw, language):
    """Gateway article dicts -> this tracker's article shape. Fields unchanged."""
    out = []
    for a in raw or []:
        out.append({
            'title':       a.get('title', ''),
            'description': '',
            'url':         a.get('url', ''),
            'source':      a.get('source') or a.get('domain') or 'GDELT',
            'source_type': 'gdelt',
            'weight':      0.75,
            'language':    language,
            'published':   a.get('published') or a.get('seendate'),
        })
    return out


def _fetch_gdelt(query, language='eng', days=7, max_records=25):
    """Returns (articles, sensed).

    NOTE on the query shape: the direct path appended `sourcelang:<lang>` to
    the query STRING. The gateway passes sourcelang as a request PARAMETER
    instead, so the bare query goes through. Same filter, expressed the way
    the GDELT doc API documents it -- and it avoids specifying the language
    twice, which is what an inline term plus a param would do.
    """
    if GDELT_GATEWAY:
        raw, probe = _gw_fetch_probed(query, language=language,
                                      timespan=f'{days}d',
                                      maxrecords=max_records,
                                      label=f'turkey/{language}')
        return _shape_gdelt(raw, language), bool(probe.get('sensed'))

    if time.time() - _GDELT_BREAKER['tripped_at'] < _GDELT_BREAKER_COOLDOWN_SEC:
        return [], False   # breaker open -- NOT a sensed zero
    try:
        params = {
            'query':         f'{query} sourcelang:{language}',
            'mode':          'artlist',
            'maxrecords':    max_records,
            'timespan':      f'{days}d',
            'format':        'json',
            'sort':          'datedesc',
        }
        r = requests.get(GDELT_BASE_URL, params=params, timeout=(10, 25))
        if r.status_code != 200:
            print(f'[Turkey Rhetoric] GDELT HTTP {r.status_code}')
            return [], False
        return _shape_gdelt(r.json().get('articles') or [], language), True
    except Exception as e:
        _GDELT_BREAKER['tripped_at'] = time.time()
        print(f'[Turkey Rhetoric] GDELT error ({query}): {str(e)[:80]} '
              f'-- breaker OPEN, skipping remaining GDELT queries for 10 min')
        return [], False


def _fetch_newsapi(query='turkey erdogan', max_records=40):
    if not NEWSAPI_KEY:
        return []
    articles = []
    try:
        params = {
            'q':        query,
            'language': 'en',
            'sortBy':   'publishedAt',
            'pageSize': max_records,
            'apiKey':   NEWSAPI_KEY,
        }
        r = requests.get(NEWSAPI_BASE_URL, params=params, timeout=12)
        if r.status_code == 200:
            for item in (r.json().get('articles') or []):
                title = (item.get('title') or '').lower()
                desc = (item.get('description') or '').lower()
                if not any(kw in title or kw in desc for kw in TURKEY_TOPIC_KEYWORDS):
                    continue
                articles.append({
                    'title':       item.get('title', ''),
                    'description': (item.get('description') or '')[:400],
                    'url':         item.get('url', ''),
                    'source':      (item.get('source') or {}).get('name', 'NewsAPI'),
                    'source_type': 'newsapi',
                    'weight':      0.80,
                    'language':    'eng',
                    'published':   item.get('publishedAt'),
                })
    except Exception as e:
        print(f'[Turkey Rhetoric] NewsAPI error: {str(e)[:80]}')
    return articles


def _fetch_brave(query='turkey erdogan lebanon israel', max_records=20):
    if not BRAVE_API_KEY:
        return []
    articles = []
    try:
        r = requests.get(
            BRAVE_BASE_URL,
            headers={'X-Subscription-Token': BRAVE_API_KEY, 'Accept': 'application/json'},
            params={'q': query, 'count': max_records},
            timeout=12
        )
        if r.status_code != 200:
            print(f'[Turkey Rhetoric] Brave HTTP {r.status_code} -- not read')
        if r.status_code == 200:
            for item in (r.json().get('results') or []):
                title = (item.get('title') or '').lower()
                desc = (item.get('description') or '').lower()
                if not any(kw in title or kw in desc for kw in TURKEY_TOPIC_KEYWORDS):
                    continue
                articles.append({
                    'title':       item.get('title', ''),
                    'description': (item.get('description') or '')[:400],
                    'url':         item.get('url', ''),
                    'source':      (item.get('meta_url') or {}).get('hostname', 'Brave'),
                    'source_type': 'brave',
                    'weight':      0.70,
                    'language':    'eng',
                    'published':   item.get('age'),
                })
    except Exception as e:
        print(f'[Turkey Rhetoric] Brave error: {str(e)[:80]}')
    return articles


def _fetch_reddit():
    """Reddit signals. The Lebanon vector surfaces in r/lebanon before
    it makes wire copy (the RUMINT lesson: r/forbiddenbromance surfaced
    the South Lebanon economic zone six months early)."""
    # v-Dec19-2026: Reddit closed its public feeds (see reddit_status.py).
    from reddit_status import reddit_off, closed_probe
    if reddit_off('Turkey Rhetoric'):
        return [], closed_probe()
    # r/Turkey is the HOME sub: posts there are about Turkey by
    # definition and rarely say "turkey" in the title -- exempt from the
    # topic gate. Cross-subs (r/lebanon etc.) keep the keyword filter.
    subs = [('Turkey', False), ('lebanon', True), ('syriancivilwar', True),
            ('Israel', True), ('geopolitics', True),
            ('forbiddenbromance', True),  # canonical RUMINT concept-seeding venue
            ('syria', True)]              # post-Assad: Turkey's strongest expansion vector
    signals = []
    # v1.4.0: 'AsifahAnalytics/1.0' was honest but BARE, and in the Oct 4 log
    # all seven of these subreddits returned 403 to it. The UA that is being
    # answered on this backend carries product, version and a descriptive
    # parenthetical with a contact URL. Honesty was never the problem; an
    # unidentifiable token was.
    headers = {'User-Agent': REDDIT_USER_AGENT, 'Accept': 'application/json'}
    probe = {'attempted': 0, 'ok': 0, 'blocked': 0, 'status': {}}
    for sub, gate in subs:
        probe['attempted'] += 1
        try:
            r = requests.get(
                f'https://www.reddit.com/r/{sub}/hot.json?limit=20',
                headers=headers, timeout=10
            )
            if r.status_code != 200:
                probe['blocked'] += 1
                probe['status'][sub] = r.status_code
                print(f'[Turkey Rhetoric] Reddit r/{sub} HTTP {r.status_code}')
                continue
            probe['ok'] += 1
            for child in (r.json().get('data', {}).get('children') or []):
                post = child.get('data', {})
                title = (post.get('title') or '').lower()
                if gate and not any(kw in title for kw in TURKEY_TOPIC_KEYWORDS):
                    continue
                signals.append({
                    'title':     post.get('title', ''),
                    'text':      post.get('title', ''),
                    'url':       f"https://reddit.com{post.get('permalink', '')}",
                    'source':    f'r/{sub}',
                    'score':     post.get('score', 0),
                    'created':   post.get('created_utc'),
                })
        except Exception as e:
            probe['blocked'] += 1
            probe['status'][sub] = type(e).__name__
            print(f'[Turkey Rhetoric] Reddit error (r/{sub}): {str(e)[:80]}')
    if probe['ok'] == 0:
        print(f'[Turkey Rhetoric] Reddit NOT SENSED -- 0 of {probe["attempted"]} '
              f'subreddits answered ({probe["status"]}). Missing data, not an '
              f'absent conversation -- and r/lebanon is where the Lebanon vector '
              f'surfaces first.')
    else:
        print(f'[Turkey Rhetoric] Reddit: {len(signals)} posts from '
              f'{probe["ok"]}/{probe["attempted"]} subreddits')
    return signals, probe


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

    for gq in GDELT_QUERIES:
        sensing['gdelt']['attempted'] += 1
        got, sensed = _fetch_gdelt(gq['query'], gq['language'])
        if sensed:
            sensing['gdelt']['sensed'] += 1
        articles.extend(got)

    sensing['newsapi']['attempted'] += 1
    got = _fetch_newsapi()
    if got:
        sensing['newsapi']['ok'] += 1
    articles.extend(got)

    # Brave is a FALLBACK (Dec 18 2026): only when RSS + GDELT + NewsAPI
    # came back thin -- same < 15 rule as the other Europe trackers.
    if len(articles) < 15:
        sensing['brave']['attempted'] += 1
        got = _fetch_brave()
        if got:
            sensing['brave']['ok'] += 1
        articles.extend(got)

    sensing['gnews'] = {'attempted': 0, 'ok': 0}
    if FEEDS_AVAILABLE:
        for q, lang in GNEWS_QUERIES:
            sensing['gnews']['attempted'] += 1
            items, ok = fetch_rss_items(gnews_url(q, lang), 'Turkey', max_items=20)
            if ok and items:
                sensing['gnews']['ok'] += 1
            for it in items:
                articles.append({
                    'title':       it.get('title', ''),
                    'description': it.get('description', ''),
                    'url':         it.get('url', ''),
                    'source':      it.get('source') or 'Google News',
                    'feed':        'gnews',
                    'source_type': 'gnews',
                    'weight':      0.80,
                    'language':    'tur' if lang == 'tr' else 'eng',
                    'published':   it.get('published'),
                    # Evidence only: kept OUT of the volume score so the
                    # theatre_score series stays comparable with v1.4.
                    'co_credit':   True,
                })

    # De-duplicate by URL
    seen, unique = set(), []
    for a in articles:
        url = a.get('url', '')
        if url and url not in seen:
            seen.add(url)
            unique.append(a)
    # Dec 24 2026: old stories never set a level (recency_gate.py, shared with Africa and Asia).
    unique, sensing['recency'] = _ER.fresh(unique, 'Turkey Rhetoric')

    sensing['any_sensed'] = bool(
        sensing['rss']['ok'] or sensing['gdelt']['sensed']
        or sensing['newsapi']['ok'] or sensing['brave']['ok']
        or sensing['gnews']['ok'])
    sensing['degraded'] = (
        sensing['gdelt']['attempted'] > 0
        and sensing['gdelt']['sensed'] == 0) or not sensing['any_sensed']
    return unique, sensing


# ============================================================
# CLASSIFICATION & SCORING
# ============================================================

def _score_article_for_actor(article, actor_def):
    # Dec 24 2026 (correction): the headline without the publisher's name, the
    # description, and the link's PATH (not its site), so "... - Turkish Minute"
    # or turkishminute.com never puts a story on Turkey.
    from urllib.parse import urlparse
    text = ' '.join([
        _ER.match_text(article).lower(),
        urlparse(article.get('url') or '').path.lower().replace('-', ' ').replace('_', ' '),
    ])
    hits = sum(1 for kw in actor_def['keywords'] if _ER.phrase_in(kw.lower(), text))
    return hits


def _classify_articles(articles):
    by_actor = {key: [] for key in ACTORS}
    for article in articles:
        # Jan 1 2027: a story about sea mines belongs on the Black Sea lane, whoever speaks in it.
        if _BSM.about(_ER.headline_of(article)):
            by_actor['black_sea_straits'].append(article)
            continue
        best_actor, best_hits = None, 0
        for actor_key, actor_def in ACTORS.items():
            hits = _score_article_for_actor(article, actor_def)
            if hits > best_hits:
                best_actor, best_hits = actor_key, hits
        if best_actor and best_hits > 0:
            by_actor[best_actor].append(article)
    for actor_key in by_actor:
        by_actor[actor_key].sort(
            key=lambda a: a.get('published') or '', reverse=True)
    return by_actor


def _compute_theatre_score(by_actor, articles):
    """Turkey baseline +8: a swing state under standing tension, not at
    war (Ukraine runs +12). The inbound and east-track actors weigh
    heaviest -- they are where the swing shows first.

    ABSENCE CAVEAT (v1.4.0): this is a volume metric. A blind scan scores
    BASELINE and bands 'normal'. The math is UNCHANGED so historical series
    stay comparable; the scan records result['sensing'] instead. The tempo
    emitter already carries a corpus denominator for the same reason."""
    BASELINE = 8
    actor_weights = {
        'turkish_presidency':    1.00,
        'turkish_mfa_defense':   1.05,
        'turkish_state_media':   0.70,
        'turkish_opposition':    0.75,
        'israel_on_turkey':      1.00,
        'nato_western_track':    0.80,
        'east_alignment_track':  0.95,
        'black_sea_straits':     0.0,    # v1.8.0: read, not scored (keeps the series comparable)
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
    if score >= 80:
        return 'critical'
    elif score >= 60:
        return 'high'
    elif score >= 40:
        return 'elevated'
    else:
        return 'normal'


# ============================================================
# TEMPO EMITTER  (v1.3.0 -- tempo_baseline.py contract)
# ============================================================
# Turkey is registered mode='tape', backend='europe'.
#
# WHY TAPE AND NOT ACTOR: Turkey denied the Abu al-Duhur delegation outright
# ("no Turkish military delegation at the airbase before or during Israel's
# attack"), while Damascus confirmed one had visited. Deniability is the
# architecture, so there is no claiming actor to fall silent and measuring
# "actor silence" would measure nothing. We measure the TAPE instead --
# emplacement tempo, denial tempo, and the rival's red-line tempo, each
# against its own baseline. Using mode='actor' here would produce confident
# nonsense, exactly as tempo_baseline.py warns.
#
# This tracker only EMITS. The engine lives on the ME backend and the shared
# Upstash Redis is the bus; nothing is computed here.

def _emit_tempo_counts(articles, by_actor):
    """Write raw daily counts + corpus health. No logic, no thresholds."""
    try:
        from tempo_baseline import emit_counts
    except ImportError:
        return False

    def _hits(triggers):
        n = 0
        for a in (articles or []):
            blob = ((a.get('title') or '') + ' ' + (a.get('description') or '')).lower()
            if any(t.lower() in blob for t in triggers):
                n += 1
        return n

    emplacement = sum(_hits(v) for v in EMPLACEMENT_PRECURSOR_TRIGGERS.values())
    streams = {
        'emplacement': emplacement,
        'denial':      _hits(EMPLACEMENT_DENIAL_TRIGGERS),
        'redline':     _hits(RIVAL_REDLINE_TRIGGERS),
    }
    # Corpus health denominator. Without this a dead RSS feed reads as an
    # actor going quiet, and the platform hallucinates menace from its own
    # outage -- the bug the engine exists to prevent.
    corpus = {
        'articles_seen': len(articles or []),
        'sources_alive': len({a.get('source') for a in (articles or []) if a.get('source')}),
    }
    try:
        emit_counts('turkey', streams, corpus)
        print(f'[Turkey] tempo emitted: {streams} corpus={corpus}')
        return True
    except Exception as e:
        print(f'[Turkey] tempo emit failed (non-fatal): {str(e)[:120]}')
        return False


def _write_cross_theater_fingerprints(fingerprints):
    for key, val in (fingerprints or {}).items():
        try:
            _redis_set(f'fingerprint:turkey:{key}', val)
        except Exception:
            pass


CROSSTHEATER_KEY = 'rhetoric:crosstheater:fingerprints'  # ME-backend shared dict

# ============================================================
# ERDOGAN PROJECTION NODE (Slice 3) -- "what is Erdogan up to?"
# ============================================================
# Mirrors Iran's command-node read, inverted: theater trackers that carry
# Turkey as an actor WRITE turkey:theater_footprints[<theater>] (Libya is
# spoke #1); this tracker READS them across theaters. Iran commands proxies;
# Turkey projects influence ecosystems -- hence "Projection", not "Command".
# Sits ON TOP of the swing-state alignment index: alignment says which way
# Ankara leans; projection says whether it is ACTING on it across theaters.
TURKEY_FOOTPRINTS_KEY        = 'turkey:theater_footprints'
THEATER_PROJECTION_FRESH_HRS = 30   # generous: theater scans run ~12h cycles

PROJECTION_DISCLAIMER = (
    'This is a CONVERGENCE indicator, NOT a probability of action. Active '
    'signals indicate Turkish projection conditions are present across '
    'theaters; they do not predict whether or when Ankara will act.'
)

# Objective tags emitted by theater trackers -> human-readable labels.
PROJECTION_OBJECTIVE_LABELS = {
    'gnu_backing':          'government backing',
    'drone_export':         'drone deployment',
    'naval_mou':            'maritime/EEZ claims',
    'energy_claim_eastmed': 'East-Med energy positioning',
    'mercenary_flow':       'proxy-fighter movement',
    'base_access':          'military basing',
    'safe_zone':            'buffer-zone operations',
    'anti_pkk_sdf':         'anti-SDF/PKK operations',
    'mediator_track':       'mediation',
}

# index -> (band, color). Non-linear: 3+ theaters is the node threshold.
PROJECTION_BANDS = {
    0: ('dormant',    '#6b7280'),
    1: ('monitoring', '#3b82f6'),
    2: ('active',     '#f59e0b'),
    4: ('elevated',   '#f97316'),
    5: ('node',       '#dc2626'),
}


def _band_for_projection_index(index):
    return PROJECTION_BANDS.get(index, ('dormant', '#6b7280'))


def _compute_theater_projection_index():
    """
    Count theaters where Turkey's footprint is lit (level>=2), reading the
    shared turkey:theater_footprints key. Non-linear curve (mirrors Iran's
    proxy-activation index) -- a coordinated multi-theater push is qualitatively
    different from one active theater.
      1 theater = 1 | 2 = 2 | 3 = 4 (non-linear) | 4+ = 5
    Returns (index, detail). CONVERGENCE indicator -- never a forecast.
    """
    try:
        footprints = _redis_get(TURKEY_FOOTPRINTS_KEY) or {}
        if not footprints:
            return 0, {'reason': 'No theater footprints available yet', 'detail': {},
                       'lit_theaters': [], 'lit_count': 0}
        now = datetime.now(timezone.utc)
        fresh = {}
        for theater, fp in footprints.items():
            if not isinstance(fp, dict):
                continue
            try:
                age = (now - datetime.fromisoformat(fp['ts'])).total_seconds() / 3600
                if age <= THEATER_PROJECTION_FRESH_HRS:
                    fresh[theater] = fp
            except Exception:
                continue
        lit = {t: fp for t, fp in fresh.items() if fp.get('level', 0) >= 2}
        n = len(lit)
        index = {0: 0, 1: 1, 2: 2, 3: 4}.get(n, 5 if n >= 4 else 0)
        detail = {t: {'level': fp.get('level', 0),
                      'mode': fp.get('mode', 'dormant'),
                      'objective_tags': fp.get('objective_tags', []),
                      'top_phrases': fp.get('top_phrases', [])}
                  for t, fp in fresh.items()}
        return index, {'index': index, 'lit_theaters': sorted(lit.keys()),
                       'lit_count': n, 'all_fresh_theaters': sorted(fresh.keys()),
                       'detail': detail}
    except Exception as e:
        print(f'[Turkey Projection] index error: {str(e)[:100]}')
        return 0, {'reason': 'error', 'detail': {}, 'lit_theaters': [], 'lit_count': 0}


def _compute_objective_convergence(fresh_detail):
    """
    Playbook detector (Unity-of-Fronts analog). When 2+ theaters share the SAME
    objective_tag (e.g. drone_export in Libya AND Syria), that is a coherent
    projection playbook -- not theater-local opportunism. Returns
    (convergent_objectives, reading_word).
    """
    tag_supporters = {}
    for theater, d in fresh_detail.items():
        if d.get('level', 0) < 2:
            continue
        for tag in d.get('objective_tags', []):
            tag_supporters.setdefault(tag, []).append(theater)
    convergent = {tag: sorted(ts) for tag, ts in tag_supporters.items() if len(ts) >= 2}
    lit_n = sum(1 for d in fresh_detail.values() if d.get('level', 0) >= 2)
    if convergent:
        reading = 'playbook'
    elif lit_n >= 2:
        reading = 'opportunism'
    elif lit_n == 1:
        reading = 'single_theater'
    else:
        reading = 'quiet'
    return convergent, reading


def _projection_bluf(index, lit, convergent, reading, dominant_mode, is_node):
    """Estimative 'what is Erdogan up to?' synthesis. Convergence, not prediction."""
    if index == 0 or not lit:
        return ''
    theaters = ', '.join(t.title() for t in lit)
    # Mediation dominant -> frame diplomatically, never as escalation.
    if dominant_mode == 'diplomatic' and reading != 'playbook':
        return (f'Turkish activity in {theaters} reads as diplomatic/backing posture; '
                f'no hard-power projection pattern present this cycle.')
    if index == 1:
        return (f'Turkish projection is active in a single theater ({theaters}); '
                f'no multi-theater pattern present.')
    if index == 2:
        if convergent:
            objs = ', '.join(PROJECTION_OBJECTIVE_LABELS.get(t, t) for t in convergent)
            return (f'Turkish footprint is co-active across {theaters}, converging on '
                    f'{objs} -- an emerging projection pattern.')
        return (f'Turkish footprint is co-active across {theaters}, but on distinct '
                f'objectives -- reads as theater-local activity, not a coordinated push.')
    # index >= 4 -> node
    if convergent:
        objs = ', '.join(PROJECTION_OBJECTIVE_LABELS.get(t, t) for t in convergent)
        return (f'What is Erdogan up to? Turkish signals are co-elevated across '
                f'{len(lit)} theaters ({theaters}), converging on {objs} -- a footprint '
                f'consistent with a coordinated {dominant_mode.replace("_"," ")} '
                f'projection, not theater-local opportunism.')
    return (f'What is Erdogan up to? Turkish signals are co-elevated across '
            f'{len(lit)} theaters ({theaters}) on distinct objectives -- consistent '
            f'with vacuum-filling opportunism rather than a single coordinated playbook.')


def _build_projection_node():
    """
    Erdogan Projection Node synthesis. Reads Turkey's footprint across theaters,
    scores the projection index, detects objective convergence (playbook vs
    opportunism), and -- at 3+ lit theaters -- flags is_projection_node with the
    estimative BLUF. CONVERGENCE indicator, never a forecast.
    """
    index, idx_detail = _compute_theater_projection_index()
    fresh_detail = idx_detail.get('detail', {})
    lit = idx_detail.get('lit_theaters', [])
    convergent, reading = _compute_objective_convergence(fresh_detail)
    is_node = index >= 4

    modes = {}
    for t in lit:
        m = fresh_detail.get(t, {}).get('mode', 'dormant')
        modes[m] = modes.get(m, 0) + 1
    # hard_power dominates economic dominates diplomatic when tied
    if modes:
        dominant_mode = max(modes, key=lambda m: (modes[m],
                            {'hard_power': 3, 'economic': 2, 'diplomatic': 1}.get(m, 0)))
    else:
        dominant_mode = 'dormant'

    band, color = _band_for_projection_index(index)
    bluf = _projection_bluf(index, lit, convergent, reading, dominant_mode, is_node)

    return {
        'index':                 index,
        'band':                  band,
        'color':                 color,
        'is_projection_node':    is_node,
        'lit_theaters':          lit,
        'lit_count':             len(lit),
        'convergent_objectives': convergent,
        'reading':               reading,
        'dominant_mode':         dominant_mode,
        'mode_distribution':     modes,
        'theater_detail':        fresh_detail,
        'bluf':                  bluf,
        'disclaimer':            PROJECTION_DISCLAIMER,
        'computed_at':           datetime.now(timezone.utc).isoformat(),
    }



def _write_crosstheater_dict_entry(score, alert, interpretation, projection=None):
    """DUAL-WRITE (the India precedent, Jun 11 2026): the ME backend
    reads a SHARED DICT at rhetoric:crosstheater:fingerprints (Lebanon /
    Israel / Syria / Iran convention), while Europe uses per-key
    fingerprint:turkey:* entries. Turkey straddles theaters, so it
    writes BOTH. Merge-write preserving the 8h TTL convention.

    NOTE for ME readers: Turkey is NOT an Iran-axis theater -- it must
    never feed the Israel threat-convergence index. Readers consume the
    turkey entry in its own lane (friction / vector / divergence)."""
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    try:
        existing = _redis_get(CROSSTHEATER_KEY) or {}
        fp = interpretation.get('cross_theater_fingerprints') or {}
        alignment = interpretation.get('alignment') or {}
        lebanon_vector = interpretation.get('lebanon_vector') or {}
        level_map = {'normal': 1, 'elevated': 2, 'high': 3, 'critical': 4}
        existing['turkey'] = {
            'ts':                   datetime.now(timezone.utc).isoformat(),
            'theatre':              'Turkey',
            'tracker_class':        'swing_state',
            'level':                level_map.get(alert, 1),
            'score':                score,
            'theatre_score':        score,
            'lebanon_vector':       fp.get('turkey_lebanon_vector', 'dormant'),
            # L5 assertion rule: rung 5 (presence) is not hostilities -> cap at 4.
            'lebanon_vector_stage': min(int(lebanon_vector.get('stage', 0) or 0), 4),
            'lebanon_vector_rung':  lebanon_vector.get('stage', 0),
            'israel_friction':      fp.get('turkey_israel_friction', 'normal'),
            'nato_divergence':      fp.get('turkey_nato_divergence', 'anchored'),
            'east_alignment':       fp.get('turkey_east_alignment', 'baseline'),
            'syria_escalation':     fp.get('turkey_syria_escalation', 'normal'),
            'straits_leverage':     fp.get('turkey_straits_leverage', False),
            'mediation_active':     fp.get('turkey_mediation_active', False),
            'nato_anchor_index':    alignment.get('nato_anchor_index', 0),
            'strategic_autonomy_index': alignment.get('strategic_autonomy_index', 0),
            # -- Erdogan Projection Node (Slice 3) --
            'is_projection_node':   (projection or {}).get('is_projection_node', False),
            'projection_index':     (projection or {}).get('index', 0),
            'projection_band':      (projection or {}).get('band', 'dormant'),
            'projection_reading':   (projection or {}).get('reading', 'quiet'),
            'projection_lit_theaters': (projection or {}).get('lit_theaters', []),
        }
        r = requests.post(
            UPSTASH_REDIS_URL,
            headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
            json=['SET', CROSSTHEATER_KEY, json.dumps(existing), 'EX', '28800'],
            timeout=10
        )
        if r.status_code == 200:
            print('[Turkey Rhetoric] Cross-theater dict entry written (ME dialect)')
        return r.status_code == 200
    except Exception as e:
        print(f'[Turkey Rhetoric] Cross-theater dict write error: {str(e)[:80]}')
        return False


# ============================================================
# HUB READ + ISRAEL SPOKE  (v1.5.0)
# ============================================================

_ALERT_ORDER = ['normal', 'elevated', 'high', 'critical']


def _evidence_capped_alert(raw_alert, interpretation):
    """Volume cannot climb above evidence: no red line APPROACHING caps the band
    at 'elevated'; none BREACHED caps it at 'high'. Returns (alert, note)."""
    rl = (interpretation or {}).get('red_lines') or {}
    # Dec 24 2026, the shared evidence rule: L3 (high) needs two outlets. A line
    # can read APPROACHING on breach language from ONE outlet, so only a line
    # carried by two or more outlets lifts the cap above 'elevated'.
    two_outlet_approach = any(
        max(int(t.get('breach_outlets') or 0), int(t.get('approach_outlets') or 0)) >= 2
        for t in (rl.get('triggered') or []) if t.get('status') == 'APPROACHING')
    if rl.get('breached_count'):
        cap = 'critical'
    elif two_outlet_approach:
        cap = 'high'
    else:
        cap = 'elevated'
    if _ALERT_ORDER.index(raw_alert) > _ALERT_ORDER.index(cap):
        return cap, (f'Volume alone read {raw_alert.upper()}; capped at {cap.upper()} because '
                     + ('no red line is breached.' if cap == 'high'
                        else 'no red line is approaching on two outlets.'))
    return raw_alert, ''


def _read_hub(interpretation, projection):
    """Turkey's wheel: periphery spokes (spoke:turkey:*), projection footprints,
    and this scan's own Israel/Lebanon reads. Never raises."""
    wheel = {}
    if WHEEL_AVAILABLE:
        try:
            wheel = read_wheel('turkey', freshness_hours=30) or {}
        except Exception as e:
            print(f'[Turkey Hub] wheel read failed (non-fatal): {str(e)[:100]}')
            wheel = {'readable': False, 'note': 'wheel read failed'}
    hub = build_hub_read(wheel, projection,
                         interpretation.get('mirror_friction') or {},
                         interpretation.get('lebanon_vector') or {})
    if wheel and not wheel.get('readable', True):
        hub['note'] = wheel.get('note', '')
    print(f"[Turkey Hub] {hub['reporting']} reporting, {hub['active_count']} active, "
          f"converged={hub['converged']}, silent={hub['silent']}")
    return hub


_FRICTION_TO_LEVEL = {'normal': 0, 'simmering': 1, 'elevated': 2, 'high': 3}


def _write_israel_spoke(interpretation):
    """spoke:israel:turkey -- Turkey as a FRICTION node on the Israel wheel.
    Level = friction band, lifted to 3 if the direct-clash line is approaching
    and 4 if it is breached (kinetic line). 30h TTL: a dead scan goes dark
    instead of lingering as a stale reading."""
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    mf = interpretation.get('mirror_friction') or {}
    level = _FRICTION_TO_LEVEL.get(mf.get('band'), 0)
    clash = next((r for r in ((interpretation.get('red_lines') or {}).get('triggered') or [])
                  if r.get('id') == 'turkey_israel_direct_clash'), {})
    if clash.get('status') == 'BREACHED':
        level = max(level, 4)
    elif clash.get('status') == 'APPROACHING' and max(
            int(clash.get('breach_outlets') or 0), int(clash.get('approach_outlets') or 0)) >= 2:
        level = max(level, 3)   # Dec 24 2026: L3 needs two outlets (one-outlet APPROACHING stays below)
    top = (clash.get('plain') if clash.get('status') in ('BREACHED', 'APPROACHING')
           else 'Turkey-Israel friction: ' + str(mf.get('band', 'normal')))
    payload = {
        'ts': datetime.now(timezone.utc).isoformat(),
        'spoke': 'turkey', 'hub': 'israel', 'node_class': 'friction',
        'relationship': 'friction', 'level': level, 'top_signal': top,
        'friction_band': mf.get('band', 'normal'),
        'synchronized': bool(mf.get('synchronized')),
        'deconfliction': (interpretation.get('deconfliction_track') or {}).get('status', 'quiet'),
        'source': 'rhetoric_tracker_turkey', 'version': TRACKER_VERSION,
    }
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
                          json=['SET', SPOKE_KEY_ISRAEL, json.dumps(payload), 'EX', str(SPOKE_TTL)],
                          timeout=10)
        print(f'[Turkey Rhetoric] {SPOKE_KEY_ISRAEL} L{level}')
        return r.status_code == 200
    except Exception as e:
        print(f'[Turkey Rhetoric] Israel spoke write failed (non-fatal): {str(e)[:80]}')
        return False


def _write_lebanon_spoke(interpretation):
    """spoke:turkey:lebanon -- Lebanon as a node on the TURKEY wheel (v1.6.0).

    Until Nov 21 2026 the Lebanon-vector ladder only fed the Lebanon tracker's
    'turkey_lebanon_vector' field; the Turkey wheel itself had no Lebanon spoke,
    so Bilal Erdogan's Nov 12-14 tour could never show as Turkey reaching into
    a country already on the Iran wheel (proxy) and the Israel wheel.
    Level = the corroborated ladder rung, capped at 4 (rung 5 is presence, and
    presence is not hostilities: L5 belongs to kinetic ladders only).
    A single-outlet higher rung is reported as unconfirmed, never as the level."""
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    lv = interpretation.get('lebanon_vector') or {}
    stage = int(lv.get('stage') or 0)
    level = min(stage, 4)
    payload = {
        'ts': datetime.now(timezone.utc).isoformat(),
        'spoke': 'lebanon', 'hub': 'turkey', 'node_class': 'expansion_vector',
        'relationship': 'expansion_vector', 'level': level,
        'top_signal': ('Turkey-Lebanon ladder: rung %d (%s)' % (stage, lv.get('stage_name') or 'Dormant')
                       if stage else 'Turkey-Lebanon ladder dormant: nothing reached its outlet bar'),
        # rungs: rhetoric & soft power = diplomatic, ports/energy = economic, security footprint = kinetic
        'pressure_type': {3: 'economic', 4: 'kinetic'}.get(level, 'diplomatic'),
        'ladder_stage': stage,
        'ladder_band': lv.get('band', 'dormant'),
        'unconfirmed_stage': lv.get('unconfirmed_stage', 0),
        'reading': (lv.get('reading') or '')[:400],
        'source': 'rhetoric_tracker_turkey', 'version': TRACKER_VERSION,
    }
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
                          json=['SET', SPOKE_KEY_LEBANON, json.dumps(payload), 'EX', str(SPOKE_TTL)],
                          timeout=10)
        print(f'[Turkey Rhetoric] {SPOKE_KEY_LEBANON} L{level} (rung {stage})')
        return r.status_code == 200
    except Exception as e:
        print(f'[Turkey Rhetoric] Lebanon spoke write failed (non-fatal): {str(e)[:80]}')
        return False


# ============================================================
# MAIN SCAN
# ============================================================

_BLACK_SEA_RX = re.compile(
    r'\b(black sea|bosphorus|bosporus|dardanelles|montreux|turkish straits|karadeniz|'
    r'bo\u011faz\w*|bogaz\w*|kerch|\u0447\u0435\u0440\u043d\w* \u043c\u043e\u0440\w*|'
    r'\u0431\u043e\u0441\u0444\u043e\u0440\w*)', re.I)


def _black_sea_block(articles, telegram_messages, bluesky_signals):
    """v1.8.0: what the Black Sea lane says this cycle -- Russia-naming items only.

    Reuses the Russia-front reader so 'live' means the same thing it does on
    the Poland and Belarus spokes (2+ distinct outlets per thread). Surface
    only: no score, no level."""
    try:
        from russia_front_spokes import read_front, pick_headline
    except ImportError:
        return {'available': False}
    pool = list(articles or []) + list(telegram_messages or []) + list(bluesky_signals or [])
    ev = read_front(pool, _BLACK_SEA_RX)
    mines = _BSM.summary([(_ER.outlet_of(a), _ER.headline_of(a)) for a in articles or []])    # Jan 1 2027
    return {
        'available': True,
        'items': ev['count'],
        'live_threads': ev['live'],
        'top_signal': pick_headline(ev, 'Black Sea', _BLACK_SEA_RX),
        'why': ('Turkey controls the Bosphorus, so Russian and Ukrainian strikes on Black Sea '
                'shipping test whether Ankara stays a neutral gatekeeper.') + (' ' + mines if mines else ''),
        'sea_mines': mines,
    }


def run_turkey_rhetoric_scan(force=False):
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

    print('[Turkey Rhetoric] Starting fresh scan...')
    started = time.time()

    articles, sensing = _fetch_all_articles()
    # Dec 24 2026: the US line, from the articles above (us_spokes.py, shared). No fetch of its own.
    try:
        import us_spoke_countries
        us_spoke_countries.run('turkey', articles)
    except Exception as _us_err:
        print(f"[US spokes] turkey skipped: {str(_us_err)[:80]}")
    print(f'[Turkey Rhetoric] Articles: {len(articles)} '
          f'(RSS {sensing["rss"]["ok"]}/{sensing["rss"]["attempted"]}, '
          f'GDELT {sensing["gdelt"]["sensed"]}/{sensing["gdelt"]["attempted"]} sensed)')
    if sensing['rss']['empty']:
        print(f'[Turkey Rhetoric] Feeds returning nothing: '
              f'{", ".join(sensing["rss"]["empty"])}')
    if not sensing['any_sensed']:
        print('[Turkey Rhetoric] BLIND -- no source family answered. The score '
              'below is the BASELINE FLOOR, not a reading of a calm swing state.')
    elif sensing['degraded']:
        print('[Turkey Rhetoric] DEGRADED -- GDELT contributed nothing this scan.')

    telegram_messages = []
    if TELEGRAM_AVAILABLE:
        try:
            telegram_messages = fetch_turkey_telegram_signals() or []
            print(f'[Turkey Rhetoric] Telegram: {len(telegram_messages)} messages')
        except Exception as e:
            print(f'[Turkey Rhetoric] Telegram fetch error: {str(e)[:120]}')

    bluesky_signals = []
    if BLUESKY_AVAILABLE:
        try:
            bluesky_signals = fetch_bluesky_for_target('turkey') or []
            print(f'[Turkey Rhetoric] Bluesky: {len(bluesky_signals)} posts')
        except Exception as e:
            print(f'[Turkey Rhetoric] Bluesky fetch error: {str(e)[:120]}')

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
        }

    score = _compute_theatre_score(by_actor, articles)
    alert = _alert_level_from_score(score)

    articles_en = [a for a in articles if a.get('language', 'eng') in ('eng', None)]
    articles_tr = [a for a in articles if a.get('language') == 'tur']
    articles_other = [a for a in articles
                      if a.get('language') not in ('eng', 'tur', None)]

    scan_data = {
        'articles_en':       articles_en,
        'articles_tr':       articles_tr,
        'articles_other':    articles_other,
        'telegram_messages': telegram_messages,
        'bluesky_signals':   bluesky_signals,
        'reddit_signals':    reddit_signals,
        'by_actor':          by_actor,
        'actor_summaries':   actor_summaries,
        'theatre_score':     score,
        'alert_level':       alert,
    }

    scan_data['sensing'] = sensing
    interpretation = interpret_signals(scan_data)
    alert_raw = alert
    alert, alert_cap_note = _evidence_capped_alert(alert_raw, interpretation)
    projection = _build_projection_node()   # Slice 3: Erdogan Projection Node
    hub = _read_hub(interpretation, projection)
    if hub.get('converged'):
        interpretation.setdefault('top_signals', []).insert(0, {
            'category': 'hub_convergence', 'level': 'elevated',
            'short_text': f"Turkey wheel converged: {hub['active_count']} theatres active",
            'long_text': hub['headline'], 'icon': '\u2638\ufe0f',
            'source_link': '/rhetoric-turkey.html#evLayer'})
    _write_israel_spoke(interpretation)
    _write_lebanon_spoke(interpretation)      # v1.6.0
    _emit_tempo_counts(articles, by_actor)  # v1.3.0 -- tempo emitter (mode='tape')
    _write_cross_theater_fingerprints(
        interpretation.get('cross_theater_fingerprints') or {}
    )
    # (crosstheater dict entry now written after the level gate, below)

    elapsed = round(time.time() - started, 1)
    result = {
        'theatre':           'turkey',
        'flag':              '\U0001f1f9\U0001f1f7',
        'display_name':      'Turkey',
        'theatre_score':     score,
        'alert_level':       alert,
        'alert_level_raw':   alert_raw,
        'alert_cap_note':    alert_cap_note,
        'pressure_score':    score,
        'tracker_version':   TRACKER_VERSION,
        # v1.5.0 -- the one line, the under-read flag, and the hub
        'top_indicator':     interpretation.get('top_indicator'),
        'thin_read':         interpretation.get('thin_read'),
        'corpus_health':     interpretation.get('corpus_health'),
        'hub_read':          hub,
        'spoke_reads':       spoke_reads_from_hub(hub),
        'kurdish_track':     interpretation.get('kurdish_track'),
        'deconfliction_track': interpretation.get('deconfliction_track'),
        'black_sea':         _black_sea_block(articles, telegram_messages, bluesky_signals),  # v1.8.0
        # Absence-honest sensing record. any_sensed=False means nothing
        # answered, and theatre_score is then the baseline floor.
        'sensing':           sensing,
        'sensing_degraded':  bool(sensing.get('degraded')),
        'any_source_sensed': bool(sensing.get('any_sensed')),
        'tracker_class':     'swing_state',
        'cached_at':         datetime.now(timezone.utc).isoformat(),
        'scan_duration_sec': elapsed,
        'cache_status':      'fresh',
        'total_articles':    len(articles),
        'articles_by_source': {
            'rss':     sum(1 for a in articles if a.get('source_type') == 'rss'),
            'gdelt':   sum(1 for a in articles if a.get('source_type') == 'gdelt'),
            'newsapi': sum(1 for a in articles if a.get('source_type') == 'newsapi'),
            'brave':   sum(1 for a in articles if a.get('source_type') == 'brave'),
            'gnews':   sum(1 for a in articles if a.get('source_type') == 'gnews'),
        },
        'telegram_count':    len(telegram_messages),
        'bluesky_count':     len(bluesky_signals),
        'reddit_count':      len(reddit_signals),
        'articles_en':       articles_en,
        'articles_tr':       articles_tr,
        'articles_other':    articles_other,
        'actor_summaries':   actor_summaries,
        'so_what':           interpretation.get('so_what'),
        'top_signals':       interpretation.get('top_signals') or [],
        'red_lines':         interpretation.get('red_lines'),
        'green_lines':       interpretation.get('green_lines'),
        'diplomatic_track':  interpretation.get('diplomatic_track'),
        'alignment':         interpretation.get('alignment'),
        'lebanon_vector':    interpretation.get('lebanon_vector'),
        'mirror_friction':   interpretation.get('mirror_friction'),
        'election_clock':    interpretation.get('election_clock'),
        'rumint':            interpretation.get('rumint'),
        'cross_theater_fingerprints': interpretation.get('cross_theater_fingerprints'),
        'composite_modifier': interpretation.get('composite_modifier', 0),
        'projection_node':    projection,   # Slice 3: cross-theater "what is Erdogan up to?"
        'interpreter_version': interpretation.get('interpreter_version'),
        'disclaimer':        interpretation.get('disclaimer'),
    }

    # Dec 23 2026: numeric platform level (L0-L6) and the shared level rule
    # (level_gate.py), before the cache write and the ME crosstheater dict
    # entry (which publishes level from the alert word). Word -> number is the
    # same map that entry uses (normal 1, elevated 2, high 3, critical 4). If
    # the gate holds the level, the word follows it. alert_level_raw keeps the
    # pre-cap volume word, as before.
    try:
        result['theatre_level'] = _ALERT_ORDER.index(result['alert_level']) + 1
        import level_gate
        result['theatre_label'] = level_gate.PLATFORM_LADDER[result['theatre_level']][0]
        _platform = {k: {'label': v[0]} for k, v in level_gate.PLATFORM_LADDER.items()}
        result = level_gate.apply(result, 'turkey', ladder=_platform, articles=articles)
        _lv = int(result['theatre_level'])
        if _lv != _ALERT_ORDER.index(result['alert_level']) + 1:
            result['alert_level'] = _ALERT_ORDER[max(0, min(3, _lv - 1))]
            result['alert_cap_note'] = ((result.get('alert_cap_note') or '') + ' '
                                        + (result.get('level_gate') or {}).get('basis', '')).strip()
        alert = result['alert_level']
    except Exception as _lg_err:
        print(f'[Turkey Rhetoric] level gate skipped: {str(_lg_err)[:80]}')
    _write_crosstheater_dict_entry(score, alert, interpretation, projection)

    _redis_set(REDIS_KEY_LATEST, result)
    _redis_lpush_trim(REDIS_KEY_HISTORY, {
        'cached_at':     result['cached_at'],
        'theatre_score': result['theatre_score'],
        'alert_level':   result['alert_level'],
        'alignment': {
            'nato_anchor_index':        (result.get('alignment') or {}).get('nato_anchor_index'),
            'strategic_autonomy_index': (result.get('alignment') or {}).get('strategic_autonomy_index'),
            'divergence':               (result.get('alignment') or {}).get('divergence'),
        },
        'lebanon_vector_stage': (result.get('lebanon_vector') or {}).get('stage'),
        'top_signals':   result['top_signals'][:5],
        'top_indicator': result.get('top_indicator'),
        'thin_read':     result.get('thin_read'),
        'hub_active':    hub.get('active', []),
    })

    print(f'[Turkey Rhetoric] Scan complete: score={score}, alert={alert}, '
          f'articles={len(articles)}, elapsed={elapsed}s')
    return result


# ============================================================
# BACKGROUND REFRESH
# ============================================================

def _background_refresh():
    time.sleep(150)
    while True:
        try:
            with _scan_lock:
                run_turkey_rhetoric_scan(force=True)
        except Exception as e:
            print(f'[Turkey Rhetoric] Background error: {str(e)[:120]}')
        time.sleep(REFRESH_INTERVAL_SEC)


def start_background_refresh():
    t = threading.Thread(target=_background_refresh, daemon=True)
    t.start()
    print('[Turkey Rhetoric] Background refresh thread started (6h cycle)')


# ============================================================
# ENDPOINT REGISTRATION
# ============================================================

def register_turkey_rhetoric_endpoints(app):
    @app.route('/api/rhetoric/turkey', methods=['GET'])
    def api_rhetoric_turkey():
        try:
            force = request.args.get('force', 'false').lower() == 'true'
            data = run_turkey_rhetoric_scan(force=force)
            return jsonify(data)
        except Exception as e:
            return jsonify({
                'success': False,
                'error':   str(e)[:200],
                'theatre': 'turkey',
            }), 500

    @app.route('/api/rhetoric/turkey/summary', methods=['GET'])
    def api_rhetoric_turkey_summary():
        try:
            d = run_turkey_rhetoric_scan(force=False)
            return jsonify({
                'theatre':         'turkey',
                'flag':            '\U0001f1f9\U0001f1f7',
                'display_name':    'Turkey',
                'theatre_score':   d.get('theatre_score', 0),
                'alert_level':     d.get('alert_level', 'normal'),
                'tracker_class':   'swing_state',
                'alignment':       d.get('alignment'),
                'lebanon_vector_stage': (d.get('lebanon_vector') or {}).get('stage'),
                'top_signals':     (d.get('top_signals') or [])[:3],
                'so_what_scenario': (d.get('so_what') or {}).get('scenario'),
                'top_indicator':   d.get('top_indicator'),
                'thin_read':       d.get('thin_read'),
                'alert_cap_note':  d.get('alert_cap_note', ''),
                'hub': {
                    'headline':  (d.get('hub_read') or {}).get('headline', ''),
                    'converged': (d.get('hub_read') or {}).get('converged', False),
                    'active':    (d.get('hub_read') or {}).get('active', []),
                    'silent':    (d.get('hub_read') or {}).get('silent', []),
                },
                'kurdish_track':  ((d.get('kurdish_track') or {}).get('status')),
                'deconfliction_track': ((d.get('deconfliction_track') or {}).get('status')),
                'tracker_version': d.get('tracker_version'),
                'cached_at':       d.get('cached_at'),
            })
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)[:200]}), 500

    @app.route('/api/rhetoric/turkey/history', methods=['GET'])
    def api_rhetoric_turkey_history():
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
                    history.append(json.loads(item))
                except Exception:
                    pass
            history.reverse()        # LPUSH stores newest first; charts want oldest -> newest
            return jsonify({
                'success': True,
                'theatre': 'turkey',
                'count':   len(history),
                'history': history,
                'entries': history,
            })
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)[:200], 'history': []}), 500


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
                    _fh_record('europe', _url, items=0, label=_label,
                               duration_ms=(time.time() - _t0) * 1000)
        except Exception:
            pass
        return _out
except ImportError:
    pass
