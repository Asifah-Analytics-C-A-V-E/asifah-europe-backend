"""
Kazakhstan Signal Interpreter v1.2.0 (Nov 3 2026)
===================================================

v1.2.0 (Nov 3 2026) -- EVIDENCE PASS + FOUR WHEELS
  1. Red/green lines and every vector count PUBLISHERS (europe_evidence).
     BREACHED needs 2+ outlets; evidence, plain title and a 'why' sentence on
     every line. Social chatter is WATCHING, never a breach -- and every
     "status != QUIET" check now means BREACHED/APPROACHING only.
  2. build_spokes(): Russia (levers), China (dual track), Turkey (Turkic
     affinity -- the Turkey wheel has listed Kazakhstan since July and nothing
     wrote it) and Iran (Caspian / rail transit -- thin by nature, honestly so).
  3. CPC attribution: since 2025 the CPC route has been hit by Ukrainian
     drones as well as by Russian "maintenance" closures. The red line now
     says which, when the reporting does -- an outage is not automatically a
     Moscow lever.
  4. Dated background tracks: the new political order (Kurultai elected Aug
     23, Vice President Karin appointed Aug 31) and the CPC route.
  5. top_indicator / thin_read / corpus_health.

v1.0.0 (Jul 12 2026) -- original design notes follow.
Analytical layer for rhetoric_tracker_kazakhstan.py.

THE FRAME: Kazakhstan is not a "drift" country. Multi-vector hedging IS the
state doctrine -- Astana sells stability to Moscow, Beijing, Washington and
the markets simultaneously, and the product is mostly real. So the sensor is
NOT "which way is it drifting" (that is the Armenia instrument). The sensor is
"IS THE HEDGE HOLDING" -- a three-pole balance index where DIVERGENCE FROM
EQUILIBRIUM is the signal, whichever pole is pulling.

THE STRUCTURAL READ the tracker exists to surface: Kazakhstan's two flagship
global exports -- crude (CPC to Novorossiysk) and ~40% of the world's uranium
-- BOTH physically transit Russia. Chromium rides Chinese rail east. Its
commodity POWER is real and its commodity ROUTES are owned by the two
neighbours it is hedging against. The Middle Corridor is the attempted escape
from exactly that. The commodity data explains the corridor's existence.

Vector set:
  1. Middle Corridor / TITR -- corridor-vector family member #2 (inherits the
     portable schema from TRIPP; BRI and IMEC to follow).
  2. Russia levers -- CPC chokehold, northern-irredentist rhetoric, sanctions-
     rerouting corridor, language-status friction. Reporting tempo, both
     directions honest.
  3. China dual-track -- ELITE PULL (BRI, trade, pipelines) vs STREET FRICTION
     (Sinophobia, land protests, Xinjiang ethnic-Kazakh grievance, Ili/Irtysh
     water). One vector, two polarities. This is what feeds the FIRST China
     spoke.
  4. Domestic tripwire -- the January 2022 pattern class: fuel/utility price
     announcement -> Mangystau/Zhanaozen labour unrest -> metastasis. Pattern
     memory, not prophecy.
  5. Hedging-integrity index -- three-pole balance. Divergence IS the signal.
  6. West/minerals anchor -- C5+1, critical-minerals courtship, TCO/Kashagan.
  7. Turkic integration (light) -- OTS, Ankara drone/defence ties.
  8. Succession -- the vice presidency created by the Jul 1 2026 constitution
     is presidentially appointed. Whoever gets it is the anointed successor.
     Highest-value discrete signal in the country.

Multipliers (NEVER standalone signals -- Black Swan discipline):
  - Kurultai election clock (Aug 23 2026; snap presidential chatter live)
  - Winter heating calendar (the Jan-2022 tripwire is seasonal)

Commodity vector is CONVERGENCE-GATED. Kazakhstan's commodity pressure is
STRUCTURAL (world's #1 uranium producer every single day), so feeding it into
the score would pin the country at 'surge' permanently and the alarm would
stop meaning anything. It fires a signal ONLY when commodity pressure
co-occurs with a live pressure vector -- because THAT is the story: a
chokepoint being squeezed, not a chokepoint merely existing.

Doctrine: convergence, not prediction. Estimative voice, precedent-anchored.
The reader completes the inference. Absence stays honest.
"""

import re
from datetime import datetime, timezone

from europe_evidence import build_corpus, corpus_health, find

INTERPRETER_VERSION = '1.3.0'   # Dec 24 2026: strict corpus (whole words, no publisher name); unrest and border lines need a headline naming Kazakhstan

CONVERGENCE_DISCLAIMER = (
    'This composite is a CONVERGENCE indicator, NOT a probability of action. '
    'Active signals indicate pressure conditions are present; they do not '
    'predict whether or when any specific outcome will occur.'
)



# ============================================================
# EVIDENCE CORPUS (v1.2.0, Nov 3 2026)
# ============================================================
# v1.0 pooled every headline into ONE string and counted distinct phrases
# anywhere in it, so one blog post carrying three phrases could breach a
# severity-5 line. The corpus is now scored PER ARTICLE and counted by
# PUBLISHER (europe_evidence -- the rule the rest of Europe runs):
#   * red lines  BREACHED = breach language from 2+ outlets (3 where the line
#                demanded three phrases); APPROACHING = 1 outlet;
#                WATCHING = social chatter only
#   * vectors    a phrase count can never exceed the outlet breadth behind it
#                (phrases <= outlets + 1) -- volume cannot climb above evidence
# Social posts (Reddit / Bluesky) never corroborate. They are recorded, not counted.

_ARTICLE_KEYS = ('articles_en', 'articles_kk', 'articles_ru')


def _corpus(scan_data):
    c = scan_data.get('_ev_corpus')
    if c is None:
        c = build_corpus(scan_data, article_keys=_ARTICLE_KEYS,
                         strict=True)   # Dec 24 2026: whole words, no publisher name
        scan_data['_ev_corpus'] = c
    return c


def _check_keywords(scan_data, keywords):
    """Distinct phrases present, capped by the number of outlets carrying them
    (phrases <= outlets + 1). Social-only matches count zero."""
    if not keywords:
        return 0
    f = find(_corpus(scan_data), keywords)
    n = len(f['outlets'])
    return min(len(f['phrases']), n + 1) if n else 0


def _line_trigger(status, n, need):
    if status == 'BREACHED':
        return f'Carried by {n} outlets.'
    if status == 'APPROACHING':
        return (f'{n} outlet' + ('s' if n != 1 else '') +
                f' so far -- needs {need} to count as breached.')
    if status == 'WATCHING':
        return 'Social chatter only -- noted, not counted.'
    return ''


# Dec 24 2026 (the shared evidence rule): these lines' phrases do not name a
# country ("tighten border controls", "gas price protest", "martial law"), and
# the regional feeds (bne IntelliNews, Eurasianet) carry the whole region. A
# story counts for them only when its HEADLINE names Kazakhstan.
_KZ_HEADLINE_LINES = {'fuel_price_unrest', 'border_health_closure', 'mass_unrest'}
_KZ_HEADLINE_RX = re.compile(r'kazakh|astana|almaty|tokayev|zhanaozen|mangystau|aktau|atyrau|'
                             r'\u043a\u0430\u0437\u0430\u0445|\u0430\u0441\u0442\u0430\u043d|\u0430\u043b\u043c\u0430\u0442|\u0442\u043e\u043a\u0430\u0435\u0432', re.I)


def _kz_headline(it):
    import evidence_rules as _er
    return bool(_KZ_HEADLINE_RX.search(_er.headline_of({'title': it.get('title') or ''})))


def _score_red_lines(scan_data):
    out = []
    corpus = _corpus(scan_data)
    kz_corpus = [it for it in corpus if _kz_headline(it)]
    for line in RED_LINES:
        f = find(kz_corpus if line['id'] in _KZ_HEADLINE_LINES else corpus, line['keywords'])
        n = len(f['outlets'])
        need = max(2, line.get('breach_threshold', 2))
        status = ('BREACHED' if n >= need else 'APPROACHING' if n >= 1
                  else 'WATCHING' if f['social'] else 'QUIET')
        out.append({'id': line['id'], 'category': line['category'],
                    'title': line['category'], 'plain': line.get('plain', ''),
                    'severity': line['severity'], 'status': status,
                    'hits': len(f['phrases']), 'outlets': n,
                    'description': line['description'],
                    'evidence': f['evidence'][:3],
                    'trigger': _line_trigger(status, n, need)})
    return out


def _score_green_lines(scan_data):
    """De-escalation lines: ACTIVE at the line's threshold in OUTLETS (a
    signature or a border opening is a big claim -- one press release does not
    make it), SIGNALED on one outlet or chatter."""
    out = []
    corpus = _corpus(scan_data)
    for line in GREEN_LINES:
        f = find(corpus, line['keywords'])
        n = len(f['outlets'])
        need = max(1, line.get('active_threshold', 2))
        status = ('ACTIVE' if n >= need else 'SIGNALED' if (n >= 1 or f['social'])
                  else 'QUIET')
        out.append({'id': line['id'], 'category': line['category'],
                    'title': line['category'], 'severity': line['severity'],
                    'status': status, 'hits': len(f['phrases']), 'outlets': n,
                    'description': line['description'],
                    'evidence': f['evidence'][:3]})
    return out


# ============================================================
# RED LINES
# ============================================================

