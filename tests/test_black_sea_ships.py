"""Run: python tests/test_black_sea_ships.py   (no network, no Redis)

Drones and missiles that hit ships off Romania and Bulgaria (black_sea_ships.py), and the two pages that read them.
NEWS holds published headlines (October 2026 to 1 January 2027) and a few written ones at its end. MADE holds written ones."""
import contextlib
import io
import os
import sys
import types
from datetime import datetime, timedelta, timezone

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, ROOT)


class _Flask:                                       # the trackers import flask and feedparser; nothing here uses them
    pass


for _name, _items in (('flask', {'jsonify': dict, 'request': _Flask, 'Flask': _Flask}), ('feedparser', {'parse': lambda *a, **k: None})):
    try:
        __import__(_name)
    except ImportError:
        sys.modules[_name] = types.ModuleType(_name)
        sys.modules[_name].__dict__.update(_items)

import black_sea_ships as S
import europe_rhetoric_engine as E

E.direct_feeds = None
with contextlib.redirect_stdout(io.StringIO()):
    import rhetoric_tracker_bulgaria as BG
    import rhetoric_tracker_romania as RO

failed = 0


def check(name, got, want):
    global failed
    ok = got == want
    failed += not ok
    print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok else '   got %r, want %r' % (got, want)))


