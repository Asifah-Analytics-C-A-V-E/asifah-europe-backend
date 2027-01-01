"""
rhetoric_tracker_romania.py -- Romania Rhetoric & Pressure Tracker v1.0.0
Asifah Analytics -- Europe backend -- built Dec 23 2026

Runs on the shared engine (europe_rhetoric_engine.py, as the UK tracker does).
This file is the CONFIG. The Russia spoke is built by russia_front_spokes.py
across every Russia thread (drones, ships, sabotage), not one actor's volume.

THE SO WHAT (why Romania matters)
  Local:    a minority government under an independent prime minister (Luca
            Niculescu, sworn in 21 Oct 2026) backed for six months by the
            Social Democrats, and a president (Nicusor Dan, elected May 2025)
            who now calls the drone strikes part of Russia's hybrid war.
            The cancelled 2024 presidential election, over Russian-linked
            interference, is still the reference point.
  Regional: the NATO country with the most Russian drone entries in 2026.
            Drones aimed at Ukraine's Danube ports (Izmail, Reni) cross into
            Tulcea and Galati counties, and since October Russian drones
            have hit merchant ships inside Romanian waters off Sulina.
            Romania is also Moldova's anchor in the EU.
  Global:   Constanta is the EU's largest Black Sea port and a grain route
            for Ukraine; Mihail Kogalniceanu is becoming NATO's biggest base
            in Europe; Deveselu hosts US missile defence (Aegis Ashore).
  The unasked question: at what point does Russia hitting ships and land
            inside a NATO country stop being "spillover" -- and who decides?

ACTORS (6) -> VECTORS (6)
  governance   presidency_government
  airspace     airspace_drones
  black_sea    black_sea_shipping
  hybrid       russian_hybrid
  moldova      moldova_ukraine_border
  nato         nato_anchor

LEVEL RULES (engine + russia_front_spokes, the house rule)
  News volume alone tops out at L2. L3 needs an event confirmed by 2+
  separate outlets (engine tripwires), or, for the Russia spoke, drones or
  missiles reported by 2+ outlets or two converging threads. Cap L4.

LANGUAGES: English and Romanian (Google News + GDELT), plus Russian on Google
News for how Moscow frames it. Articles stay in their original language.

Dated facts (Dated Dec 23 2026; re-verify ~Feb 2027):
  * PM Luca Niculescu (independent) sworn in 21 Oct 2026, minority cabinet,
    approved 280-58 (Euronews, 21 Oct 2026).
  * Romania counted 35 unauthorised airspace entries in 2026 by 18 Oct.
  * Russian drones hit three merchant ships near Sulina around 18 Dec 2026;
    President Dan said they were launched from Crimea (The Defense Post,
    19 Dec 2026). Earlier ship strikes: 15 Oct (tanker Wine Trader), 13-14 Nov.
  * The Defence Ministry said on 18 Dec 2026 it foiled Russian-coordinated
    sabotage attempts against Mihail Kogalniceanu airbase, drone and
    explosives makers and energy sites (Al Jazeera, 18 Dec 2026).

Asifah does not make its own predictions. This tracker reads what open
sources report, to help inform geopolitical analysts.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re

import black_sea_mines
import black_sea_ships
from europe_rhetoric_engine import CountryRhetoricTracker, outlet_of

VERSION = '1.0.0'

_RO_CONTEXT = ['romania', 'romanian', 'bucharest', 'bucuresti', 'constanta', 'tulcea', 'galati', 'sulina',
               'braila', 'danube delta', 'delta dunarii', 'deveselu', 'kogalniceanu', 'nicusor dan',
               'niculescu', 'mapn', 'csat']
_RUSSIA = ['russia', 'russian', 'kremlin', 'moscow', 'putin', 'rusia', 'rus', 'rusesc', 'ruseasca', 'rusa',
           'gru', 'crimea', 'crimeea']

ACTORS = {
    'presidency_government': {
        'name': 'President & Government', 'flag': '🇷🇴', 'icon': '🏛️', 'vector': 'governance',
        'role': 'President Nicusor Dan, PM Luca Niculescu\'s minority cabinet, the Supreme Defence Council (CSAT), '
                'the foreign and defence ministries, Parliament',
        'baseline': 6,
        'keywords': ['nicusor dan', 'president dan', 'presedintele dan', 'luca niculescu', 'prime minister niculescu',
                     'premierul niculescu', 'romanian government', 'guvernul', 'csat', 'supreme council of national defence',
                     'consiliul suprem de aparare', 'romanian foreign ministry', 'mae', 'ministry of national defence',
                     'mapn', 'romanian parliament', 'motion of censure', 'motiune de cenzura'],
        'tripwires': [
            # Dec 27 2026, the ripple sets the level (leader_exit.py).
            ('censure_passed', 2, ['motion of censure passed', 'government falls', 'government dismissed',
                                   'motiunea de cenzura a trecut', 'guvernul a cazut']),
            ('csat_emergency', 2, ['csat emergency meeting', 'emergency csat', 'sedinta de urgenta a csat',
                                   'supreme defence council convened']),
            ('russian_diplomats_expelled', 2, ['expels russian diplomats', 'russian diplomat expelled',
                                               'persona non grata', 'expulzeaza diplomati rusi']),
            ('ambassador_summoned', 1, ['summons russian ambassador', 'russian ambassador summoned',
                                        'convoaca ambasadorul rus']),
        ],
    },
    'airspace_drones': {
        'name': 'Drones over Romania', 'flag': '🇷🇺', 'icon': '🛩️', 'vector': 'airspace',
        'role': 'Russian drones crossing from strikes on Ukraine\'s Danube ports into Tulcea and Galati; F-16 '
                'scrambles and shoot-downs; fragments on Romanian soil; alerts to residents (RO-Alert)',
        'baseline': 6,
        'keywords': ['drone', 'drones', 'drona', 'drone', 'dronei', 'shahed', 'geran', 'airspace', 'spatiul aerian',
                     'f-16', 'scrambled', 'ro-alert', 'fragments', 'fragmente', 'izmail', 'reni', 'plauru'],
        'requires_any': _RO_CONTEXT,
        'tripwires': [
            ('airspace_violation', 2, ['violated romanian airspace', 'entered romanian airspace',
                                       'airspace violation', 'incalcarea spatiului aerian', 'a patruns in spatiul aerian']),
            ('drone_crash_romania', 3, ['drone crashed in romania', 'drone fell in', 'drone fragments found',
                                        'fragmente de drona', 'drona prabusita', 'drone crashed near',
                                        'prabusita in', 'drona cazuta', 'resturi de drona']),
            ('drone_shot_down', 3, ['shot down a drone over romania', 'f-16s shot down', 'f-16 shot down',
                                    'drona doborata', 'a doborat o drona']),
            ('strike_on_romanian_soil', 4, ['drone hit a building in', 'drone struck a home in', 'struck romanian territory',
                                            'injured in tulcea', 'killed in tulcea', 'injured in galati',
                                            'killed in galati', 'drona a lovit o casa', 'drona a lovit un bloc']),
        ],
    },
    'black_sea_shipping': {
        'name': 'Black Sea & the Danube', 'flag': '🌊', 'icon': '⚓', 'vector': 'black_sea',
        'role': 'Russian drones hitting merchant ships off Sulina and at the Danube mouth, sea mines, the Constanta '
                'grain route, the Romanian Naval Authority and ARSVOM rescues',
        'baseline': 6,
        'keywords': ['black sea', 'marea neagra', 'sulina', 'constanta', 'danube', 'dunare', 'tanker', 'cargo ship',
                     'merchant ship', 'vessel', 'nava', 'petrolier', 'sea mine', 'mina marina', 'mine marine', 'arsvom',
                     'naval authority', 'autoritatea navala', 'grain corridor'],
        'requires_any': _RO_CONTEXT,
        'tripwires': [
            # Jan 1 2027: sea mines and drone hits on ships are read from the headline (see _stories below)
            ('port_struck', 4, ['port of constanta hit', 'constanta port struck', 'portul constanta lovit',
                                'drone hit the port of']),
        ],
    },
    'russian_hybrid': {
        'name': 'Russia inside Romania', 'flag': '🇷🇺', 'icon': '🕵️', 'vector': 'hybrid',
        'role': 'Sabotage plots against Mihail Kogalniceanu airbase, arms and drone makers and energy sites; '
                'recruitment over Telegram; cyber attacks; election interference and disinformation',
        'baseline': 6,
        'keywords': ['sabotage', 'sabotaj', 'saboteur', 'arson', 'incendiu', 'carfil', 'espionage', 'spionaj', 'spy',
                     'cyber attack', 'atac cibernetic', 'disinformation', 'dezinformare', 'election interference',
                     'interferenta', 'georgescu', 'tiktok', 'sri', 'diicot', 'hybrid war', 'razboi hibrid'],
        'requires_any': _RUSSIA,
        'tripwires': [
            ('sabotage_foiled', 3, ['foiled sabotage', 'sabotage attempts', 'sabotage plot', 'sabotage plots',
                                    'thwarted sabotage', 'foiled russian-linked sabotage', 'tentative de sabotaj',
                                    'sabotaj dejucat', 'actiuni de sabotaj']),
            ('sabotage_carried_out', 4, ['sabotage caused', 'russian-linked arson', 'fire linked to russia',
                                         'sabotaj comis', 'incendiu provocat de rusia']),
            ('cyber_attack_ro', 3, ['cyber attack on romanian', 'russian hackers romania', 'atac cibernetic rusesc']),
            ('election_interference_ro', 2, ['election interference', 'interference in the election',
                                             'ingerinta in alegeri', 'interferenta in alegeri']),
        ],
    },
    'moldova_ukraine_border': {
        'name': 'Moldova & the Ukraine Border', 'flag': '🇲🇩', 'icon': '🌉', 'vector': 'moldova',
        'role': 'Romania as Moldova\'s anchor in the EU, Transnistria, the Danube ports of Izmail and Reni across the '
                'river, refugees and aid routes',
        'baseline': 6,
        'keywords': ['moldova', 'republica moldova', 'chisinau', 'transnistria', 'transnistrian', 'maia sandu',
                     'izmail', 'reni', 'odesa', 'ukrainian border', 'granita cu ucraina'],
        'requires_any': _RO_CONTEXT,
        'tripwires': [
            ('transnistria_escalation', 3, ['transnistria escalation', 'russian troops transnistria', 'tiraspol troops',
                                            'escaladare in transnistria']),
            ('moldova_unification_row', 1, ['unification with romania', 'unirea cu romania']),
        ],
    },
    'nato_anchor': {
        'name': 'NATO & the US', 'flag': '🛡️', 'icon': '🤝', 'vector': 'nato',
        'role': 'Mihail Kogalniceanu base, Deveselu (Aegis Ashore), the NATO battlegroup, US troop levels, air '
                'defence deployments, Article 4',
        'baseline': 6,
        'keywords': ['nato', 'kogalniceanu', 'deveselu', 'aegis ashore', 'us troops', 'trupe americane',
                     'battlegroup', 'patriot', 'f-35', 'article 4', 'articolul 4', 'eastern flank', 'flancul estic'],
        'requires_any': _RO_CONTEXT,
        'tripwires': [
            ('article4_romania', 3, ['article 4 consultations', 'invokes article 4', 'articolul 4']),
            ('us_troop_cut_ro', 2, ['reduce troops in romania', 'us troops withdraw from romania',
                                    'retragerea trupelor americane', 'troop reduction in romania']),
            ('nato_air_defence_up', 1, ['additional air defence for romania', 'nato deploys to romania',
                                        'patriot to romania', 'counter-drone systems to romania']),
        ],
    },
}

VECTORS = {
    'governance': {'name': 'President & Government', 'plain': 'the president, the government and Parliament',
                   'actors': ['presidency_government']},
    'airspace': {'name': 'Drones over Romania', 'plain': 'Russian drones in Romanian airspace and on Romanian soil',
                 'actors': ['airspace_drones']},
    'black_sea': {'name': 'Black Sea & the Danube', 'plain': 'attacks on shipping off Sulina and the Danube mouth',
                  'actors': ['black_sea_shipping']},
    'hybrid': {'name': 'Russia inside Romania', 'plain': 'sabotage, spying, cyber attacks and interference',
               'actors': ['russian_hybrid']},
    'moldova': {'name': 'Moldova & the Ukraine Border', 'plain': 'Moldova, Transnistria and the Danube ports',
                'actors': ['moldova_ukraine_border']},
    'nato': {'name': 'NATO & the US', 'plain': 'allied bases, troops and air defence', 'actors': ['nato_anchor']},
}

RED_LINES = [
    {'id': 'soil_strike', 'label': 'A Russian drone or missile hits Romanian homes, people or a port',
     'tripwires': ['strike_on_romanian_soil', 'port_struck'],
     'why': ('Drones have crashed in fields and fallen on buildings in Galati before. A strike that kills or injures '
             'people on Romanian soil, or hits Constanta, is the point where "spillover" stops being the word: '
             'Bucharest would face pressure to shoot down drones before they cross and to call for NATO consultations.')},
    {'id': 'ships', 'label': 'Russian drones hitting ships inside Romanian waters',
     'tripwires': ['ship_struck_romanian_waters'],
     'why': ('It has happened in October, November and December 2026 off Sulina. Each time it moves the war onto a '
             'NATO coastline and threatens the Danube route Ukraine uses for grain. Watch insurance rates and whether '
             'the navy escorts ships.')},
    {'id': 'mines', 'label': 'A sea mine hits a ship off Romania, or somebody lays new mines there',
     'tripwires': ['mine_hits_ship', 'mines_laid'],
     'why': ('A found mine is common here: mines have drifted in the Black Sea since 2022, and the navy clears them. A '
             'ship that hits one, or new mines in Romanian waters, is different. It can stop grain ships on the '
             'Danube route, raise insurance costs and put a NATO navy at risk.')},
    {'id': 'sabotage', 'label': 'Russian sabotage carried out on Romanian soil',
     'tripwires': ['sabotage_carried_out'],
     'why': ('The Defence Ministry said in December 2026 it had foiled plots against Mihail Kogalniceanu airbase, '
             'arms and drone makers and energy sites. A plot that succeeds is an attack on a NATO base country.')},
    {'id': 'article4', 'label': 'Romania asks for NATO Article 4 consultations', 'tripwires': ['article4_romania'],
     'why': 'Article 4 is the formal step before any collective response. Poland used it in September 2025.'},
    {'id': 'government', 'label': 'The government falls', 'tripwires': ['censure_passed'],
     'why': ('The minority cabinet has a six-month backing deal from October 2026. A fall would leave Romania without '
             'a full government while the drone and ship attacks continue.')},
]
GREEN_LINES = [
    {'id': 'air_defence', 'label': 'More allied air defence or counter-drone systems for Romania',
     'tripwires': ['nato_air_defence_up'],
     'why': 'Fewer drones get through, and the alliance shows it backs the front line.'},
]

MEANINGS = {
    'governance': {
        'plain': ('President Nicusor Dan (elected May 2025) and an independent prime minister, Luca Niculescu, who has '
                  'led a minority government since 21 October 2026 with Social Democrat support for six months.'),
        'not_implied': 'Coalition talks and budget rows are ordinary Romanian politics, not instability.',
    },
    'airspace': {
        'plain': ('Russia strikes Ukraine\'s Danube ports (Izmail, Reni) just across the river from Tulcea and Galati. '
                  'Drones cross into Romania, crash or are shot down. Romania counted 35 entries in 2026 by mid-October.'),
        'global': ('Each entry tests how NATO treats drones over its territory: shoot first, or track and protest. '
                   'Romania changed its law in 2025 to allow shoot-downs.'),
        'not_implied': 'An RO-Alert to residents or jets scrambled during a Russian attack on Ukraine is routine.',
    },
    'black_sea': {
        'plain': ('Since October 2026 Russian drones have hit merchant ships inside Romanian waters off Sulina, at the '
                  'mouth of the Danube shipping channel to Ukraine\'s river ports.'),
        'global': ('Constanta and the Danube are a main route for Ukrainian grain. Attacks there raise insurance and '
                   'freight costs and put a NATO navy next to the war.'),
        'not_implied': 'Ships waiting at anchor or routine navy patrols are not attacks.',
    },
    'hybrid': {
        'plain': ('Romania cancelled its 2024 presidential election over Russian-linked interference. In 2026 its '
                  'services linked a fire at the Carfil arms plant to a Russian network and foiled further plots.'),
        'not_implied': 'An arrest or an indictment is serious; an unsourced claim of interference is not.',
    },
    'moldova': {
        'plain': ('Romania is Moldova\'s closest partner and its door to the EU. Russian troops remain in breakaway '
                  'Transnistria, and the Danube ports Russia strikes are a few hundred metres from Romanian soil.'),
        'not_implied': 'Visits and aid packages are routine.',
    },
    'nato': {
        'plain': ('Mihail Kogalniceanu near Constanta is being built into NATO\'s largest base in Europe; Deveselu hosts '
                  'US missile defence; a NATO battlegroup is based in Romania.'),
        'not_implied': 'Exercises and routine deployments are not escalation.',
    },
}

TRIPWIRE_PLAIN = {
    'censure_passed': ('the government falling in a censure vote', 'governance'),
    'csat_emergency': ('an emergency meeting of the Supreme Defence Council', 'governance'),
    'russian_diplomats_expelled': ('Russian diplomats being expelled', 'diplomatic'),
    'ambassador_summoned': ('the Russian ambassador being summoned', 'diplomatic'),
    'airspace_violation': ('a Russian drone entering Romanian airspace', 'kinetic'),
    'drone_crash_romania': ('a drone crashing on Romanian soil', 'kinetic'),
    'drone_shot_down': ('Romanian or allied jets shooting down a drone over Romania', 'kinetic'),
    'strike_on_romanian_soil': ('a drone hitting homes or people in Romania', 'kinetic'),
    'ship_struck_romanian_waters': ('Russian drones hitting ships in Romanian waters', 'kinetic'),
    'sea_mine': ('a sea mine near the Romanian coast', 'kinetic'),
    'mine_hits_ship': ('a sea mine hitting a ship, hurting people or closing a port in Romania', 'kinetic'),
    'mines_laid': ('new sea mines laid off Romania, or a warship hitting a mine there', 'kinetic'),
    'port_struck': ('a strike on a Romanian port', 'kinetic'),
    'sabotage_foiled': ('Russian-linked sabotage plots being foiled', 'kinetic'),
    'sabotage_carried_out': ('Russian-linked sabotage carried out in Romania', 'kinetic'),
    'cyber_attack_ro': ('a Russian cyber attack on Romanian systems', 'kinetic'),
    'election_interference_ro': ('Russian interference in Romanian politics', 'governance'),
    'transnistria_escalation': ('an escalation in Transnistria', 'kinetic'),
    'moldova_unification_row': ('a row over Moldova uniting with Romania', 'diplomatic'),
    'article4_romania': ('Romania asking for NATO Article 4 consultations', 'diplomatic'),
    'us_troop_cut_ro': ('US troops being cut in Romania', 'diplomatic'),
    'nato_air_defence_up': ('more allied air defence for Romania', 'diplomatic'),
}

TRIPWIRE_MEANING = {
    'censure_passed': 'governance', 'csat_emergency': 'governance', 'russian_diplomats_expelled': 'hybrid',
    'ambassador_summoned': 'airspace', 'airspace_violation': 'airspace', 'drone_crash_romania': 'airspace',
    'drone_shot_down': 'airspace', 'strike_on_romanian_soil': 'airspace', 'ship_struck_romanian_waters': 'black_sea',
    'sea_mine': 'black_sea', 'mine_hits_ship': 'black_sea', 'mines_laid': 'black_sea', 'port_struck': 'black_sea', 'sabotage_foiled': 'hybrid', 'sabotage_carried_out': 'hybrid',
    'cyber_attack_ro': 'hybrid', 'election_interference_ro': 'hybrid', 'transnistria_escalation': 'moldova',
    'moldova_unification_row': 'moldova', 'article4_romania': 'nato', 'us_troop_cut_ro': 'nato',
    'nato_air_defence_up': 'nato',
}

SO_WHAT_RULES = [
    {'tripwires': ['strike_on_romanian_soil', 'port_struck'], 'weight': 8.0,
     'confirmed': ('A Russian strike on Romanian homes, people or a port is confirmed by 2+ outlets. Watch three '
                   'things: whether Romania asks for NATO Article 4 consultations, whether allies send more air '
                   'defence, and whether shipping on the Danube route stops.'),
     'single': 'One outlet reports a strike on Romanian soil or a port; not yet corroborated.'},
    {'tripwires': ['ship_struck_romanian_waters'], 'weight': 7.0,
     'confirmed': ('Russian drones hit ships in Romanian waters again, confirmed by 2+ outlets. The war is on a NATO '
                   'coastline; watch insurance on the Danube route and whether the Romanian navy starts escorting ships.'),
     'single': 'One outlet reports a ship hit off the Romanian coast; check the Naval Authority and ARSVOM.'},
    {'tripwires': ['mine_hits_ship', 'mines_laid'], 'weight': 7.0,
     'confirmed': ('Two or more outlets report a serious sea mine event off Romania. Watch three things: whether ships '
                   'avoid the Danube route, whether insurance costs rise, and whether Romania, Bulgaria and Turkey send '
                   'more mine hunters.'),
     'single': 'One outlet reports a serious sea mine event off Romania. It needs a second outlet; check the Naval Authority.'},
    {'tripwires': ['sea_mine'], 'weight': 2.5,
     'confirmed': ('A sea mine was found near Romania. This is common: mines have drifted in the Black Sea since 2022, '
                   'and Romania, Bulgaria and Turkey clear them together. A found mine alone never reads above L2.')},
    {'tripwires': ['sabotage_carried_out', 'sabotage_foiled', 'cyber_attack_ro'], 'weight': 6.0,
     'confirmed': ('Russian-linked sabotage or a cyber attack in Romania is confirmed. Read it with the drones and the '
                   'ships: three kinds of pressure on one NATO country at once is a campaign, not an accident.')},
    {'tripwires': ['drone_crash_romania', 'drone_shot_down'], 'weight': 5.0,
     'confirmed': ('A drone came down in Romania, or was shot down, confirmed by 2+ outlets. Each one is a test of how '
                   'quickly NATO acts over its own territory.')},
    {'tripwires': ['article4_romania'], 'weight': 7.5,
     'confirmed': 'Romania has asked for NATO Article 4 consultations: the alliance now has to answer as a group.'},
    {'tripwires': ['censure_passed'], 'weight': 5.0,
     'confirmed': 'The government has fallen. Defence and Black Sea decisions wait on a new cabinet.'},
]
VECTOR_SO_WHAT = {
    'airspace': (3.2, 'Reporting on drones over Romania is busier than usual. ' + MEANINGS['airspace']['not_implied']),
    'black_sea': (3.2, 'Reporting on Black Sea shipping off Romania is up. ' + MEANINGS['black_sea']['global']),
    'hybrid': (3.0, 'Reporting on Russian pressure inside Romania is up. ' + MEANINGS['hybrid']['not_implied']),
}
STANDING_SO_WHAT = [
    'The unasked question: at what point does Russia hitting ships and land inside a NATO country stop being '
    '"spillover"? Romania sees drones, ship strikes and sabotage plots at the same time.',
    'Why Romania matters to everyone else: Constanta and the Danube carry Ukrainian grain, and Mihail Kogalniceanu '
    'is becoming NATO\'s largest base in Europe.',
]

_RO_SPOKE_RX = re.compile(
    r'\b(romania\w*|rom[aâ]n(?:ia|iei|esc\w*|easc\w*|i|ă)\b|bucharest|bucure[sșş]ti|constan[tțţ]a|tulcea|'
    r'gala[tțţ]i|sulina|deveselu|kog[aă]lniceanu)', re.I)
_RO_WHY = ('Romania has had more Russian drone entries than any other NATO country in 2026, and Russian drones now '
           'hit ships in its waters off the Danube mouth.')
_RO_RELATIONSHIP = ('Inbound target: Russia\'s strikes on Ukraine\'s Danube ports spill drones into Romania and onto '
                    'ships off Sulina, alongside sabotage plots against NATO\'s main base there.')


def _russia_spoke(kept):
    """spoke:russia:romania across every Russia thread, with the house gate."""
    try:
        from russia_front_spokes import build_spoke, write_spoke
    except ImportError:
        return []
    items = [dict(a, title=a.get('title', ''), description=a.get('_text', '')) for a in kept or []]
    spoke = build_spoke('romania', 'Romania', items, _RO_SPOKE_RX, 'inbound_target',
                        _RO_RELATIONSHIP, _RO_WHY, source='rhetoric_tracker_romania', version=VERSION)
    return ['russia'] if write_spoke(spoke) else []


def _mines(art, fired):
    """Sea mines, read from the headline (black_sea_mines.py). A find stays at L2. A hit ship reads like a ship that
    a drone hits (L3). New mines in Romanian waters read L4. Two outlets are needed for L3 and L4."""
    return black_sea_mines.country_events(art, fired, 'romania', 'black_sea_shipping', {
        'found': ('sea_mine', 2), 'hit': ('mine_hits_ship', 3), 'laid': ('mines_laid', 4)}, ())


def _stories(kept):
    """Sea mines and drone hits on ships. A hit on a ship reads L3 with two outlets, as before. A story counts only when
    it is new: Google News sometimes gives an old story a new date (black_sea_ships.py)."""
    new = black_sea_ships.new_hits(kept, 'romania', outlet_of)
    mines = black_sea_ships.new_hits(kept, 'romania', outlet_of, reports=black_sea_ships.serious_mine('romania'))

    def read(art, fired):
        fired += [m for m in _mines(art, []) if m[2] <= 2 or id(art) in mines]
        return fired + [('black_sea_shipping', 'ship_struck_romanian_waters', 3)] if id(art) in new else fired
    return read


CONFIG = {
    'slug': 'romania', 'name': 'Romania', 'flag': '🇷🇴', 'version': VERSION, 'facts_as_of': '2026-12-23',
    'actors': ACTORS, 'vectors': VECTORS,
    'rss_feeds': {
        'balkan_insight': {'url': 'https://balkaninsight.com/feed/', 'name': 'Balkan Insight', 'language': 'en', 'max': 30},
    },
    'google_queries': [
        ('Romania drone Russia', 'en-US', 'US'), ('Romania Black Sea ship drone Sulina', 'en-US', 'US'),
        ('Romania sabotage Russia', 'en-US', 'US'), ('Romania NATO Kogalniceanu', 'en-US', 'US'),
        ('Romania government Niculescu', 'en-US', 'US'),
        ('site:romania-insider.com Russia OR drone OR Black Sea', 'en-US', 'US'),   # its RSS path is unconfirmed
        ('dronă rusească România', 'ro', 'RO'), ('(Sulina navă dronă) OR "mină marină"', 'ro', 'RO'),
        ('sabotaj Rusia România', 'ro', 'RO'), ('Nicușor Dan Rusia', 'ro', 'RO'),
        ('Румыния дрон OR мина', 'ru', 'RU'),
    ],
    'gdelt_langs': (('eng', 'gdelt_en'), ('ron', 'gdelt_ro')),
    'gdelt_en': ['Romania (drone OR airspace) Russia', 'Romania Black Sea (ship OR tanker OR vessel OR mine)',
                 'Romania (sabotage OR interference) Russia'],
    'gdelt_ro': ['dronă România', 'Sulina navă'],
    'newsapi_queries': ['Romania drone'],
    'brave_queries': ['Romania Russia drone Black Sea'],
    'bluesky_target': 'romania',
    'scrub': ['roman empire', 'roman catholic', 'romania-born'],
    'context_terms': tuple(_RO_CONTEXT),
    'own_outlets': ('romania insider', 'digi24', 'g4media', 'hotnews', 'agerpres', 'rfi romania', 'rfi românia',
                    'adevarul', 'adevărul', 'libertatea', 'mediafax', 'europa libera romania', 'antena 3', 'observator',
                    'stirile protv', 'news.ro', 'radio romania'),
    'own_tld': '.ro/',
    'foreign_markers': ('roman empire',),
    'exclusions': {
        'strike_on_romanian_soil': ('anniversary', 'drill', 'exercise', 'simulation'),
        'drone_shot_down': ('exercise', 'drill', 'training'),
        'sabotage_carried_out': ('documentary', 'film', 'anniversary'),
        'censure_passed': ('fails', 'failed', 'rejected', 'a picat',
                           'falls short', 'falls behind', 'falls foul', 'falls silent', 'falls flat', 'falls back', 'falls in line', 'falls out with', 'falls victim', 'falls further'),
    },
    'red_lines': RED_LINES, 'green_lines': GREEN_LINES,
    'meanings': MEANINGS, 'tripwire_plain': TRIPWIRE_PLAIN, 'tripwire_meaning': TRIPWIRE_MEANING,
    'actor_meaning': {'presidency_government': 'governance', 'airspace_drones': 'airspace',
                      'black_sea_shipping': 'black_sea', 'russian_hybrid': 'hybrid',
                      'moldova_ukraine_border': 'moldova', 'nato_anchor': 'nato'},
    'vector_pressure': {'governance': 'governance', 'airspace': 'kinetic', 'black_sea': 'kinetic',
                        'hybrid': 'kinetic', 'moldova': 'diplomatic', 'nato': 'diplomatic'},
    'so_what_rules': SO_WHAT_RULES, 'vector_so_what': VECTOR_SO_WHAT, 'standing_so_what': STANDING_SO_WHAT,
    'quiet_so_what': ('Romania reads quiet this cycle. What would change that: a drone hitting homes or a port, more '
                      'ships hit off Sulina, confirmed sabotage, or a request for NATO Article 4 consultations.'),
    'background': MEANINGS['airspace']['plain'],
    # The Russia spoke comes from _russia_spoke (all Russia threads, gated);
    # the engine writes the US one from the NATO actor.
    'spokes': [
        ('us', 'nato_anchor', 'guarantor_ally',
         'US forces at Mihail Kogalniceanu and US missile defence at Deveselu make Romania a front-line US ally '
         'on the Black Sea.'),
    ],
    'spoke_builder': _russia_spoke,
    'story_reader': _stories,
    'hub_names': {'us': 'US', 'russia': 'Russia'},
    'fingerprints': {'romania_soil_struck': ['strike_on_romanian_soil', 'port_struck'],
                     'romania_ships_struck': ['ship_struck_romanian_waters'],
                     'romania_sabotage': ['sabotage_carried_out', 'sabotage_foiled']},
}

tracker = CountryRhetoricTracker(CONFIG)


def scan_romania_rhetoric(force=False):
    return tracker.scan(force=force)


def register_romania_rhetoric_endpoints(app, force_gate=None, start_background=True):
    tracker.register(app, force_gate=force_gate, start_background=start_background, warmup_seconds=360)