RED_LINES = [
    {
        'id': 'fuel_price_unrest',
        'plain': 'Fuel-price protests in the oil belt (the January 2022 pattern)',
        'category': 'Fuel-Price Unrest (Jan-2022 Pattern)',
        'severity': 5,
        'breach_threshold': 2,
        'description': ('The precursor chain that produced Bloody January: fuel or utility '
                        'price change -> Mangystau/Zhanaozen labour action -> metastasis. '
                        'Pattern memory, not prophecy.'),
        'keywords': [
            'fuel price protest kazakhstan', 'lpg price kazakhstan', 'gas price protest',
            'utility tariff protest kazakhstan', 'petrol price kazakhstan protest',
            'zhanaozen protest', 'mangystau strike', 'mangistau protest',
            'oil workers strike kazakhstan', 'aktau protest', 'zhanaozen strike',
            'tariff increase protest', 'price hike protest kazakhstan',
            'протесты из-за цен на топливо', 'жанаозен забастовка',
            'забастовка нефтяников',
        ],
    },
    {
        'id': 'mass_unrest',
        'plain': 'Nationwide unrest and a security crackdown',
        'category': 'Mass Unrest / Security Response',
        'severity': 5,
        'breach_threshold': 2,
        'description': ('Nationwide mobilization, state-of-emergency declarations, or CSTO '
                        'assistance requests -- the January 2022 escalation ladder.'),
        'keywords': [
            'state of emergency kazakhstan', 'csto troops kazakhstan', 'csto request kazakhstan',
            'shoot to kill order', 'mass protests kazakhstan', 'riots kazakhstan',
            'internet shutdown kazakhstan', 'security forces open fire kazakhstan',
            'almaty unrest', 'nationwide protests kazakhstan', 'bloody january',
            'чрезвычайное положение казахстан', 'одкб казахстан', 'беспорядки казахстан',
        ],
    },
    {
        'id': 'cpc_disruption',
        'plain': 'Kazakh oil exports through Russia (CPC) disrupted',
        'category': 'CPC Route Disruption',
        'severity': 4,
        'breach_threshold': 2,
        'description': ('Suspension, damage, or "maintenance" closure of the Caspian Pipeline '
                        'Consortium route. Two different causes produce the same outage: Russian '
                        '"maintenance" closures during political friction, and -- since 2025 -- '
                        'Ukrainian drone strikes on Novorossiysk-area infrastructure. The '
                        'dependency is the exposure either way; the attribution is in the evidence.'),
        'keywords': [
            'cpc pipeline suspended', 'cpc terminal halt', 'caspian pipeline consortium suspend',
            'novorossiysk terminal closed', 'cpc maintenance halt', 'cpc export halt',
            'kazakh oil export disruption', 'cpc court ruling', 'cpc drone damage',
            'oil export blocked kazakhstan', 'transit halt kazakhstan',
            'ктк приостановлен', 'ктк остановка', 'новороссийск терминал',
        ],
    },
    {
        'id': 'russian_irredentist',
        'plain': "Russian voices questioning Kazakhstan's borders",
        'category': 'Russian Irredentist Rhetoric',
        'severity': 4,
        'breach_threshold': 2,
        'description': ('Russian nationalist or official language questioning Kazakh territorial '
                        'integrity or the status of northern Kazakhstan. Post-Ukraine, Astana '
                        'reads this as existential.'),
        'keywords': [
            'northern kazakhstan russian', 'kazakhstan territorial claim', 'gift from russia',
            'kazakhstan is russian land', 'kazakhstan next after ukraine',
            'russian nationalist kazakhstan', 'kazakhstan artificial state',
            'protect russian speakers kazakhstan', 'russian language kazakhstan status',
            'северный казахстан', 'территориальные претензии казахстан',
            'подарок россии', 'русскоязычные казахстан',
        ],
    },
    {
        # ── v1.1.0 (Oct 6 2026) ──
        # Added during the Irkutsk plague event, when Kazakhstan, Uzbekistan and
        # Kyrgyzstan tightened controls at the Russian frontier within 48 hours
        # of a suspected pneumonic plague death at a Siberian anti-plague
        # institute. This tracker had eight actors and seven red lines and could
        # not see any of it.
        #
        # WHY IT IS A RED LINE AND NOT A HEALTH CARD: the analytical content is
        # not epidemiological. A state that restricts movement at the Russian
        # border pays a real economic price -- Kazakh crude and uranium both
        # transit Russia -- and has every incentive not to antagonise Moscow.
        # Acting anyway is a judgement about the quality of information coming
        # out of Russia, made by a party with costs to bear and no motive to
        # overstate. That is a hedging-integrity event, which is this tracker\'s
        # subject.
        #
        # It is ALSO the emitter for ca_containment_kazakhstan in the convergence
        # registry. severity 4 -> level 4 clears the entry\'s
        # trigger_signal_min_level of 3 through the Europe Layer 2 regime gate.
        'id': 'border_health_closure',
        'plain': 'Kazakhstan restricting the Russian border on health grounds',
        'category': 'Border / Movement Restriction at the Russian Frontier',
        'severity': 4,
        'breach_threshold': 2,
        'description': ('Border, transit, quarantine or movement restriction applied at the '
                        'Russian frontier on health or sanitary grounds. Reported as STATE '
                        'ACTION, never as evidence of outbreak severity -- precautionary '
                        'closure on thin information is correct behaviour for a neighbour.'),
        'keywords': [
            # PHRASES THAT ACTUALLY APPEAR. A first draft of this list used
            # fully-qualified strings like 'tighten border controls russia',
            # and the real Oct 6 wire copy -- "Kazakhstan, Uzbekistan and
            # Kyrgyzstan tighten border controls over suspected plague outbreak
            # in Russia" -- matched ONE of twenty-four. _check_keywords is a
            # substring scan; it cannot bridge the words a sub-editor puts in
            # the middle.
            #
            # SCOPING WITHOUT OVER-FITTING: bare 'border closure' and 'border
            # restrictions' are deliberately NOT here. Kazakhstan has live
            # border stories with China and Kyrgyzstan that have nothing to do
            # with this axis, and a generic border word would fire this red
            # line on a customs dispute. Every entry below is either
            # health-specific (sanitary, quarantine, screening, plague) or
            # explicitly names the Russian frontier.
            'tighten border controls', 'tightens border controls',
            'tighten borders', 'tightens borders', 'tightened border',
            'border with russia', 'russian border', 'border crossings with russia',
            'closed its border with russia', 'suspends border traffic',
            'sanitary control', 'sanitary measures', 'sanitary cordon',
            'sanitary and epidemiological', 'epidemic restrictions',
            'quarantine measures', 'hospitals quarantined', 'placed under quarantine',
            'health screening', 'thermal screening', 'medical screening at',
            'movement restrictions', 'transit restrictions',
            'plague outbreak', 'pneumonic plague', 'bubonic plague',
            'suspected plague', 'plague case', 'anti-plague institute',
            'rospotrebnadzor',
            '\u0437\u0430\u043a\u0440\u044b\u0442\u0438\u0435 \u0433\u0440\u0430\u043d\u0438\u0446\u044b',
            '\u0443\u0441\u0438\u043b\u0435\u043d\u0438\u0435 \u043a\u043e\u043d\u0442\u0440\u043e\u043b\u044f',
            '\u043a\u0430\u0440\u0430\u043d\u0442\u0438\u043d',
            '\u0447\u0443\u043c\u0430',
            '\u0441\u0430\u043d\u0438\u0442\u0430\u0440\u043d\u044b\u0439 \u043a\u043e\u043d\u0442\u0440\u043e\u043b\u044c',
            '\u044d\u043f\u0438\u0434\u0435\u043c\u0438\u044f',
        ],
    },
    {
        'id': 'sanctions_secondary',
        'plain': 'Western sanctions hitting Kazakh firms over Russia re-exports',
        'category': 'Secondary-Sanctions Exposure',
        'severity': 3,
        'breach_threshold': 2,
        'description': ('OFAC/EU action or warnings against Kazakh entities over sanctions '
                        're-export. The rerouting corridor is simultaneously a revenue lifeline '
                        'and a liability -- both directions reported honestly.'),
        'keywords': [
            'ofac kazakhstan', 'secondary sanctions kazakhstan', 'sanctions evasion kazakhstan',
            'parallel imports kazakhstan', 're-export russia kazakhstan',
            'eu sanctions kazakhstan', 'dual-use goods kazakhstan',
            'sanctions circumvention kazakhstan', 'kazakh bank sanctioned',
            'санкции казахстан', 'параллельный импорт', 'реэкспорт в россию',
        ],
    },
    {
        'id': 'sinophobia_flashpoint',
        'plain': 'Anti-China street anger flaring',
        'category': 'China Street Friction',
        'severity': 3,
        'breach_threshold': 2,
        'description': ('Anti-China protest, land-lease backlash, Xinjiang ethnic-Kazakh '
                        'grievance surfacing, or water-dispute escalation. The street half of '
                        'the China dual-track -- elites pull one way, the street pulls back.'),
        'keywords': [
            'anti-china protest kazakhstan', 'sinophobia kazakhstan', 'land lease china protest',
            'xinjiang kazakhs', 'ethnic kazakhs detained china', 'atajurt',
            'chinese factory protest kazakhstan', 'anti-chinese rally',
            'water dispute china kazakhstan', 'ili river china', 'irtysh water china',
            'debt trap china kazakhstan',
            'антикитайские протесты', 'синьцзян казахи',
        ],
    },
    {
        'id': 'succession_rupture',
        'plain': 'An elite fight around the succession',
        'category': 'Succession Rupture',
        'severity': 3,
        'breach_threshold': 2,
        'description': ('Elite fracture around the succession machinery: the vice presidency '
                        'created by the July 2026 constitution is presidentially appointed, '
                        'making the appointment the highest-value discrete signal in the '
                        'country. Purges, arrests, and clan-conflict reporting cluster here.'),
        'keywords': [
            'vice president kazakhstan appointed', 'vice presidency kazakhstan',
            'successor tokayev', 'tokayev health', 'elite purge kazakhstan',
            'nazarbayev family arrest', 'clan conflict kazakhstan',
            'security service purge kazakhstan', 'knb arrest', 'coup plot kazakhstan',
            'snap presidential election kazakhstan', 'tokayev to run again',
            'вице-президент казахстан', 'преемник токаева', 'досрочные выборы казахстан',
        ],
    },
]


# ============================================================
# GREEN LINES
# ============================================================