NEWS = [      # bg / ro = a hit in that country's water, '-' = it does not count
    ('bg', 'Drones struck two ships off the coast of Bulgaria; one sank'),
    ('bg', 'Drone-Hit Container Ship Sinks Off Bulgaria’s Black Sea Coast'),
    ('bg', 'Drones hit ships in Black Sea, sinking 1 and prompting rescue operations, Bulgaria says'),
    ('bg', 'Drone attack sinks ship off Bulgaria’s Black Sea coast, PM says'),
    ('bg', 'Drones hit 2 ships off Bulgaria, 1 sinks : PM Radev'),
    ('bg', '11 sailors missing after drone sinks ship off Bulgaria'),
    ('bg', "Cargo ship sinks in Bulgaria's Black Sea after reported drone attack, all 12 crew rescued"),
    ('bg', "Ship sinks after drone attack in Bulgaria's Black Sea zone, crew missing"),
    ('bg', "Ship sinks off Bulgaria's Black Sea coast after being hit by drones"),
    ('bg', "Naval drones sink Greek container ship sailing from Israel off Bulgaria's coast"),
    ('bg', '12 crew members rescued after cargo ship capsizes off Bulgaria following suspected drone strike'),
    ('bg', 'LPG tanker sinks off Bulgaria after reported drone attack, all 19 crew rescued'),
    ('bg', 'At least 11 missing after two ships struck off Bulgaria in latest Black Sea attack, official says'),
    ('bg', 'Пореден кораб бе ударен от дронове и потъна в Черно море край България. Екипажът е спасен (обновена)'),
    ('bg', 'Два нови кораба бяха ударени до България. Кабинетът допуска, че дроновете са руски (обновена)'),
    ('bg', 'Руски дронове удариха кораби в наши води'),
    ('bg', 'Потъващият кораб край Калиакра ударен от два морски дрона. Нови подробности'),
    ('bg', 'Нови удари с дронове по два кораба край българския бряг, единият потъна'),
    ('bg', 'Два са ударените кораби край българския бряг, единият е потънал'),
    ('bg', 'Удареният контейнеровоз край Шабла потъна. Радев очаква най-сетне да имаме доказателство кой стои зад атаката (обновена)'),
    ('bg', 'Удареният контейнеровоз потъна край Калиакра'),
    ('bg', 'Поразеният от 3 дрона контейнеровоз е потънал край Шабла'),
    ('bg', 'Нова атака! Три морски дрона удариха кораб на 21 мили от Шабла'),
    ('bg', 'Удареният край нос Калиакра кораб е потънал'),
    ('bg', 'Дронове атакуваха кораби на 70 мили от Бяла, единият потъна, Радев свиква извънредна среща'),
    ('bg', 'Безпрецедентна атака с дронове срещу кораби в български води, единият е потънал'),
    ('bg', 'Поредна атака в Черно море: Дронове удариха контейнеровоз на 16 мили от нос "Калиакра"'),
    ('bg', 'Біля узбережжя Болгарії дрони такували два цивільні судна - одне затонуло, є загиблі'),
    ('bg', 'Дрони уразили два судна біля берегів Болгарії, одне затонуло'),
    ('bg', 'Безпілотники атакували два судна біля берегів Болгарії: одне затонуло'),
    ('bg', 'Біля узбережжя Болгарії дрони атакували 2 торгові судна: одне затонуло, 2 людей загинули'),
    ('bg', 'Bulgaristan açıklarında konteyner gemisine İHA saldırısı'),
    ('bg', 'Bulgaristan duyurdu: "Karadeniz’de üç deniz dronuyla vurulan konteyner gemisi battı"'),
    ('ro', 'Romania Convenes Security Meeting After Drones Hit 3 Ships Near Sulina, Sybiha Blames Russia'),
    ('ro', 'Three Black Sea ships struck by drones, Romania says'),
    ('-', "What happened off Romania's coast? Drones hit three cargo ships near the Sulina Canal"),
    ('ro', 'Romania says drones hit three ships off Sulina'),
    ('ro', "Drones Hit 3 Merchant Ships Off Romania on Ukraine's Danube Route"),
    ('ro', 'Drones Hit Three Ships Off Romania'),
    ('ro', "Drones strike 3 ships off Romania's Black Sea coast"),
    ('ro', 'Three more ships hit by drone strikes off coast of Romania'),
    ('ro', 'Drones hit three ships off Romania, leaving one captain missing'),
    ('ro', 'Drones strike three ships in Romanian Black Sea waters, tanker captain missing'),
    ('ro', 'Trei nave comerciale, lovite de drone în apropiere de Sulina. Un petrolier a luat foc, iar comandantul său a fost rănit'),
    ('ro', 'Autoritățile române confirmă că trei nave comerciale au fost lovite de drone în apropiere de Sulina'),
    ('ro', 'Trei nave lovite de drone în zona Sulina. Aproape nouă ore de intervenții pentru echipajul SAR APOLLO'),
    ('ro', 'Radu Oprea și Raed Arafat confirmă atacurile din Marea Neagră: Trei nave lovite de drone lângă Sulina, echipajele au fost salvate'),
    ('ro', 'UPDATE. Atacuri cu drone în apele teritoriale ale României: trei nave comerciale lovite lângă Sulina, două cuprinse de flăcări. Reacția MAE'),
    ('ro', 'Val de drone rusești în apele României, nave civile în flăcări'),
    ('ro', 'Дрони атакували три судна біля Румунії в Чорному морі 18 грудня'),
    ('ro', 'Атака біля кордону НАТО: дрони вдарили по трьох суднах у румунських водах'),
    ('ro', 'ЗМІ: дрон уразив танкер у територіальних водах Румунії в Чорному морі'),
    ('-', 'Дрони атакували торговельні судна біля берегів країни НАТО: Румунія підняла винищувачі'),
    ('ro', 'У Чорному морі неподалік узбережжя Румунії дронової атаки зазнали три судна'),
    ('ro', 'Три торговельні судна біля берегів Румунії на Чорному морі уражено дронами, один капітан зник безвісти'),
    ('-', 'Romanian president blames Russia for drone attacks on 3 ships in Black Sea'),
    ('-', 'Russia’s drone war on Black Sea shipping reaches NATO waters as Ukraine joins naval talks'),
    ('-', 'Russian drone attacks turn the Black Sea into the world’s deadliest waterway'),
    ('-', 'Putin’s Black Sea Drone Campaign Poses a Question NATO Can’t Duck: Act or Kowtow?'),
    ('-', 'Russia-Ukraine war spillover: Why ship attacks are surging in the Black Sea'),
    ('-', 'Drones keep sinking ships off Romania and Bulgaria—French and US patrol planes are watching'),
    ('-', 'Black Sea attacks test NATO resolve as strikes surge'),
    ('-', 'Bulgaria Proposes NATO Protective Shield for Black Sea Shipping'),
    ('-', 'Ukraine, Türkiye, Romania and Bulgaria to hold meeting on Black Sea security'),
    ('-', 'On Bulgaria’s Black Sea Coast, Reformists Struggle to Stay Above Water'),
    ('-', 'За втори път за година България ще плаща за изтеглянето на танкера „Кайрос“ от руския сенчест флот'),
    ('-', 'Bulgaria Takes Over Removal Of 274-Metre Shadow Fleet Tanker After Hong Kong Owner Misses Deadline'),
    ('-', "Russia's Attacks in the Black Sea Expose Divisions Between Bulgaria and Romania"),
    ('-', 'Romania hunts Russian drones in its waters and skies'),
    ('-', 'Romania destroys drone in Black Sea'),
    ('-', 'NATO sends drone-interception equipment to Romania as Black Sea attacks mount'),
    ('-', 'Romania Says It Has Proof of Russian Attacks on Black Sea Shipping'),
    ('-', 'Poland Joins European Outcry Over Drone Strikes on Black Sea Ships Blamed on Russia'),
    ('-', 'What We Know About the Drone Attacks on Three Ships Off Romania'),
    ('-', 'Black Sea Ship Strikes Reach 18 as Turkish Captain Found Dead'),
    ('-', 'Body of missing tanker captain found after drone strike off Romania'),
    ('-', 'Un nou front, la porțile României: 19 nave lovite de drone și rachete în Marea Neagră într-un an. Zeci de marinari au murit sau au dispărut'),
    ('-', 'RETROSPECTIVĂ 2026. Atacurile cu drone în Marea Neagră pun în pericol navele civile şi testează limitele NATO'),
    ('-', 'Bilanț ALARMANT al ATACURILOR cu DRONE în Marea Neagră: 19 NAVE AVARIATE în zona României, în 2026'),
    ('-', 'Nave comerciale atacate în Marea Neagră. Cine răspunde de siguranța salvatorilor români? Explicațiile Ministerului Transporturilor'),
    ('-', 'Cine îi anunță pe marinari că vin dronele? Întrebarea rămasă după atacurile de la Sulina'),
    ('-', 'Войната в Черно море: над 200 удара по търговски кораби'),
    ('-', 'Какво се знае за дрона, атакувал контейнеровозa CONTSHIP JET в Черно море'),
    ('-', 'Атаките с дронове превръщат Черно море във все по-опасен морски коридор'),
    ('-', 'Началникът на ВМС отказа да каже кой е ударил кораба до нос Калиакра'),
    ('-', 'Контейнери дрейфат в морето край Бургас, вероятно са от потъналия Contship Jet'),
    ('-', 'Ten dead as Russia strikes a Turkish-owned bulk carrier off Odesa'),
    ('-', 'Russian-bound tanker hit by drone in Black Sea, maritime sources say'),
    ('-', 'Karadeniz’de iki petrol tankerine dron saldırısı'),
    ('-', 'Romania and Bulgaria deny report that a drone hit a ship off Bulgaria'),
    ('-', 'Cargo ship sinks off Bulgaria in storm, crew rescued'),
    ('-', "Ship was not hit by a drone off Romania's coast, navy says"),
    ('-', 'Romanian navy shoots down drone near cargo ship off Sulina'),
    ('-', 'NATO exercise off Romania: drones attack ship in drill'),
    ('-', 'Bulgarian port drone ban after ships hit off Romania last month: 3 weeks later'),
    ('-', 'Няма поразен кораб край Варна, съобщиха от ВМС'),
    ('-', 'România: MApN dezminte că o navă a fost lovită de dronă lângă Constanța'),
    ('-', 'Румъния обвинява Русия за атаките с дронове по три кораба'),
    ('-', "Cargo ship hits mine off Romania's coast"),
    ('-', 'All 9 Indian seafarers safe as drone-hit tanker reaches Romanian port: Embassy'),
    ('-', 'Misiune de salvare în zona Sulina. Un marinar de pe o navă turcească, evacuat de urgență'),
    ('-', 'ARSVOM, în misiune de evacuare medicală la bordul unei nave sub pavilion turcesc, în zona Sulina'),
    ('-', 'Romanian Border police acquires maritime patrol vessel and aircraft'),
    ('-', 'Ministrul Apărării a verificat la Tulcea și Sulina cum sunt adaptate Forțele Navale la riscurile din Deltă'),
    ('-', 'Ministrul Apărării a descins la Tulcea și Sulina: A inspectat și sistemul anti-dronă MEROPS'),
    ('-', 'Drone attacks near Ukraine-Romania border rise fivefold'),
    ('-', 'Posibilă incursiune de drone în apropierea graniței României. Mesaj RO-ALERT transmis în Tulcea'),
    ('-', 'Black Sea drone threat spurs big rise in NATO fighter jet responses in Romania'),
    ('-', 'Romania’s Energy Problem Isn’t About Assets, But Exposure'),
    ('-', 'A șasea dronă detectată azi de radarele României. MApN a ridicat în această seară avioane F-16 după ce o dronă a fost detectată în apropiere de Insula Șerpilor'),
]
MADE = [
    ('bg', 'Two cargo vessels hit by naval drones off Varna'),
    ('bg', 'Tanker ablaze near Burgas after drone strike, navy says'),
    ('bg', 'Russian missile hits merchant ship near Bulgarian coast'),
    ('bg', "Grain ship struck by drone in Bulgaria's exclusive economic zone"),
    ('bg', 'Bulk carrier sunk by drones off Cape Kaliakra'),
    ('bg', 'Танкер гори край Бургас след удар с дрон'),
    ('bg', 'Дрон порази търговски кораб край Варна'),
    ('bg', 'Два дрона удариха сухогруз в българската икономическа зона'),
    ('bg', 'Дрон ударил сухогруз у берегов Болгарии'),
    ('bg', 'У побережья Болгарии беспилотник атаковал танкер'),
    ('bg', 'Безпілотник влучив у танкер поблизу Варни'),
    ('bg', 'Navă comercială lovită de dronă în apele Bulgariei'),
    ('bg', 'Varna açıklarında gemi dronla vuruldu'),
    ('ro', 'Drone hits grain ship off Constanta'),
    ('ro', 'Romania: tanker on fire after drone attack near Sulina'),
    ('ro', 'Freighter sinks off Constanta after being struck by two drones'),
    ('ro', 'Navy: missile struck cargo ship in Romanian waters'),
    ('ro', 'O dronă a lovit un cargou lângă Constanța'),
    ('ro', 'Petrolier în flăcări după un atac cu drone la Sulina'),
    ('ro', 'Navă scufundată în largul Constanței după ce a fost lovită de drone'),
    ('ro', 'У берегов Румынии дрон поразил сухогруз'),
    ('ro', 'Біля Суліни безпілотник атакував судно'),
    ('ro', 'Дронове удариха три кораба край Румъния'),
    ('ro', 'Romanya açıklarında tankere İHA saldırısı'),
    ('ro', 'Romanya karasularında gemi vuruldu'),
    ('-', 'Bulgaria to escort ships after drone attacks, minister says'),
    ('-', 'Romania plans convoy for grain ships off Sulina'),
    ('-', 'Drone found on beach near Varna'),
    ('-', 'Drone crashes near Constanta port, no ships hit'),
    ('-', 'Bulgarian navy rescues crew of ship in distress off Varna'),
    ('-', 'Fire on ferry off Burgas put out'),
    ('-', 'Romanian frigate fires missile in Black Sea exercise'),
    ('-', 'Ukraine hits Russian tanker near Novorossiysk with sea drones'),
    ('-', "Drones hit ship off Turkey's Black Sea coast"),
    ('-', 'Moscow denies drones hit ships off Romania'),
    ('-', 'EU condemns attacks on ships off Romania and Bulgaria'),
    ('-', 'Insurers raise rates for ships off Romania after drone strikes'),
    ('-', 'Bulgaria marks anniversary of ship attack off Varna'),
    ('-', 'Three years ago: drone hit ship off Sulina'),
    ('-', 'Cruise ships return to Varna'),
    ('-', 'Bulgaria rules out drone in ship fire off Burgas'),
    ('-', 'Russian warship hit by missile off Crimea'),
    ('-', 'Нов кораб ще патрулира край Варна срещу дронове'),
    ('-', 'Корабът край Варна не е ударен от дрон'),
    ('-', 'ВМС: няма ударени кораби в българските води'),
    ('-', 'România trimite nave să caute drone în largul Constanței'),
    ('-', 'MApN: nicio navă nu a fost lovită de drone în apele României'),
    ('-', 'Россия отрицает удар по судну у берегов Румынии'),
    ('-', 'Росія заперечує атаку дрона на судно біля Болгарії'),
    ('-', 'Bulgaristan açıklarında gemi fırtınada battı'),
    ('-', 'Russian ship strikes reef off Bulgaria'),
    ('-', 'Dolphin deaths off Varna: drones watch from above ships'),
    ('-', 'Bulgaria buys US missiles and ships for its navy'),
    ('-', 'Houthi missile hits Greek ship in Red Sea'),
    ('-', 'Bulgarian sailor killed as drone hits ship off Odesa'),
    ('-', 'Romanian sailors on ship hit by drone in Red Sea'),
]
NAME = {'bg': ['bulgaria'], 'ro': ['romania'], '-': []}
for want, head in NEWS + MADE:
    check('%s: %s' % (want, head), [c for c in ('romania', 'bulgaria') if S.hit(head) and c in S.where(head)], NAME[want])

