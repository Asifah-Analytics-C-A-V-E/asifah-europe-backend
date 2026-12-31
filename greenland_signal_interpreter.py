"""
greenland_signal_interpreter.py
Asifah Analytics -- Europe Backend Module
v1.1.0 (Nov 3 2026)   (v1.0.0 Apr 2026)

v1.1.0 -- EVIDENCE, THE DEAL, AND HONEST GAPS
  1. Red lines are scored on the WHOLE corpus, per article, counting publishers
     (europe_evidence): BREACHED needs 2+ outlets. v1.0 scanned only each actor's
     top-5 headlines and breached on ONE -- "Article 5 invoked" fired on any
     single story containing "collective defense".
  2. AGREEMENT TRACK. The Sept 18 2026 US-Denmark-Greenland defence agreement
     (amends the 1951 agreement; Pituffik expanded, new areas at Narsarsuaq and
     Mestersvig; non-NATO militaries excluded; investment screening) moved the
     crisis from coercion to a negotiated track, pending both parliaments. The
     tracker now reads whether that track holds or re-escalates. The old
     "dialogue" pseudo-red-line became this green read.
  3. THIN READ + top_indicator. Greenland's premier since April 2025 is
     Jens-Frederik Nielsen (Demokraatit); the v1.0 tracker text still named Mute Egede.
  4. Spoke levels for spoke:us / spoke:russia / spoke:china :greenland.

Signal interpretation engine for the Greenland Sovereignty Rhetoric Tracker.

Greenland's analytical frame is fundamentally three-question:

  1. Is the U.S. escalating from rhetoric to coercion to unilateral action?
     How far is Washington actually willing to go -- and what's the trigger?

  2. Is Denmark/NATO holding the line -- or is alliance cohesion cracking
     under sustained U.S. pressure?

  3. Is Russia exploiting the friction to weaken NATO, establish Arctic
     access, or position Northern Fleet assets that threaten the US
     East Coast and Caribbean approach corridors?

Key contextual factors baked in:
  - Pituffik Space Base (formerly Thule AFB) is the US military's
    northernmost installation -- NORAD missile warning, space surveillance
  - Greenland sits in the polar flight corridor Russia-to-North-America
  - GIUK Gap (Greenland-Iceland-UK) is NATO's primary anti-submarine
    chokepoint for tracking Russian SSBN approaches to US East Coast
  - Russia Northern Fleet SSBNs (nuclear-armed submarines) patrol
    routes through GIUK -- Greenland access = US submarine detection
  - Northwest Passage increasingly navigable -- Arctic shipping stakes
  - ~56,000 Greenlanders (majority Inuit) have broad self-rule;
    paradox: US pressure is strengthening independence movement
  - DKK 3.9B (~$560M) annual Danish subsidy is the economic binding
    constraint on independence
  - Trump rhetoric has shifted from "interest" to "necessity" framing --
    qualitative escalation signal

Author: RCGG / Asifah Analytics
"""

import re
from datetime import datetime, timezone

from europe_evidence import build_corpus, score_line, score_green, find, corpus_health

# Dec 24 2026 (the shared evidence rule): a red line is read only from stories
# whose HEADLINE names Greenland, Denmark or the Arctic. Several breach phrases name no
# country ("expels russian diplomats", "talks collapsed", "invokes article 5"),
# so a story about two other parties could breach a line here; now it cannot.
_HEADLINE_RX = re.compile(r'greenland|greenlandic|nuuk|pituffik|thule|denmark|danish|copenhagen|frederiksen|giuk|gr\u00f8nland|kalaallit|arctic', re.I)


def _named_in_headline(it):
    import evidence_rules as _er
    return bool(_HEADLINE_RX.search(_er.headline_of({'title': it.get('title') or ''})))


INTERPRETER_VERSION = '1.3.0'   # Dec 31 2026: page text answers first, from greenland_lines; no level moves
# 1.2.0: Dec 24 2026: strict corpus (whole words, no publisher name); red lines read from headlines naming the country
THIN_MIN_ARTICLES = 25

# Evidence triggers per red line (breach, approach). BREACHED = a breach phrase
# carried by 2+ outlets; APPROACHING = 1 outlet, or approach phrases in 2+.
RED_LINE_TRIGGERS = {
    'us_unilateral_action': (
        ['us seizes greenland', 'us annexes greenland', 'annexation of greenland announced',
         'us troops land in greenland', 'us forces seize', 'us takes control of greenland'],
        ['military force greenland', 'rule out force', 'rule out military force', 'take greenland by force',
         'one way or another', 'no going back', 'take greenland', 'annex greenland']),
    'pituffik_access_demand': (
        ['pituffik ultimatum', 'basing ultimatum', 'base ultimatum greenland'],
        ['pituffik demand', 'basing demand', 'demands more bases', 'base access demand']),
    'nato_article5_invocation': (
        ['invokes article 5', 'article 5 invoked', 'invoke article 4', 'article 4 consultations'],
        ['article 5', 'collective defence', 'collective defense', 'nato consultations greenland']),
    'russia_northern_fleet_surge': (
        ['russian submarine off greenland', 'russian submarines near greenland', 'northern fleet surge',
         'russian warships off greenland', 'giuk gap russian'],
        ['northern fleet exercise', 'northern fleet', 'russian submarine arctic', 'ssbn', 'severomorsk',
         'russia arctic exercise']),
    'us_economic_coercion_denmark': (
        ['tariffs on denmark', 'tariff on denmark', 'sanctions on denmark', 'tariffs on european countries over greenland'],
        ['threatens tariffs', 'tariff threat', 'economic pressure on denmark', 'trade war denmark']),
    'greenland_formal_independence_vote': (
        ['independence referendum date', 'greenland calls referendum', 'referendum on independence set',
         'inatsisartut votes for referendum'],
        ['independence referendum', 'independence vote', 'independence poll']),
    'denmark_military_deployment_arctic': (
        ['denmark deploys troops to greenland', 'danish troops to greenland', 'danish frigate greenland',
         'european troops greenland', 'troops arrive in greenland', 'reinforces greenland'],
        ['arctic sentry', 'arktisk kommando', 'arctic command', 'danish defence greenland', 'operation arctic']),
    'russia_wedge_diplomacy': (
        ['russia offers greenland', 'kremlin offers greenland'],
        ['russia greenland cooperation', 'moscow greenland', 'kremlin greenland']),
    'nato_ally_public_rebuke_us': (
        ['joint statement greenland sovereignty', 'leaders back danish sovereignty', 'european leaders back denmark',
         'allies back denmark'],
        ['europe condemns', 'eu greenland sovereignty', 'macron greenland', 'merz greenland', 'starmer greenland']),
}
SCORED_RED_LINES = list(RED_LINE_TRIGGERS)