GREEN_LINES = [
    {
        'id': 'middle_corridor_milestone',
        'category': 'Middle Corridor Milestone',
        'severity': 4,
        'active_threshold': 2,
        'description': 'Trans-Caspian route capacity, volume, or investment milestone -- the hedge maturing',
        'keywords': [
            'middle corridor volume', 'trans-caspian route record', 'titr freight',
            'aktau port expansion', 'kuryk port', 'middle corridor investment',
            'global gateway kazakhstan', 'trans-caspian agreement',
            'middle corridor record', 'caspian shipping capacity',
            'средний коридор', 'транскаспийский маршрут',
        ],
    },
    {
        'id': 'export_diversification',
        'category': 'Export Route Diversification',
        'severity': 4,
        'active_threshold': 2,
        'description': 'Non-Russian export routes advancing -- BTC pipeline, Caspian tanker volumes, Druzhba alternatives',
        'keywords': [
            'baku tbilisi ceyhan kazakhstan', 'btc pipeline kazakh oil',
            'kazakh oil via azerbaijan', 'tanker route caspian oil',
            'export diversification kazakhstan', 'bypass russia oil kazakhstan',
            'alternative export route kazakhstan', 'kazmunaygas azerbaijan',
            'диверсификация экспорта казахстан',
        ],
    },
    {
        'id': 'west_minerals_anchor',
        'category': 'West / Critical-Minerals Track',
        'severity': 3,
        'active_threshold': 2,
        'description': 'C5+1, EU/US critical-minerals agreements, major Western energy investment',
        'keywords': [
            'c5+1', 'critical minerals kazakhstan', 'us kazakhstan minerals',
            'eu kazakhstan raw materials', 'tengizchevroil expansion', 'chevron kazakhstan',
            'kashagan investment', 'western investment kazakhstan',
            'rare earths kazakhstan', 'abraham accords kazakhstan',
        ],
    },
    {
        'id': 'turkic_integration',
        'category': 'Turkic Integration (OTS)',
        'severity': 2,
        'active_threshold': 2,
        'description': 'Organization of Turkic States cooperation, Ankara defence/drone ties -- a fourth, lighter pole',
        'keywords': [
            'organization of turkic states', 'turkic states summit', 'ots summit',
            'turkey kazakhstan drone', 'anka drone kazakhstan', 'baykar kazakhstan',
            'turkey kazakhstan defence', 'turkic council', 'turkic investment fund',
            'организация тюркских государств',
        ],
    },
    {
        'id': 'de_escalation_diplomacy',
        'category': 'Multi-Vector Diplomacy',
        'severity': 2,
        'active_threshold': 2,
        'description': 'Balanced diplomatic engagement across poles -- the hedge working as designed',
        'keywords': [
            'tokayev visit beijing', 'tokayev visit moscow', 'tokayev visit washington',
            'multi-vector foreign policy', 'balanced foreign policy kazakhstan',
            'kazakhstan mediation', 'astana talks', 'kazakhstan neutrality',
            'многовекторная политика',
        ],
    },
]




# ============================================================
# VECTOR 1 — MIDDLE CORRIDOR (corridor-vector family member #2)
# Inherits the portable schema minted for TRIPP. BRI and IMEC follow.
# ============================================================

CORRIDOR_PROGRESS_KEYWORDS = [
    'middle corridor', 'trans-caspian', 'titr', 'trans caspian international transport route',
    'aktau port', 'kuryk port', 'caspian freight', 'corridor volume record',
    'global gateway kazakhstan', 'container train china europe', 'khorgos',
    'rail freight kazakhstan europe', 'corridor investment', 'port capacity expansion',
    'средний коридор', 'транскаспийский', 'актау порт',
]

CORRIDOR_THREAT_KEYWORDS = [
    'corridor bottleneck', 'caspian shipping delay', 'port congestion aktau',
    'corridor capacity limit', 'russia pressure transit', 'transit tariff increase',
    'caspian water level', 'shipping constraint caspian', 'corridor unviable',
    'rail bottleneck kazakhstan', 'china rail restriction',
    'узкое место коридора',
]

_CORRIDOR_BLOCKERS = {
    'russia':    ['russia', 'moscow', 'kremlin', 'россия', 'москва'],
    'china':     ['china', 'beijing', 'китай', 'пекин'],
    'capacity':  ['bottleneck', 'congestion', 'capacity limit', 'water level', 'delay'],
}


def _score_middle_corridor(scan_data):
    progress = _check_keywords(scan_data, CORRIDOR_PROGRESS_KEYWORDS)
    threat = _check_keywords(scan_data, CORRIDOR_THREAT_KEYWORDS)

    blockers = []
    if threat:
        for actor, net in _CORRIDOR_BLOCKERS.items():
            if _check_keywords(scan_data, net):
                blockers.append(actor)

    if progress >= 6:
        stage, stage_name = 4, 'Scaling'
    elif progress >= 4:
        stage, stage_name = 3, 'Operational Growth'
    elif progress >= 2:
        stage, stage_name = 2, 'Active Build-Out'
    elif progress >= 1:
        stage, stage_name = 1, 'Rhetorical'
    else:
        stage, stage_name = 0, 'Dormant This Cycle'

    threat_band = ('high' if threat >= 4 else 'elevated' if threat >= 2
                   else 'simmering' if threat >= 1 else 'quiet')

    if stage >= 2 and threat_band in ('elevated', 'high'):
        status_read = (
            'Corridor build-out and constraint reporting are rising together -- consistent '
            'with the pattern seen when a bypass route matures fast enough to matter to the '
            'states it bypasses.')
    elif stage >= 2:
        status_read = (
            'Trans-Caspian build-out signals active with constraint rhetoric quiet -- '
            'consistent with an uncontested expansion window for the primary hedge against '
            'route dependency.')
    elif threat_band in ('elevated', 'high'):
        status_read = (
            'Constraint reporting active while build-out signals are quiet -- consistent with '
            'friction surfacing faster than progress.')
    else:
        status_read = 'Corridor axis quiet this cycle.'

    return {
        # -- portable corridor schema (shared with TRIPP; BRI/IMEC inherit) --
        'corridor_name':    'Middle Corridor / TITR',
        'class':            'trans_caspian',
        'progress_signals': progress,
        'threat_signals':   threat,
        'blocker_actors':   blockers,
        'status_read':      status_read,
        'ts':               datetime.now(timezone.utc).isoformat(),
        # -- vector extras --
        'stage':            stage,
        'stage_name':       stage_name,
        'threat_band':      threat_band,
    }


# ============================================================
# VECTOR 2 — RUSSIA LEVERS (tempo sensor, both directions honest)
# ============================================================

RU_LEVER_KEYWORDS = [
    'cpc pipeline', 'caspian pipeline consortium', 'novorossiysk', 'transit through russia',
    'russian railways kazakhstan', 'rail transit russia kazakhstan', 'eaeu kazakhstan',
    'eurasian economic union kazakhstan', 'gazprom kazakhstan', 'rosatom kazakhstan',
    'baikonur lease', 'russian language kazakhstan', 'csto kazakhstan',
    'ктк', 'евразийский союз казахстан', 'байконур',
]

RU_FRICTION_KEYWORDS = [
    'kazakhstan refuses recognize', 'tokayev refuses', 'kazakhstan distances from russia',
    'kazakhstan complies with sanctions', 'kazakhstan denies helping russia',
    'summons russian ambassador', 'kazakhstan protests russian statement',
    'kazakhstan will not recognize', 'moscow criticizes kazakhstan',
    'russian mp kazakhstan', 'kazakhstan russia tension',
    'казахстан не признает', 'казахстан россия напряженность',
]

RU_ALIGNMENT_KEYWORDS = [
    'kazakhstan russia cooperation', 'tokayev putin meeting', 'kazakhstan russia trade record',
    'joint venture russia kazakhstan', 'russia kazakhstan gas deal',
    'rosatom nuclear plant kazakhstan', 'kazakhstan russia union',
    'казахстан россия сотрудничество',
]


def _score_russia_levers(scan_data):
    lever_tempo = _check_keywords(scan_data, RU_LEVER_KEYWORDS)
    friction = _check_keywords(scan_data, RU_FRICTION_KEYWORDS)
    alignment = _check_keywords(scan_data, RU_ALIGNMENT_KEYWORDS)

    combined = lever_tempo + friction
    band = ('high' if combined >= 7 else 'elevated' if combined >= 4
            else 'simmering' if combined >= 1 else 'quiet')

    # Net polarity: friction vs alignment. Both are honest reads; the pole is
    # whichever the tape is actually carrying this cycle.
    net = friction - alignment
    if net >= 2:
        polarity = 'friction'
    elif net <= -2:
        polarity = 'alignment'
    else:
        polarity = 'balanced'

    parts = []
    if lever_tempo:
        parts.append(f'Lever-infrastructure coverage at {lever_tempo} signals '
                     '(CPC, rail, EAEU, Baikonur, Rosatom class).')
    if friction:
        parts.append(f'Friction reporting at {friction} signals.')
    if alignment:
        parts.append(f'Counter-direction honesty: cooperation reporting also active '
                     f'({alignment} signals). The sensor measures tempo both ways.')
    reading = ' '.join(parts) if parts else 'Russia-lever reporting quiet this cycle.'

    return {
        'band': band, 'lever_tempo': lever_tempo, 'friction_signals': friction,
        'alignment_signals': alignment, 'polarity': polarity, 'reading': reading,
    }


# ============================================================
# VECTOR 3 — CHINA DUAL-TRACK (feeds the FIRST China spoke)
# Elite pull and street friction are DIFFERENT signals with DIFFERENT
# polarities. A country where the government leans in while the street pushes
# back is a legible, emittable state -- and it is the normal state here.
# ============================================================

CN_ELITE_KEYWORDS = [
    'china kazakhstan trade', 'belt and road kazakhstan', 'bri kazakhstan',
    'xi jinping kazakhstan', 'tokayev beijing', 'china kazakhstan investment',
    'khorgos dry port', 'china kazakhstan pipeline', 'china kazakhstan rail',
    'sco summit', 'china central asia summit', 'chinese loan kazakhstan',
    'kazakhstan uranium china', 'china kazakhstan agreement',
    'китай казахстан сотрудничество', 'один пояс один путь',
]

CN_STREET_KEYWORDS = [
    'anti-china protest kazakhstan', 'sinophobia', 'land lease protest',
    'chinese factory protest', 'anti-chinese sentiment kazakhstan',
    'xinjiang kazakhs', 'ethnic kazakhs china camps', 'atajurt',
    'water dispute china', 'ili river', 'irtysh river china', 'lake balkhash',
    'debt trap kazakhstan', 'chinese workers protest kazakhstan',
    'антикитайские настроения', 'синьцзян казахи',
]