# ---- new or old? ----
NOW = datetime.now(timezone.utc)


def art(title, outlet, hours_ago, feed='google_news', url=None):
    day = (NOW - timedelta(hours=hours_ago)).strftime('%a, %d %b %Y %H:%M:%S GMT')
    link = 'https://news.google.com/rss/articles/%s?oc=5' % outlet if feed == 'google_news' else 'https://%s.example/a' % outlet
    return {'title': title, 'url': url or link, 'source': outlet, 'published': day, 'language': 'en', 'feed_type': feed}


def page(mod, articles):
    t = mod.tracker
    for f in ('fetch_rss', 'fetch_gdelt', 'fetch_newsapi', 'fetch_social', 'fetch_brave', 'write_spokes'):
        setattr(t, f, lambda *a, **k: [])
    t.c = dict(t.c, spoke_builder=None)
    t.fetch_google = lambda: articles
    with contextlib.redirect_stdout(io.StringIO()):
        x = t._scan(7)
    return x['theatre_level'], [(w['id'], w['grade']) for w in x['tripwires_global']]


SANK = 'Drones struck two ships off the coast of Bulgaria; one sank'
SINKS = 'Drone-Hit Container Ship Sinks Off Bulgaria\u2019s Black Sea Coast'
MORE = 'Two cargo vessels hit by naval drones off Varna'
HIT, ONE = ('ship_struck_bg_waters', 'corroborated'), ('ship_struck_bg_waters', 'single_source')