# The negotiated track (Sept 2026 deal). Date-stamped background, not scored.
AGREEMENT_BASELINE = {
    'as_of': '2026-12-31',
    'what': ('The US, Denmark and Greenland signed a defense pact on September 22, 2026. It changes their 1951 agreement. '
             'The US may modernize Pituffik and use two more areas, Narsarsuaq and Mestersvig. Only NATO forces may be '
             'based on the island. Investors from outside NATO and the EU are screened. The pact has no end date.'),
    'sovereignty': ('Denmark keeps sovereignty, and the people of Greenland keep the right to choose their future. '
                    'An independent Greenland would have to stay in NATO and keep the pact.'),
    'status': ('Greenland\'s parliament approved the pact in early November 2026 (16 to 0, with seven abstentions). '
               'Denmark\'s parliament approved it on November 19 (109 to 0). It takes effect when Denmark gives '
               'the US formal notice. We found no report of that notice by December 31.'),
    'rhetoric_gap': ('The words and the text do not match. Trump said \u201ctotal control\u201d on December 24 and '
                     '\u201cGreenland is ours\u201d on December 29. Greenland\'s government answered that the US '
                     'does not have total control.'),
    'sources': ['https://eprs.europarl.europa.eu/contents/publications/EPRS/2026/10/EPRS_ATA(2026)791543.html',
                'https://www.aljazeera.com/news/2026/9/22/us-signs-tremendous-arctic-security-deal-with-denmark-greenland',
                'https://www.aljazeera.com/news/2026/11/19/denmark-parliament-approves-security-deal-with-greenland-and-us',
                'https://www.newsweek.com/greenland-trump-total-control-12889659'],
}
AGREEMENT_ACTIVE = ['defence agreement', 'defense agreement', 'greenland agreement', 'greenland deal',
                    '1951 agreement', 'narsarsuaq', 'mestersvig', 'inatsisartut approves', 'folketing approves',
                    'parliament approves greenland', 'ratifies greenland', 'agreement signed greenland',
                    'pituffik modernisation', 'pituffik modernization']
AGREEMENT_STRAIN = ['permanent control', 'control over greenland', 'deal collapses', 'rejects the agreement',
                    'rejects greenland agreement', 'agreement in doubt', 'not for sale', 'renegotiate greenland',
                    'protest against us consulate', 'hands off greenland']


# ============================================================
# RED LINE DEFINITIONS
# ============================================================
RED_LINES = [

    # ── Category A: US escalation triggers ─────────────────
    {
        'id':       'us_unilateral_action',
        'label':    'U.S. Takes Unilateral Action re: Greenland',
        'detail':   'US deploys forces, imposes sanctions on Denmark, or takes formal unilateral steps '
                    'toward Greenland acquisition without Danish/Greenlandic consent',
        'severity': 3,
        'color':    '#dc2626',
        'icon':     '🦅',
        'category': 'us_escalation',
        'source':   'Why it matters: one NATO member would take land from another. NATO has no plan for that.',
    },
    {
        'id':       'pituffik_access_demand',
        'label':    'US Issues Formal Pituffik/Basing Ultimatum',
        'detail':   'Washington formally demands expanded Pituffik/Thule access or new basing rights '
                    'under threat of economic or diplomatic consequences',
        'severity': 3,
        'color':    '#dc2626',
        'icon':     '🛡️',
        'category': 'us_escalation',
        'source':   'Why it matters: Pituffik is the northernmost US base. A demand with a deadline turns an ally into a target.',
    },
    {
        'id':       'nato_article5_invocation',
        'label':    'NATO Article 5 Language Invoked re: Greenland',
        'detail':   'Denmark or NATO leadership explicitly invokes Article 5 collective defense '
                    'in context of US pressure on Greenland',
        'severity': 3,
        'color':    '#dc2626',
        'icon':     '🛡️',
        'category': 'alliance_fracture',
        'source':   'Why it matters: NATO has used Article 5 once, after September 11, 2001, and never against a member.',
    },
    {
        'id':       'russia_northern_fleet_surge',
        'label':    'Russian Northern Fleet Surge / SSBN Deployment Signal',
        'detail':   'Credible intelligence or reporting of Northern Fleet surge activity, '
                    'SSBN patrols through GIUK Gap, or Russian Arctic basing expansion '
                    'timed to US-Greenland friction',
        'severity': 3,
        'color':    '#ef4444',
        'icon':     '🐻',
        'category': 'russia_opportunism',
        'source':   'Why it matters: Russian submarines reach the Atlantic through the gap between Greenland, Iceland and Britain.',
    },
    {
        'id':       'us_economic_coercion_denmark',
        'label':    'U.S. Imposes Economic Pressure on Denmark',
        'detail':   'US imposes tariffs, sanctions, aid cuts, or formal economic leverage '
                    'explicitly linked to Greenland policy',
        'severity': 2,
        'color':    '#f97316',
        'icon':     '💰',
        'category': 'us_escalation',
        'source':   'Why it matters: it moves the dispute from words to costs. In January 2026 the US announced such tariffs and dropped them four days later.',
    },
    {
        'id':       'greenland_formal_independence_vote',
        'label':    'Greenland Calls Formal Independence Referendum',
        'detail':   'Naalakkersuisut or Inatsisartut formally initiates independence referendum '
                    'process -- potentially accelerated by US pressure',
        'severity': 2,
        'color':    '#f97316',
        'icon':     '🧊',
        'category': 'sovereignty_signal',
        'source':   'Why it matters: an independent Greenland could make its own deals, but the 2026 pact would still bind it.',
    },
    {
        'id':       'denmark_military_deployment_arctic',
        'label':    'Denmark Deploys Military Assets to Greenland',
        'detail':   'Denmark sends frigates, aircraft, or ground forces to Greenland in direct '
                    'response to US pressure -- sovereignty enforcement signal',
        'severity': 2,
        'color':    '#f97316',
        'icon':     '🛳️',
        'category': 'sovereignty_signal',
        'source':   'Why it matters: Denmark sent more troops in January 2026, during the US threats.',
    },
    {
        'id':       'russia_wedge_diplomacy',
        'label':    'Russia Offers Greenland "Alternative" to US Pressure',
        'detail':   'Kremlin offers Greenland economic, security, or diplomatic alternatives '
                    'to US/Danish arrangements -- wedge diplomacy signal',
        'severity': 2,
        'color':    '#f59e0b',
        'icon':     '🐻',
        'category': 'russia_opportunism',
        'source':   'Why it matters: Russia gains when NATO members argue. An offer to Greenland would widen the split.',
    },
    {
        'id':       'nato_ally_public_rebuke_us',
        'label':    'Multiple NATO Allies Publicly Rebuke US on Greenland',
        'detail':   'Two or more NATO allies (beyond Denmark) formally condemn US Greenland '
                    'rhetoric or actions in public diplomatic statements',
        'severity': 2,
        'color':    '#f59e0b',
        'icon':     '🌐',
        'category': 'alliance_fracture',
        'source':   'Why it matters: the dispute would no longer be only between Denmark and the US.',
    },
    {
        'id':       'greenland_us_dialogue',
        'label':    'Greenland/Denmark Opens Direct Dialogue with Washington',
        'detail':   'Naalakkersuisut or Danish government opens formal negotiations with '
                    'US administration on Greenland status, security, or mineral rights',
        'severity': 1,
        'color':    '#10b981',
        'icon':     '🤝',
        'category': 'deescalation_signal',
        'source':   'Why it matters: talks lower the risk, if Greenland and Denmark both take part.',
    },
]