def _score_china_dual_track(scan_data):
    elite = _check_keywords(scan_data, CN_ELITE_KEYWORDS)
    street = _check_keywords(scan_data, CN_STREET_KEYWORDS)

    # spoke:china:kazakhstan relationship (Turkey-wheel vocabulary, per doctrine)
    if elite >= 3 and elite > street:
        relationship, level = 'alignment', 2
    elif elite >= 1 and elite > street:
        relationship, level = 'alignment', 1
    elif street > elite and street >= 2:
        relationship, level = 'friction', 2
    elif street >= 1:
        relationship, level = 'friction', 1
    else:
        relationship, level = 'alignment', 0

    if elite >= 2 and street >= 2:
        track = 'diverging'
        reading = (
            'Elite alignment and street friction are BOTH active -- the signature Kazakh '
            'condition: the government leans into Beijing while the street pushes back. '
            'Historically this gap widens before land, labour, or water disputes surface '
            'as protest.')
        top_signal = 'China dual-track diverging: elite alignment vs street friction both live'
    elif elite >= 2:
        track = 'elite_pull'
        reading = ('Elite-level China alignment leading the tape; street-friction signals quiet '
                   'this cycle.')
        top_signal = 'China elite alignment active (BRI / trade / energy class)'
    elif street >= 2:
        track = 'street_friction'
        reading = ('Street-level China friction leading the tape while elite alignment is quiet '
                   '-- consistent with a societal-grievance cycle rather than a state-level shift.')
        top_signal = 'China street friction active (land / labour / Xinjiang / water class)'
    else:
        track = 'quiet'
        reading = 'China axis quiet this cycle.'
        top_signal = 'Kazakhstan-China axis quiet this cycle'

    return {
        'track': track, 'elite_signals': elite, 'street_signals': street,
        'divergence': abs(elite - street),
        'relationship': relationship,   # feeds spoke:china:kazakhstan
        'level': level,
        'top_signal': top_signal,
        'reading': reading,
    }


# ============================================================
# VECTOR 4 — DOMESTIC TRIPWIRE (the January 2022 pattern class)
# ============================================================

DOMESTIC_KEYWORDS = [
    'protest kazakhstan', 'strike kazakhstan', 'rally kazakhstan', 'demonstration astana',
    'labour dispute kazakhstan', 'oil workers kazakhstan', 'zhanaozen', 'mangystau',
    'fuel price kazakhstan', 'utility tariff kazakhstan', 'lpg price',
    'arrest activist kazakhstan', 'crackdown kazakhstan', 'opposition kazakhstan',
    'протесты казахстан', 'забастовка казахстан', 'жанаозен',
]

PATTERN_CHAIN = [
    ('price_trigger', ['fuel price', 'lpg price', 'utility tariff', 'petrol price',
                       'tariff increase', 'цены на топливо']),
    ('labour_action', ['strike', 'oil workers', 'zhanaozen', 'mangystau', 'mangistau',
                       'забастовка']),
    ('metastasis',    ['nationwide', 'almaty', 'spread to', 'mass protests',
                       'state of emergency', 'по всей стране']),
]


def _score_domestic_tripwire(scan_data):
    tempo = _check_keywords(scan_data, DOMESTIC_KEYWORDS)

    # Pattern-chain progression: how far along the Jan-2022 precursor sequence
    # is the tape? This is PATTERN MEMORY -- it reports where the chain stands,
    # it does not forecast that the chain will complete.
    chain_stage = 0
    chain_links = []
    for name, kws in PATTERN_CHAIN:
        if _check_keywords(scan_data, kws):
            chain_stage += 1
            chain_links.append(name)

    band = ('high' if tempo >= 7 else 'elevated' if tempo >= 4
            else 'simmering' if tempo >= 1 else 'quiet')

    if chain_stage >= 3:
        reading = ('All three links of the January-2022 precursor chain are present in the same '
                   'cycle: price trigger, labour action, and geographic spread. In 2022 that '
                   'sequence ran from a fuel-price announcement to nationwide unrest in roughly '
                   'seventy-two hours. Pattern memory, not prediction.')
    elif chain_stage == 2:
        reading = ('Two links of the January-2022 precursor chain are present '
                   f"({', '.join(chain_links)}). The sequence has historically preceded "
                   'escalation; it has also frequently stopped here.')
    elif chain_stage == 1:
        reading = (f"One link of the January-2022 precursor chain is present ({chain_links[0]}). "
                   'Isolated; below the historical escalation pattern.')
    else:
        reading = 'Domestic tape quiet this cycle.'

    return {
        'band': band, 'tempo': tempo, 'chain_stage': chain_stage,
        'chain_links': chain_links, 'reading': reading,
    }


# ============================================================
# VECTOR 5 — HEDGING INTEGRITY (three-pole balance)
# The Kazakhstan instrument. NOT a drift axis: multi-vector balance IS the
# doctrine, so DIVERGENCE FROM EQUILIBRIUM is the signal -- whichever pole
# is pulling. A country leaning hard toward ANY single pole is the story.
# ============================================================

POLE_RUSSIA = [
    'russia kazakhstan', 'moscow astana', 'eaeu', 'csto', 'putin tokayev',
    'russian investment kazakhstan', 'rosatom', 'gazprom kazakhstan',
    'россия казахстан', 'одкб',
]
POLE_CHINA = [
    'china kazakhstan', 'beijing astana', 'belt and road', 'bri', 'sco',
    'xi jinping kazakhstan', 'chinese investment kazakhstan', 'khorgos',
    'китай казахстан',
]
POLE_WEST = [
    'us kazakhstan', 'eu kazakhstan', 'c5+1', 'chevron', 'tengizchevroil',
    'critical minerals', 'western investment kazakhstan', 'brussels astana',
    'washington astana', 'сша казахстан', 'ес казахстан',
]


def _score_hedging_integrity(scan_data, russia=None, china=None):
    """Three-pole balance -- WITH direction.

    v1.1.0 (Oct 6 2026) -- THE POLARITY BUG.
    ----------------------------------------
    This function counted pole-signal VOLUME and nothing else. Volume is
    attention, not direction, and the two come apart exactly when the reading
    matters most.

    The case that exposed it: in October 2026 Kazakhstan tightened controls at
    its Russian frontier over a suspected plague outbreak. That is a state
    leaning AWAY from Moscow -- at real cost, since Kazakh crude and uranium
    both transit Russia. Coverage of it says "Russia-Kazakhstan border", which
    increments POLE_RUSSIA, which pushed the dominance maths toward Russia,
    which this function then reported as the hedge TILTING TOWARD MOSCOW.

    Exactly backwards, and confidently worded.

    The information to fix it was already being computed one function away:
    _score_russia_levers returns polarity (friction / alignment / balanced) and
    _score_china_dual_track returns relationship (friction / alignment). They
    were simply never consulted here.

    THREE STATES ON DIRECTION, and the third is load-bearing:
      toward   the dominant pole\'s own vector reads alignment
      away     it reads friction -- dominance is ATTENTION, not attraction
      unread   no directional vector exists for that pole (the West pole has
               none today) -- never silently treated as "toward"

    Volume maths is UNCHANGED, so the divergence series stays comparable with
    everything recorded before today. Only the direction field and the prose
    are new.
    """
    ru = _check_keywords(scan_data, POLE_RUSSIA)
    cn = _check_keywords(scan_data, POLE_CHINA)
    we = _check_keywords(scan_data, POLE_WEST)
    total = ru + cn + we

    poles = {'russia': ru, 'china': cn, 'west': we}

    # Direction per pole, read from the vectors that already measure it.
    def _dir_from(vec, key):
        if not isinstance(vec, dict):
            return 'unread'
        val = vec.get(key)
        if val == 'friction':
            return 'away'
        if val == 'alignment':
            return 'toward'
        if val == 'balanced':
            return 'balanced'
        return 'unread'

    pole_direction = {
        'russia': _dir_from(russia, 'polarity'),
        'china':  _dir_from(china, 'relationship'),
        # No West-pole directional vector exists yet. UNREAD, never 'toward' --
        # a pole with no sensor must not inherit a direction by default.
        'west':   'unread',
    }

    if total == 0:
        return {
            'integrity': 'unread', 'poles': poles, 'total_signals': 0,
            'dominant_pole': None, 'dominance_pct': 0, 'divergence': 0,
            'pole_direction': pole_direction, 'dominant_direction': 'unread',
            'reading': 'Insufficient pole signal this cycle to read the hedge. Absence stays honest.',
        }

    dominant = max(poles, key=lambda k: poles[k])
    dominance_pct = round((poles[dominant] / total) * 100)
    # Divergence from perfect three-way equilibrium (33/33/33). UNCHANGED.
    divergence = round(sum(abs((v / total) * 100 - 33.3) for v in poles.values()) / 2)

    direction = pole_direction.get(dominant, 'unread')
    DIR_PHRASE = {
        'away': ('and the direction on that pole reads FRICTION -- so this is the tape paying '
                 'ATTENTION to that capital, not Astana moving toward it. A hedge can lean away '
                 'from a pole and generate more coverage of it than ever, and this is what that '
                 'looks like.'),
        'toward': 'and the direction on that pole reads ALIGNMENT -- dominance and attraction agree.',
        'balanced': ('and the direction on that pole is BALANCED -- friction and cooperation '
                     'reporting are running at similar tempo, so the volume says little about '
                     'which way it is moving.'),
        'unread': ('and NO directional vector exists for that pole, so this reading is volume '
                   'only. Dominance here means the tape is talking about it, which is not the '
                   'same as leaning toward it.'),
    }
    dir_clause = DIR_PHRASE[direction]

    if divergence >= 40:
        integrity = 'strained'
        reading = (f'Hedge reading STRAINED: the {dominant.upper()} pole carries {dominance_pct}% of '
                   f'pole-signal this cycle, well outside the balance Astana sells to all three '
                   f'capitals at once -- {dir_clause} Sustained single-pole dominance is the '
                   'condition that has historically preceded either a public rebalancing gesture '
                   'or a concession.')
    elif divergence >= 22:
        integrity = 'tilting'
        # NOTE the wording: "tilting toward" is only said when the direction
        # actually supports it. That sentence was the bug.
        lean = ('TILTING toward the %s pole' % dominant if direction == 'toward'
                else 'CONCENTRATED on the %s pole' % dominant)
        reading = (f'Hedge reading {lean} ({dominance_pct}% of pole-signal) -- {dir_clause} '
                   'Within historical range, but the tape is no longer balanced.')
    else:
        integrity = 'holding'
        reading = (f'Hedge reading HOLDING: pole-signal distributed across Russia/China/West with no '
                   f'single pole dominant ({dominant} leads at {dominance_pct}%). The multi-vector '
                   'doctrine is functioning as designed this cycle.')

    return {
        'integrity': integrity, 'poles': poles, 'total_signals': total,
        'dominant_pole': dominant, 'dominance_pct': dominance_pct,
        'divergence': divergence,
        # v1.1.0 -- direction travels with the reading so no consumer has to
        # infer attraction from volume the way this function used to.
        'pole_direction': pole_direction,
        'dominant_direction': direction,
        'reading': reading,
    }