check('two October stories that Google News dates 28 and 31 December do not count',
      page(BG, [art(SANK, 'radar', 88), art(SINKS, 'tovima', 19)])[1], [])
check('an October story that Google News dates 30 December does not count',
      page(RO, [art('All 9 Indian seafarers safe as drone-hit tanker reaches Romanian port: Embassy', 'dd', 40)])[1], [])
check('two Google outlets on one day are not enough', page(BG, [art(SANK, 'a', 5), art(SINKS, 'b', 6)])[1], [])
check('three Google outlets in two days: a new hit, L3', page(BG, [art(SANK, 'a', 5), art(SINKS, 'b', 6), art(MORE, 'c', 30)]), (3, [HIT]))
check('one outlet three times is one outlet', page(BG, [art(SANK, 'a', 5), art(SINKS, 'a', 6), art(MORE, 'a', 30)])[1], [])
check('a feed with its own date and one Google outlet: L3', page(BG, [art(SANK, 'a', 5, 'rss'), art(SINKS, 'b', 6)]), (3, [HIT]))
check('one feed alone stays below L3', page(BG, [art(SANK, 'a', 5, 'rss')]), (2, [ONE]))
check('a link with an October date in it is old',
      page(BG, [art(SANK, 'a', 5, 'gdelt', 'https://a.example/%s/x' % (NOW - timedelta(days=70)).strftime('%Y/%m/%d'))])[1], [])