# ============================================================
# HISTORICAL PRECEDENTS
# ============================================================
HISTORICAL_PRECEDENTS = [
    {
        'id':          'us_greenland_purchase_1946',
        'label':       'US Attempt to Purchase Greenland (1946)',
        'description': 'Truman administration offered Denmark $100M for Greenland; Denmark refused',
        'source':      'US State Dept archives; NARA; Danish Foreign Ministry records',
        'signals': {
            'us_pressure_min':  2,
            'denmark_level_min': 2,
            'nato_invoked':     False,
        },
        'outcome':     'Denmark refused to sell. The US kept its base at Thule under a 1951 agreement, and the two stayed allies.',
        'window_hours': 0,
        'confidence':   'High',
    },
    {
        'id':          'alaska_purchase_1867',
        'label':       'Alaska Purchase (1867)',
        'description': 'US purchased Alaska from Russia for $7.2M -- "Seward\'s Folly" became strategic cornerstone',
        'source':      'US State Dept; Library of Congress; USGS Strategic Minerals Report 2023',
        'signals': {
            'us_pressure_min':   3,
            'seller_willing':    True,
            'nato_invoked':      False,
        },
        'outcome':     'Russia wanted to sell, so the sale went through. Denmark does not want to sell, so the case is a weak match.',
        'window_hours': 0,
        'confidence':   'Low',
    },
    {
        'id':          'svalbard_treaty_1920',
        'label':       'Svalbard Treaty (1920) -- Arctic Sovereignty Negotiated',
        'description': 'Norway given sovereignty over Svalbard; other nations retain economic rights',
        'source':      'Treaty of Svalbard 1920; Norwegian Polar Institute; IISS Arctic Security 2023',
        'signals': {
            'us_pressure_min':   1,
            'multilateral':      True,
            'nato_invoked':      False,
        },
        'outcome':     'Norway got sovereignty, and other states kept the right to work and trade there. The 2026 Greenland pact follows the same idea: Denmark keeps sovereignty, and the US gets bases.',
        'window_hours': 0,
        'confidence':   'Medium',
    },
    {
        'id':          'panama_canal_pressure_2024',
        'label':       'Trump Panama Canal Rhetoric (2024-2025)',
        'description': 'Trump demanded US retake Panama Canal; Panama rejected; no action followed',
        'source':      'Reuters; AP; Panama MFA statements; US State Dept 2025',
        'signals': {
            'us_pressure_min':   2,
            'nato_invoked':      False,
            'sovereignty_defense_min': 2,
        },
        'outcome':     'The US demanded the canal, Panama said no, and the US did not take it. Strong words did not turn into an act.',
        'window_hours': 168,
        'confidence':   'High',
    },
    {
        'id':          'russia_ukraine_crimea_2014',
        'label':       'Russia Crimea Annexation (2014) -- Coercive Acquisition Template',
        'description': 'Russia annexed Crimea after military deployment; framed as referendum',
        'source':      'ICJ; UN General Assembly Resolution 68/262; ISW; IISS',
        'signals': {
            'us_pressure_min':       4,
            'unilateral_action':     True,
            'sovereignty_defense_min': 1,
        },
        'outcome':     'Russia sent troops first and held a vote under occupation after. We keep this case only as a measure of the worst outcome.',
        'window_hours': 72,
        'confidence':   'High',
    },
]


# ============================================================
# CORE SCORING FUNCTIONS
# ============================================================

def _corpus(scan_data):
    arts = scan_data.get('rumint_articles') or []
    if not arts:   # cached / test payloads: fall back to actors' top articles
        for a in (scan_data.get('actors') or {}).values():
            arts = arts + list(a.get('top_articles') or [])
    return build_corpus({'articles_en': arts, 'telegram_messages': scan_data.get('rumint_telegram') or []}, strict=True)   # Dec 24 2026: whole words, no publisher name


def _score_red_lines(scan_data, corpus=None):
    """v1.1.0: evidence-based (see module docstring). Returns only lines that
    are WATCHING or above, sorted by severity -- the page lists what is live."""
    corpus = corpus if corpus is not None else _corpus(scan_data)
    corpus = [it for it in corpus if _named_in_headline(it)]   # Dec 24 2026, see _HEADLINE_RX
    triggered = []
    for rid in SCORED_RED_LINES:
        base = next(r for r in RED_LINES if r['id'] == rid)
        br, ap = RED_LINE_TRIGGERS[rid]
        sc = score_line(corpus, br, ap)
        if sc['status'] == 'INACTIVE':
            continue
        n = sc['breach_outlets'] if sc['status'] == 'BREACHED' else max(sc['breach_outlets'], sc['approach_outlets'])
        ev = sc['evidence'][0] if sc['evidence'] else None
        triggered.append({
            **base, **sc,
            'trigger': (f"{sc['status'].title()} on {n} outlet{'s' if n != 1 else ''}"
                        + (f" -- e.g. \"{ev['title'][:90]}\" ({ev['outlet']})" if ev else '')),
        })
    triggered.sort(key=lambda x: (-{'BREACHED': 2, 'APPROACHING': 1}.get(x['status'], 0), -x['severity']))
    return triggered


def _agreement_track(corpus):
    act = find(corpus, AGREEMENT_ACTIVE)
    strain = find(corpus, AGREEMENT_STRAIN)
    na, ns = len(act['outlets']), len(strain['outlets'])
    # The status rule is unchanged; only the words are plain (Dec 31 2026).
    if na and ns >= 2:
        status, read = 'contested', (f'The 2026 defense pact is under strain. {na} outlets report on it, and {ns} report '
                                     'claims of control, protests or a rejection.')
    elif na:
        status, read = 'holding', (f'The 2026 defense pact still holds. {na} outlet{"s" if na != 1 else ""} '
                                   f'report{"s" if na == 1 else ""} on it this week, and no two outlets report a break.')
    elif ns >= 2:
        status, read = 'strain', (f'{ns} outlets report claims of control or a rejection, and none of them mentions the '
                                  '2026 defense pact.')
    else:
        status, read = 'quiet', 'No outlet we read reports news on the 2026 defense pact this week.'
    return {'status': status, 'agreement_outlets': na, 'strain_outlets': ns, 'read': read,
            'baseline': AGREEMENT_BASELINE,
            'evidence': (act['evidence'][:2] + strain['evidence'][:2])[:4]}


