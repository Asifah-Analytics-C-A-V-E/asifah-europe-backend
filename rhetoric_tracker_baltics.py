"""
rhetoric_tracker_baltics.py -- Baltic States Rhetoric & Pressure Tracker v1.0.0
Asifah Analytics -- Europe backend -- built Dec 23 2026 (Russia-front build #2)

One tracker for Lithuania, Latvia and Estonia on the shared engine
(europe_rhetoric_engine.py, like the UK and Romania). The page reads the three
together; the wheel reads them apart: spoke_builder writes one Russia spoke
per country (spoke:russia:lithuania / latvia / estonia), each gated by
russia_front_spokes on the headlines that name that country.

THE SO WHAT (why the Baltics matter)
  Local:    three small NATO and EU states on Russia's border, two of them with
            large Russian-speaking minorities, all three spending well above
            NATO's defence target and building a line of border defences.
  Regional: the Suwalki Gap (between Belarus and Russia's Kaliningrad) is the
            only land link from the Baltics to the rest of NATO. Drones from
            Belarus have been shot down over Lithuania, balloons from Belarus
            have closed Vilnius airport, and undersea cables and pipelines in
            the Baltic Sea keep being cut, with shadow-fleet tankers suspected.
  Global:   the Baltics are where NATO's Article 5 promise is most exposed; a
            test there is a test of the alliance everywhere.
  The unasked question: if Russia tests the Baltics below the threshold of
            war -- drones, cables, jamming, balloons -- where is the line that
            makes allies treat it as an attack?

LEVEL RULES: news volume alone tops out at L2; L3 needs an event confirmed by
2+ separate outlets (engine tripwires) or, for each Russia spoke, drones or
missiles reported by 2+ outlets or two converging threads. Cap L4.

LANGUAGES: English, Lithuanian, Latvian, Estonian and Russian (Google News),
GDELT in English and Lithuanian. Articles stay in their original language.

Dated facts (Dated Dec 23 2026; re-verify ~Feb 2027):
  * Lithuania: a drone from Belarus carrying an explosive was shot down over
    Kaisiadorys on 15 Sep 2026; further incidents 18 Oct and 11 Nov 2026.
    Balloons from Belarus forced border closures and airport shutdowns from
    Oct 2025.
  * Latvia: a drone hit an oil depot at Rezekne on 7 May 2026.
  * Estonia: the Auvere power station was struck on 25 Mar 2026; a drone
    crossed into south-eastern Estonia on 1 Sep 2026.
  * Baltic Sea: two cables were hit in early Jan 2026; Finland seized a
    tanker over cable damage on 1 Aug 2026.
  Sources: a running record of incursions (grosswald.org, read Dec 23 2026),
  Euromaidan Press (6 Jan 2026), The Moscow Times (1 Aug 2026). Attribution
  varies: some drones were Ukrainian ones diverted by Russian jamming, and the
  record lists them as the reporting authority did.

Asifah does not make its own predictions. This tracker reads what open
sources report, to help inform geopolitical analysts.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re

from europe_rhetoric_engine import CountryRhetoricTracker

VERSION = '1.1.0'   # Dec 23 2026: the unasked questions (Rachel) -- spoke whys, vector meanings, standing So What

_BALTIC = ['lithuania', 'lithuanian', 'latvia', 'latvian', 'estonia', 'estonian', 'baltic states', 'baltics',
           'vilnius', 'riga', 'tallinn', 'narva', 'kaunas', 'klaipeda', 'daugavpils', 'rezekne', 'tartu',
           'suwalki', 'lietuva', 'latvija', 'eesti']
_RUSSIA = ['russia', 'russian', 'kremlin', 'moscow', 'putin', 'kaliningrad', 'gru', 'rusija', 'krievija',
           'venemaa', 'belarus', 'belarusian', 'lukashenko', 'minsk']

ACTORS = {
    'governments': {
        'name': 'The Three Governments', 'flag': '🇱🇹🇱🇻🇪🇪', 'icon': '🏛️', 'vector': 'governance',
        'role': 'Presidents, prime ministers, foreign and defence ministers of Lithuania, Latvia and Estonia; '
                'parliaments (Seimas, Saeima, Riigikogu); border-closure and emergency decisions',
        'baseline': 6,
        'keywords': ['lithuanian government', 'latvian government', 'estonian government', 'seimas', 'saeima',
                     'riigikogu', 'lithuanian president', 'latvian president', 'estonian president',
                     'prime minister of lithuania', 'prime minister of latvia', 'prime minister of estonia',
                     'foreign minister', 'defence minister', 'defense minister', 'state of emergency',
                     'national emergency'],
        'requires_any': _BALTIC,
        'tripwires': [
            ('baltic_emergency', 2, ['declares national emergency', 'declares a state of emergency',
                                     'state of emergency over', 'national emergency over']),
            ('border_closed', 2, ['closes border with belarus', 'closes the border with belarus',
                                  'closes border with russia', 'border crossings closed', 'shuts border with']),
            ('russian_diplomats_expelled_b', 2, ['expels russian diplomat', 'russian diplomats expelled',
                                                 'persona non grata', 'declared persona non grata']),
        ],
    },
    'airspace_drones': {
        'name': 'Drones, Balloons & Airspace', 'flag': '🇷🇺', 'icon': '🛩️', 'vector': 'airspace',
        'role': 'Drones from Belarus and Russia, balloons that close Vilnius airport, Russian jets over Estonia, '
                'shoot-downs by allied fighters, GPS jamming of aircraft',
        'baseline': 6,
        'keywords': ['drone', 'drones', 'dronas', 'drons', 'droon', 'balloon', 'balloons', 'airspace', 'shot down',
                     'scrambled', 'eurofighter', 'f-35', 'vilnius airport', 'airport closed', 'gps jamming',
                     'gps interference', 'mig-31'],
        'requires_any': _BALTIC,
        'tripwires': [
            ('baltic_airspace_violation', 2, ['violated estonian airspace', 'violated lithuanian airspace',
                                              'violated latvian airspace', 'entered lithuanian airspace',
                                              'entered latvian airspace', 'entered estonian airspace',
                                              'airspace violation']),
            ('baltic_drone_down', 3, ['drone shot down over lithuania', 'drone shot down over latvia',
                                      'drone shot down over estonia', 'shot down a drone', 'drone crashed in',
                                      'drone exploded in', 'drone with explosives found']),
            ('baltic_airport_shut', 2, ['vilnius airport closed', 'vilnius airport shut', 'airport closed due to balloons',
                                        'airport suspended flights', 'balloons forced']),
            ('baltic_strike', 4, ['drone hit an oil depot', 'drone struck', 'power station struck',
                                  'killed in lithuania', 'killed in latvia', 'killed in estonia',
                                  'injured by drone']),
        ],
    },
    'baltic_sea': {
        'name': 'The Baltic Sea', 'flag': '🌊', 'icon': '⚓', 'vector': 'baltic_sea',
        'role': 'Undersea cables and pipelines (Estlink, Balticconnector, data cables), shadow-fleet tankers, '
                'anchor-dragging, Russian naval escorts, NATO\'s Baltic Sentry patrols',
        'baseline': 6,
        'keywords': ['baltic sea', 'undersea cable', 'subsea cable', 'cable damage', 'cable cut', 'estlink',
                     'balticconnector', 'pipeline', 'shadow fleet', 'tanker', 'anchor', 'gulf of finland',
                     'baltic sentry', 'russian navy', 'kaliningrad', 'seized vessel'],
        'requires_any': ['baltic', 'estonia', 'latvia', 'lithuania', 'finland', 'gulf of finland', 'estlink',
                         'balticconnector', 'kaliningrad'],
        'tripwires': [
            ('baltic_cable_cut', 3, ['cable damaged', 'cable cut', 'cables damaged', 'cable was damaged',
                                     'pipeline damaged', 'cable outage', 'cable severed', 'cables hit']),
            ('tanker_seized_baltic', 2, ['seized tanker', 'seizes tanker', 'tanker detained', 'vessel detained',
                                         'boarded the tanker', 'boards tanker']),
            ('russian_naval_escort', 3, ['russian warship escorts', 'russian navy escort', 'escorted by a russian warship',
                                         'russian fighter jet violated', 'russian navy confronts']),
        ],
    },
    'belarus_border': {
        'name': 'Belarus, Kaliningrad & the Suwalki Gap', 'flag': '🇧🇾', 'icon': '🚧', 'vector': 'border',
        'role': 'Migrants pushed across from Belarus, smuggling balloons, border closures, Russian and Belarusian '
                'exercises, Kaliningrad transit, the Suwalki Gap',
        'baseline': 6,
        'keywords': ['belarus', 'belarusian', 'lukashenko', 'minsk', 'kaliningrad', 'suwalki', 'suwalki gap',
                     'migrants', 'border wall', 'border fence', 'zapad', 'transit to kaliningrad', 'smuggling'],
        'requires_any': _BALTIC,
        'tripwires': [
            ('suwalki_blockade', 4, ['kaliningrad blockade', 'suwalki gap closed', 'transit to kaliningrad halted',
                                     'blockade of kaliningrad']),
            ('belarus_border_incident', 3, ['shots fired at the border', 'border guards fired', 'border incident with belarus',
                                            'armed incident on the border']),
            ('migrant_push', 2, ['migrants pushed across', 'attempts to cross from belarus', 'migrant pressure from belarus',
                                 'illegal crossings from belarus']),
        ],
    },
    'russian_hybrid': {
        'name': 'Russia inside the Baltics', 'flag': '🇷🇺', 'icon': '🕵️', 'vector': 'hybrid',
        'role': 'Sabotage and arson, spies, cyber attacks, GPS jamming, Narva and the Russian-speaking minority, '
                'disinformation, pressure on the Orthodox church',
        'baseline': 6,
        'keywords': ['sabotage', 'arson', 'spy', 'espionage', 'cyber attack', 'ddos', 'disinformation', 'narva',
                     'russian speakers', 'russian-speaking', 'russian minority', 'orthodox church', 'gps jamming',
                     'hybrid attack', 'hybrid war', 'detained on suspicion'],
        'requires_any': _RUSSIA,
        'tripwires': [
            ('baltic_sabotage_confirmed', 4, ['russian-backed sabotage', 'charged with sabotage', 'sabotage on behalf of russia',
                                              'arson on behalf of russia', 'sabotage ordered by russia']),
            ('baltic_spy_arrest', 2, ['arrested for spying for russia', 'detained on suspicion of spying',
                                      'charged with espionage', 'spying for russia']),
            ('narva_provocation', 3, ['narva provocation', 'russian troops near narva', 'buoys removed narva',
                                      'narva river buoys']),
            ('baltic_cyber_attack', 3, ['cyber attack on lithuania', 'cyber attack on latvia', 'cyber attack on estonia',
                                        'russian hackers']),
        ],
    },
    'nato_anchor': {
        'name': 'NATO on the Baltic Front', 'flag': '🛡️', 'icon': '🤝', 'vector': 'nato',
        'role': 'Germany\'s brigade in Lithuania, the forward battlegroups, air policing, Baltic and Eastern Sentry, '
                'the Baltic Defence Line, Article 4',
        'baseline': 6,
        'keywords': ['nato', 'german brigade', 'panzerbrigade 45', 'battlegroup', 'forward presence', 'air policing',
                     'eastern sentry', 'baltic sentry', 'baltic defence line', 'article 4', 'article 5', 'us troops'],
        'requires_any': _BALTIC,
        'tripwires': [
            ('article4_baltics', 3, ['article 4 consultations', 'invokes article 4', 'requests article 4']),
            ('us_troop_cut_baltics', 2, ['us troops withdraw from the baltics', 'reduce us troops in the baltics',
                                         'troop reduction in lithuania', 'troop reduction in estonia']),
            ('nato_reinforce_baltics', 1, ['additional air defence', 'nato reinforces', 'brigade fully operational',
                                           'deploys to lithuania', 'deploys to estonia', 'deploys to latvia']),
        ],
    },
}

VECTORS = {
    'governance': {'name': 'The Three Governments', 'plain': 'the governments in Vilnius, Riga and Tallinn',
                   'actors': ['governments']},
    'airspace': {'name': 'Drones, Balloons & Airspace', 'plain': 'drones, balloons and jets crossing in',
                 'actors': ['airspace_drones']},
    'baltic_sea': {'name': 'The Baltic Sea', 'plain': 'cables, pipelines and shadow-fleet tankers',
                   'actors': ['baltic_sea']},
    'border': {'name': 'Belarus, Kaliningrad & Suwalki', 'plain': 'the Belarus border and the Suwalki Gap',
               'actors': ['belarus_border']},
    'hybrid': {'name': 'Russia inside the Baltics', 'plain': 'sabotage, spies, jamming and pressure on minorities',
               'actors': ['russian_hybrid']},
    'nato': {'name': 'NATO on the Baltic Front', 'plain': 'allied troops, air policing and sea patrols',
             'actors': ['nato_anchor']},
}

RED_LINES = [
    {'id': 'strike', 'label': 'A Russian or Belarusian drone hits people or infrastructure in a Baltic state',
     'tripwires': ['baltic_strike'],
     'why': ('Drones have already hit an oil depot in Latvia (May 2026) and a power station in Estonia (March 2026). '
             'A strike that kills or injures people moves the question from air defence to Article 4 and beyond.')},
    {'id': 'cables', 'label': 'Undersea cables or pipelines cut, with a ship identified',
     'tripwires': ['baltic_cable_cut'],
     'why': ('Cables and pipelines between the Baltics, Finland and Sweden have been cut repeatedly since 2023, with '
             'shadow-fleet tankers suspected. Each cut tests whether NATO will board and seize ships at sea.')},
    {'id': 'suwalki', 'label': 'A blockade or armed incident around the Suwalki Gap or the Belarus border',
     'tripwires': ['suwalki_blockade', 'belarus_border_incident'],
     'why': ('The Suwalki Gap is the Baltics\' only land link to the rest of NATO. Closing it, or shooting at the '
             'border, is the scenario NATO plans around.')},
    {'id': 'narva', 'label': 'A Russian provocation at Narva', 'tripwires': ['narva_provocation'],
     'why': ('Narva is a mostly Russian-speaking Estonian city on the Russian border. Russia removed Estonian border '
             'buoys on the Narva river in 2024; a move there would test NATO on a NATO city.')},
    {'id': 'article4', 'label': 'A Baltic state asks for NATO Article 4 consultations', 'tripwires': ['article4_baltics'],
     'why': 'Article 4 is the formal step before any collective response. Estonia used it in September 2025.'},
    {'id': 'sabotage', 'label': 'Russian-backed sabotage confirmed in a Baltic state',
     'tripwires': ['baltic_sabotage_confirmed'],
     'why': 'A confirmed attack on people or infrastructure on NATO soil, below the threshold of open war.'},
]
GREEN_LINES = [
    {'id': 'reinforce', 'label': 'Allied reinforcement of the Baltic front', 'tripwires': ['nato_reinforce_baltics'],
     'why': 'More allied forces and air defence raise the cost of testing the Baltics.'},
]

MEANINGS = {
    'governance': {
        'plain': ('Three small democracies on Russia\'s border, all spending more than NATO\'s target on defence and '
                  'building a line of border defences.'),
        'global': ('Baltic leaders hold the EU\'s top foreign-policy and defence jobs (Kaja Kallas, Andrius Kubilius), so how '
                   'the Baltics read the threat shapes EU sanctions and defence spending for all 27 members.'),
        'not_implied': 'Coalition changes and budget debates are ordinary politics, not instability.',
    },
    'airspace': {
        'plain': ('Drones from Belarus have been shot down over Lithuania; a drone hit an oil depot in Latvia in May '
                  '2026; balloons from Belarus have closed Vilnius airport. Some drones were Ukrainian ones diverted '
                  'by Russian jamming.'),
        'global': ('Each incident tests how fast NATO shoots and how it shares the cost of air defence on its '
                   'eastern edge.'),
        'not_implied': 'Allied jets scrambled during a Russian attack on Ukraine is routine.',
    },
    'baltic_sea': {
        'plain': ('Undersea power and data cables and gas pipelines link the Baltics to Finland and Sweden. Several '
                  'have been damaged since 2023, with shadow-fleet tankers dragging anchors suspected.'),
        'global': 'The Baltic Sea carries Russia\'s oil exports past NATO coasts on ageing, poorly insured tankers.',
        'not_implied': 'A ship shadowed by a navy, or a routine inspection, is not an incident.',
    },
    'border': {
        'plain': ('Belarus borders Lithuania and Latvia; Russia\'s Kaliningrad sits between Lithuania and Poland. The '
                  'Suwalki Gap between them is the Baltics\' only land link to the rest of NATO.'),
        'global': ('If the Suwalki Gap were closed, the Baltics would be cut off by land from the rest of NATO; it is the '
                   'scenario the alliance plans around.'),
        'not_implied': 'Exercises announced in advance and routine border arrests are not escalation.',
    },
    'hybrid': {
        'plain': ('Russia works below the threshold of war: sabotage, spies, cyber attacks, GPS jamming and appeals to '
                  'Russian speakers, especially in Narva and Latvia.'),
        'global': ('Moscow calls Russian speakers abroad "compatriots" it may protect; it used the same language about '
                   'Georgia in 2008 and Ukraine in 2014.'),
        'not_implied': 'An arrest is serious; an unsourced claim of interference is not.',
    },
    'nato': {
        'plain': ('Germany is stationing a full brigade in Lithuania; NATO battlegroups are in all three states, and '
                  'allies police the airspace and patrol the sea.'),
        'global': ('Allied troops in the Baltics are a tripwire: an attack on them would draw in Germany, the UK, Canada '
                   'and the US at once.'),
        'not_implied': 'Exercises and rotations are routine.',
    },
}

TRIPWIRE_PLAIN = {
    'baltic_emergency': ('a national emergency declared in a Baltic state', 'governance'),
    'border_closed': ('a border with Belarus or Russia closed', 'governance'),
    'russian_diplomats_expelled_b': ('Russian diplomats expelled', 'diplomatic'),
    'baltic_airspace_violation': ('Baltic airspace violated', 'kinetic'),
    'baltic_drone_down': ('a drone shot down or crashing in a Baltic state', 'kinetic'),
    'baltic_airport_shut': ('a Baltic airport shut by balloons or drones', 'kinetic'),
    'baltic_strike': ('a drone hitting people or infrastructure in a Baltic state', 'kinetic'),
    'baltic_cable_cut': ('an undersea cable or pipeline cut', 'kinetic'),
    'tanker_seized_baltic': ('a tanker seized or detained in the Baltic Sea', 'kinetic'),
    'russian_naval_escort': ('a Russian warship escorting or confronting at sea', 'kinetic'),
    'suwalki_blockade': ('a blockade around Kaliningrad or the Suwalki Gap', 'kinetic'),
    'belarus_border_incident': ('an armed incident on the Belarus border', 'kinetic'),
    'migrant_push': ('migrants pushed across from Belarus', 'governance'),
    'baltic_sabotage_confirmed': ('Russian-backed sabotage confirmed', 'kinetic'),
    'baltic_spy_arrest': ('an arrest for spying for Russia', 'kinetic'),
    'narva_provocation': ('a Russian provocation at Narva', 'kinetic'),
    'baltic_cyber_attack': ('a Russian cyber attack on a Baltic state', 'kinetic'),
    'article4_baltics': ('a Baltic state asking for NATO Article 4 consultations', 'diplomatic'),
    'us_troop_cut_baltics': ('US troops cut in the Baltics', 'diplomatic'),
    'nato_reinforce_baltics': ('allied reinforcement of the Baltics', 'diplomatic'),
}

TRIPWIRE_MEANING = {
    'baltic_emergency': 'governance', 'border_closed': 'border', 'russian_diplomats_expelled_b': 'hybrid',
    'baltic_airspace_violation': 'airspace', 'baltic_drone_down': 'airspace', 'baltic_airport_shut': 'airspace',
    'baltic_strike': 'airspace', 'baltic_cable_cut': 'baltic_sea', 'tanker_seized_baltic': 'baltic_sea',
    'russian_naval_escort': 'baltic_sea', 'suwalki_blockade': 'border', 'belarus_border_incident': 'border',
    'migrant_push': 'border', 'baltic_sabotage_confirmed': 'hybrid', 'baltic_spy_arrest': 'hybrid',
    'narva_provocation': 'hybrid', 'baltic_cyber_attack': 'hybrid', 'article4_baltics': 'nato',
    'us_troop_cut_baltics': 'nato', 'nato_reinforce_baltics': 'nato',
}

SO_WHAT_RULES = [
    {'tripwires': ['baltic_strike'], 'weight': 8.0,
     'confirmed': ('A drone strike on people or infrastructure in a Baltic state is confirmed by 2+ outlets. Watch '
                   'for Article 4, for allies sending air defence, and for whether the drone is traced to Russia, '
                   'Belarus or Russian jamming of a Ukrainian drone.'),
     'single': 'One outlet reports a drone strike in a Baltic state; not yet corroborated.'},
    {'tripwires': ['suwalki_blockade', 'belarus_border_incident', 'narva_provocation'], 'weight': 7.5,
     'confirmed': ('A confirmed incident at the Suwalki Gap, the Belarus border or Narva. These are the places NATO '
                   'plans around; read it with any Russian or Belarusian exercise underway.')},
    {'tripwires': ['baltic_cable_cut', 'russian_naval_escort'], 'weight': 6.5,
     'confirmed': ('Baltic Sea infrastructure was hit or a Russian warship stepped in, confirmed by 2+ outlets. Watch '
                   'whether a ship is named, boarded or seized, and whether Russia escorts its tankers.')},
    {'tripwires': ['baltic_drone_down', 'baltic_airspace_violation', 'baltic_airport_shut'], 'weight': 5.0,
     'confirmed': ('Drones, balloons or jets crossed into the Baltics, confirmed by 2+ outlets. Each one is a test of '
                   'how quickly NATO acts over its own territory.')},
    {'tripwires': ['article4_baltics'], 'weight': 7.5,
     'confirmed': 'A Baltic state has asked for NATO Article 4 consultations: the alliance has to answer as a group.'},
    {'tripwires': ['baltic_sabotage_confirmed', 'baltic_cyber_attack'], 'weight': 6.0,
     'confirmed': 'Russian-backed sabotage or a cyber attack is confirmed: pressure below war, on NATO soil.'},
]
VECTOR_SO_WHAT = {
    'airspace': (3.2, 'Reporting on drones, balloons and airspace is busier than usual. '
                      + MEANINGS['airspace']['not_implied']),
    'baltic_sea': (3.2, 'Reporting on the Baltic Sea is up. ' + MEANINGS['baltic_sea']['global']),
    'border': (3.0, 'Reporting on the Belarus border and Kaliningrad is up. ' + MEANINGS['border']['not_implied']),
    'hybrid': (3.0, 'Reporting on Russian pressure inside the Baltics is up. ' + MEANINGS['hybrid']['not_implied']),
}
STANDING_SO_WHAT = [
    # Dec 23 2026 (Rachel): build for the unasked questions -- what a lit spoke means for the country, the region,
    # Europe and the world; what a drone overflight means; whether Russia has imperial aims here; how it moves the EU.
    'The unasked question: if Russia tests the Baltics below the threshold of war -- drones, cables, jamming, '
    'balloons -- where is the line that makes allies treat it as an attack?',
    'What a drone overflight means: one drone is usually spillover from Russia\'s war on Ukraine, or a drone pushed '
    'off course by jamming. Repeated drones, balloons and jets on the same border are a pattern of probing that tests '
    'how fast NATO responds and who pays for air defence.',
    'Does Russia have imperial aims here? The Kremlin denies any plan to attack NATO. It also calls the Soviet collapse '
    'a catastrophe, speaks of protecting Russian "compatriots" abroad, has put Baltic officials on wanted lists over '
    'Soviet monuments, and in 2024 briefly published, then withdrew, a plan to redraw its Baltic Sea borders. The test '
    'is whether words become acts.',
    'How it moves the EU: Baltic threat readings drive EU sanctions packages, the drone-defence plans for the eastern '
    'flank and joint defence borrowing. When Baltic incidents rise, those decisions move faster.',
    'Why the Baltics matter to everyone else: the Suwalki Gap is their only land link to NATO, and a test there '
    'is a test of Article 5 everywhere.',
]

# ── one Russia spoke per country ───────────────────────────────────────
_COUNTRIES = {
    'lithuania': ('Lithuania',
                  re.compile(r'\b(lithuania\w*|lietuv\w*|vilni\w*|kaunas|klaip[eė]d\w*|литв\w*|литовск\w*)', re.I),
                  'Inbound target: drones and balloons from Belarus, Kaliningrad next door, and the Suwalki Gap.',
                  'Lithuania guards the Suwalki Gap, the Baltics\' only land link to NATO. A lit spoke means pressure '
                  'on the alliance\'s weakest point, not only on Lithuania.'),
    'latvia': ('Latvia',
               re.compile(r'\b(latvia\w*|latvij\w*|riga\b|r[iī]ga\b|daugavpils|r[eē]zekne|латви\w*|рига\b)', re.I),
               'Inbound target: a border with Russia and Belarus, drones, and a large Russian-speaking minority.',
               'Latvia borders Russia and Belarus and has a large Russian-speaking minority. A lit spoke tests '
               'whether Moscow\'s talk of protecting "compatriots" turns into acts.'),
    'estonia': ('Estonia',
                re.compile(r'\b(estonia\w*|eesti\b|tallinn\w*|narva\b|tartu\b|эстони\w*|таллин\w*|нарва\b)', re.I),
                'Inbound target: Narva on the border, airspace violations and cuts to undersea cables.',
                'Estonia borders Russia at Narva and sits on the Gulf of Finland, Russia\'s Baltic oil route. A lit '
                'spoke tests NATO on NATO soil and puts that oil route in play.'),
}


def _country_spokes(kept):
    """The Russia and the US line for each of the three countries."""
    written = list(_russia_spokes(kept))
    try:                                   # Dec 24 2026: us_spokes.py (shared), same articles
        import us_spoke_countries
        for slug in _COUNTRIES:
            if us_spoke_countries.run(slug, kept or []):
                written.append('us:%s' % slug)
    except Exception as e:
        print('[Baltics Rhetoric] US spokes skipped: %s' % str(e)[:80])
    return written


def _russia_spokes(kept):
    """spoke:russia:<lithuania|latvia|estonia>, each gated on its own headlines."""
    try:
        from russia_front_spokes import build_spoke, write_spoke
    except ImportError:
        return []
    items = [dict(a, title=a.get('title', ''), description=a.get('_text', '')) for a in kept or []]
    written = []
    for slug, (display, rx, relationship, why) in _COUNTRIES.items():
        spoke = build_spoke(slug, display, items, rx, 'inbound_target', relationship, why,
                            source='rhetoric_tracker_baltics', version=VERSION)
        if write_spoke(spoke):
            written.append('russia:%s' % slug)
    return written


CONFIG = {
    'slug': 'baltics', 'name': 'Baltic States', 'flag': '🇱🇹🇱🇻🇪🇪', 'version': VERSION, 'facts_as_of': '2026-12-23',
    'actors': ACTORS, 'vectors': VECTORS,
    'rss_feeds': {
        'err_news': {'url': 'https://news.err.ee/rss', 'name': 'ERR News', 'language': 'en', 'max': 30},
    },
    'google_queries': [
        ('Lithuania drone Belarus', 'en-US', 'US'), ('Estonia Russia airspace OR Narva', 'en-US', 'US'),
        ('Latvia drone OR Russia border', 'en-US', 'US'), ('Baltic Sea cable damage OR "shadow fleet"', 'en-US', 'US'),
        ('Suwalki Gap OR Kaliningrad Lithuania', 'en-US', 'US'),
        ('site:lrt.lt Russia OR Belarus', 'en-US', 'US'), ('site:eng.lsm.lv Russia OR Belarus', 'en-US', 'US'),
        ('dronas Lietuva Baltarusija', 'lt', 'LT'), ('drons Latvija Krievija', 'lv', 'LV'),
        ('droon Eesti Venemaa', 'et', 'EE'), ('Прибалтика дрон OR Литва Калининград', 'ru', 'RU'),
    ],
    'gdelt_langs': (('eng', 'gdelt_en'), ('lit', 'gdelt_lt')),
    'gdelt_en': ['(Lithuania OR Latvia OR Estonia) (drone OR airspace) Russia',
                 'Baltic Sea (cable OR pipeline) damage', '(Lithuania OR Latvia) Belarus border'],
    'gdelt_lt': ['dronas Lietuva'],
    'newsapi_queries': ['Baltic drone Russia'],
    'brave_queries': ['Baltic states Russia drone cable'],
    'bluesky_target': 'baltics',
    'scrub': ['riga rd', 'rigatoni'],
    'context_terms': tuple(_BALTIC),
    'own_outlets': ('lrt', 'err news', 'err.ee', 'lsm', 'delfi', 'postimees', 'baltic times', 'the baltic times',
                    'bns', 'kauno diena', 'tvnet'),
    'own_tld': '.lt/',
    'foreign_markers': (),
    'exclusions': {
        'baltic_strike': ('anniversary', 'drill', 'exercise', 'simulation'),
        'baltic_drone_down': ('exercise', 'drill', 'training'),
        'baltic_cable_cut': ('anniversary', 'last year', 'documentary'),
        'suwalki_blockade': ('scenario', 'war game', 'wargame', 'exercise', 'could', 'would'),
        'baltic_sabotage_confirmed': ('documentary', 'film'),
    },
    'red_lines': RED_LINES, 'green_lines': GREEN_LINES,
    'meanings': MEANINGS, 'tripwire_plain': TRIPWIRE_PLAIN, 'tripwire_meaning': TRIPWIRE_MEANING,
    'actor_meaning': {'governments': 'governance', 'airspace_drones': 'airspace', 'baltic_sea': 'baltic_sea',
                      'belarus_border': 'border', 'russian_hybrid': 'hybrid', 'nato_anchor': 'nato'},
    'vector_pressure': {'governance': 'governance', 'airspace': 'kinetic', 'baltic_sea': 'kinetic',
                        'border': 'kinetic', 'hybrid': 'kinetic', 'nato': 'diplomatic'},
    'so_what_rules': SO_WHAT_RULES, 'vector_so_what': VECTOR_SO_WHAT, 'standing_so_what': STANDING_SO_WHAT,
    'quiet_so_what': ('The Baltics read quiet this cycle. What would change that: a drone strike on people or '
                      'infrastructure, a cut cable with a ship named, an incident at Narva or the Suwalki Gap, or a '
                      'request for NATO Article 4 consultations.'),
    'background': MEANINGS['border']['plain'],
    # No engine-written spokes: the wheel reads the three countries apart,
    # through _russia_spokes, never a single 'baltics' node.
    'spokes': [],
    'spoke_builder': _country_spokes,
    'hub_names': {'russia': 'Russia'},
    'fingerprints': {'baltic_strike': ['baltic_strike'], 'baltic_cable_cut': ['baltic_cable_cut'],
                     'baltic_suwalki': ['suwalki_blockade', 'belarus_border_incident']},
}

tracker = CountryRhetoricTracker(CONFIG)


def scan_baltics_rhetoric(force=False):
    return tracker.scan(force=force)


def register_baltics_rhetoric_endpoints(app, force_gate=None, start_background=True):
    tracker.register(app, force_gate=force_gate, start_background=start_background, warmup_seconds=420)