check('a stale story far from a new hit does not join it',
      len(S.new_hits([art(SANK, 'a', 5, 'rss'), art(SINKS, 'b', 6), art(MORE, 'c', 120)], 'bulgaria', E.outlet_of)), 2)

MINE = ["Cargo ship hits mine off Romania's coast", 'Ship strikes sea mine off Sulina, Romanian navy says']
check('a hit mine needs the same: two Google outlets do not count', page(RO, [art(h, 'o%d' % i, 9) for i, h in enumerate(MINE)])[1], [])
check('a hit mine with a feed of its own date: L3', page(RO, [art(MINE[0], 'a', 9, 'rss'), art(MINE[1], 'b', 12)]), (3, [('mine_hits_ship', 'corroborated')]))
check('a found mine needs no such check', page(RO, [art('Drifting sea mine destroyed off Constanta', 'a', 9)])[1], [('sea_mine', 'single_source')])

# ---- the headlines of the real attacks, as on the day ----
check('Bulgaria, October and November 2026: L3', page(BG, [art(h, 'o%d' % i, i % 20) for i, (w, h) in enumerate(NEWS) if w == 'bg']), (3, [HIT]))
check('Romania, 18 December 2026: L3', page(RO, [art(h, 'o%d' % i, i % 20) for i, (w, h) in enumerate(NEWS) if w == 'ro']),
      (3, [('ship_struck_romanian_waters', 'corroborated')]))
check('later talk about the attacks is no new hit',
      [page(m, [art(h, 'o%d' % i, i % 20) for i, (w, h) in enumerate(NEWS) if w == '-' and 'mine' not in h])[1] for m in (RO, BG)], [[], []])

print('%d failed' % failed)
sys.exit(1 if failed else 0)