def _top_indicator(actors_lv, red_lines, agreement, health, lines=None):
    """One plain sentence, the answer first. Words only: nothing reads a level from it."""
    br = [r for r in red_lines if r['status'] == 'BREACHED']
    ap = [r for r in red_lines if r['status'] == 'APPROACHING']
    if br:
        line = f"{br[0]['label']}: {br[0]['breach_outlets']} outlets report it."
    elif (lines or {}).get('lit') and lines.get('lead'):
        line = lines['lead']
    elif agreement['status'] == 'contested':
        line = 'The 2026 defense pact is under strain: claims of US control and the answer to them are both in the news.'
    elif ap:
        line = f"{ap[0]['label']}: one report, not yet confirmed by a second outlet."
    elif (lines or {}).get('lead'):
        line = lines['lead']
    else:
        line = 'No threat over Greenland is confirmed by two outlets this week.'
    return ('We read few reports in this scan, so something may be missing. ' + line) if health['thin'] else line


# ============================================================
# HISTORICAL PATTERN MATCHING
# ============================================================

def _match_historical(scan_data):
    """Match Greenland signal state against historical precedents."""
    actors = scan_data.get('actors', {})

    us_level       = actors.get('us_pressure',     {}).get('level',
                     actors.get('us_pressure',     {}).get('escalation_level', 0))
    denmark_level  = actors.get('denmark_nato',    {}).get('level',
                     actors.get('denmark_nato',    {}).get('escalation_level', 0))
    greenland_level = actors.get('greenland_inuit', {}).get('level',
                      actors.get('greenland_inuit', {}).get('escalation_level', 0))

    russia_opportunism = scan_data.get('russia_opportunism', False)
    theatre_score  = scan_data.get('theatre_score', 0)

    # Derived booleans for matching
    nato_invoked      = denmark_level >= 4
    unilateral_action = us_level >= 4
    sovereignty_defense = max(denmark_level, greenland_level)
    seller_willing    = False  # Greenland has not signaled willingness to be sold
    multilateral      = denmark_level >= 2  # NATO/EU engagement = multilateral frame

    matches = []

    for precedent in HISTORICAL_PRECEDENTS:
        sigs = precedent['signals']
        score = 0
        max_score = 0
        matched_signals = []
        missed_signals  = []

        def check(condition, label, weight=1):
            nonlocal score, max_score
            max_score += weight
            if condition:
                score += weight
                matched_signals.append(label)
            else:
                missed_signals.append(label)

        if 'us_pressure_min' in sigs:
            check(
                us_level >= sigs['us_pressure_min'],
                f'US pressure is at L{us_level}',
                weight=3
            )
        if 'sovereignty_defense_min' in sigs:
            check(
                sovereignty_defense >= sigs['sovereignty_defense_min'],
                f'Pushback is at L{sovereignty_defense}',
                weight=2
            )
        if 'nato_invoked' in sigs:
            check(
                nato_invoked == sigs['nato_invoked'],
                'NATO was called in' if nato_invoked else 'NATO was not called in',
                weight=2
            )
        if 'unilateral_action' in sigs:
            check(
                unilateral_action == sigs['unilateral_action'],
                'The US acted alone' if unilateral_action else 'The US did not act alone',
                weight=3
            )
        if 'seller_willing' in sigs:
            check(
                seller_willing == sigs['seller_willing'],
                'The owner wants to sell' if seller_willing else 'The owner does not want to sell',
                weight=2
            )
        if 'multilateral' in sigs:
            check(
                multilateral == sigs['multilateral'],
                'Several states take part' if multilateral else 'Only the parties take part',
                weight=1
            )

        if max_score == 0:
            continue

        similarity = round((score / max_score) * 100)
        if similarity >= 50:
            matches.append({
                'id':              precedent['id'],
                'label':           precedent['label'],
                'description':     precedent['description'],
                'source':          precedent['source'],
                'outcome':         precedent['outcome'],
                'window_hours':    precedent['window_hours'],
                'confidence':      precedent['confidence'],
                'similarity':      similarity,
                'matched_signals': matched_signals,
                'missed_signals':  missed_signals,
            })

    matches.sort(key=lambda x: x['similarity'], reverse=True)
    return matches[:3]


# ============================================================
# SO WHAT BUILDER
# ============================================================

def _lit(lines, line_id):
    return next((r for r in (lines or {}).get('lines') or [] if r.get('id') == line_id and r.get('state') == 'lit'), None)


# What a lit line means, in this order: the most serious first.
_MEANING_ORDER = ('us_force', 'us_trade', 'us_claim', 'us_offer', 'us_moves', 'russia', 'independence', 'pushback', 'china')

WATCH_LIST = [
    'US troops or ships go outside the areas that the 2026 pact allows. That would be an act and not words.',
    'Washington announces tariffs or sanctions over Greenland, as it did in January 2026.',
    'Denmark gives the US formal notice, and the pact takes effect.',
    'Denmark asks NATO for formal talks (Article 4), or large allies stay silent.',
    'Greenland sets a date for a vote on independence.',
    'Russia moves forces or opens bases in answer to new US bases.',
]


