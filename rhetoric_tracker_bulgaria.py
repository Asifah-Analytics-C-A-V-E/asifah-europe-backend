"""
rhetoric_tracker_bulgaria.py -- Bulgaria Rhetoric & Pressure Tracker v1.0.0
Asifah Analytics -- Europe backend -- built Dec 23 2026 (Russia-front build #3)

Runs on the shared engine (europe_rhetoric_engine.py, as Romania and the
Baltics do). This file is the CONFIG. The Russia spoke is built by
russia_front_spokes.py across every Russia thread (drones, ships, sabotage),
not one actor's volume.

THE SO WHAT (why Bulgaria matters)
  Local:    Rumen Radev, president until January 2026, won an outright
            majority in the 19 April 2026 snap election (Progressive
            Bulgaria, 131 of 240 seats) on a platform of dialogue with
            Moscow, criticism of sanctions and of the euro. He has led a
            single-party government since 8 May 2026. Iliana Iotova won the
            presidency on 1 Nov 2026.
  Regional: Russian drones hit four ships near the Bulgarian coast in one
            week in October 2026 (two sank). TurkStream, Russia's last gas
            pipeline into the EU, crosses Bulgaria to Serbia and Hungary.
            Lukoil's Burgas refinery, the largest in the Balkans, is under a
            Bulgarian state administrator while US-licensed sale talks run.
  Global:   EU Russia sanctions need unanimity. With Hungary's new government
            dropping Orban-era vetoes, Sofia is now the capital most likely
            to slow EU Russia decisions: it held up the June 2026 sanctions
            package until three Russians were taken off it, left the
            Coalition of the Willing, halted arms deliveries to Ukraine and
            opposes a ban on tourist visas for Russians.
  The unasked question: is Bulgaria becoming the vote Moscow counts on
            inside the EU and NATO, and what does that cost the Black Sea
            flank between Romania and Turkey?

ACTORS (6) -> VECTORS (6)
  governance   government_president
  eu_line      eu_russia_line      (the drift vector: what Sofia does in Brussels)
  black_sea    black_sea_coast
  energy       energy_levers
  hybrid       russian_hybrid
  nato         nato_anchor

LEVEL RULES (engine + russia_front_spokes, the house rule)
  News volume alone tops out at L2. L3 needs an event confirmed by 2+
  separate outlets (engine tripwires), or, for the Russia spoke, drones or
  missiles reported by 2+ outlets or two converging threads. Cap L4.
  The Russia spoke reads what Russia DOES to Bulgaria. Sofia's own softer
  line on Russia is read by the eu_line vector, not by the spoke level.

LANGUAGES: English and Bulgarian (Google News + GDELT), plus Russian on
Google News for how Moscow frames it. Articles stay in their original language.

Dated facts (Dated Dec 23 2026; re-verify ~Feb 2027):
  * 19 Apr 2026 election: Progressive Bulgaria 43.9%, 131 of 240 seats; Radev
    government sworn in 8 May 2026 (Wikipedia / Central Electoral Commission).
  * Iotova won the presidential runoff on 1 Nov 2026 with 57.6%.
  * June 2026: Radev held up the EU sanctions package until Patriarch Kirill,
    Vagit Alekperov and Iskander Makhmudov were dropped (Hudson, 27 Aug 2026).
  * Oct 2026: four ships hit near the Bulgarian coast in a week, two sank;
    Radev said Russia has a motive but Bulgaria cannot prove it (Sofia Globe,
    14 Oct 2026).
  * 17 Dec 2026: Radev opposes a full EU ban on tourist visas for Russians
    (Sofia Globe).
  * Lukoil Burgas: US licence for Lukoil's four Bulgarian companies runs to
    24 Apr 2027; sale-negotiation licence extended to 23 Jan 2027 (19 Dec
    2026); an Eldridge-led US consortium agreed in Nov 2026 to buy Lukoil's
    international assets, pending OFAC approval.
  * Poll (Market Links, 8-20 Dec 2026): government 36% approve / 42% disapprove.

Asifah does not make its own predictions. This tracker reads what open
sources report, to help inform geopolitical analysts.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re

import black_sea_mines
import black_sea_ships
from europe_rhetoric_engine import CountryRhetoricTracker, outlet_of

VERSION = '1.0.0'

_BG_CONTEXT = ['bulgaria', 'bulgarian', 'bulgarians', 'sofia', 'varna', 'burgas', 'shabla', 'kozloduy', 'novo selo',
               'bezmer', 'graf ignatievo', 'radev', 'iotova', 'balgariya', 'bulgariya',
               'българия', 'български', 'българска', 'българско', 'софия', 'варна', 'бургас', 'радев', 'йотова',
               'болгария', 'болгарии', 'шабла', 'козлодуй', 'черноморието']
_RUSSIA = ['russia', 'russian', 'kremlin', 'moscow', 'putin', 'gru', 'русия', 'руски', 'руска', 'руско', 'кремъл',
           'москва', 'путин', 'россия', 'российский']

ACTORS = {
    'government_president': {
        'name': 'Government & President', 'flag': '🇧🇬', 'icon': '🏛️', 'vector': 'governance',
        'role': 'PM Rumen Radev\'s single-party majority government (Progressive Bulgaria), President Iliana '
                'Iotova, the National Assembly, the foreign and defence ministries, the Consultative Council for '
                'National Security',
        'baseline': 6,
        'keywords': ['rumen radev', 'roumen radev', 'prime minister radev', 'pm radev', 'radev government',
                     'progressive bulgaria', 'iliana iotova', 'president iotova', 'bulgarian government',
                     'national assembly', 'bulgarian parliament', 'no-confidence', 'no confidence vote',
                     'velislava petrova', 'dimitar stoyanov', 'galab donev', 'радев', 'правителството',
                     'народното събрание', 'вот на недоверие', 'йотова'],
        'requires_any': _BG_CONTEXT,
        'tripwires': [
            # Dec 27 2026, the ripple sets the level (leader_exit.py).
            ('government_falls', 2, ['no-confidence motion passed', 'government falls', 'government resigns',
                                     'government resigned', 'радев подаде оставка', 'правителството подаде оставка']),
            ('snap_election_called', 2, ['snap election called', 'early elections called', 'early parliamentary elections',
                                         'предсрочни избори']),
            ('russian_diplomats_expelled', 2, ['expels russian diplomats', 'russian diplomat expelled',
                                               'persona non grata', 'експулсира руски дипломати']),
            ('ambassador_summoned', 1, ['summons russian ambassador', 'russian ambassador summoned',
                                        'mitrofanova summoned', 'привика руския посланик']),
        ],
    },
    'eu_russia_line': {
        'name': 'Sofia\'s Line in Brussels', 'flag': '🇪🇺', 'icon': '⚖️', 'vector': 'eu_line',
        'role': 'How Bulgaria votes on EU Russia sanctions, Ukraine aid, visas for Russians and the Coalition of the '
                'Willing; sanctions renewals need every member\'s vote',
        'baseline': 6,
        'keywords': ['sanctions package', 'russia sanctions', 'eu sanctions', 'veto', 'vetoes', 'unanimity',
                     'visa ban', 'visas for russians', 'coalition of the willing', 'arms to ukraine',
                     'military aid to ukraine', 'ukraine aid', 'frozen assets', 'alekperov', 'patriarch kirill',
                     'санкции', 'вето', 'визи за руснаци', 'военна помощ за украйна'],
        'requires_any': _BG_CONTEXT,
        'tripwires': [
            ('sanctions_veto', 3, ['bulgaria vetoes', 'bulgaria blocks sanctions', 'bulgaria blocked the sanctions',
                                   'sofia blocks', 'radev vetoes', 'radev blocks', 'българия наложи вето',
                                   'блокира санкциите']),
            ('sanctions_held_up', 2, ['bulgaria holds up', 'held up the sanctions', 'bulgaria delays sanctions',
                                      'radev threatens veto', 'threatens to veto', 'заплаши с вето']),
            ('ukraine_aid_blocked', 3, ['bulgaria blocks aid to ukraine', 'bulgaria blocks ukraine funding',
                                        'bulgaria blocks the loan', 'блокира помощта за украйна']),
            ('aid_halted', 2, ['halts arms to ukraine', 'halt arms supplies to ukraine', 'stops military aid to ukraine',
                               'спира военната помощ']),
        ],
    },
    'black_sea_coast': {
        'name': 'Black Sea Coast & Shipping', 'flag': '🌊', 'icon': '⚓', 'vector': 'black_sea',
        'role': 'Drone strikes on merchant ships off the Bulgarian coast, sea mines, the ports of Varna and Burgas, '
                'the shipping lane from Ukraine to the Bosphorus, the Bulgarian navy and border police',
        'baseline': 6,
        'keywords': ['black sea', 'черно море', 'varna', 'burgas', 'shabla', 'cargo ship', 'merchant ship', 'tanker',
                     'vessel', 'sea mine', 'naval mine', 'bulgarian navy', 'exclusive economic zone', 'kaliakra',
                     'кораб', 'танкер', 'морска мина', 'плаваща мина', 'плаващи мини', 'варна', 'бургас', 'дрон', 'дронове', 'drone', 'drones',
                     'airspace', 'въздушното пространство'],
        'requires_any': _BG_CONTEXT,
        'tripwires': [
            # Jan 1 2027: sea mines and drone hits on ships are read from the headline (see _stories below)
            ('port_struck_bg', 4, ['port of varna hit', 'port of burgas hit', 'varna port struck', 'burgas port struck',
                                   'пристанище варна ударено', 'пристанище бургас ударено']),
            ('drone_on_bg_soil', 3, ['drone crashed in bulgaria', 'drone found in bulgaria', 'drone fell in bulgaria',
                                     'drone washed ashore in bulgaria', 'дрон падна', 'паднал дрон', 'открит дрон']),
            ('airspace_violation_bg', 2, ['violated bulgarian airspace', 'entered bulgarian airspace',
                                          'нарушение на въздушното пространство']),
        ],
    },
    'energy_levers': {
        'name': 'Energy: TurkStream, Lukoil & Kozloduy', 'flag': '⚡', 'icon': '🛢️', 'vector': 'energy',
        'role': 'TurkStream gas transit to Serbia and Hungary, Lukoil\'s Burgas refinery under a state administrator, '
                'US sanctions licences and the sale of Lukoil\'s foreign assets, Kozloduy nuclear plant, the Vertical '
                'Gas Corridor',
        'baseline': 6,
        'keywords': ['turkstream', 'turkish stream', 'balkan stream', 'bulgartransgaz', 'gas transit', 'lukoil',
                     'neftohim', 'burgas refinery', 'kozloduy', 'vertical gas corridor', 'russian gas', 'russian oil',
                     'ofac', 'турски поток', 'лукойл', 'нефтохим', 'козлодуй', 'руски газ'],
        'requires_any': _BG_CONTEXT,
        'tripwires': [
            ('turkstream_halt', 3, ['turkstream halted', 'turkstream shut', 'gas transit halted', 'transit through bulgaria stopped',
                                    'спря транзита', 'турски поток спрян']),
            ('energy_sabotage_bg', 4, ['pipeline sabotage', 'explosion at the pipeline', 'gas pipeline explosion bulgaria',
                                       'refinery explosion', 'взрив на газопровода']),
            ('refinery_shutdown', 3, ['burgas refinery shut', 'refinery to halt', 'refinery stops', 'нефтохим спира']),
            ('russian_energy_resumed', 2, ['resume russian oil', 'resume imports of russian oil', 'russian crude to burgas',
                                           'вноса на руски петрол']),
            ('lukoil_sale_approved', 1, ['ofac approves lukoil sale', 'lukoil sale completed', 'burgas refinery sold',
                                         'sale of the burgas refinery approved', 'продажбата на нефтохим']),
        ],
    },
    'russian_hybrid': {
        'name': 'Russia inside Bulgaria', 'flag': '🇷🇺', 'icon': '🕵️', 'vector': 'hybrid',
        'role': 'Sabotage and arms-depot explosions, spy rings, cyber attacks, GPS jamming, disinformation, '
                'election interference; the State Agency for National Security (DANS)',
        'baseline': 6,
        'keywords': ['sabotage', 'saboteur', 'explosion at arms depot', 'arms depot', 'gebrev', 'espionage', 'spy', 'spies',
                     'spy ring', 'cyber attack', 'cyberattack', 'gps jamming', 'disinformation', 'propaganda',
                     'election interference', 'dans', 'state agency for national security', 'hybrid war',
                     'диверсия', 'саботаж', 'шпионаж', 'шпионин', 'дезинформация', 'кибератака', 'данс', 'хибридна'],
        'requires_any': _RUSSIA,
        'tripwires': [
            ('sabotage_foiled_bg', 3, ['foiled sabotage', 'sabotage plot', 'thwarted sabotage', 'предотвратена диверсия']),
            ('sabotage_carried_out_bg', 4, ['arms depot explosion', 'explosion at arms depot', 'sabotage caused',
                                            'russian-linked arson', 'взрив в склад', 'взрив във военен склад']),
            ('spy_arrest_bg', 2, ['charged with spying for russia', 'arrested for spying', 'spy ring for russia',
                                  'russian spy arrested', 'шпионаж в полза на русия']),
            ('cyber_attack_bg', 3, ['cyber attack on bulgarian', 'russian hackers bulgaria', 'кибератака срещу']),
        ],
    },
    'nato_anchor': {
        'name': 'NATO & the US', 'flag': '🛡️', 'icon': '🤝', 'vector': 'nato',
        'role': 'Novo Selo training area, Bezmer and Graf Ignatievo air bases, the Italian-led NATO battlegroup, US '
                'deployments, the 10-year Bulgaria-Ukraine defence agreement (March 2026), Article 4',
        'baseline': 6,
        'keywords': ['nato', 'novo selo', 'bezmer', 'graf ignatievo', 'battlegroup', 'us troops', 'us aircraft',
                     'kc-135', 'f-16', 'article 4', 'defence spending', 'defense spending', 'eastern flank',
                     'нато', 'ново село', 'безмер', 'граф игнатиево', 'бойна група'],
        'requires_any': _BG_CONTEXT,
        'tripwires': [
            ('article4_bg', 3, ['article 4 consultations', 'invokes article 4', 'член 4']),
            ('us_presence_cut_bg', 2, ['us troops leave bulgaria', 'us aircraft leave bulgaria', 'reduce troops in bulgaria',
                                       'american troops withdraw from bulgaria', 'refuses us aircraft']),
            ('nato_air_defence_up_bg', 1, ['air defence for bulgaria', 'nato deploys to bulgaria', 'patriot to bulgaria',
                                           'counter-drone systems to bulgaria', 'joins nato drone initiative']),
        ],
    },
}

VECTORS = {
    'governance': {'name': 'Government & President', 'plain': 'Radev\'s government, the president and Parliament',
                   'actors': ['government_president']},
    'eu_line': {'name': 'Sofia\'s Line in Brussels', 'plain': 'how Bulgaria votes on EU Russia sanctions and Ukraine aid',
                'actors': ['eu_russia_line']},
    'black_sea': {'name': 'Black Sea Coast & Shipping', 'plain': 'attacks on ships off the Bulgarian coast',
                  'actors': ['black_sea_coast']},
    'energy': {'name': 'Energy: TurkStream, Lukoil & Kozloduy', 'plain': 'Russian gas transit, the Burgas refinery and nuclear power',
               'actors': ['energy_levers']},
    'hybrid': {'name': 'Russia inside Bulgaria', 'plain': 'sabotage, spying, cyber attacks and interference',
               'actors': ['russian_hybrid']},
    'nato': {'name': 'NATO & the US', 'plain': 'allied bases, troops and air defence', 'actors': ['nato_anchor']},
}

RED_LINES = [
    {'id': 'veto', 'label': 'Bulgaria blocks an EU Russia sanctions decision or Ukraine funding outright',
     'tripwires': ['sanctions_veto', 'ukraine_aid_blocked'],
     'why': ('In June 2026 Radev held up a sanctions package until three names came off, then let it pass. An outright '
             'block would make Sofia the EU\'s Russia veto now that Hungary\'s new government has dropped Orban-era '
             'vetoes, and sanctions renewals need every member\'s vote.')},
    {'id': 'ships', 'label': 'Russian drones hitting ships off the Bulgarian coast, or a Bulgarian port',
     'tripwires': ['ship_struck_bg_waters', 'port_struck_bg'],
     'why': ('Four ships were hit near the Bulgarian coast in one week in October 2026 and two sank. A strike on Varna or '
             'Burgas, or on a Bulgarian-flagged ship, would put the war inside a NATO country that has said it cannot '
             'prove who launched the drones.')},
    {'id': 'mines', 'label': 'A sea mine hits a ship off Bulgaria, or somebody lays new mines there',
     'tripwires': ['mine_hits_ship_bg', 'mines_laid_bg'],
     'why': ('A found mine is common here: mines have drifted in the Black Sea since 2022, and the navy clears them. A '
             'ship that hits one, or new mines in Bulgarian waters, is different. Ships with Ukrainian grain pass this '
             'coast on their way to the Bosphorus, so it can raise insurance costs and put a NATO navy at risk.')},
    {'id': 'turkstream', 'label': 'Gas through TurkStream stops or the pipeline is attacked',
     'tripwires': ['turkstream_halt', 'energy_sabotage_bg'],
     'why': ('TurkStream is the last pipeline carrying Russian gas into the EU; Bulgaria carries it on to Serbia and '
             'Hungary. A halt is a supply question for the whole Balkans.')},
    {'id': 'sabotage', 'label': 'Russian sabotage carried out on Bulgarian soil', 'tripwires': ['sabotage_carried_out_bg'],
     'why': ('Bulgarian prosecutors have linked arms-depot explosions between 2011 and 2020 to Russian military '
             'intelligence officers. A new attack would test whether Radev\'s government names Moscow.')},
    {'id': 'government', 'label': 'The government falls or a snap election is called',
     'tripwires': ['government_falls', 'snap_election_called'],
     'why': ('Bulgaria held seven snap elections between 2021 and 2026. Radev\'s majority ended that run; a collapse '
             'would bring it back.')},
]
GREEN_LINES = [
    {'id': 'lukoil_sale', 'label': 'The Burgas refinery sale to a non-Russian owner is approved',
     'tripwires': ['lukoil_sale_approved'],
     'why': 'The Balkans\' largest refinery leaves Russian ownership, removing one of Moscow\'s levers in Sofia.'},
    {'id': 'air_defence', 'label': 'More allied air defence or counter-drone help for Bulgaria',
     'tripwires': ['nato_air_defence_up_bg'],
     'why': 'Bulgaria asked NATO for drone surveillance and response help in October 2026.'},
]

MEANINGS = {
    'governance': {
        'plain': ('Rumen Radev, president from 2017 until January 2026, won an outright majority in the April 2026 snap '
                  'election and has led a single-party government since 8 May. He campaigned on dialogue with Moscow '
                  'and against the way the euro was adopted. Iliana Iotova was elected president on 1 November.'),
        'global': ('Analysts disagree on how far he will go. The Atlantic Council warned he could replace Hungary as '
                   'Moscow\'s voice inside the EU; ECFR expects him to resemble Slovakia\'s Fico more than Orban, '
                   'criticising but not blocking major EU decisions for fear of losing EU funds.'),
        'not_implied': ('Criticism of sanctions or calls for dialogue with Moscow are his stated platform, not news. '
                        'He has said Bulgaria stays in the EU, the euro area and NATO.'),
    },
    'eu_line': {
        'plain': ('In June 2026 Radev held up an EU sanctions package until Patriarch Kirill and two Lukoil owners were '
                  'taken off it. Since then Bulgaria has halted arms deliveries to Ukraine, left the Coalition of the '
                  'Willing and, in December, opposed an EU ban on tourist visas for Russians.'),
        'global': ('EU Russia sanctions are decided and renewed by unanimity. With Hungary\'s new government dropping '
                   'Orban-era vetoes, Bulgaria is now the member most likely to slow or water down EU decisions on '
                   'Russia. So far it has trimmed them, not blocked them.'),
        'not_implied': ('A threat to veto is leverage, often traded for an exemption. Radev still says he backs '
                        'Ukraine\'s EU membership on its own merits.'),
    },
    'black_sea': {
        'plain': ('In October 2026 drones hit four ships near the Bulgarian coast in one week, and two sank. Radev said '
                  'Russia has a motive but Bulgaria cannot prove it, and asked NATO for drone surveillance help.'),
        'global': ('Ships carrying Ukrainian exports run down the Bulgarian coast to the Bosphorus. Attacks there raise '
                   'insurance costs and put the war next to NATO\'s southern Black Sea members.'),
        'not_implied': 'Navy patrols, exercises and ships waiting at anchor are not attacks.',
    },
    'energy': {
        'plain': ('TurkStream, Russia\'s last gas pipeline into the EU, crosses Bulgaria to Serbia and Hungary. Lukoil\'s '
                  'Burgas refinery, the Balkans\' largest, is run by a Bulgarian state administrator under US sanctions '
                  'licences while a US-led consortium negotiates to buy Lukoil\'s foreign assets.'),
        'global': ('The EU has agreed to end Russian gas imports by late 2027, which makes Bulgaria\'s transit role a '
                   'test of that policy. A Burgas sale would remove one of Moscow\'s levers in the Balkans.'),
        'not_implied': 'Licence extensions and routine transit figures are not escalation.',
    },
    'hybrid': {
        'plain': ('Bulgarian prosecutors charged Russian military intelligence officers over arms-depot explosions in '
                  '2011-2020 and the 2015 poisoning of arms dealer Emilian Gebrev. A Bulgarian spy ring working for '
                  'Russia was convicted in London in 2025.'),
        'not_implied': 'An arrest or a charge is serious; an unsourced claim of interference is not.',
    },
    'nato': {
        'plain': ('Bulgaria hosts an Italian-led NATO battlegroup, the Novo Selo training area and the Bezmer and Graf '
                  'Ignatievo air bases. Radev first set a deadline for US tanker aircraft to leave, then let them stay '
                  'until they left in August 2026.'),
        'global': 'Bulgaria holds NATO\'s Black Sea flank between Romania and Turkey.',
        'not_implied': 'Exercises and routine rotations are not escalation.',
    },
}

TRIPWIRE_PLAIN = {
    'government_falls': ('the government falling', 'governance'),
    'snap_election_called': ('a snap election being called', 'governance'),
    'russian_diplomats_expelled': ('Russian diplomats being expelled', 'diplomatic'),
    'ambassador_summoned': ('the Russian ambassador being summoned', 'diplomatic'),
    'sanctions_veto': ('Bulgaria blocking an EU sanctions decision', 'diplomatic'),
    'sanctions_held_up': ('Bulgaria holding up or threatening to veto EU sanctions', 'diplomatic'),
    'ukraine_aid_blocked': ('Bulgaria blocking EU help for Ukraine', 'diplomatic'),
    'aid_halted': ('Bulgaria halting military aid to Ukraine', 'diplomatic'),
    'ship_struck_bg_waters': ('drones hitting ships off the Bulgarian coast', 'kinetic'),
    'sea_mine_bg': ('a sea mine near the Bulgarian coast', 'kinetic'),
    'mine_hits_ship_bg': ('a sea mine hitting a ship, hurting people or closing a port in Bulgaria', 'kinetic'),
    'mines_laid_bg': ('new sea mines laid off Bulgaria, or a warship hitting a mine there', 'kinetic'),
    'port_struck_bg': ('a strike on Varna or Burgas', 'kinetic'),
    'drone_on_bg_soil': ('a drone coming down in Bulgaria', 'kinetic'),
    'airspace_violation_bg': ('a drone or aircraft entering Bulgarian airspace', 'kinetic'),
    'turkstream_halt': ('gas through TurkStream stopping', 'kinetic'),
    'energy_sabotage_bg': ('an attack on a pipeline or refinery in Bulgaria', 'kinetic'),
    'refinery_shutdown': ('the Burgas refinery shutting down', 'governance'),
    'russian_energy_resumed': ('Bulgaria moving to resume Russian oil imports', 'diplomatic'),
    'lukoil_sale_approved': ('the Burgas refinery sale being approved', 'diplomatic'),
    'sabotage_foiled_bg': ('Russian-linked sabotage plots being foiled', 'kinetic'),
    'sabotage_carried_out_bg': ('Russian-linked sabotage carried out in Bulgaria', 'kinetic'),
    'spy_arrest_bg': ('arrests for spying for Russia', 'kinetic'),
    'cyber_attack_bg': ('a Russian cyber attack on Bulgarian systems', 'kinetic'),
    'article4_bg': ('Bulgaria asking for NATO Article 4 consultations', 'diplomatic'),
    'us_presence_cut_bg': ('US forces leaving or being refused in Bulgaria', 'diplomatic'),
    'nato_air_defence_up_bg': ('more allied air defence for Bulgaria', 'diplomatic'),
}

TRIPWIRE_MEANING = {
    'government_falls': 'governance', 'snap_election_called': 'governance', 'russian_diplomats_expelled': 'hybrid',
    'ambassador_summoned': 'black_sea', 'sanctions_veto': 'eu_line', 'sanctions_held_up': 'eu_line',
    'ukraine_aid_blocked': 'eu_line', 'aid_halted': 'eu_line', 'ship_struck_bg_waters': 'black_sea',
    'sea_mine_bg': 'black_sea', 'mine_hits_ship_bg': 'black_sea', 'mines_laid_bg': 'black_sea', 'port_struck_bg': 'black_sea', 'drone_on_bg_soil': 'black_sea',
    'airspace_violation_bg': 'black_sea', 'turkstream_halt': 'energy', 'energy_sabotage_bg': 'energy',
    'refinery_shutdown': 'energy', 'russian_energy_resumed': 'energy', 'lukoil_sale_approved': 'energy',
    'sabotage_foiled_bg': 'hybrid', 'sabotage_carried_out_bg': 'hybrid', 'spy_arrest_bg': 'hybrid',
    'cyber_attack_bg': 'hybrid', 'article4_bg': 'nato', 'us_presence_cut_bg': 'nato', 'nato_air_defence_up_bg': 'nato',
}

SO_WHAT_RULES = [
    {'tripwires': ['sanctions_veto', 'ukraine_aid_blocked'], 'weight': 7.5,
     'confirmed': ('Bulgaria has blocked an EU decision on Russia or Ukraine, confirmed by 2+ outlets. Watch whether '
                   'the EU finds a way around Sofia, as it did with Hungary, and what Bulgaria gets in exchange.'),
     'single': 'One outlet reports a Bulgarian veto; not yet corroborated.'},
    {'tripwires': ['port_struck_bg', 'ship_struck_bg_waters'], 'weight': 7.0,
     'confirmed': ('Drones have hit ships off the Bulgarian coast or a Bulgarian port, confirmed by 2+ outlets. Watch '
                   'insurance on the route to the Bosphorus, whether Sofia names Russia, and NATO\'s answer.'),
     'single': 'One outlet reports a ship hit off Bulgaria; check the Bulgarian Maritime Administration and the navy.'},
    {'tripwires': ['mine_hits_ship_bg', 'mines_laid_bg'], 'weight': 7.0,
     'confirmed': ('Two or more outlets report a serious sea mine event off Bulgaria. Watch three things: whether ships '
                   'avoid the route to the Bosphorus, whether insurance costs rise, and whether Bulgaria, Romania and '
                   'Turkey send more mine hunters.'),
     'single': 'One outlet reports a serious sea mine event off Bulgaria. It needs a second outlet; check the navy.'},
    {'tripwires': ['sea_mine_bg'], 'weight': 2.5,
     'confirmed': ('A sea mine was found near Bulgaria. This is common: mines have drifted in the Black Sea since 2022, '
                   'and Bulgaria, Romania and Turkey clear them together. A found mine alone never reads above L2.')},
    {'tripwires': ['turkstream_halt', 'energy_sabotage_bg'], 'weight': 7.0,
     'confirmed': ('Gas through TurkStream has stopped or a pipeline or refinery in Bulgaria was attacked, confirmed by '
                   '2+ outlets. Serbia and Hungary feel it first.')},
    {'tripwires': ['sabotage_carried_out_bg', 'sabotage_foiled_bg', 'cyber_attack_bg'], 'weight': 6.0,
     'confirmed': ('Russian-linked sabotage or a cyber attack in Bulgaria is confirmed. The test is whether a government '
                   'that wants dialogue with Moscow names it.')},
    {'tripwires': ['sanctions_held_up', 'aid_halted'], 'weight': 5.0,
     'confirmed': ('Bulgaria is holding up an EU Russia decision or cutting help to Ukraine, confirmed by 2+ outlets. '
                   'So far Sofia has traded such threats for exemptions rather than blocking outright.')},
    {'tripwires': ['government_falls', 'snap_election_called'], 'weight': 5.0,
     'confirmed': 'The government has fallen or a snap election is called: Bulgaria\'s run of short-lived governments is back.'},
]
VECTOR_SO_WHAT = {
    'eu_line': (3.2, 'Reporting on Bulgaria\'s line on EU Russia policy is up. ' + MEANINGS['eu_line']['not_implied']),
    'black_sea': (3.2, 'Reporting on shipping off the Bulgarian coast is up. ' + MEANINGS['black_sea']['global']),
    'energy': (3.0, 'Reporting on TurkStream, Lukoil or Kozloduy is up. ' + MEANINGS['energy']['not_implied']),
}
STANDING_SO_WHAT = [
    'The unasked question: with Hungary\'s new government dropping Orban-era vetoes, is Bulgaria becoming the EU vote '
    'Moscow counts on? So far Radev has trimmed EU decisions on Russia (the June 2026 sanctions package) but not '
    'blocked one.',
    'What a lit Russia spoke means here: drones hit four ships near the Bulgarian coast in one week in October 2026, '
    'and Russia\'s last gas pipeline into the EU crosses Bulgaria. Pressure on Bulgaria is pressure on the route to '
    'the Bosphorus and on EU energy policy.',
    'Does Russia have imperial aims in Bulgaria? Open sources describe influence, not territory: energy, Church and '
    'historical ties, and a friendly voice when the EU and NATO vote.',
]

_BG_SPOKE_RX = re.compile(
    r'\b(bulgaria\w*|sofia|varna|burgas|kozloduy|radev|българи\w*|софия|варна|бургас|радев\w*|болгари\w*)', re.I)
_BG_WHY = ('Drones hit four ships near Bulgaria\'s coast in one week in October 2026, and Russia\'s last gas pipeline '
           'into the EU crosses Bulgaria.')
_BG_RELATIONSHIP = ('Inbound target with a friendlier government: Russian drones strike shipping off the Bulgarian '
                    'coast and Russian energy runs through it, while Sofia argues against tougher EU sanctions. The '
                    'level reads what Russia does, not what Sofia says.')


def _russia_spoke(kept):
    """spoke:russia:bulgaria across every Russia thread, with the house gate."""
    try:
        from russia_front_spokes import build_spoke, write_spoke
    except ImportError:
        return []
    items = [dict(a, title=a.get('title', ''), description=a.get('_text', '')) for a in kept or []]
    spoke = build_spoke('bulgaria', 'Bulgaria', items, _BG_SPOKE_RX, 'inbound_target',
                        _BG_RELATIONSHIP, _BG_WHY, source='rhetoric_tracker_bulgaria', version=VERSION)
    return ['russia'] if write_spoke(spoke) else []


def _mines(art, fired):
    """Sea mines, read from the headline (black_sea_mines.py). A find stays at L2. A hit ship reads like a ship that
    a drone hits (L3). New mines in Bulgarian waters read L4. Two outlets are needed for L3 and L4."""
    return black_sea_mines.country_events(art, fired, 'bulgaria', 'black_sea_coast', {
        'found': ('sea_mine_bg', 2), 'hit': ('mine_hits_ship_bg', 3), 'laid': ('mines_laid_bg', 4)}, ())


def _stories(kept):
    """Sea mines and drone hits on ships. A hit on a ship reads L3 with two outlets, as before. A story counts only when
    it is new: Google News sometimes gives an old story a new date (black_sea_ships.py)."""
    new = black_sea_ships.new_hits(kept, 'bulgaria', outlet_of)
    mines = black_sea_ships.new_hits(kept, 'bulgaria', outlet_of, reports=black_sea_ships.serious_mine('bulgaria'))

    def read(art, fired):
        fired += [m for m in _mines(art, []) if m[2] <= 2 or id(art) in mines]
        return fired + [('black_sea_coast', 'ship_struck_bg_waters', 3)] if id(art) in new else fired
    return read


CONFIG = {
    'slug': 'bulgaria', 'name': 'Bulgaria', 'flag': '🇧🇬', 'version': VERSION, 'facts_as_of': '2026-12-23',
    'actors': ACTORS, 'vectors': VECTORS,
    'rss_feeds': {
        'sofia_globe': {'url': 'https://sofiaglobe.com/feed/', 'name': 'The Sofia Globe', 'language': 'en', 'max': 30},
        'balkan_insight': {'url': 'https://balkaninsight.com/feed/', 'name': 'Balkan Insight', 'language': 'en', 'max': 30},
    },
    'google_queries': [
        ('Bulgaria Russia', 'en-US', 'US'), ('Bulgaria Black Sea ship drone OR mine', 'en-US', 'US'),
        ('Bulgaria Radev sanctions OR veto', 'en-US', 'US'), ('Bulgaria TurkStream OR Lukoil OR Burgas refinery', 'en-US', 'US'),
        ('Bulgaria NATO Novo Selo OR Bezmer OR battlegroup', 'en-US', 'US'),
        ('site:novinite.com Russia OR Black Sea OR Radev', 'en-US', 'US'),
        ('България Русия', 'bg', 'BG'), ('Радев санкции', 'bg', 'BG'), ('(Черно море кораб дрон) OR "морска мина" OR "плаваща мина"', 'bg', 'BG'),
        ('Турски поток OR Нефтохим', 'bg', 'BG'),
        ('Болгария Радев', 'ru', 'RU'),
    ],
    'gdelt_langs': (('eng', 'gdelt_en'), ('bul', 'gdelt_bg')),
    'gdelt_en': ['Bulgaria Russia (sanctions OR veto OR Radev)', 'Bulgaria Black Sea (ship OR tanker OR drone OR mine)',
                 'Bulgaria (TurkStream OR Lukoil OR sabotage)'],
    'gdelt_bg': ['България Русия', 'Черно море дрон'],
    'newsapi_queries': ['Bulgaria Russia'],
    'brave_queries': ['Bulgaria Russia Radev Black Sea'],
    'bluesky_target': 'bulgaria',
    'scrub': ['sofia vergara', 'sofia coppola', 'sofia richie', 'sofia carson', 'sofia boutella', 'princess sofia',
              'queen sofia', 'sofia the first', 'santa sofia', 'hagia sofia'],
    'context_terms': tuple(_BG_CONTEXT),
    'own_outlets': ('sofia globe', 'novinite', 'bta', 'bnr', 'bnt', 'dnevnik', 'capital.bg', 'mediapool', '24 chasa',
                    'offnews', 'clubz', 'bivol', 'nova.bg', 'btv'),
    'own_tld': '.bg/',
    'foreign_markers': ('hagia sofia',),
    'exclusions': {
        'government_falls': ('survives', 'survived', 'fails', 'failed', 'rejected',
                             'falls short', 'falls behind', 'falls foul', 'falls silent', 'falls flat', 'falls back', 'falls in line', 'falls out with', 'falls victim', 'falls further'),
        'sabotage_carried_out_bg': ('documentary', 'anniversary', 'trial of', 'years ago'),
        'port_struck_bg': ('exercise', 'drill', 'simulation'),
        'drone_on_bg_soil': ('exercise', 'drill', 'training'),
    },
    'red_lines': RED_LINES, 'green_lines': GREEN_LINES,
    'meanings': MEANINGS, 'tripwire_plain': TRIPWIRE_PLAIN, 'tripwire_meaning': TRIPWIRE_MEANING,
    'actor_meaning': {'government_president': 'governance', 'eu_russia_line': 'eu_line',
                      'black_sea_coast': 'black_sea', 'energy_levers': 'energy',
                      'russian_hybrid': 'hybrid', 'nato_anchor': 'nato'},
    'vector_pressure': {'governance': 'governance', 'eu_line': 'diplomatic', 'black_sea': 'kinetic',
                        'energy': 'diplomatic', 'hybrid': 'kinetic', 'nato': 'diplomatic'},
    'so_what_rules': SO_WHAT_RULES, 'vector_so_what': VECTOR_SO_WHAT, 'standing_so_what': STANDING_SO_WHAT,
    'quiet_so_what': ('Bulgaria reads quiet this cycle. What would change that: an outright Bulgarian veto in Brussels, '
                      'more ships hit off the coast, TurkStream stopping, or confirmed Russian sabotage.'),
    'background': MEANINGS['eu_line']['plain'],
    # The Russia spoke comes from _russia_spoke (all Russia threads, gated);
    # the engine writes the US one from the NATO actor.
    'spokes': [
        ('us', 'nato_anchor', 'guarantor_ally',
         'A NATO battlegroup and US use of Bezmer and Novo Selo make Bulgaria part of the US-backed Black Sea flank, '
         'even as its government questions sanctions on Russia.'),
    ],
    'spoke_builder': _russia_spoke,
    'story_reader': _stories,
    'hub_names': {'us': 'US', 'russia': 'Russia'},
    'fingerprints': {'bulgaria_veto': ['sanctions_veto', 'ukraine_aid_blocked'],
                     'bulgaria_ships_struck': ['ship_struck_bg_waters', 'port_struck_bg'],
                     'bulgaria_energy': ['turkstream_halt', 'energy_sabotage_bg'],
                     'bulgaria_sabotage': ['sabotage_carried_out_bg', 'sabotage_foiled_bg']},
}

tracker = CountryRhetoricTracker(CONFIG)


def scan_bulgaria_rhetoric(force=False):
    return tracker.scan(force=force)


def register_bulgaria_rhetoric_endpoints(app, force_gate=None, start_background=True):
    tracker.register(app, force_gate=force_gate, start_background=start_background, warmup_seconds=420)