# ============================================================
# VECTOR 6 — SUCCESSION (the VP is the tell)
# ============================================================

SUCCESSION_KEYWORDS = [
    'vice president kazakhstan', 'vice presidency', 'successor tokayev', 'succession kazakhstan',
    'tokayev term', 'snap election kazakhstan', 'presidential election kazakhstan',
    'kurultai election', 'tokayev run again', 'constitutional court kazakhstan term',
    'ashimbayev', 'tasmagambetov', 'karin kazakhstan',
    'вице-президент', 'преемник', 'досрочные выборы',
]


def _score_succession(scan_data):
    hits = _check_keywords(scan_data, SUCCESSION_KEYWORDS)
    if hits >= 4:
        band = 'active'
        reading = ('Succession machinery is live on the tape. The July 2026 constitution created a '
                   'PRESIDENTIALLY APPOINTED vice presidency, and the Constitutional Court has ruled '
                   "Tokayev's current term does not count against the single-term limit. The VP "
                   'appointment is the single highest-value discrete signal in the country -- whoever '
                   'receives it is the anointed successor.')
    elif hits >= 1:
        band = 'simmering'
        reading = ('Succession chatter present below cluster threshold. Watch the vice-presidential '
                   'appointment: it is the appointment that names the heir.')
    else:
        band = 'quiet'
        reading = 'Succession tape quiet this cycle.'
    return {'band': band, 'hits': hits, 'reading': reading}


# ============================================================
# VECTOR 7 — TURKIC INTEGRATION (light, fourth pole)
# ============================================================

TURKIC_KEYWORDS = [
    'organization of turkic states', 'turkic states summit', 'turkic council',
    'turkey kazakhstan', 'ankara astana', 'turkish drone kazakhstan', 'anka kazakhstan',
    'baykar kazakhstan', 'turkic investment fund', 'turkey kazakhstan defence',
    'организация тюркских государств', 'турция казахстан',
]


def _score_turkic(scan_data):
    hits = _check_keywords(scan_data, TURKIC_KEYWORDS)
    band = 'active' if hits >= 3 else 'simmering' if hits >= 1 else 'quiet'
    reading = ({
        'active': ('Turkic-integration signals active (OTS / Ankara defence-industrial class) -- a '
                   'fourth, lighter pole that Astana uses to dilute the big-three hedge.'),
        'simmering': 'Scattered Turkic-integration signals; below cluster threshold.',
        'quiet': 'Turkic axis quiet this cycle.',
    })[band]
    return {'band': band, 'hits': hits, 'reading': reading}


# ============================================================
# COMMODITY CONVERGENCE (the compound read — CONVERGENCE-GATED)
#
# Kazakhstan's commodity pressure is STRUCTURAL, not episodic: it is the
# world's #1 uranium producer and a top-tier oil exporter every single day.
# Feeding that into the theatre score would pin the country at 'surge'
# permanently and the alarm would stop meaning anything. A sensor that always
# says SURGE says nothing.
#
# So the commodity vector fires ONLY on convergence: commodity pressure
# co-occurring with a LIVE pressure vector. Commodity surge alone is the
# commodity card's job. Commodity surge + Russia lever tempo is a story about
# a chokepoint being SQUEEZED -- and that is what belongs in the BLUF and GPI.
#
# The structural fact underneath: Kazakh crude exits via CPC through Russia,
# and Kazakh uranium transits Russia too. The commodity power is real; the
# commodity ROUTES belong to the neighbours being hedged against.
# ============================================================

def _score_commodity_convergence(commodity_data, russia, corridor, domestic, china):
    if not commodity_data or not commodity_data.get('success', True):
        return {'active': False, 'gate': 'no_data', 'pressure': 0, 'alert': 'unknown',
                'commodities': [], 'convergence_with': [],
                'reading': 'Commodity proxy returned no data this cycle. Absence stays honest.'}

    pressure = commodity_data.get('commodity_pressure', 0) or 0
    alert = (commodity_data.get('alert_level') or 'normal').lower()
    summaries = commodity_data.get('commodity_summaries') or []
    names = [c.get('commodity') or c.get('name') for c in summaries][:6]
    names = [n for n in names if n]

    # The GATE: which pressure vectors are live RIGHT NOW?
    convergence_with = []
    if russia.get('band') in ('elevated', 'high'):
        convergence_with.append('russia_levers')
    if corridor.get('threat_band') in ('elevated', 'high'):
        convergence_with.append('corridor_threat')
    if domestic.get('band') in ('elevated', 'high') or domestic.get('chain_stage', 0) >= 2:
        convergence_with.append('domestic_tripwire')
    if china.get('track') == 'diverging':
        convergence_with.append('china_divergence')

    commodity_live = (alert in ('elevated', 'high', 'surge', 'critical')) or pressure >= 60

    if not commodity_live:
        return {'active': False, 'gate': 'commodity_quiet', 'pressure': pressure,
                'alert': alert, 'commodities': names, 'convergence_with': [],
                'reading': 'Commodity pressure below threshold this cycle.'}

    if not convergence_with:
        # Commodity hot, everything else quiet -> STRUCTURAL, not a signal.
        return {
            'active': False, 'gate': 'structural_only', 'pressure': pressure,
            'alert': alert, 'commodities': names, 'convergence_with': [],
            'reading': (
                f'Commodity pressure reads {alert.upper()} ({pressure:.0f}) but no pressure vector '
                'is live to converge with. This is Kazakhstan\'s STRUCTURAL exposure -- it is the '
                "world's largest uranium producer and a top-tier oil exporter every day of the "
                'year. Reported, not escalated: a commodity reading that is always high is not an '
                'alarm. See the commodity card for the standing exposure.'),
        }

    # CONVERGENCE. This is the read the platform exists to produce.
    vec_labels = {
        'russia_levers':     'Russia lever tempo',
        'corridor_threat':   'corridor constraint rhetoric',
        'domestic_tripwire': 'domestic tripwire chain',
        'china_divergence':  'China elite/street divergence',
    }
    live = ', '.join(vec_labels[v] for v in convergence_with)
    reading = (
        f'Commodity pressure ({alert.upper()}, {pressure:.0f}) is co-occurring with {live}. '
        'This is the convergence that matters: Kazakh crude exits through Russian territory via '
        'CPC, and Kazakh uranium transits Russia as well -- the commodity power is real, the '
        'commodity ROUTES belong to the neighbours being hedged against. Commodity pressure '
        'rising while route-holders are simultaneously active is the pattern consistent with a '
        'chokepoint being tested rather than merely existing.')

    return {
        'active': True, 'gate': 'converged', 'pressure': pressure, 'alert': alert,
        'commodities': names, 'convergence_with': convergence_with, 'reading': reading,
    }


# ============================================================
# MULTIPLIERS — never standalone signals (Black Swan discipline)
# ============================================================

ELECTION_CLOCK_KEYWORDS = [
    'kurultai election', 'parliamentary election kazakhstan', 'snap election kazakhstan',
    'presidential election kazakhstan', 'election campaign kazakhstan', 'maslikhat election',
    'выборы казахстан', 'курултай выборы', 'early presidential election kazakhstan',
]


def _election_clock_multiplier(scan_data, red_lines):
    """Kurultai elections Aug 23 2026; snap-presidential chatter live after the
    Jul 7 2026 Constitutional Court ruling. AMPLIFIER ONLY -- an election during
    a quiet period contributes nothing."""
    hits = _check_keywords(scan_data, ELECTION_CLOCK_KEYWORDS)
    stack_active = any(r['status'] in ('BREACHED', 'APPROACHING') for r in red_lines)
    if hits >= 2 and stack_active:
        return {'active': True, 'multiplier': 0.20, 'hits': hits,
                'reading': 'Election-window conditions amplifying an active signal stack.'}
    if hits >= 1 and stack_active:
        return {'active': True, 'multiplier': 0.10, 'hits': hits,
                'reading': 'Early election-clock chatter amplifying an active stack.'}
    return {'active': False, 'multiplier': 0.0, 'hits': hits, 'reading': ''}


def _winter_calendar_multiplier(red_lines, domestic):
    """THE Kazakhstan calendar multiplier. Bloody January began with a fuel-price
    change on January 1st, in the coldest weeks of a very cold country. Heating
    season is when a tariff decision stops being an economic story and becomes a
    survival story. AMPLIFIER ONLY -- winter with a quiet tape contributes zero."""
    month = datetime.now(timezone.utc).month
    in_heating_season = month in (11, 12, 1, 2, 3)
    deep_winter = month in (12, 1, 2)

    tripwire_live = (domestic.get('chain_stage', 0) >= 1
                     or domestic.get('band') in ('elevated', 'high')
                     or any(r['id'] in ('fuel_price_unrest', 'mass_unrest')
                            and r['status'] in ('BREACHED', 'APPROACHING') for r in red_lines))

    if not in_heating_season or not tripwire_live:
        return {'active': False, 'multiplier': 0.0, 'in_heating_season': in_heating_season,
                'reading': ''}
    mult = 0.25 if deep_winter else 0.15
    return {
        'active': True, 'multiplier': mult, 'in_heating_season': True,
        'reading': ('Heating-season conditions amplifying a live domestic tripwire. The January '
                    '2022 sequence began with a fuel-price change on January 1st -- in this '
                    'country, winter is when a tariff decision becomes a survival question.'),
    }