def _build_so_what(scan_data, red_lines_triggered, historical_matches):
    """The assessment card, answer first, in short plain sentences (Dec 31 2026).

    The three flags at the end feed the regional signals, so their rules are
    unchanged. The words come from greenland_lines (what was said this week).
    """
    actors = scan_data.get('actors', {}) or {}

    def lv(actor):
        a = actors.get(actor) or {}
        return a.get('level', a.get('escalation_level', 0)) or 0

    us_level, greenland_level = lv('us_pressure'), lv('greenland_inuit')
    denmark_level, russia_level = lv('denmark_nato'), lv('russia_arctic')
    lines = scan_data.get('statement_lines') or {}
    delta = scan_data.get('delta', {}) or {}
    breached = [r for r in red_lines_triggered if r['status'] == 'BREACHED']

    sovereignty_hardening = greenland_level >= 3 or denmark_level >= 3
    nato_cohesion_risk = us_level >= 3 and denmark_level >= 2
    russia_exploiting = scan_data.get('russia_opportunism', False) or russia_level >= 3
    alliance_fracture_risk = us_level >= 4 and denmark_level >= 3

    # ── The headline of the card ──
    if us_level >= 4 and denmark_level >= 4:
        scenario, color, icon = 'Open confrontation: the US against a NATO ally', '#dc2626', '🔴'
    elif us_level >= 4 or (us_level >= 3 and russia_exploiting):
        scenario, color, icon = 'Crisis: the US presses hard, and Russia can gain from it', '#f97316', '🟠'
    elif us_level >= 3 and sovereignty_hardening:
        scenario, color, icon = 'High pressure: the US presses, and Greenland or Denmark pushes back hard', '#f59e0b', '🟡'
    elif us_level >= 2 and (denmark_level >= 2 or russia_level >= 2):
        scenario, color, icon = 'Pressure: the US presses, and others respond', '#3b82f6', '🔵'
    elif _lit(lines, 'us_force') or _lit(lines, 'us_trade'):
        scenario, color, icon = 'Threats: no act is confirmed', '#6b7280', '⚪'
    elif us_level >= 1 or _lit(lines, 'us_claim') or _lit(lines, 'us_offer'):
        scenario, color, icon = 'Words, not acts: the US talks about Greenland, and no move against it is confirmed', '#6b7280', '⚪'
    else:
        scenario, color, icon = 'Quiet: no US pressure is confirmed', '#6b7280', '⚪'

    # ── Situation ──
    situation = [lines.get('read') or 'No threat over Greenland is confirmed by two outlets this week.']
    if delta.get('direction') == 'rising' and (delta.get('score_change') or 0) >= 8:
        situation.append('Reports are rising fast against the recent average.')

    # ── What to know behind it ──
    indicators = []
    if nato_cohesion_risk:
        indicators.append('NATO: watch whether France, Britain and Germany speak for Denmark. Silence tells Washington '
                          'that pressure works.')
    if russia_exploiting:
        indicators.append('Russia: its submarines pass between Greenland, Iceland and Britain to reach the Atlantic. '
                          'When allies argue about Greenland, they watch that gap less.')
    if sovereignty_hardening:
        indicators.append('Independence: US pressure can push Greenland toward independence from Denmark. That does not '
                          'mean that it would join the US.')
    if breached:
        indicators.append(f'{len(breached)} red line{"s are" if len(breached) != 1 else " is"} crossed: '
                          + '; '.join(r['label'] for r in breached[:3]) + '.')

    # ── What it means ──
    row = next((r for r in (_lit(lines, i) for i in _MEANING_ORDER) if r), None)
    if row:
        assessment = ' '.join(f"{m['who']}: {m['text']}" for m in row['means'])
    else:
        assessment = ('A quiet week changes nothing in the law. Denmark keeps sovereignty, and the 2026 pact sets what '
                      'the US may do.')

    return {
        'scenario':                scenario,
        'scenario_color':          color,
        'scenario_icon':           icon,
        'situation':               ' '.join(situation),
        'key_indicators':          indicators,
        'assessment':              assessment,
        'assessment_line':         row['label'] if row else '',
        'watch_list':              list(WATCH_LIST),
        'nato_cohesion_risk':      nato_cohesion_risk,
        'russia_exploiting':       russia_exploiting,
        'alliance_fracture_risk':  alliance_fracture_risk,
        'generated_at':            datetime.now(timezone.utc).isoformat(),
        'confidence_note': (
            'This text comes from public news reports. It is not a forecast. A line needs two outlets before we treat it as confirmed.'
        ),
    }


# ============================================================
# PUBLIC ENTRY POINT
# ============================================================

# ============================================================
# RUMINT -- concept-seeding / posture-probing detection
# ------------------------------------------------------------
# A lightweight read that rides ALONGSIDE the theatre level and never inflates
# it. Detects trial-balloon behavior: US Greenland-acquisition signaling floated
# as a possible precursor to a move. Bands on an escalating-OBSERVABLE ladder --
#   Watch -> Active -> Corroborated
# -- where each rung is gated by a NEW present-tense signal, not a forecast.
# 'off' = no pill (absence stays honest).
#
# PORTABILITY: cloned from turkey_signal_interpreter.py. Greenland is the
# INVERTED case -- every article names the subject (Greenland), so "specificity"
# is repurposed from "names a target" to "names a concrete MOVE-RUMOR" (leaked
# talks / principal visit / military signaling), and "Corroborated" gates on the
# announcement layer alone (an announcement is definitive; it needs no prior
# move-rumor in the same scan).
# ============================================================

# --- COUNTRY-SPECIFIC (Greenland: US-acquisition signaling) ---
RUMINT_SUBJECT = 'US Greenland-acquisition signaling'

# WATCH layer -- US INTEREST / intent framing (the rumor that the US wants it)
RUMINT_EXPANSION_KEYWORDS = [
    'buy greenland', 'purchase greenland', 'acquire greenland',
    'acquisition of greenland', 'greenland acquisition', 'take over greenland',
    'taking greenland', 'take greenland', 'get greenland', 'own greenland',
    'control greenland', 'us control of greenland', 'american greenland',
    'greenland will be ours', 'greenland part of the united states',
    'greenland part of the us', 'make greenland american',
    'annex greenland', 'greenland annexation', 'we need greenland',
    'we want greenland', 'greenland national security',
    'greenland for national security', 'trump wants greenland',
]

# ACTIVE layer -- concrete MOVE-RUMORS (a step past interest, still pre-fact)
RUMINT_TARGETS = [
    'leaked greenland', 'leaked talks greenland', 'secret greenland talks',
    'secret negotiations greenland', 'us denmark talks', 'us-denmark talks',
    'us nuuk talks', 'nuuk washington', 'washington nuuk', 'nuuk talks',
    'backchannel greenland', 'back-channel greenland', 'back channel greenland',
    'vance greenland', 'jd vance greenland', 'vance visit greenland',
    'vance to visit greenland', 'us delegation greenland',
    'us military greenland', 'us troops greenland', 'us forces greenland',
    'pentagon greenland', 'pituffik buildup', 'thule buildup',
    'military buildup greenland', 'us base greenland', 'us military buildup',
    'sell greenland', 'selling greenland', 'denmark sell greenland',
    'greenland sale', 'greenland for sale', 'us offer greenland',
    'greenland offer',
]

# CORROBORATED layer -- announcement-grade fact-claims
RUMINT_CORROBORATION_KEYWORDS = [
    'greenland joins united states', 'greenland joins the us',
    'greenland to join the united states', 'greenland becomes us territory',
    'greenland becomes american', 'greenland statehood', 'greenland accession',
    'denmark sells greenland', 'denmark agrees to sell greenland',
    'denmark cedes greenland', 'greenland sold to', 'greenland sold to us',
    'us annexes greenland', 'annexation of greenland announced',
    'us attacks greenland', 'us invades greenland', 'us seizes greenland',
    'us military deploys to greenland', 'us troops land in greenland',
    'greenland votes to join', 'greenland sovereignty transfer',
    'greenland referendum passes', 'greenland referendum result',
]

RUMINT_RECEPTION_VENUES = ['r/greenland', 'r/denmark', 'r/geopolitics', 'r/arctic']
RUMINT_FRAMING_FLOOR = 2   # distinct interest-framing terms below which we stay silent


