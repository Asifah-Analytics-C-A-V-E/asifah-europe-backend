"""
rhetoric_tracker_finland.py -- Finland Rhetoric & Pressure Tracker v1.1.1
Asifah Analytics -- Europe backend -- built Dec 23 2026 (Russia-front build #4)

Runs on the shared engine (europe_rhetoric_engine.py, as Romania, the Baltics
and Bulgaria do). This file is the CONFIG. The Russia spoke is built by
russia_front_spokes.py across every Russia thread (drones, ships, sabotage,
border), not one actor's volume.

THE SO WHAT (why Finland matters)
  Local:    NATO's longest land border with Russia (1,340 km), closed since
            December 2023 and now until the end of 2028 over what Helsinki
            calls Russian-organised migration. President Alexander Stubb;
            PM Petteri Orpo's coalition faces an election on 18 April 2027.
  Regional: on 23 Dec 2026 Finnish F/A-18s shot down an object that radar
            showed crossing the eastern border. On 25 Dec Stubb said it was
            "highly likely" a Russian cruise missile; on 28 Dec Putin told
            him by phone it entered by technical fault and apologised
            (Yle, presidentti.fi, Verkkouutiset). In November a
            Russian military cargo ship (Sparta II) was hit by drones,
            likely Ukrainian, in the Gulf of Finland and drifted into Finnish
            waters. Cables and pipelines to Estonia have been cut before.
  Global:   Finnish Lapland borders the Kola Peninsula, home of Russia's
            Northern Fleet and its sea-based nuclear forces. NATO's newest
            forward land force (Sweden-led, HQ in Rovaniemi) began in June
            2026.
  The unasked question: Finland fought the Soviet Union twice in 1939-44
            and stayed out of NATO for 75 years to keep Moscow calm. Now it
            is shooting objects out of its sky. What does Russia do with a
            neighbour that no longer bends?

ACTORS (8) -> VECTORS (8)
  governance  government_president
  diplomacy   moscow_channel   (Rachel, Dec 24 2026: track Stubb's role as a go-between with Moscow)
  airspace    airspace_drones
  gulf        gulf_of_finland
  border      eastern_border
  hybrid      russian_hybrid
  arctic      arctic_lapland   (Rachel, Dec 24 2026: the Arctic is its own area, not folded into NATO)
  nato        nato_anchor

LEVEL RULES (engine + russia_front_spokes, the house rule)
  News volume alone tops out at L2. L3 needs an event confirmed by 2+
  separate outlets (engine tripwires), or, for the Russia spoke, drones or
  missiles reported by 2+ outlets or two converging threads. Cap L4.
  A drone that is Ukrainian (Russian jamming pushing it off course, or a
  Ukrainian strike on a Russian ship) still counts as spillover from Russia's
  war; the reader text says whose it was when the reporting says so.

LANGUAGES: English and Finnish (Google News + GDELT), plus Russian on Google
News for how Moscow frames it. Articles stay in their original language.

Dated facts (Dated Dec 23 2026; re-verify ~Feb 2027):
  * 23 Dec 2026: object crossed the eastern border at 11:18 and was shot down
    near Pihtipudas (Havukkamaki), central Finland, at about 11:55 by F/A-18s;
    type (drone or missile) and origin unconfirmed as of 24 Dec; Border Guard
    preliminary investigation, contacted Russia's border service; Defence
    Forces: "no military threat to Finland"; Stubb: "War is being waged close
    to our borders" (Yle, Euronews, UNN, Xinhua, 23-24 Dec 2026).
  * 25 Dec 2026: Stubb: the object was "highly likely" a Russian cruise
    missile; Finland summoned Russia's ambassador; a second airspace
    violation reported days later (Yle, Reuters, BBC, France 24).
  * 28 Dec 2026: Putin phoned Stubb (at Putin's initiative), said the missile
    entered Finland by technical fault and apologised; Stubb asked for a full
    explanation (presidentti.fi, Yle, Verkkouutiset, 28-29 Dec 2026).
  * 26 Nov 2026: border closure extended from 1 Dec 2026 to 31 Dec 2028
    (The Moscow Times).
  * 21 Nov 2026: Sparta II hit by drones west of Gogland; Finland said Ukraine
    likely did it; Orpo: "War is spilling over into our immediate vicinity"
    (Al Jazeera, 22 Nov 2026). A Russian helicopter entered Finnish airspace
    the same day (Finnish MoD).
  * 16 Dec 2026: Border Guard buying counter-drone systems for the eastern
    border and coast, EUR 76m first phase (Euronews).
  * NATO Forward Land Forces Finland began 6 Jun 2026, Sweden-led, staff in
    Rovaniemi; first drill with Finnish troops (Lapland Steel) Dec 2026.
  * Election: 18 Apr 2027.
  * Four of the eleven new US Coast Guard Arctic Security Cutters are being
    built in Finland (Rauma, Helsinki), first deliveries due 2028 (gCaptain).
  * 27 Oct 2026: Stubb and Norway's PM Jonas Gahr Store phoned Putin together
    for about 90 minutes, as leaders of their own countries, not for the EU;
    prepared with Ukraine after an Oslo meeting with Zelensky on 20 Oct and
    tied to the Abu Dhabi talks; topics included energy strikes, food
    security and the Baltic and High North (Office of the President, Yle,
    27-28 Oct 2026). Peskov: "If he can make a constructive contribution,
    this can be evaluated positively" (Ara, 27 Oct). Kremlin said the
    leaders agreed to keep phone contact (Yle, 28 Oct). Denmark's Frederiksen
    ("very skeptical") and Sweden's Kristersson ("quite low" expectations)
    objected that it was not coordinated with other Europeans (Ara, Yle).
  * 11 Nov 2026: Stubb to FAZ: Putin is "very perceptive, very analytical,
    very well prepared" (European Pravda). 17 Nov: urged Europeans to talk
    to Putin directly rather than leave it to Washington (FT, via Kyiv Post).
  * 14 Dec 2026: Stubb at the G20: "Russia is losing badly"; doubts Putin is
    ready for peace (Kyiv Post / Fox News). No second Stubb-Putin call found
    as of 24 Dec 2026.
  * Russia reports a record of more than 44 million tonnes on the Northern Sea
    Route in 2026 (TASS citing the Russian government, 23 Dec 2026).

Asifah does not make its own predictions. This tracker reads what open
sources report, to help inform geopolitical analysts.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re

from europe_rhetoric_engine import CountryRhetoricTracker

VERSION = '1.1.1'

_FI_CONTEXT = ['finland', 'finnish', 'finns', 'helsinki', 'lapland', 'rovaniemi', 'kouvola', 'kotka', 'loviisa',
               'porvoo', 'virolahti', 'imatra', 'lappeenranta', 'vaalimaa', 'pihtipudas', 'gulf of finland', 'stubb',
               'orpo', 'hakkanen', 'suomi', 'suomen', 'suomessa', 'itaraja', 'rajavartiolaitos', 'puolustusvoimat',
               'финляндия', 'финляндии', 'финский', 'финского', 'хельсинки', 'финский залив']
_RUSSIA = ['russia', 'russian', 'kremlin', 'moscow', 'putin', 'gru', 'venaja', 'venajan', 'venalainen', 'venalaiset',
           'россия', 'российский', 'кремль', 'москва', 'путин']

ACTORS = {
    'government_president': {
        'name': 'President & Government', 'flag': '🇫🇮', 'icon': '🏛️', 'vector': 'governance',
        'role': 'President Alexander Stubb (foreign and security policy with the government), PM Petteri Orpo\'s '
                'coalition, Defence Minister Antti Hakkanen, the Eduskunta; election 18 April 2027',
        'baseline': 6,
        'keywords': ['alexander stubb', 'president stubb', 'petteri orpo', 'prime minister orpo', 'antti hakkanen',
                     'defence minister hakkanen', 'elina valtonen', 'finnish government', 'eduskunta',
                     'finnish parliament', 'tasavallan presidentti', 'paaministeri orpo', 'hallitus'],
        'requires_any': _FI_CONTEXT,
        'tripwires': [
            # Dec 27 2026, the ripple sets the level (leader_exit.py).
            ('government_falls_fi', 2, ['finnish government collapses', 'orpo government resigns', 'hallitus kaatui']),
            ('russian_diplomats_expelled_fi', 2, ['finland expels russian diplomats', 'russian diplomat expelled from finland',
                                                  'persona non grata']),
            ('ambassador_summoned_fi', 1, ['summons russian ambassador', 'russian ambassador summoned',
                                           'venajan suurlahettilas kutsuttiin']),
        ],
    },
    'moscow_channel': {
        'name': 'Stubb\'s Channel to Moscow', 'flag': '☎️', 'icon': '🕊️', 'vector': 'diplomacy',
        'role': 'President Stubb as a go-between with the Kremlin: his calls with Putin (the first with Norway\'s PM '
                'Jonas Gahr Store, 27 Oct 2026), his place in the US-Ukraine-Russia talks, and how Kyiv, Moscow and other '
                'Europeans react',
        'baseline': 4,
        'keywords': ['call with putin', 'spoke with putin', 'talked to putin', 'phone call with putin', 'conversation with putin',
                     'stubb putin', 'putin stubb', 'kremlin', 'peskov', 'peace talks', 'peace negotiations', 'abu dhabi',
                     'mediator', 'mediate', 'go-between', 'envoy', 'direct talks', 'gahr store', 'witkoff',
                     'puhelu putinin', 'keskusteli putinin', 'putinin kanssa', 'stubb ja putin', 'puhelinkeskustelu', 'rauhanneuvottelu', 'valittaja',
                     'путин', 'переговоры', 'посредник', 'песков'],
        'requires_any': ['stubb', 'стубб', 'president of finland', 'finnish president', 'tasavallan presidentti'],
        'tripwires': [
            ('stubb_putin_call', 2, ['stubb spoke with putin', 'stubb and putin spoke', 'stubb held a call with putin',
                                     'call between stubb and putin', 'finnish president spoke with putin', 'finnish president held a call with putin',
                                     'stubb held talks with putin', 'store held a call with putin', 'støre held a call with putin', 'stubb and store held a call with putin',
                                     'keskusteli putinin kanssa', 'stubb ja putin', 'стубб и путин', 'стубб провел разговор']),
            ('stubb_named_mediator', 2, ['stubb as mediator', 'stubb as a mediator', 'stubb to mediate', 'stubb named envoy',
                                         'stubb as eu envoy', 'european envoy to moscow', 'stubb valittajaksi']),
            ('kremlin_rebuffs_stubb', 2, ['kremlin rejects stubb', 'kremlin dismisses stubb', 'moscow rejects finnish mediation',
                                          'peskov criticised stubb', 'peskov criticized stubb']),
            ('europe_objects_stubb', 1, ['criticised stubb', 'criticized stubb', 'not coordinated with other europeans',
                                         'skeptical of stubb', 'nordic criticism of stubb']),
        ],
    },
    'airspace_drones': {
        'name': 'Drones & Objects over Finland', 'flag': '🛩️', 'icon': '🛩️', 'vector': 'airspace',
        'role': 'Drones and other objects crossing the eastern border or straying in from Ukrainian strikes on Russian '
                'ports, Russian aircraft and helicopters in Finnish airspace, F/A-18 and F-35 scrambles and shoot-downs',
        'baseline': 6,
        'keywords': ['drone', 'drones', 'drooni', 'droonit', 'lennokki', 'unmanned aircraft', 'aerial object', 'missile',
                     'ohjus', 'airspace', 'ilmatila', 'ilmatilaloukkaus', 'f/a-18', 'hornet', 'f-35', 'scrambled',
                     'shot down', 'ammuttiin alas', 'helicopter', 'no-fly zone'],
        'requires_any': _FI_CONTEXT,
        'tripwires': [
            ('airspace_violation_fi', 2, ['violated finnish airspace', 'entered finnish airspace', 'airspace violation',
                                          'ilmatilaloukkaus', 'loukkasi suomen ilmatilaa']),
            ('drone_down_fi', 3, ['drone crashed in finland', 'drone found in finland', 'drone fell in', 'drones fell in eastern finland',
                                  'drone found on the shore', 'drooni putosi', 'drooni loytyi']),
            ('shot_down_fi', 3, ['finland shot down', 'finnish air force shot down', 'shot down an unmanned object',
                                 'shot down a suspected drone', 'object shot down over finland', 'ammuttiin alas']),
            ('strike_on_finnish_soil', 4, ['drone hit a building in finland', 'injured in finland by a drone', 'explosion in finland drone',
                                           'missile hit finland', 'struck finnish territory']),
        ],
    },
    'gulf_of_finland': {
        'name': 'Gulf of Finland & the Baltic Sea', 'flag': '🌊', 'icon': '⚓', 'vector': 'gulf',
        'role': 'Russian oil exports from Primorsk and Ust-Luga, shadow-fleet tankers, undersea cables and pipelines to '
                'Estonia (Estlink, Balticconnector), ships hit by drones, GPS jamming, the Finnish navy and Border Guard',
        'baseline': 6,
        'keywords': ['gulf of finland', 'suomenlahti', 'baltic sea', 'itameri', 'shadow fleet', 'varjolaivasto', 'tanker',
                     'cargo ship', 'estlink', 'balticconnector', 'undersea cable', 'subsea cable', 'cable damage',
                     'anchor', 'gogland', 'primorsk', 'ust-luga', 'gps jamming', 'eagle s', 'sparta ii',
                     'финский залив', 'теневой флот'],
        'requires_any': _FI_CONTEXT,
        'tripwires': [
            ('cable_cut_fi', 3, ['cable damaged in the gulf of finland', 'estlink damaged', 'balticconnector damaged',
                                 'cable between finland and estonia', 'kaapeli vaurioitui', 'cable cut']),
            ('ship_struck_gulf', 3, ['ship hit by drones in the gulf of finland', 'drifted into finnish waters',
                                     'struck in the gulf of finland', 'drone attack in the gulf of finland']),
            ('tanker_seized_fi', 2, ['finland seized the tanker', 'finnish authorities detained', 'boarded the tanker',
                                     'took control of the vessel']),
            ('russian_naval_escort', 3, ['russian warship escort', 'russian navy escorting tankers', 'naval escort for tankers']),
        ],
    },
    'eastern_border': {
        'name': 'The Eastern Border', 'flag': '🚧', 'icon': '🚧', 'vector': 'border',
        'role': 'The 1,340 km land border with Russia, closed since December 2023 and until the end of 2028; migrants '
                'Helsinki says Russia sends; the border fence; Russian forces rebuilt across the border (Leningrad '
                'Military District)',
        'baseline': 6,
        'keywords': ['eastern border', 'itaraja', 'border closure', 'border crossing', 'raja-asema', 'border guard',
                     'rajavartiolaitos', 'asylum seekers', 'migrants', 'instrumentalised', 'border fence', 'rajaaita',
                     'leningrad military district', 'vaalimaa', 'nuijamaa', 'salla', 'raja'],
        'requires_any': _FI_CONTEXT,
        'tripwires': [
            ('migrant_push_fi', 2, ['migrants at the finnish border', 'asylum seekers arrive at the border', 'pushed migrants toward finland']),
            ('border_incident_fi', 3, ['crossed the border into finland', 'russian soldiers crossed', 'shots at the border',
                                       'border incident with russia', 'rajaloukkaus']),
            ('russian_buildup_fi', 2, ['russian troops near the finnish border', 'new russian base near finland',
                                       'military buildup near finland', 'leningrad military district']),
        ],
    },
    'russian_hybrid': {
        'name': 'Russia inside Finland', 'flag': '🇷🇺', 'icon': '🕵️', 'vector': 'hybrid',
        'role': 'Sabotage, spying, cyber attacks, GPS interference, disinformation; the Finnish Security and Intelligence '
                'Service (Supo)',
        'baseline': 6,
        'keywords': ['sabotage', 'sabotoi', 'espionage', 'vakoilu', 'spy', 'cyber attack', 'kyberhyokkays', 'disinformation',
                     'supo', 'security intelligence service', 'hybrid', 'hybridivaikuttaminen', 'gps interference', 'arson'],
        'requires_any': _RUSSIA,
        'tripwires': [
            ('sabotage_foiled_fi', 3, ['foiled sabotage', 'sabotage plot', 'sabotage suspected']),
            ('sabotage_carried_out_fi', 4, ['sabotage caused', 'russian-linked arson', 'sabotage confirmed']),
            ('spy_arrest_fi', 2, ['arrested for spying for russia', 'charged with espionage', 'vakoilusta']),
            ('cyber_attack_fi', 3, ['cyber attack on finnish', 'russian hackers finland', 'kyberhyokkays']),
        ],
    },
    'arctic_lapland': {
        'name': 'The Arctic: Lapland, Kola & the Sea Routes', 'flag': '🧊', 'icon': '🧊', 'vector': 'arctic',
        'role': 'Finnish Lapland next to the Kola Peninsula, home of Russia\'s Northern Fleet and its sea-based nuclear '
                'forces; NATO\'s forward land force (Sweden-led, staff in Rovaniemi); Russia\'s Northern Sea Route; Finland\'s '
                'icebreaker yards, now building cutters for the US Coast Guard',
        'baseline': 6,
        'keywords': ['arctic', 'arktinen', 'arktis', 'lapland', 'lappi', 'rovaniemi', 'kola', 'kola peninsula', 'murmansk',
                     'northern fleet', 'severomorsk', 'pechenga', 'salla', 'ivalo', 'kuusamo', 'icebreaker', 'jaanmurtaja',
                     'arctic security cutter', 'northern sea route', 'koillisvayla', 'forward land forces', 'boden',
                     'barents', 'high north', 'арктика', 'кольский', 'северный флот', 'севморпуть'],
        'requires_any': _FI_CONTEXT,
        'tripwires': [
            ('kola_buildup', 2, ['troops near lapland', 'new russian base near finland', 'buildup on the kola peninsula',
                                 'russian forces near salla', 'russia reinforces kola']),
            ('arctic_incident_fi', 3, ['incident in lapland', 'russian aircraft over lapland', 'drone over lapland',
                                      'airspace violation in lapland']),
            ('flf_reinforced', 1, ['forward land forces finland expands', 'allied troops to lapland', 'nato force in lapland grows']),
        ],
    },
    'nato_anchor': {
        'name': 'NATO & the US', 'flag': '🛡️', 'icon': '🤝', 'vector': 'nato',
        'role': 'The US defence cooperation agreement, allied air defence, Article 4; Finland\'s own wartime army '
                '(the Arctic land force sits in the Arctic area)',
        'baseline': 6,
        'keywords': ['nato', 'article 4', 'dca', 'defence cooperation agreement', 'us troops', 'eastern flank',
                     'eastern flank watch', 'puolustusvoimat', 'defence forces', 'conscription', 'reservists', 'f-35'],
        'requires_any': _FI_CONTEXT,
        'tripwires': [
            ('article4_fi', 3, ['finland requests article 4', 'article 4 consultations', 'invokes article 4']),
            ('nato_reinforcement_fi', 1, ['nato reinforces finland', 'allied air defence to finland', 'additional nato troops in finland']),
            ('us_presence_cut_fi', 2, ['us troops withdraw from finland', 'reduce us presence in finland']),
        ],
    },
}

VECTORS = {
    'governance': {'name': 'President & Government', 'plain': 'the president, the government and Parliament',
                   'actors': ['government_president']},
    'diplomacy': {'name': 'Stubb\'s Channel to Moscow', 'plain': 'President Stubb\'s talks with Putin and the peace process',
                  'actors': ['moscow_channel']},
    'airspace': {'name': 'Drones & Objects over Finland', 'plain': 'drones, objects and aircraft in Finnish airspace',
                 'actors': ['airspace_drones']},
    'gulf': {'name': 'Gulf of Finland & the Baltic Sea', 'plain': 'ships, tankers, cables and pipelines off the coast',
             'actors': ['gulf_of_finland']},
    'border': {'name': 'The Eastern Border', 'plain': 'the closed land border and the Russian forces behind it',
               'actors': ['eastern_border']},
    'hybrid': {'name': 'Russia inside Finland', 'plain': 'sabotage, spying, cyber attacks and interference',
               'actors': ['russian_hybrid']},
    'arctic': {'name': 'The Arctic: Lapland, Kola & the Sea Routes', 'plain': 'Lapland, the Kola Peninsula and Arctic shipping',
               'actors': ['arctic_lapland']},
    'nato': {'name': 'NATO & the US', 'plain': 'the US agreement, allied air defence and Article 4', 'actors': ['nato_anchor']},
}

RED_LINES = [
    {'id': 'soil_strike', 'label': 'A drone or missile hits people or buildings in Finland',
     'tripwires': ['strike_on_finnish_soil'],
     'why': ('On 23 December 2026 Finland shot down an object that crossed its eastern border; the Air Force commander '
             'believes it was the first time Finland fired on a hostile target inside its borders since the Second World '
             'War. A strike that hurts people would put the question of who launched it, and NATO\'s answer, front and centre.')},
    {'id': 'shootdown', 'label': 'Finland shoots down an object from the east',
     'tripwires': ['shot_down_fi'],
     'why': ('One shoot-down can be an accident of Russia\'s war. A pattern is pressure. Moscow called the 23 December '
             'missile a technical fault (28 December 2026). Watch for a second object and whether Finland asks for '
             'NATO consultations.')},
    {'id': 'cables', 'label': 'Undersea cables or pipelines in the Gulf of Finland are cut',
     'tripwires': ['cable_cut_fi'],
     'why': ('Balticconnector (2023) and Estlink 2 (2024) were damaged by ships dragging anchors. Another cut hits power '
             'and gas links between Finland and Estonia.')},
    {'id': 'border', 'label': 'An armed incident on the land border', 'tripwires': ['border_incident_fi'],
     'why': 'The border is closed and fenced. Soldiers crossing it or shots fired would be a new kind of pressure.'},
    {'id': 'article4', 'label': 'Finland asks for NATO Article 4 consultations', 'tripwires': ['article4_fi'],
     'why': 'Article 4 is the formal step before any collective response. Estonia used it in September 2025.'},
]
GREEN_LINES = [
    {'id': 'reinforcement', 'label': 'More allied forces or air defence for Finland', 'tripwires': ['nato_reinforcement_fi'],
     'why': 'NATO\'s forward land force in Finland has about 350 troops and aims for 600; growth shows allies backing the border.'},
]

MEANINGS = {
    'governance': {
        'plain': ('President Alexander Stubb leads foreign and security policy with the government of PM Petteri Orpo. '
                  'The next parliamentary election is on 18 April 2027.'),
        'not_implied': 'Coalition rows over the budget are ordinary Finnish politics; Finland\'s line on Russia is shared across parties.',
    },
    'diplomacy': {
        'plain': ('President Stubb is one of the few European leaders talking to Putin directly. On 27 October 2026 he and '
                  'Norway\'s prime minister phoned Putin for about 90 minutes, prepared with Ukraine and tied to the '
                  'US-Ukraine-Russia talks in Abu Dhabi. The Kremlin said the leaders agreed to keep in touch.'),
        'global': ('A Finnish channel to Moscow matters because Finland is a NATO front-line state that Moscow used to call '
                   'hostile, and Stubb is close to Washington and Kyiv. It also splits Europe: Denmark and Sweden objected '
                   'that the October call was not coordinated with other Europeans. Watch whether a second call comes, '
                   'whether Stubb gets a formal European role, and whether Moscow uses the channel to talk past Kyiv.'),
        'not_implied': ('Talking to Putin is not a softer Finnish line: Stubb says Russia is losing badly, backs Ukraine, '
                        'and Finland "never talks about Ukraine over Ukraine\'s head".'),
    },
    'airspace': {
        'plain': ('Drones have strayed into Finland from Ukrainian strikes on Russian Baltic ports, some pushed off course by '
                  'Russian jamming, and a Russian helicopter entered Finnish airspace in November 2026. On 23 December 2026 '
                  'Finnish jets shot down an object that radar showed crossing the eastern border.'),
        'global': ('Each object tests how NATO treats its airspace: shoot down, or track and protest. Finland now shoots. '
                   'On 25 December President Stubb said it was highly likely a Russian cruise missile. On 28 December Putin '
                   'told Stubb that it entered Finland by a technical fault, and apologised.'),
        'not_implied': 'An air alert or a no-fly zone during a Ukrainian strike on a Russian port is routine.',
    },
    'gulf': {
        'plain': ('Russia\'s Baltic oil exports leave Primorsk and Ust-Luga through the Gulf of Finland, much of it on '
                  'shadow-fleet tankers. In November 2026 a Russian military cargo ship was hit by drones there, likely '
                  'Ukrainian, and drifted into Finnish waters.'),
        'global': ('The Gulf is Russia\'s main Baltic oil route and a war zone at sea. A seizure, a cable cut or a Russian '
                   'naval escort here moves oil, insurance and NATO\'s Baltic patrols.'),
        'not_implied': 'Tankers passing or navy patrols are routine.',
    },
    'border': {
        'plain': ('Finland closed its 1,340 km land border with Russia in December 2023, saying Moscow was sending migrants '
                  'to the crossings, and has extended the closure to the end of 2028. A fence is going up along the most '
                  'used stretches.'),
        'global': ('It is the EU\'s longest land border with Russia. In 2024 Russia re-created its Leningrad Military District, '
                   'citing Finland\'s NATO membership.'),
        'not_implied': 'Closure extensions are expected; they are not a new escalation.',
    },
    'hybrid': {
        'plain': ('Finland\'s Security and Intelligence Service (Supo) has warned of Russian spying, cyber attacks and '
                  'sabotage. A tanker linked to Russia\'s shadow fleet, the Eagle S, was seized after the Estlink 2 cable '
                  'was cut in December 2024.'),
        'not_implied': 'A warning in an annual report is not an attack.',
    },
    'arctic': {
        'plain': ('Finnish Lapland borders the Kola Peninsula, home of Russia\'s Northern Fleet and its sea-based nuclear '
                  'forces. NATO\'s forward land force for Finland, led by Sweden from Boden with staff in Rovaniemi, began in '
                  'June 2026 and first drilled with Finnish troops in Lapland in December.'),
        'global': ('The Arctic is the Suez backup on the chokepoint wheel: Russia reports record cargo on its Northern Sea '
                   'Route in 2026, and Finland\'s yards are building four of the US Coast Guard\'s eleven new Arctic cutters. '
                   'Lapland is where NATO\'s land frontier meets Russia\'s nuclear bastion.'),
        'not_implied': 'Arctic exercises and routine Russian drills on Kola are not escalation.',
    },
    'nato': {
        'plain': ('Finland joined NATO in 2023 and has a defence cooperation agreement with the US. It keeps one of Europe\'s '
                  'largest wartime armies through conscription.'),
        'global': 'Finland\'s border is half of NATO\'s land frontier with Russia.',
        'not_implied': 'Exercises and routine rotations are not escalation.',
    },
}

TRIPWIRE_PLAIN = {
    'government_falls_fi': ('the government collapsing', 'governance'),
    'stubb_putin_call': ('President Stubb speaking with Putin', 'diplomatic'),
    'stubb_named_mediator': ('Stubb being named a mediator or envoy to Moscow', 'diplomatic'),
    'kremlin_rebuffs_stubb': ('the Kremlin rejecting Stubb\'s channel', 'diplomatic'),
    'europe_objects_stubb': ('other Europeans objecting to Stubb\'s talks', 'diplomatic'),
    'russian_diplomats_expelled_fi': ('Russian diplomats being expelled', 'diplomatic'),
    'ambassador_summoned_fi': ('the Russian ambassador being summoned', 'diplomatic'),
    'airspace_violation_fi': ('an aircraft or drone entering Finnish airspace', 'kinetic'),
    'drone_down_fi': ('a drone coming down in Finland', 'kinetic'),
    'shot_down_fi': ('Finland shooting down an object', 'kinetic'),
    'strike_on_finnish_soil': ('a drone or missile hitting people or buildings in Finland', 'kinetic'),
    'cable_cut_fi': ('an undersea cable or pipeline being cut', 'kinetic'),
    'ship_struck_gulf': ('a ship hit by drones in the Gulf of Finland', 'kinetic'),
    'tanker_seized_fi': ('Finland seizing or boarding a tanker', 'diplomatic'),
    'russian_naval_escort': ('Russian warships escorting tankers', 'kinetic'),
    'migrant_push_fi': ('migrants pushed toward the border', 'kinetic'),
    'border_incident_fi': ('an armed incident on the land border', 'kinetic'),
    'russian_buildup_fi': ('Russian forces building up near Finland', 'kinetic'),
    'sabotage_foiled_fi': ('sabotage plots being foiled', 'kinetic'),
    'sabotage_carried_out_fi': ('Russian-linked sabotage carried out in Finland', 'kinetic'),
    'spy_arrest_fi': ('arrests for spying for Russia', 'kinetic'),
    'cyber_attack_fi': ('a Russian cyber attack on Finnish systems', 'kinetic'),
    'article4_fi': ('Finland asking for NATO Article 4 consultations', 'diplomatic'),
    'nato_reinforcement_fi': ('more allied forces for Finland', 'diplomatic'),
    'us_presence_cut_fi': ('US forces being cut in Finland', 'diplomatic'),
    'kola_buildup': ('Russian forces building up on the Kola Peninsula near Lapland', 'kinetic'),
    'arctic_incident_fi': ('an incident over or in Lapland', 'kinetic'),
    'flf_reinforced': ('more allied troops for the Arctic land force', 'diplomatic'),
}

TRIPWIRE_MEANING = {
    'government_falls_fi': 'governance', 'stubb_putin_call': 'diplomacy', 'stubb_named_mediator': 'diplomacy',
    'kremlin_rebuffs_stubb': 'diplomacy', 'europe_objects_stubb': 'diplomacy', 'russian_diplomats_expelled_fi': 'hybrid', 'ambassador_summoned_fi': 'airspace',
    'airspace_violation_fi': 'airspace', 'drone_down_fi': 'airspace', 'shot_down_fi': 'airspace',
    'strike_on_finnish_soil': 'airspace', 'cable_cut_fi': 'gulf', 'ship_struck_gulf': 'gulf', 'tanker_seized_fi': 'gulf',
    'russian_naval_escort': 'gulf', 'migrant_push_fi': 'border', 'border_incident_fi': 'border',
    'russian_buildup_fi': 'border', 'sabotage_foiled_fi': 'hybrid', 'sabotage_carried_out_fi': 'hybrid',
    'spy_arrest_fi': 'hybrid', 'cyber_attack_fi': 'hybrid', 'article4_fi': 'nato', 'nato_reinforcement_fi': 'nato',
    'us_presence_cut_fi': 'nato', 'kola_buildup': 'arctic', 'arctic_incident_fi': 'arctic', 'flf_reinforced': 'arctic',
}

SO_WHAT_RULES = [
    {'tripwires': ['strike_on_finnish_soil'], 'weight': 8.0,
     'confirmed': ('A drone or missile has hit people or buildings in Finland, confirmed by 2+ outlets. Watch who '
                   'officials say launched it, whether Finland asks for NATO Article 4 consultations, and allied air defence.'),
     'single': 'One outlet reports a strike on Finnish soil; not yet corroborated.'},
    {'tripwires': ['shot_down_fi'], 'weight': 7.0,
     'confirmed': ('Finland has shot down an object, confirmed by 2+ outlets. The question is what it was and who '
                   'launched it; until officials say, read it as spillover from Russia\'s war, not as an attack.')},
    {'tripwires': ['cable_cut_fi', 'russian_naval_escort'], 'weight': 6.5,
     'confirmed': ('A cable or pipeline in the Gulf of Finland is cut, or Russian warships are escorting tankers, '
                   'confirmed by 2+ outlets. The Gulf is Russia\'s main Baltic oil route; watch insurance and NATO\'s Baltic patrols.')},
    {'tripwires': ['border_incident_fi'], 'weight': 7.0,
     'confirmed': 'An armed incident on the closed land border is confirmed: a new kind of pressure on NATO\'s longest border with Russia.'},
    {'tripwires': ['sabotage_carried_out_fi', 'sabotage_foiled_fi', 'cyber_attack_fi'], 'weight': 6.0,
     'confirmed': ('Russian-linked sabotage or a cyber attack in Finland is confirmed. Read it with the airspace and the '
                   'Gulf: pressure on several fronts at once is a campaign, not an accident.')},
    {'tripwires': ['stubb_putin_call', 'stubb_named_mediator'], 'weight': 5.0,
     'confirmed': ('President Stubb has spoken with Putin again, or been given a formal role with Moscow, confirmed by 2+ '
                   'outlets. Finland is one of the few European channels to the Kremlin. Watch whether Kyiv and Washington '
                   'say it was coordinated with them, and whether other Europeans back it or object, as Denmark and Sweden '
                   'did in October 2026.'),
     'single': 'One outlet reports new Stubb-Putin contact; not yet corroborated.'},
    {'tripwires': ['article4_fi'], 'weight': 7.5,
     'confirmed': 'Finland has asked for NATO Article 4 consultations: the alliance now has to answer as a group.'},
]
VECTOR_SO_WHAT = {
    'airspace': (3.2, 'Reporting on drones and objects over Finland is busier than usual. ' + MEANINGS['airspace']['not_implied']),
    'gulf': (3.2, 'Reporting on the Gulf of Finland is up. ' + MEANINGS['gulf']['global']),
    'border': (3.0, 'Reporting on the eastern border is up. ' + MEANINGS['border']['not_implied']),
    'arctic': (3.0, 'Reporting on Lapland and the Arctic is up. ' + MEANINGS['arctic']['global']),
    'diplomacy': (2.8, 'Reporting on Stubb and the Kremlin is up. ' + MEANINGS['diplomacy']['not_implied']),
}
STANDING_SO_WHAT = [
    'What the 23 December 2026 shoot-down means: the Air Force commander believes it was the first time Finland fired on '
    'a hostile target inside its borders since the Second World War. On 25 December Stubb said it '
    'was highly likely a Russian cruise missile. On 28 December Putin told him it entered by a technical fault, and '
    'apologised.',
    'Does Russia have imperial aims in Finland? Russia ruled Finland from 1809 to 1917 and took Karelia in the wars of '
    '1939-44. Moscow claims no Finnish land today, but it re-created its Leningrad Military District in 2024, citing '
    'Finland joining NATO.',
    'Why Finland talks to Moscow: President Stubb phoned Putin on 27 October 2026 with Norway\'s prime minister, '
    'prepared with Ukraine. A NATO front-line neighbour as a go-between gives Europe a voice in the peace talks, but '
    'Denmark and Sweden objected that it was not coordinated, and Moscow may try to use it to talk past Kyiv.',
    'Why Finland matters to everyone else: its border is half of NATO\'s land frontier with Russia, the Gulf of Finland is '
    'Russia\'s main Baltic oil route, and Lapland faces the Kola Peninsula, home of Russia\'s Northern Fleet and its '
    'sea-based nuclear forces.',
]

_FI_SPOKE_RX = re.compile(
    r'\b(finland\w*|finnish|helsinki|lapland|suom\w*|финлянд\w*|хельсинк\w*|gulf of finland)', re.I)
_FI_WHY = ('Finland shot down an object crossing its eastern border on 23 December 2026, and the Gulf of Finland is '
           'Russia\'s main Baltic oil route, where drones now hit ships.')
_FI_RELATIONSHIP = ('Inbound target on NATO\'s longest border with Russia: objects crossing into Finnish airspace, a war at '
                    'sea in the Gulf of Finland, a land border closed over migrants Helsinki says Moscow sends, and the '
                    'Kola Peninsula next door.')


def _russia_spoke(kept):
    """spoke:russia:finland across every Russia thread, with the house gate."""
    try:
        from russia_front_spokes import build_spoke, write_spoke
    except ImportError:
        return []
    items = [dict(a, title=a.get('title', ''), description=a.get('_text', '')) for a in kept or []]
    spoke = build_spoke('finland', 'Finland', items, _FI_SPOKE_RX, 'inbound_target',
                        _FI_RELATIONSHIP, _FI_WHY, source='rhetoric_tracker_finland', version=VERSION)
    return ['russia'] if write_spoke(spoke) else []


CONFIG = {
    'slug': 'finland', 'name': 'Finland', 'flag': '🇫🇮', 'version': VERSION, 'facts_as_of': '2026-12-24',
    'actors': ACTORS, 'vectors': VECTORS,
    'rss_feeds': {
        'yle_news': {'url': 'https://feeds.yle.fi/uutiset/v1/recent.rss?publisherIds=YLE_NEWS', 'name': 'Yle News',
                     'language': 'en', 'max': 30},
    },
    'google_queries': [
        ('Finland Russia', 'en-US', 'US'), ('Finland drone OR airspace OR "shot down"', 'en-US', 'US'),
        ('Gulf of Finland ship OR tanker OR cable', 'en-US', 'US'), ('Finland border Russia migrants OR closure', 'en-US', 'US'),
        ('Finland NATO Rovaniemi OR "forward land forces"', 'en-US', 'US'),
        ('Lapland OR Kola Finland Arctic Russia', 'en-US', 'US'),
        ('Stubb Putin OR Kremlin OR "peace talks"', 'en-US', 'US'),
        ('site:yle.fi Russia OR drone OR border', 'en-US', 'US'),
        ('Suomi Venäjä drooni', 'fi', 'FI'), ('itäraja Venäjä', 'fi', 'FI'), ('Suomenlahti alus', 'fi', 'FI'), ('Stubb Putin', 'fi', 'FI'),
        ('Финляндия', 'ru', 'RU'), ('Стубб Путин', 'ru', 'RU'),
    ],
    'gdelt_langs': (('eng', 'gdelt_en'), ('fin', 'gdelt_fi')),
    'gdelt_en': ['Finland Russia (drone OR airspace OR border)', '"Gulf of Finland" (ship OR tanker OR cable)',
                 'Finland (sabotage OR espionage) Russia'],
    'gdelt_fi': ['Suomi Venäjä', 'itäraja OR drooni'],
    'newsapi_queries': ['Finland Russia'],
    'brave_queries': ['Finland Russia drone border Gulf of Finland'],
    'bluesky_target': 'finland',
    'scrub': ['finland, minnesota', 'finlandia university'],
    'context_terms': tuple(_FI_CONTEXT),
    'own_outlets': ('yle', 'helsingin sanomat', 'hs.fi', 'ilta-sanomat', 'iltalehti', 'mtv uutiset', 'kauppalehti',
                    'hufvudstadsbladet', 'stt'),
    'own_tld': '.fi/',
    'foreign_markers': ('finland, minnesota',),
    'exclusions': {
        'strike_on_finnish_soil': ('exercise', 'drill', 'simulation'),
        'shot_down_fi': ('exercise', 'drill', 'training'),
        'sabotage_carried_out_fi': ('documentary', 'anniversary'),
        'stubb_named_mediator': ('dismisses', 'rejects', 'denies', 'not a mediator', 'rules out'),
        'government_falls_fi': ('survives', 'survived', 'confidence vote passed'),
    },
    'red_lines': RED_LINES, 'green_lines': GREEN_LINES,
    'meanings': MEANINGS, 'tripwire_plain': TRIPWIRE_PLAIN, 'tripwire_meaning': TRIPWIRE_MEANING,
    'actor_meaning': {'government_president': 'governance', 'moscow_channel': 'diplomacy', 'airspace_drones': 'airspace', 'gulf_of_finland': 'gulf',
                      'eastern_border': 'border', 'russian_hybrid': 'hybrid', 'arctic_lapland': 'arctic',
                      'nato_anchor': 'nato'},
    'vector_pressure': {'governance': 'governance', 'diplomacy': 'diplomatic', 'airspace': 'kinetic', 'gulf': 'kinetic', 'border': 'kinetic',
                        'hybrid': 'kinetic', 'arctic': 'kinetic', 'nato': 'diplomatic'},
    'so_what_rules': SO_WHAT_RULES, 'vector_so_what': VECTOR_SO_WHAT, 'standing_so_what': STANDING_SO_WHAT,
    'quiet_so_what': ('Finland reads quiet this cycle. What would change that: another object shot down, a cable cut in '
                      'the Gulf of Finland, an incident on the land border, or a request for NATO Article 4 consultations.'),
    'background': MEANINGS['airspace']['plain'],
    'spokes': [
        ('us', 'nato_anchor', 'guarantor_ally',
         'A defence cooperation agreement with the US, and Finnish yards building US Coast Guard Arctic cutters, make '
         'Finland the alliance\'s northern anchor on Russia\'s border.'),
    ],
    'spoke_builder': _russia_spoke,
    'hub_names': {'us': 'US', 'russia': 'Russia'},
    'fingerprints': {'finland_shootdown': ['shot_down_fi', 'strike_on_finnish_soil'],
                     'finland_gulf': ['cable_cut_fi', 'ship_struck_gulf', 'russian_naval_escort'],
                     'finland_border': ['border_incident_fi', 'migrant_push_fi'],
                     'finland_arctic': ['arctic_incident_fi', 'kola_buildup'],
                     'finland_moscow_channel': ['stubb_putin_call', 'stubb_named_mediator']},
}

tracker = CountryRhetoricTracker(CONFIG)


def scan_finland_rhetoric(force=False):
    return tracker.scan(force=force)


def register_finland_rhetoric_endpoints(app, force_gate=None, start_background=True):
    tracker.register(app, force_gate=force_gate, start_background=start_background, warmup_seconds=480)