# ============================================================
# SO WHAT — the analyst voice
# ============================================================

def _build_so_what(red_lines, green_lines, corridor, russia, china, domestic,
                   hedge, succession, turkic, commodity, elec_clock, winter):
    breached = [r for r in red_lines if r['status'] == 'BREACHED']
    approaching = [r for r in red_lines if r['status'] == 'APPROACHING']
    active_green = [g for g in green_lines if g['status'] == 'ACTIVE']

    if breached and any(r['severity'] >= 5 for r in breached):
        priority = 'critical'
    elif breached:
        priority = 'high'
    elif (approaching or hedge['integrity'] == 'strained'
          or domestic.get('chain_stage', 0) >= 2 or commodity.get('active')):
        priority = 'elevated'
    else:
        priority = 'normal'

    if breached:
        cats = ', '.join(sorted({r['category'] for r in breached}))
        scenario = f'Red-line breach: {cats}'
    elif domestic.get('chain_stage', 0) >= 2:
        scenario = 'Domestic precursor chain active (Jan-2022 pattern class)'
    elif hedge['integrity'] == 'strained':
        scenario = f"Hedge strained -- {hedge['dominant_pole']} pole dominant"
    elif approaching:
        cats = ', '.join(sorted({r['category'] for r in approaching}))
        scenario = f'Pressure approaching: {cats}'
    else:
        scenario = 'Baseline -- multi-vector hedge holding'

    parts = [
        'The Kazakhstan read is a hedging-integrity question, not a drift question: multi-vector '
        'balance IS the state doctrine, so the sensor asks whether the hedge is holding, not which '
        'way the country is turning.'
    ]
    parts.append(hedge['reading'])
    if corridor['stage'] >= 1 or corridor['threat_band'] != 'quiet':
        parts.append(f"Middle Corridor: {corridor['stage_name']} with constraint rhetoric "
                     f"{corridor['threat_band']}"
                     + (f" ({', '.join(corridor['blocker_actors'])})" if corridor['blocker_actors'] else '')
                     + '.')
    if russia['band'] != 'quiet':
        parts.append(f"Russia levers: {russia['band']} / {russia['polarity']}. {russia['reading']}")
    if china['track'] != 'quiet':
        parts.append(f"China: {china['reading']}")
    if domestic['chain_stage'] >= 1 or domestic['band'] != 'quiet':
        parts.append(domestic['reading'])
    if succession['band'] != 'quiet':
        parts.append(succession['reading'])
    if turkic['band'] == 'active':
        parts.append(turkic['reading'])
    if commodity.get('active'):
        parts.append(commodity['reading'])
    if winter.get('active'):
        parts.append(winter['reading'])
    if elec_clock.get('active'):
        parts.append(elec_clock['reading'])
    if active_green:
        parts.append('De-escalation markers active: '
                     + ', '.join(g['category'] for g in active_green) + '.')
    if (not breached and not approaching and not active_green
            and russia['band'] == 'quiet' and china['track'] == 'quiet'
            and corridor['stage'] == 0):
        parts.append('All vectors quiet this cycle. Silence is a valid analytical output; '
                     'manufactured signal is not.')

    return {
        'scenario': scenario, 'priority': priority, 'assessment': ' '.join(parts),
        'situation': scenario, 'breached_count': len(breached),
        'approaching_count': len(approaching), 'active_green_count': len(active_green),
        'disclaimer': CONVERGENCE_DISCLAIMER,
    }


# ============================================================
# TOP SIGNALS
# ============================================================

# ═════════════════════════════════════════════════════════════
# v1.1.0 (Oct 6 2026) -- EVERY TOP SIGNAL CARRIES A LEVEL
#
# THE BLOCKER THIS FIXES. These signals ride into europe_regional_bluf, whose
# _build_signals sets priority / category / theatre / icon / colour / text --
# and NOT level. convergence_layer2\'s regime gate reads sig[\'level\'], and its
# _level() returns None for a missing field rather than 0, which is correct:
# a signal with no level is UNREADABLE, not quiet. The consequence was that
# every registry entry triggered by a Kazakh category would report
# trigger_level_unreadable forever and never fire.
#
# So the tracker stamps its own level, because the tracker is the only layer
# that actually knows the severity. Red lines already carry severity 1-5; that
# number was being computed and then thrown away at this boundary.
#
# NOTHING IS INVENTED. Every level is derived from a field the interpreter
# already measured, and `level_basis` travels with it so a derived level is
# never mistaken for a measured one downstream.
# ═════════════════════════════════════════════════════════════

# A signal that did not come from a red line has no severity of its own. Its
# PRIORITY is a real measured field, so the level derives from that -- capped
# below 5, because nothing without a breached red line behind it should reach
# the top of the platform ladder on a volume read.
_PRIORITY_TO_LEVEL = {1: 4, 2: 3, 3: 2}


def _level_from_red_line(rl):
    """BREACHED carries the line\'s own severity; APPROACHING is two rungs below.

    A breached severity-5 line (mass unrest) reads L5. The same line approaching
    reads L3 -- present, not firing. Never below 1.
    """
    sev = int(rl.get('severity') or 3)
    if rl.get('status') == 'BREACHED':
        return max(1, min(5, sev)), 'red_line_severity'
    return max(1, min(5, sev - 2)), 'red_line_severity_approaching'


def _stamp_levels(signals):
    """Give every emitted signal a level and say where the level came from.

    Runs once, at the end of _build_top_signals, so a future signal type cannot
    be added without one -- the failure mode that produced this fix.
    """
    for sg in signals:
        if 'level' in sg and sg['level'] is not None:
            sg.setdefault('level_basis', 'set_by_builder')
            continue
        lvl = _PRIORITY_TO_LEVEL.get(sg.get('priority'), 2)
        sg['level'] = lvl
        sg['level_basis'] = 'derived_from_priority'
    return signals


def _build_top_signals(red_lines, green_lines, corridor, russia, china, domestic,
                       hedge, succession, turkic, commodity):
    signals = []

    for r in red_lines:
        if r['status'] == 'BREACHED':
            _lvl, _basis = _level_from_red_line(r)
            signals.append({
                'priority': 1, 'category': r['id'],
                'level': _lvl, 'level_basis': _basis,
                'short_text': f"RED LINE BREACHED: {r.get('plain') or r['category']} ({r['outlets']} outlets)",
                'long_text': f"{r['description']} Carried by {r['outlets']} outlets this cycle -- "
                             'a level consistent with the tripwire condition being live.',
                'pressure_type': 'kinetic' if r['id'] in ('mass_unrest', 'fuel_price_unrest')
                                 else 'economic' if r['id'] in ('cpc_disruption', 'sanctions_secondary')
                                 else 'diplomatic',
            })
    for r in red_lines:
        if r['status'] == 'APPROACHING':
            _lvl, _basis = _level_from_red_line(r)
            signals.append({
                'priority': 2, 'category': r['id'],
                'level': _lvl, 'level_basis': _basis,
                'short_text': f"Approaching: {r.get('plain') or r['category']}",
                'long_text': f"{r['description']} {r['trigger']}",
                'pressure_type': 'economic' if r['id'] in ('cpc_disruption', 'sanctions_secondary')
                                 else 'diplomatic',
            })

    # COMMODITY CONVERGENCE — fires only when gated open. The compound read.
    if commodity.get('active'):
        signals.append({
            'priority': 1,
            'category': 'commodity_convergence',
            'short_text': (f"CONVERGENCE: commodity {commodity['alert'].upper()} "
                           f"({commodity['pressure']:.0f}) + "
                           f"{len(commodity['convergence_with'])} live pressure vector(s)"),
            'long_text': commodity['reading'],
            'pressure_type': 'economic',
        })

    if domestic.get('chain_stage', 0) >= 2:
        signals.append({
            'priority': 1 if domestic['chain_stage'] >= 3 else 2,
            'category': 'domestic_tripwire',
            'short_text': f"Jan-2022 precursor chain at stage {domestic['chain_stage']}/3 "
                          f"({', '.join(domestic['chain_links'])})",
            'long_text': domestic['reading'],
            'pressure_type': 'kinetic',
        })

    if hedge['integrity'] in ('strained', 'tilting'):
        signals.append({
            'priority': 2 if hedge['integrity'] == 'strained' else 3,
            'category': 'hedging_integrity',
            'short_text': (f"Hedge {hedge['integrity'].upper()}: {hedge['dominant_pole']} pole "
                           f"{hedge['dominance_pct']}% of pole-signal"
                           + (' (direction: FRICTION -- attention, not attraction)'
                              if hedge.get('dominant_direction') == 'away' else '')),
            'long_text': hedge['reading'],
            'pressure_type': 'diplomatic',
        })

    if russia['band'] in ('elevated', 'high'):
        signals.append({
            'priority': 2, 'category': 'russia_levers',
            'short_text': f"Russia levers {russia['band']} / {russia['polarity']} "
                          f"({russia['lever_tempo']} lever signals)",
            'long_text': russia['reading'],
            'pressure_type': 'economic',
        })

    if china['track'] == 'diverging':
        signals.append({
            'priority': 2, 'category': 'china_dual_track',
            'short_text': china['top_signal'],
            'long_text': china['reading'],
            'pressure_type': 'diplomatic',
        })
    elif china['track'] in ('elite_pull', 'street_friction'):
        signals.append({
            'priority': 3, 'category': 'china_dual_track',
            'short_text': china['top_signal'],
            'long_text': china['reading'],
            'pressure_type': 'diplomatic',
        })

    if corridor['stage'] >= 2 or corridor['threat_band'] in ('elevated', 'high'):
        signals.append({
            'priority': 2 if corridor['threat_band'] in ('elevated', 'high') else 3,
            'category': 'middle_corridor',
            'short_text': f"Middle Corridor: {corridor['stage_name']} / constraints "
                          f"{corridor['threat_band']}",
            'long_text': corridor['status_read'],
            'pressure_type': 'economic',
        })

    if succession['band'] == 'active':
        signals.append({
            'priority': 2, 'category': 'succession',
            'short_text': f"Succession machinery active ({succession['hits']} signals)",
            'long_text': succession['reading'],
            'pressure_type': 'diplomatic',
        })

    for g in green_lines:
        if g['status'] == 'ACTIVE':
            signals.append({
                'priority': 3, 'category': g['id'],
                'short_text': f"GREEN LINE: {g['category']} active ({g['outlets']} outlets)",
                'long_text': f"{g['description']}. De-escalatory marker active this cycle.",
                'pressure_type': 'diplomatic',
            })

    if turkic['band'] == 'active':
        signals.append({
            'priority': 3, 'category': 'turkic_integration',
            'short_text': f"Turkic integration active ({turkic['hits']} signals)",
            'long_text': turkic['reading'],
            'pressure_type': 'diplomatic',
        })

    signals.sort(key=lambda s: s['priority'])
    return _stamp_levels(signals[:8])