# --- GENERIC (portable across RUMINT-enabled countries; gate tuned for inverted model) ---
def _check_keywords(scan_data, keywords):
    """How many of these phrases stand in a HEADLINE that names Greenland.

    Dec 31 2026: it used to search every article, link and Telegram post joined into
    one text, so "nuuk talks" from one story and "greenland deal" (the signed pact)
    from another lit a rumor that no one had reported.
    """
    if not keywords:
        return 0
    import evidence_rules as _er
    heads = [_er.headline_of(a).lower() for a in (scan_data.get('rumint_articles') or [])]
    heads += [_er.headline_of({'title': m.get('title') or ''}).lower() for m in (scan_data.get('rumint_telegram') or [])]
    heads = [h for h in heads if _GREENLAND_RX.search(h)]
    return sum(1 for kw in keywords if any(_er.phrase_in(kw.lower(), h) for h in heads))


_GREENLAND_RX = re.compile(r'greenland|gr\u00f8nland|nuuk|pituffik|kalaallit', re.I)


def _count_terms_in_reception(scan_data, keywords, venues):
    """Distinct keyword count restricted to reddit signals whose source is a
    reception venue -- the 'is the public reacting?' read. (Greenland does not
    yet fetch reddit, so this returns 0 today and lights up when reddit is wired.)"""
    if not keywords:
        return 0
    parts = []
    for sig in (scan_data.get('rumint_reddit') or []):
        if (sig.get('source') or '') in venues:
            parts.append((sig.get('text') or sig.get('title') or '').lower())
    corpus = ' | '.join(parts)
    if not corpus:
        return 0
    return sum(1 for kw in keywords if kw.lower() in corpus)


def _band_rumint(framing, specificity, reception, corroboration, subject):
    """Band the RUMINT read on the escalating-observable ladder. Each rung is
    gated by a NEW present-tense signal, never a forecast. 'off' returns an
    inactive payload so the frontend shows no pill (absence stays honest).
    Announcement-grade language is self-justifying -- Corroborated fires even
    when interest-framing is below the floor."""
    if corroboration >= 1:
        band, label = 'corroborated', 'Corroborated'
        driver = ('Headlines say that a sale, a transfer or a seizure of Greenland has happened. '
                  'Check it against the governments before you repeat it.')
        return {'active': True, 'band': band, 'label': label, 'driver': driver,
                'framing': framing, 'specificity': specificity,
                'reception': reception, 'corroboration': corroboration}
    # Active: a concrete move-rumor (or public echo), read as RUMINT only when at
    # least some acquisition-interest framing is also present -- so the STANDING
    # US presence at Pituffik/Thule does not false-positive on its own.
    if framing >= 1 and (specificity >= 1 or reception >= 1):
        band, label = 'active', 'Active'
        driver = ('Headlines carry rumors of a US step on Greenland, such as secret talks, a visit or a troop move. '
                  'No government has confirmed them.')
        return {'active': True, 'band': band, 'label': label, 'driver': driver,
                'framing': framing, 'specificity': specificity,
                'reception': reception, 'corroboration': corroboration}
    # Watch: interest-framing density, no concrete move yet.
    if framing >= RUMINT_FRAMING_FLOOR:
        band, label = 'watch', 'Watch'
        driver = ('Headlines say that the US wants Greenland. None of them reports a step toward it.')
        return {'active': True, 'band': band, 'label': label, 'driver': driver,
                'framing': framing, 'specificity': specificity,
                'reception': reception, 'corroboration': corroboration}
    return {'active': False, 'band': 'off', 'label': '', 'driver': '',
            'framing': framing, 'specificity': specificity,
            'reception': reception, 'corroboration': corroboration}


def _score_rumint(scan_data):
    """Compute the RUMINT read from the captured corpus. Framing / specificity /
    corroboration use the full corpus; reception is venue-filtered. Counts are
    distinct-term counts -- a volume proxy, never a probability. Short-circuits
    when interest-framing is below the floor."""
    framing       = _check_keywords(scan_data, RUMINT_EXPANSION_KEYWORDS)
    corroboration = _check_keywords(scan_data, RUMINT_CORROBORATION_KEYWORDS)
    specificity   = _check_keywords(scan_data, RUMINT_TARGETS)
    reception     = _count_terms_in_reception(
        scan_data, RUMINT_EXPANSION_KEYWORDS + RUMINT_TARGETS,
        RUMINT_RECEPTION_VENUES)
    return _band_rumint(framing, specificity, reception, corroboration, RUMINT_SUBJECT)


def _hub_note(scan_data, line_id, quiet):
    """A hub's note names its event: the headline of that line, or that there is none."""
    row = _lit(scan_data.get('statement_lines'), line_id)
    it = ((row or {}).get('items') or [{}])[0]
    return f"\u201c{it['title']}\u201d ({it['outlet']})" if it.get('title') else quiet


def interpret_signals(scan_data):
    """
    Main entry point. Called from rhetoric_tracker_greenland.py with full scan_data.
    Returns interpretation dict embedded as result['interpretation'].
    """
    try:
        corpus = _corpus(scan_data)
        health = corpus_health(scan_data, corpus, THIN_MIN_ARTICLES)
        red_lines = _score_red_lines(scan_data, corpus)
        historical = _match_historical(scan_data)
        so_what = _build_so_what(scan_data, red_lines, historical)
        rumint = _score_rumint(scan_data)
        agreement = _agreement_track(corpus)

        actors = scan_data.get('actors', {}) or {}
        lv = {k: (v or {}).get('level', 0) for k, v in actors.items()}
        top_indicator = _top_indicator(lv, red_lines, agreement, health, scan_data.get('statement_lines'))

        # So What: the thin-read warning first, the pact last.
        so_what['agreement'] = agreement['read']
        so_what['situation'] = (('We read few reports in this scan, so a quiet line may be unread and not calm. '
                                 if health['thin'] else '') + so_what.get('situation', '') + ' ' + agreement['read'])

        breached = [r for r in red_lines if r['status'] == 'BREACHED']
        approaching = [r for r in red_lines if r['status'] == 'APPROACHING']
        spokes = {
            'us': {'level': min(4, lv.get('us_pressure', 0)), 'node_class': 'inbound_target',
                   'note': (scan_data.get('statement_lines') or {}).get('lead') or agreement['read']},
            'russia': {'level': min(4, lv.get('russia_arctic', 0)), 'node_class': 'inbound_target',
                       'note': _hub_note(scan_data, 'russia', 'No two outlets report a new Russian statement or move on Greenland this week.')},
            'china': {'level': min(2, lv.get('china_observer', 0)), 'node_class': 'resource_interest',
                      'note': _hub_note(scan_data, 'china', 'No two outlets report a new Chinese statement or move on Greenland this week. The 2026 pact lets Denmark screen Chinese investors.')},
        }
        return {
            'so_what': so_what,
            'red_lines': {'triggered': red_lines, 'breached_count': len(breached),
                          'approaching_count': len(approaching),
                          'highest_severity': max((r['severity'] for r in breached), default=0)},
            'historical_matches': historical,
            'rumint': rumint,
            'agreement_track': agreement,
            'top_indicator': top_indicator,
            'corpus_health': health,
            'thin_read': health['thin'],
            'spokes': spokes,
            'interpreter_version': INTERPRETER_VERSION,
            'interpreted_at': datetime.now(timezone.utc).isoformat(),
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f'[Greenland Interpreter] Error: {str(e)[:120]}')
        return {
            'so_what': {'scenario': 'Interpreter error -- unread, not calm', 'assessment': str(e)[:200]},
            'red_lines': {'triggered': [], 'breached_count': 0, 'approaching_count': 0, 'highest_severity': 0},
            'historical_matches': [],
            'rumint': {'active': False, 'band': 'off', 'label': '', 'driver': '', 'framing': 0,
                       'specificity': 0, 'reception': 0, 'corroboration': 0},
            'top_indicator': 'Interpreter error this cycle -- unread, not calm.',
            'thin_read': True, 'corpus_health': {'thin': True, 'reason': 'interpreter error'},
            'spokes': {}, 'interpreter_version': INTERPRETER_VERSION, 'error': str(e)[:200],
        }