# ============================================================
# FINGERPRINT SLICES
# ============================================================

def _build_fingerprints(corridor, russia, china, domestic, hedge, succession,
                        turkic, commodity):
    return {
        'hedging_integrity': {
            'integrity':     hedge['integrity'],
            'dominant_pole': hedge['dominant_pole'],
            'divergence':    hedge['divergence'],
            'poles':         hedge['poles'],
            # v1.1.0 -- the Russia wheel reads this fingerprint. Without
            # direction it could only ever see that Kazakhstan was talking
            # about Moscow, never which way.
            'dominant_direction': hedge.get('dominant_direction', 'unread'),
            'pole_direction':     hedge.get('pole_direction', {}),
        },
        'middle_corridor': {
            'corridor_name':  corridor['corridor_name'],
            'class':          corridor['class'],
            'stage':          corridor['stage'],
            'threat_band':    corridor['threat_band'],
            'blocker_actors': corridor['blocker_actors'],
        },
        'russia_levers': {
            'band':        russia['band'],
            'polarity':    russia['polarity'],
            'lever_tempo': russia['lever_tempo'],
        },
        'china_spoke': {
            'level':         china['level'],
            'relationship':  china['relationship'],
            'track':         china['track'],
            'top_signal':    china['top_signal'],
            'elite_signals': china['elite_signals'],
            'street_signals': china['street_signals'],
        },
        'domestic_tripwire': {
            'band':        domestic['band'],
            'chain_stage': domestic['chain_stage'],
            'chain_links': domestic['chain_links'],
        },
        'succession': {
            'band': succession['band'],
            'hits': succession['hits'],
        },
        'turkic_integration': {
            'band': turkic['band'],
        },
        'commodity_convergence': {
            'active':           commodity.get('active', False),
            'gate':             commodity.get('gate'),
            'alert':            commodity.get('alert'),
            'pressure':         commodity.get('pressure', 0),
            'convergence_with': commodity.get('convergence_with', []),
        },
    }


# ============================================================
# IRAN (v1.2.0) -- the thin wheel, read honestly
# ============================================================
# Iran is not a lever on Kazakhstan. The ties are transit and trade: the
# Kazakhstan-Turkmenistan-Iran railway (the INSTC's eastern branch), Caspian
# grain shipments to Iranian ports, and Aktau-Amirabad shipping. Kazakhstan
# joined the Abraham Accords in Nov 2025, which Tehran noticed. The spoke
# usually reads L0-L1, and that IS the finding.

IRAN_KZ_KEYWORDS = [
    'iran kazakhstan', 'tehran astana', 'kazakhstan iran trade', 'kazakhstan turkmenistan iran railway',
    'north-south transport corridor', 'north south corridor kazakhstan', 'instc',
    'kazakh grain iran', 'caspian shipping iran', 'amirabad', 'bandar anzali', 'aktau iran',
    'pezeshkian tokayev', 'araghchi astana', 'abraham accords kazakhstan iran',
    'иран казахстан', 'север-юг коридор',
]
CPC_UA_KEYWORDS = [
    'drone attack cpc', 'ukrainian drones novorossiysk', 'drone strike novorossiysk',
    'cpc terminal attacked', 'cpc drone damage', 'drones hit caspian pipeline',
    'атака беспилотников ктк',
]
CPC_RU_KEYWORDS = [
    'cpc maintenance halt', 'cpc court ruling', 'russian court cpc', 'cpc suspended by russia',
    'rostransnadzor cpc', 'moscow halts cpc',
]


def _score_iran(scan_data):
    hits = _check_keywords(scan_data, IRAN_KZ_KEYWORDS)
    level = 2 if hits >= 4 else 1 if hits >= 1 else 0
    return {'hits': hits, 'level': level,
            'reading': ('Iran-Kazakhstan transit/trade reporting is active this cycle.' if level
                        else 'Iran axis quiet this cycle -- normal for this relationship.')}


def _cpc_attribution(scan_data):
    ua = _check_keywords(scan_data, CPC_UA_KEYWORDS)
    ru = _check_keywords(scan_data, CPC_RU_KEYWORDS)
    if ua and ru:
        return 'mixed'
    return 'ukrainian_strike' if ua else 'russian_lever' if ru else 'unattributed'


# ============================================================
# DATED BACKGROUND TRACKS (v1.2.0)
# ============================================================

POLITICS_BASELINE = {
    'as_of': '2026-11-03',
    'what': ('March 2026 referendum approved a new constitution (in force July 1): a unicameral '
             'Kurultai replaces the two-chamber parliament, and a presidentially appointed vice '
             'presidency is created.'),
    'status': ('Aug 23: first Kurultai election -- Adilet won 71.2% '
               '(110 of 145 seats); four more parties scraped past 5%. Aug 31: Tokayev appointed '
               'Erlan Karin, his former state adviser, as vice president; PM Bektenov stayed.'),
    'constraint': ('The vice presidency names the likely heir. The July Constitutional Court '
                   'ruling that Tokayev\'s current term does not count leaves his own future open.'),
    'sources': ['https://www.euronews.com/2026/09/01/kazakhstan-enters-a-new-political-era-after-historic-parliamentary-reform'],
}

ROUTE_BASELINE = {
    'as_of': '2026-11-03',
    'what': ('~80% of Kazakh crude leaves through Russia via the CPC pipeline to Novorossiysk. The '
             'Middle Corridor (Aktau/Kuryk - Baku) is the bypass.'),
    'status': ('2025-26: the CPC route has been disrupted repeatedly by Ukrainian drone strikes, '
               'not only by Russian "maintenance" -- the exposure now runs through the war itself. '
               'Late October: Samruk-Kazyna and Azerbaijan\'s AZCON signed a Caspian ferry system '
               'deal; Tokayev announced a 6.5 trn tenge (~$14bn) infrastructure programme to 2029.'),
    'constraint': ('Oct 30, Ankara OTS summit: Tokayev proposed a Russian observer / "OTS+" format '
                   '-- hedging the Turkic pole toward Moscow even while building the bypass.'),
    'sources': ['https://www.eurasiareview.com/18102026-turkmenistan-making-moves-to-diversify-energy-exports/',
                'https://turancenter.substack.com/p/monitor-59-october-27-november-2'],
}


def _line(lines, line_id):
    return next((l for l in lines if l['id'] == line_id), {})


def _politics_track(red_lines, succession):
    sr = _line(red_lines, 'succession_rupture')
    if sr.get('status') == 'BREACHED':
        status, read = 'strain', 'Two or more outlets carry elite-fracture language around the succession.'
    elif sr.get('status') == 'APPROACHING' or succession.get('band') in ('elevated', 'active', 'high'):
        status, read = 'contested', 'Succession talk is in the reporting; no corroborated fracture.'
    elif succession.get('hits'):
        status, read = 'holding', 'The new order is in the news without fracture language.'
    else:
        status, read = 'quiet', ('The succession is not in this scan\'s reporting. Unread, not settled -- '
                                 'the August appointments are the standing baseline.')
    return {'status': status, 'read': read, 'title': 'THE NEW ORDER — KURULTAI, VICE PRESIDENT, SUCCESSION',
            'evidence': sr.get('evidence') or [], 'baseline': POLITICS_BASELINE}


def _route_track(red_lines, corridor, attribution):
    cpc = _line(red_lines, 'cpc_disruption')
    st = cpc.get('status', 'QUIET')
    who = {'ukrainian_strike': ' The reporting attributes it to Ukrainian drone strikes.',
           'russian_lever': ' The reporting attributes it to a Russian closure.',
           'mixed': ' The reporting carries both a strike and a Russian-closure story.',
           'unattributed': ''}[attribution]
    if st == 'BREACHED':
        status, read = 'strain', 'Two or more outlets report CPC exports disrupted.' + who
    elif st == 'APPROACHING':
        status, read = 'contested', 'One outlet reports a CPC disruption.' + who
    elif corridor.get('stage', 0) >= 2:
        status, read = 'holding', 'Oil is flowing as far as this scan can see, and the bypass is being built.'
    else:
        status, read = 'quiet', 'The export route is not in this scan\'s reporting. Unread, not calm.'
    return {'status': status, 'read': read, 'title': 'THE EXPORT ROUTE — CPC AND THE BYPASS',
            'evidence': cpc.get('evidence') or [], 'baseline': ROUTE_BASELINE,
            'attribution': attribution}


# ============================================================
# FOUR WHEELS (v1.2.0) -- Kazakhstan as a spoke
# ============================================================

_BAND_LEVEL = {'quiet': 0, 'simmering': 1, 'elevated': 2, 'high': 3}