# ============================================================
# STANDALONE TEST
# ============================================================
if __name__ == '__main__':
    test_data = {
        'theatre_score': 55,
        'russia_opportunism': True,
        'convergence_signal': 'US pressure meets sovereignty defense',
        'delta': {'direction': 'rising', 'score_change': 12},
        'actors': {
            'us_pressure': {'level': 3, 'escalation_level': 3, 'top_articles': [
                {'title': 'Trump says US will take Greenland one way or another', 'published': ''},
                {'title': 'Pentagon reviewing Arctic basing options including Pituffik expansion', 'published': ''},
            ]},
            'greenland_inuit': {'level': 2, 'escalation_level': 2, 'top_articles': [
                {'title': 'Egede: Greenland is not for sale to anyone', 'published': ''},
                {'title': 'Greenland independence poll hits record high amid US pressure', 'published': ''},
            ]},
            'denmark_nato': {'level': 3, 'escalation_level': 3, 'top_articles': [
                {'title': 'Danish PM calls emergency NATO consultations on Greenland', 'published': ''},
                {'title': 'Denmark sends additional naval patrol to Greenland waters', 'published': ''},
            ]},
            'russia_arctic': {'level': 3, 'escalation_level': 3, 'top_articles': [
                {'title': 'Russia Northern Fleet conducts Arctic exercise as NATO tensions rise', 'published': ''},
                {'title': 'Kremlin offers to discuss Arctic cooperation with Greenland', 'published': ''},
            ]},
            'china_observer': {'level': 1, 'escalation_level': 1, 'top_articles': []},
        },
    }

    result = interpret_signals(test_data)

    print('\n' + '='*65)
    print('SCENARIO:', result['so_what']['scenario'])
    print('NATO COHESION RISK:', result['so_what'].get('nato_cohesion_risk'))
    print('RUSSIA EXPLOITING:', result['so_what'].get('russia_exploiting'))
    print('='*65)
    print('\nSITUATION:')
    print(result['so_what']['situation'][:600])
    print('\nKEY INDICATORS:')
    for ind in result['so_what']['key_indicators']:
        print(f'  -- {ind[:120]}')
    print('\nWATCH LIST:')
    for item in result['so_what']['watch_list']:
        print(f'  -> {item[:100]}')
    print('\nRED LINES:')
    for rl in result['red_lines']['triggered']:
        print(f'  {rl["icon"]} [{rl["status"]}] {rl["label"]} (Sev {rl["severity"]}) [{rl["category"]}]')
    print('\nHISTORICAL MATCHES:')
    for hm in result['historical_matches']:
        print(f'  {hm["similarity"]}% -- {hm["label"]} | Confidence: {hm["confidence"]}')


# ============================================================
# v2.0+ — TOP SIGNALS (BLUF / GPI consumable)
# ============================================================
# Greenland is an INVERTED-rhetoric tracker — the threat language is
# inbound from the US, not outbound from Greenland. Categories reflect
# this asymmetry: us_pressure_high (escalation), nato_cohesion_risk,
# russia_exploiting (cross-theater opportunism), sovereignty_crisis.

GREENLAND_FLAG = '\U0001f1ec\U0001f1f1'  # 🇬🇱

def build_top_signals(scan_data):
    """
    Build Greenland's top_signals[] for BLUF/GPI consumption.
    Greenland tracker writes interpreter output under 'interpretation' (ME pattern).
    Returns sorted list (descending priority).
    """
    signals = []

    # ME pattern: interpreter output lives under 'interpretation' wrapper
    interp = scan_data.get('interpretation', {}) or {}
    so_what   = interp.get('so_what', {}) or {}
    red_lines = interp.get('red_lines', {}) or {}

    # Theatre-level fields at top of scan_data
    theatre_level = scan_data.get('theatre_level', 0) or 0
    theatre_score = scan_data.get('theatre_score', 0) or 0

    # Actor levels
    us_level        = scan_data.get('us_pressure_level', 0) or 0
    greenland_level = scan_data.get('greenland_level', 0) or 0
    denmark_level   = scan_data.get('denmark_level', 0) or 0
    russia_level    = scan_data.get('russia_level', 0) or 0

    # Special signals
    convergence_signal = scan_data.get('convergence_signal', '') or ''
    defence_intensity  = scan_data.get('defence_intensity', 0) or 0
    russia_opportunism = scan_data.get('russia_opportunism', 0) or 0

    # Red lines
    rl_triggered = red_lines.get('triggered', []) or []
    breached = [r for r in rl_triggered if isinstance(r, dict) and r.get('status') == 'BREACHED']
    approaching = [r for r in rl_triggered if isinstance(r, dict) and r.get('status') == 'APPROACHING']

    # ============================================
    # 1. RED LINES BREACHED
    # ============================================
    for rl in breached[:3]:
        label    = rl.get('label', 'Sovereignty red line')
        severity = rl.get('severity', 5) or 5
        signals.append({
            'priority':   12,
            'category':   'red_line_breached',
            'theatre':    'greenland',
            'level':      max(theatre_level, 3),   # Dec 31 2026: words stop at L3; an act has already made the theatre L4
            'icon':       rl.get('icon', '🚨'),
            'color':      '#dc2626',
            'short_text': f'{GREENLAND_FLAG} GREENLAND: BREACH — {label[:55]}',
            'long_text':  f'GREENLAND sovereignty red line breached (severity {severity}): {label}',
        })

    for rl in approaching[:2]:
        label = rl.get('label', 'Sovereignty red line')
        signals.append({
            'priority':   8,
            'category':   'red_line_approaching',
            'theatre':    'greenland',
            'level':      theatre_level,
            'icon':       '🟠',
            'color':      '#f97316',
            'short_text': f'{GREENLAND_FLAG} GREENLAND: Approaching — {label[:50]}',
            'long_text':  f'GREENLAND approaching red line: {label}',
        })

    # ============================================
    # 2. THEATRE-HIGH (sovereignty crisis at L3+)
    # ============================================
    if theatre_level >= 4:
        signals.append({
            'priority':   9 + theatre_level,
            'category':   'theatre_high',
            'theatre':    'greenland',
            'level':      theatre_level,
            'icon':       '🔴',
            'color':      '#dc2626' if theatre_level >= 5 else '#ef4444',
            'short_text': f'{GREENLAND_FLAG} GREENLAND L{theatre_level} — Sovereignty crisis',
            'long_text':  f'GREENLAND at L{theatre_level} sovereignty crisis. '
                          f'Inbound US pressure L{us_level}, Russia opportunism L{russia_level}.',
        })
    elif theatre_level >= 3:
        signals.append({
            'priority':   8,
            'category':   'theatre_high',
            'theatre':    'greenland',
            'level':      theatre_level,
            'icon':       '🟠',
            'color':      '#f97316',
            'short_text': f'{GREENLAND_FLAG} GREENLAND L{theatre_level} — Sovereignty pressure',
            'long_text':  f'GREENLAND at L{theatre_level} sovereignty pressure. '
                          f'US rhetoric L{us_level} vs. Greenland posture L{greenland_level}.',
        })

    # ============================================
    # 3. US PRESSURE HIGH (Greenland's KEY inbound signal)
    # ============================================
    if us_level >= 4:
        signals.append({
            'priority':   11,
            'category':   'us_pressure_high',
            'theatre':    'greenland',
            'level':      us_level,
            'icon':       '🦅',
            'color':      '#dc2626',
            'short_text': f'{GREENLAND_FLAG} GREENLAND: US pressure L{us_level}',
            'long_text':  f'GREENLAND inbound US sovereignty pressure L{us_level} — explicit acquisition '
                          f'or coercive language from the US administration.',
        })
    elif us_level >= 3:
        signals.append({
            'priority':   8,
            'category':   'us_pressure_high',
            'theatre':    'greenland',
            'level':      us_level,
            'icon':       '🦅',
            'color':      '#f97316',
            'short_text': f'{GREENLAND_FLAG} GREENLAND: US pressure L{us_level}',
            'long_text':  f'GREENLAND inbound US pressure L{us_level} — direct rhetoric from US administration.',
        })

    # ============================================
    # 4. NATO COHESION RISK / ALLIANCE FRACTURE
    # ============================================
    nato_risk = so_what.get('nato_cohesion_risk', False)
    alliance_fracture = so_what.get('alliance_fracture_risk', False)
    if nato_risk or alliance_fracture:
        signals.append({
            'priority':   10,
            'category':   'nato_cohesion_risk',
            'theatre':    'greenland',
            'level':      max(us_level, denmark_level, 3),
            'icon':       '⚠️',
            'color':      '#dc2626',
            'short_text': f'{GREENLAND_FLAG} GREENLAND: NATO cohesion at risk',
            'long_text':  f'GREENLAND NATO cohesion risk active — US-Denmark alliance friction over '
                          f'Greenland sovereignty signals could fracture allied posture.',
        })
    elif denmark_level >= 3:
        signals.append({
            'priority':   6,
            'category':   'denmark_pushback',
            'theatre':    'greenland',
            'level':      denmark_level,
            'icon':       '🇩🇰',
            'color':      '#3b82f6',
            'short_text': f'{GREENLAND_FLAG} GREENLAND: Denmark pushback L{denmark_level}',
            'long_text':  f'GREENLAND: Denmark sovereignty defense L{denmark_level} — Copenhagen '
                          f'asserting sovereignty against US pressure.',
        })

    # ============================================
    # 5. RUSSIA EXPLOITATION (cross-theater opportunism)
    # ============================================
    russia_exploiting = so_what.get('russia_exploiting', False)
    if russia_exploiting or russia_level >= 3:
        signals.append({
            'priority':   9,
            'category':   'russia_exploiting',
            'theatre':    'greenland',
            'level':      max(russia_level, 3),
            'icon':       '🇷🇺',
            'color':      '#7c3aed',
            'short_text': f'{GREENLAND_FLAG} GREENLAND: Russia exploiting Arctic L{russia_level}',
            'long_text':  f'GREENLAND: Russia exploiting US-Greenland friction L{russia_level} — '
                          f'GIUK gap, Northern Fleet posture, or sub-cable interference signaling.',
        })

    # ============================================
    # 6. GREENLAND POSTURE (defensive sovereignty)
    # ============================================
    if greenland_level >= 4:
        signals.append({
            'priority':   8,
            'category':   'greenland_posture',
            'theatre':    'greenland',
            'level':      greenland_level,
            'icon':       '🛡️',
            'color':      '#3b82f6',
            'short_text': f'{GREENLAND_FLAG} GREENLAND: Sovereignty posture L{greenland_level}',
            'long_text':  f'GREENLAND defensive sovereignty rhetoric L{greenland_level} — Nuuk asserting '
                          f'self-determination, possible election or referendum signals.',
        })

    # ============================================
    # 7. CONVERGENCE SIGNAL (special semantic flag)
    # ============================================
    if convergence_signal:
        signals.append({
            'priority':   7,
            'category':   'convergence_signal',
            'theatre':    'greenland',
            'level':      theatre_level,
            'icon':       '📡',
            'color':      '#f59e0b',
            'short_text': f'{GREENLAND_FLAG} GREENLAND: {convergence_signal[:55]}',
            'long_text':  f'GREENLAND convergence: {convergence_signal}',
        })

    # ============================================
    # 8. AGREEMENT TRACK (v1.1.0)
    # ============================================
    ag = interp.get('agreement_track') or {}
    if ag.get('status') in ('contested', 'strain'):
        signals.append({
            'priority': 8, 'category': 'agreement_strain', 'theatre': 'greenland', 'level': max(theatre_level, 2),
            'icon': '📜', 'color': '#f59e0b',
            'short_text': f'{GREENLAND_FLAG} GREENLAND: The 2026 defense pact is under strain',
            'long_text': 'GREENLAND: ' + (ag.get('read') or ''),
        })
    elif ag.get('status') == 'holding':
        signals.append({
            'priority': 4, 'category': 'agreement_holding', 'theatre': 'greenland', 'level': theatre_level,
            'icon': '📜', 'color': '#10b981',
            'short_text': f'{GREENLAND_FLAG} GREENLAND: The 2026 defense pact holds',
            'long_text': 'GREENLAND: ' + (ag.get('read') or ''),
        })

    # Sort descending; BLUF will dedupe + globally rank
    signals.sort(key=lambda s: s['priority'], reverse=True)
    return signals