def build_spokes(red_lines, russia, china, turkic, iran, attribution):
    ru = _BAND_LEVEL.get(russia.get('band'), 0)
    for lid in ('cpc_disruption', 'russian_irredentist'):
        st = _line(red_lines, lid).get('status')
        if lid == 'cpc_disruption' and attribution == 'ukrainian_strike':
            continue          # a Ukrainian strike is not Moscow working the spoke
        if st == 'BREACHED':
            ru = max(ru, 4 if lid == 'russian_irredentist' else 3)
        elif st == 'APPROACHING':
            ru = max(ru, 3 if lid == 'russian_irredentist' else 2)
    tk = {'quiet': 0, 'simmering': 1, 'active': 2}.get(turkic.get('band'), 0)
    return {
        'russia': {'level': min(ru, 4), 'node_class': 'friction',
                   'relationship': russia.get('polarity', 'balanced'),
                   'top_signal': f"Russia levers {russia.get('band', 'quiet')}; polarity {russia.get('polarity', 'balanced')}",
                   'note': 'CPC route, northern-Kazakhstan rhetoric, EAEU, Baikonur.'},
        'china': {'level': int(china.get('level', 0) or 0), 'node_class': 'bri_corridor',
                  'relationship': china.get('relationship', 'alignment'),
                  'top_signal': china.get('top_signal', ''), 'track': china.get('track'),
                  'note': 'Elite pull vs street friction -- the read is in the gap.'},
        'turkey': {'level': tk, 'node_class': 'turkic_affinity', 'relationship': 'alignment',
                   'top_signal': turkic.get('reading', ''),
                   'note': 'The fourth, cheapest pole -- which is why leaning on it is informative.'},
        'iran': {'level': iran.get('level', 0), 'node_class': 'transit_partner', 'relationship': 'transit',
                 'top_signal': iran.get('reading', ''),
                 'note': 'Caspian and rail transit; not a lever. Usually L0-L1, and that is the finding.'},
    }


def _top_indicator(red_lines, hedge, politics, route, winter, spokes, health):
    breached = sorted([r for r in red_lines if r['status'] == 'BREACHED'], key=lambda r: -r['severity'])
    approaching = sorted([r for r in red_lines if r['status'] == 'APPROACHING'], key=lambda r: -r['severity'])
    if breached:
        r = breached[0]
        line = (f"{r.get('plain') or r['category']} -- carried by {r['outlets']} outlets this cycle. "
                'A corroborated tripwire, not a forecast.')
        if r['id'] == 'cpc_disruption' and route.get('attribution') == 'ukrainian_strike':
            line += ' The reporting points to Ukrainian strikes, not a Russian lever.'
    elif approaching:
        r = approaching[0]
        line = (f"Closest tripwire: {r.get('plain') or r['category']} -- not breached; "
                f"{r['trigger'].rstrip('.').lower()}.")
    else:
        integ = hedge.get('integrity', 'unread')
        line = {'holding': 'The three-way hedge (Moscow, Beijing, the West) is holding, and no tripwire is corroborated.',
                'tilting': f"The hedge is tilting toward {hedge.get('dominant_pole') or 'one pole'} this cycle; no tripwire is corroborated.",
                'strained': 'The hedge is strained this cycle, though no tripwire is corroborated.'}.get(
            integ, 'No tripwire is corroborated, and the hedge itself is unread this cycle.')
    if winter.get('in_heating_season') and not breached:
        line += ' Heating season has begun -- the January 2022 chain started with a fuel-price change.'
    if health.get('thin'):
        line = 'Thin read -- ' + line
    return line


# ============================================================
# MAIN ENTRY POINT
# ============================================================

def interpret_signals(scan_data):
    """Main entry point. Called from rhetoric_tracker_kazakhstan.py.
    scan_data may carry 'commodity_data' (from commodity_proxy_europe
    get_commodity_data) -- read server-side so the commodity read reaches the
    BLUF and GPI, not just the page."""
    try:
        red_lines = _score_red_lines(scan_data)
        green_lines = _score_green_lines(scan_data)

        corridor   = _score_middle_corridor(scan_data)
        russia     = _score_russia_levers(scan_data)
        china      = _score_china_dual_track(scan_data)
        domestic   = _score_domestic_tripwire(scan_data)
        # v1.1.0 -- hedge is computed AFTER russia and china because it now
        # consults their direction rather than inferring it from volume.
        hedge      = _score_hedging_integrity(scan_data, russia=russia, china=china)
        succession = _score_succession(scan_data)
        turkic     = _score_turkic(scan_data)

        commodity = _score_commodity_convergence(
            scan_data.get('commodity_data'), russia, corridor, domestic, china)

        elec_clock = _election_clock_multiplier(scan_data, red_lines)
        winter     = _winter_calendar_multiplier(red_lines, domestic)

        # v1.2.0 -- evidence health, tracks, wheels, the one line
        health      = corpus_health(scan_data, _corpus(scan_data), min_articles=20, min_outlets=4)
        iran        = _score_iran(scan_data)
        attribution = _cpc_attribution(scan_data)
        politics    = _politics_track(red_lines, succession)
        route       = _route_track(red_lines, corridor, attribution)
        spokes      = build_spokes(red_lines, russia, china, turkic, iran, attribution)
        top_indicator = _top_indicator(red_lines, hedge, politics, route, winter, spokes, health)

        so_what = _build_so_what(red_lines, green_lines, corridor, russia, china,
                                 domestic, hedge, succession, turkic, commodity,
                                 elec_clock, winter)
        top_signals = _build_top_signals(red_lines, green_lines, corridor, russia,
                                         china, domestic, hedge, succession, turkic,
                                         commodity)
        fingerprints = _build_fingerprints(corridor, russia, china, domestic, hedge,
                                           succession, turkic, commodity)

        breached = [r for r in red_lines if r['status'] == 'BREACHED']
        approaching = [r for r in red_lines if r['status'] == 'APPROACHING']
        active_gl = [g for g in green_lines if g['status'] == 'ACTIVE']

        # Composite modifier. Green lines subtract (capped -25, canon).
        # Commodity NEVER contributes on its own -- only via the convergence gate.
        green_score = sum(g['severity'] for g in active_gl)
        red_load = (sum(r['severity'] for r in breached) * 2
                    + sum(r['severity'] for r in approaching))
        if commodity.get('active'):
            red_load += 4   # convergence bonus ONLY when the gate opened
        composite = red_load - min(25, green_score * 2)
        composite = int(round(composite
                              * (1.0 + elec_clock['multiplier'] + winter['multiplier'])))

        return {
            'so_what':     so_what,
            'top_signals': top_signals,
            'red_lines': {
                'triggered':         red_lines,
                'breached_count':    len(breached),
                'approaching_count': len(approaching),
                'highest_severity':  max((r['severity'] for r in red_lines
                                          if r['status'] in ('BREACHED', 'APPROACHING')), default=0),
                'rule':              'BREACHED = breach language from 2+ outlets; APPROACHING = 1 outlet; WATCHING = social only.',
            },
            'green_lines': {
                'triggered':      green_lines,
                'active_count':   len(active_gl),
                'signaled_count': len([g for g in green_lines if g['status'] == 'SIGNALED']),
                'diplomatic_score': green_score,
            },
            'middle_corridor':       corridor,
            'russia_levers':         russia,
            'china_dual_track':      china,
            'domestic_tripwire':     domestic,
            'hedging_integrity':     hedge,
            'succession':            succession,
            'turkic_integration':    turkic,
            'commodity_convergence': commodity,
            'election_clock':        elec_clock,
            'winter_calendar':       winter,
            'top_indicator':         top_indicator,
            'thin_read':             health['thin'],
            'corpus_health':         health,
            'politics_track':        politics,
            'route_track':           route,
            'iran_axis':             iran,
            'spokes':                spokes,
            'cross_theater_fingerprints': fingerprints,
            'composite_modifier':    composite,
            'interpreter_version':   INTERPRETER_VERSION,
            'interpreted_at':        datetime.now(timezone.utc).isoformat(),
            'disclaimer':            CONVERGENCE_DISCLAIMER,
        }

    except Exception as e:
        print(f'[Kazakhstan Interpreter] Error: {str(e)[:140]}')
        return {
            'so_what': {
                'scenario': 'Interpreter error', 'priority': 'normal',
                'assessment': str(e)[:200], 'situation': 'Interpreter error',
                'breached_count': 0, 'approaching_count': 0, 'active_green_count': 0,
                'disclaimer': CONVERGENCE_DISCLAIMER,
            },
            'top_signals': [],
            'red_lines':   {'triggered': [], 'breached_count': 0, 'approaching_count': 0,
                            'highest_severity': 0},
            'green_lines': {'triggered': [], 'active_count': 0, 'signaled_count': 0,
                            'diplomatic_score': 0},
            'middle_corridor':   {'corridor_name': 'Middle Corridor / TITR',
                                  'class': 'trans_caspian', 'stage': 0,
                                  'stage_name': 'Unknown', 'threat_band': 'quiet',
                                  'blocker_actors': [], 'progress_signals': 0,
                                  'threat_signals': 0, 'status_read': ''},
            'russia_levers':     {'band': 'quiet', 'polarity': 'balanced', 'lever_tempo': 0,
                                  'friction_signals': 0, 'alignment_signals': 0, 'reading': ''},
            'china_dual_track':  {'track': 'quiet', 'relationship': 'alignment', 'level': 0,
                                  'elite_signals': 0, 'street_signals': 0, 'divergence': 0,
                                  'top_signal': '', 'reading': ''},
            'domestic_tripwire': {'band': 'quiet', 'tempo': 0, 'chain_stage': 0,
                                  'chain_links': [], 'reading': ''},
            'hedging_integrity': {'integrity': 'unread', 'poles': {}, 'total_signals': 0,
                                  'dominant_pole': None, 'dominance_pct': 0,
                                  'divergence': 0, 'reading': '',
                                  'dominant_direction': 'unread', 'pole_direction': {}},
            'succession':        {'band': 'quiet', 'hits': 0, 'reading': ''},
            'turkic_integration': {'band': 'quiet', 'hits': 0, 'reading': ''},
            'commodity_convergence': {'active': False, 'gate': 'error', 'pressure': 0,
                                      'alert': 'unknown', 'commodities': [],
                                      'convergence_with': [], 'reading': ''},
            'election_clock':    {'active': False, 'multiplier': 0.0, 'hits': 0, 'reading': ''},
            'winter_calendar':   {'active': False, 'multiplier': 0.0,
                                  'in_heating_season': False, 'reading': ''},
            'cross_theater_fingerprints': {},
            'composite_modifier': 0,
            'interpreter_version': INTERPRETER_VERSION,
            'error': str(e)[:200],
        }
