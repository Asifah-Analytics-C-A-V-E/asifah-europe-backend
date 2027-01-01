"""Run: python tests/test_black_sea_mines.py   (no network, no Redis)

Sea mines in the Black Sea (black_sea_mines.py) and the pages that read them. REAL holds published headlines
(March 2022 to December 2026). MADE holds written ones: denials, land mines, old mines and drills in each language."""
import contextlib
import io
import os
import sys
import types
from datetime import datetime, timezone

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

import black_sea_mines as B

failed = 0


def check(name, got, want):
    global failed
    ok = got == want
    failed += not ok
    print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok else '   got %r, want %r' % (got, want)))


REAL = [      # level, headline
    (0, "Downed Drones, Not Sea Mines, Now Black Sea's Most Common Unexploded Ordnance Threat"),
    (1, 'Дрейфующие дроны вытеснили морские мины как главную угрозу в Черном море'),
    (1, 'Nave militare şi un elicopter supraveghează Marea Neagră şi Dunărea pentru identificarea fragmentelor de drone şi a minelor marine'),
    (1, 'Forțele Navale Române au mobilizat mai multe nave și un elicopter pe Marea Neagră. Sunt căutate drone și mine marine'),
    (1, 'Misiuni militare în Marea Neagră și pe Dunăre. Forțele Navale Române caută mine marine și fragmente de drone'),
    (1, 'Лето-2027 в Крыму: «Не подплывайте к якорным минам и незнакомым дрейфующим предметам!»'),
    (2, 'ВМС са унищожили 35 дрона и шест мини в български води през 2026 г.'),
    (2, 'Унищожават плаващите мини в българските морски пространства'),
    (2, 'Българските Военноморски сили отчитат дейност по обезвреждане на дронове и мини в Черно море'),
    (1, 'Bulgarian Navy Reports Fewer Drifting Mines in Black Sea'),
    (1, 'Black Sea Mine Threat Eases, but Unmanned Vessel Risks Rise, Bulgarian Navy Says'),
    (2, 'Біля узбережжя Одеси знешкодили дрейфуючу морську міну'),
    (2, 'Біля Одеси виявлено дрейфуючу міну, яка загрожувала життю людей'),
    (2, 'Дрейфуюча міна біля Одеси — ВМС показали, як її знешкодили'),
    (2, 'Військові моряки знешкодили дрейфуючу міну в Чорному морі поблизу Одеси'),
    (2, 'У морі поблизу Одеси виявлено дрейфуючу міну, що становила загрозу для судноплавства та життя людей'),
    (2, 'Дрейфующая мина у Одессы: ВМС Украины обезвредили угрозу'),
    (2, 'МО Румынии заявило об обнаружении морской мины на берегу Черного моря'),
    (2, "Karadeniz'de Tespit Edilen Mayın SAS Tarafından İmha Edildi"),
    (2, 'MSB duyurdu: İğneada açıklarında tespit edilen mayın imha edildi'),
    (2, "Karadeniz'de mayın alarmı! Şüpheli cisimler SAS timlerince imha edildi"),
    (2, "MSB açıkladı! Karadeniz'de yüzlercesi imha edildi.... İHA, İDA, mayın..."),
    (2, 'Sea mine drifts into Turkish Black Sea coast near Istanbul'),
    (2, 'Romania Destroys a Stray Mine Discovered on Its Black Sea Coast'),
    (2, 'Romania neutralized a mine that washed up on the Black Sea coast'),
    (2, 'Румъния обезвреди руска мина, изплувала на черноморския ѝ бряг'),
    (2, 'Морска мина изплува край Паша дере, военни я унищожиха'),
    (2, 'Военни унищожиха нова плаваща мина в Черно море'),
    (2, 'Министерството на отбраната на Турция съобщи, че военноморските сили са унищожили плаваща мина в Черно море'),
    (0, 'Приключи международното противоминно учение „Посейдон 2026“ в Черно море'),
    (0, 'Exerciţii de combatere a minelor maritime în Marea Neagră'),
    (1, 'România își întărește apărarea la Marea Neagră. Șeful Forțelor Navale anunță refacerea stocului de mine marine'),
    (1, 'MCM Black Sea Task Group resumes operations under Turkish command'),
    (1, 'Turkey, Bulgaria, Romania team up to clear Black Sea mines'),
    (1, 'Turkish-Led Sea Mine Removal Effort Starts Operations in Black Sea'),
    (4, 'Military: Civilian vessel hits Russian mine in Black Sea, 2 sailors injured'),
    (4, 'Media: Oil tanker hits mine in Black Sea, sustains minor damage'),
    (4, 'Cargo ship picking up Ukrainian grain hits Russian floating mine in Black Sea: officials'),
    (3, 'Sea mine explosions kill three Ukrainian swimmers'),
    (4, 'У Чорному морі на міні підірвалося торгівельне судно'),
    (4, 'Суховантаж SEAMA, який прямував до Ізмаїла, підірвався на міні в Чорному морі - відео'),
    (0, 'Земснаряд, який у липні підірвався на міні, підняли з дна Дунаю'),
    (4, 'Сухогруз получил повреждения после подрыва на мине у Одессы'),
    (4, 'Сухогруз подорвался на мине у побережья Одессы и начал тонуть'),
    (4, 'Гражданское судно подорвалось на мине у побережья Одессы'),
    (2, 'В Черном море мог подорваться на мине танкер "теневого флота" РФ'),
    (2, 'Могли подорваться на мине: в Черном море горят танкеры из "теневого флота" РФ (видео)'),
    (4, "Türk bayraklı kargo gemisi Karadeniz'de mayına çarptı"),
    (4, "Karadeniz'de korkutan gelişme: Türk şilebi mayına çarptı"),
    (0, "'Türk Gemisi Mayına Çarptı' iddialarına Denizcilik Genel Müdürlüğü'nden yanıt"),
    (4, 'Türk kargo gemisi Romanya kıyısı yakınlarında mayına çarptı'),
    (4, "İçinde 4 Türk'ün de bulunduğu gemi Tuna Nehri'nde mayına çarptı"),
    (2, 'O navă străină a explodat în apropiere de Sulina, după ce ar fi lovit o mină marină. Echipajul de 12 persoane a fost salvat'),
    (0, 'Explozie la bordul unei nave aflate în apropiere de Sulina. MApN a trimis scafandri militari. ANR: Nu sunt indicii că ar fi fost o mină'),
    (2, 'O navă a explodat la Sulina, după ce ar fi lovit o mină marină'),
    (4, 'Росія знову мінує Чорне море: чи є загроза для Одеси'),
    (2, 'Наслідки дій російської авіації — на узбережжя Чорного моря продовжує виносити міни'),
    (0, 'ВМС ЗСУ показали, як розміновують морський коридор під водою'),
    (0, 'Вибух біля берегів Одеси — у ВМС ЗСУ розповіли, чи дійсно це була морська міна'),
    (2, 'Минобороны предупредило об угрозе из-за украинской мины в Черном море'),
    (2, 'Черноморский флот предупредил об опасности из-за дрейфующей мины'),
    (0, 'Houthis Have Begun Mining Southern Red Sea Shipping Lanes, Coalition Says'),
    (0, "Iran's Navy Says Four Tankers Hit Mines in Hormuz Overnight, Guards Claim Two More"),
    (0, 'Три танкера удрят мини в Ормузкия проток, твърди Иран'),
    (0, "Russia strikes cargo vessel near Ukraine's Odesa"),
    (0, "Karadeniz'de üç gemi vuruldu: NATO ülkesi F-16'ları kaldırdı"),
    (0, 'Над 100 дрона в Черно море през тази година, ВМС са унищожили 35 опасни находки'),
    (0, 'Türkiye expands Black Sea surveillance as 275 suspicious objects detected'),
    (3, 'Turkey closes Bosphorus to ships after suspected mine'),
    (3, 'Turkey briefly stops traffic in Bosphorus Strait to defuse mine'),
    (3, 'The Bosphorus closed amid a mine report, probably a mine used by Russia to block Ukraine'),
    (2, 'Turkey disposes stray naval mine in Bosphorus'),
    (2, 'A sea mine was neutralized in the Bosphorus'),
    (2, 'Turkey Holds Talks With Russia and Ukraine After Mine Discovered in Bosphorus Strait'),
    (2, 'Turkey finds second mine off its coast near Bulgaria'),
    (2, 'Turkey discovers 2nd armed Ukrainian mine floating off coast'),
    (0, 'The movement of ships in the Bosphorus strait is suspended'),
]
MADE = [      # kind, headline. '-' = it does not count
    ('ship_hit', 'Cargo ship strikes sea mine off Odesa, crew evacuated'),
    ('ship_hit', "Turkish-owned bulker hits mine off Romania's coast"),
    ('ship_hit', 'Ship hits drifting mine near Sulina, Romanian navy says'),
    ('ship_hit', 'Mine damages grain ship near Chornomorsk'),
    ('ship_hit', 'Mine explosion damages tanker in the Black Sea'),
    ('navy_hit', 'Romanian minesweeper hits mine in Black Sea'),
    ('navy_hit', 'Bulgarian frigate damaged by sea mine off Varna'),
    ('laid', 'Russia lays mines in Black Sea shipping lanes, Ukraine says'),
    ('laid', 'Ukraine: Russian jets drop sea mines near Odesa ports'),
    ('laid', 'Russia accuses Ukraine of planting mines off Crimea'),
    ('laid', 'Russia mines approaches to Odesa port'),
    ('laid', 'Kyiv says Russia lays mines in Black Sea, Moscow denies it'),
    ('laid', 'Mines laid by Russia in Romanian waters, minister says'),
    ('threat', 'Russia threatens to mine Black Sea ports'),
    ('threat', 'Ukraine warns Russia may lay mines along Black Sea grain corridor'),
    ('closed', 'Turkey closes Bosphorus after drifting mine found'),
    ('closed', 'Bosphorus traffic suspended over suspected mine'),
    ('closed', 'Mine alert shuts Constanta port'),
    ('hurt', 'Two swimmers killed by sea mine at Odesa beach'),
    ('hurt', 'Sea mine kills two fishermen off Zatoka'),
    ('hurt', "Fishing boat hits mine off Turkey's Black Sea coast"),
    ('found', 'Bosphorus reopens after mine is cleared'),
    ('found', 'Mine found off Bulgarian coast, navy destroys it'),
    ('found', 'Mine laid by Russia cleared off Odesa'),
    ('found', 'Romanian divers destroy sea mine near Constanta'),
    ('found', "Drifting mine spotted off Turkey's Igneada"),
    ('maybe', 'Tanker may have hit a mine in the Black Sea'),
    ('maybe', 'Blast on tanker off Sulina, sea mine suspected'),
    ('talk', 'Turkey, Romania and Bulgaria extend joint mine-clearing mission in Black Sea'),
    ('talk', '161 naval mines neutralised in Black Sea since start of full-scale war'),
    ('talk', 'Britain and Norway plan to sweep Black Sea mines after ceasefire'),
    ('-', 'No mines found in Romanian waters after search, navy says'),
    ('-', 'Ship was not hit by a mine off Odesa, navy says'),
    ('-', 'Turkey denies reports of mines in the Bosphorus'),
    ('-', 'Russia denies laying mines in the Black Sea'),
    ('-', 'World War II mine destroyed off Sevastopol'),
    ('-', 'German-era sea mine found in Black Sea near Varna'),
    ('-', 'NATO navies train to clear mines in Black Sea exercise'),
    ('-', 'Two killed by land mine in Odesa region'),
    ('-', "Farmer's tractor hits mine in Mykolaiv region"),
    ('-', 'Car hits mine on road near Kherson, three dead'),
    ('-', 'Deminers clear 300 hectares of mines in Odesa region'),
    ('-', 'Houthis lay mines in Red Sea'),
    ('-', 'Tankers hit mines in Strait of Hormuz, Iran says'),
    ('-', 'Explosion at coal mine in Zonguldak, Black Sea Turkey'),
    ('-', 'Gold mine protest in Bulgaria near Black Sea coast'),
    ('-', 'Drone hits tanker off Romania'),
    ('-', 'Ship hit by drone as Romania searches the sea'),
    ('-', 'Mine workers strike at Black Sea port'),
    ('-', 'A friend of mine sails the Black Sea'),
    ('ship_hit', 'Суховантаж підірвався на морській міні поблизу Одеси'),
    ('ship_hit', 'На міні в Чорному морі підірвалося судно з зерном'),
    ('laid', 'Росія мінує підходи до портів Одещини, заявили у ВМС'),
    ('laid', 'Росіяни скидають морські міни в Чорному морі'),
    ('threat', 'Росія може замінувати Чорне море, попереджає розвідка'),
    ('closed', 'Порт Одеса закрили через дрейфуючу міну'),
    ('hurt', 'В Одесі на пляжі морська міна вбила двох людей, які купалися'),
    ('found', 'На узбережжя Одещини винесло морську міну'),
    ('-', 'ВМС спростували: судно не підривалося на міні біля Одеси'),
    ('-', 'На Одещині трактор підірвався на протитанковій міні'),
    ('-', 'На Херсонщині чоловік підірвався на міні в лісі'),
    ('-', 'У Чорному морі знищили міну часів Другої світової війни'),
    ('-', 'Міноборони: у Чорному морі два кораблі рф'),
    ('-', 'Через 15 хв поїзд до Одеси, море поруч'),
    ('ship_hit', 'Танкер подорвался на мине в Черном море'),
    ('navy_hit', 'Десантный корабль подорвался на мине у берегов Крыма'),
    ('laid', 'Украина ставит мины в Черном море, заявили в Минобороны РФ'),
    ('laid', 'ФСБ: Украина минирует акваторию Черного моря'),
    ('closed', 'Движение судов через Босфор приостановили из-за мины'),
    ('found', 'У берегов Крыма обнаружили морскую мину'),
    ('found', 'В Севастополе уничтожили дрейфующую мину'),
    ('-', 'Минобороны РФ: в Черном море уничтожены 15 катеров'),
    ('-', 'В Черном море уничтожена мина времен Второй мировой войны'),
    ('-', 'В Одесской области мужчина подорвался на мине в поле'),
    ('-', 'Сирена в Севастополе длилась 15 мин, море закрыто'),
    ('-', 'Румыния опровергла сообщения о мине в порту Констанца'),
    ('ship_hit', "Kuru yük gemisi Karadeniz'de mayına çarptı"),
    ('ship_hit', "Karadeniz'de gemi mayın patlaması sonucu hasar gördü"),
    ('laid', "Rusya Karadeniz'e mayın döşedi"),
    ('closed', 'İstanbul Boğazı mayın nedeniyle gemi trafiğine kapatıldı'),
    ('closed', "Boğaz'da mayın alarmı: Gemi trafiği askıya alındı"),
    ('hurt', "Karadeniz'de mayın patladı, iki balıkçı yaralandı"),
    ('found', 'Şile açıklarında sürüklenen mayın bulundu'),
    ('found', "Kefken'de mayın alarmı: SAS timleri etkisiz hale getirdi"),
    ('-', "MSB: Karadeniz'de görülen cisim mayın değil"),
    ('-', "Karadeniz'de mayın tatbikatı başladı"),
    ('-', "Karadeniz'de maden ocağında patlama"),
    ('-', "Kırım'da İkinci Dünya Savaşı'ndan kalma deniz mayını imha edildi"),
    ('-', "Mayıs ayında Karadeniz'de gemi kazası"),
    ('ship_hit', 'Navă cargo lovită de o mină marină în largul Constanței'),
    ('ship_hit', 'Un petrolier a lovit o mină în Marea Neagră'),
    ('laid', 'Rusia a plasat mine în Marea Neagră, lângă apele României'),
    ('closed', 'Portul Constanța, închis după descoperirea unei mine marine'),
    ('found', 'Mină marină distrusă de scafandrii militari la Corbu'),
    ('found', 'Mină în derivă, descoperită în apropiere de Mangalia'),
    ('-', 'MApN: obiectul găsit la Constanța nu este o mină marină'),
    ('-', 'Exercițiu de deminare în Marea Neagră'),
    ('-', 'Mină din al Doilea Război Mondial, detonată în Marea Neagră'),
    ('-', 'Petrolierul avariat în Marea Neagră, lovit de dronă'),
    ('-', 'Vino cu mine la Marea Neagră'),
    ('ship_hit', 'Кораб се натъкна на мина край Варна'),
    ('ship_hit', 'Товарен кораб удари плаваща мина в Черно море'),
    ('navy_hit', 'Български военен кораб се взриви на мина в Черно море'),
    ('laid', 'Русия поставя мини в Черно море, твърди Украйна'),
    ('closed', 'Затвориха пристанище Варна заради плаваща мина'),
    ('found', 'ВМС обезвредиха плаваща мина край Шабла'),
    ('found', 'Откриха морска мина край Созопол'),
    ('-', 'Корабът мина през Босфора'),
    ('-', 'Ферибот мина покрай Варна, море спокойно'),
    ('-', 'Мини круиз в Черно море'),
    ('-', 'ВМС: предметът край Варна не е мина'),
    ('-', 'Противоминно учение в Черно море'),
    ('-', 'Мина от Втората световна война край Бургас'),
    ('ship_hit', 'Bulk carrier strikes mine in Danube mouth near Vylkove'),
    ('ship_hit', 'Explosion on cargo ship off Romania caused by sea mine, ministry confirms'),
    ('ship_hit', 'Civilian tug sinks after hitting mine near Izmail'),
    ('found', 'Romanian fishermen find mine off Sulina'),
    ('found', 'Turkish navy neutralizes naval mine near Bosphorus'),
    ('found', 'Georgia detonates mine washed up at Batumi'),
    ('found', 'Sea mine washes up on beach in Bulgaria, tourists evacuated'),
    ('maybe', 'Possible mine blast rocks freighter near Odesa'),
    ('laid', "Ukraine's navy: Russia has resumed mining Black Sea corridor"),
    ('-', 'Kremlin: no mines were laid in Black Sea'),
    ('-', 'Insurers cut Black Sea war risk premium'),
    ('-', 'Ukraine, Russia agree prisoner swap in Istanbul'),
    ('-', 'Russian drone damages ship at Izmail port, fire put out'),
    ('-', 'Mine-resistant vehicles delivered to Ukraine through Romanian port of Constanta'),
    ('-', 'Lithium mine deal: Ukraine and US sign in Odesa'),
    ('-', "Romania's navy buys two minehunters from Britain"),
    ('-', 'Kyiv buys demining robots, trains sappers near Odesa'),
    ('-', 'Украинские дроны атаковали порт Новороссийск, пожар длился 40 мин'),
    ('-', 'Міністр оборони України відвідав Одесу'),
    ('-', 'Минимум два танкера загорелись в Черном море'),
    ('-', "Karadeniz'de fırtına: gemi karaya oturdu"),
    ('-', 'Vremea la mare: minime de 5 grade la Constanța'),
    ('-', 'România: salariul minim crește, navele rămân în port'),
    ('ship_hit', 'Турецкое судно наскочило на мину у берегов Румынии'),
    ('ship_hit', 'Біля Ізмаїла баржа підірвалася на морській міні'),
    ('found', 'Турция уничтожила мину у входа в Босфор'),
    ('found', 'Румънски водолази взривиха морска мина край Констанца'),
    ('found', 'Sulina: o mină marină a fost neutralizată de Forțele Navale'),
    ('found', "Zonguldak'ta sahile vuran mayın imha edildi"),
    ('ship_hit', 'Mayına çarpan gemi Tuna ağzında battı'),
    ('talk', 'Mine hunters from Turkey, Romania and Bulgaria start new Black Sea patrol'),
    ('-', 'Black Sea Fleet loses minesweeper to Ukrainian drone'),
    ('found', 'Two sea mines found in the Black Sea'),
    ('found', 'Russian mines in the Black Sea found off Constanta'),
    ('found', 'Naval mines detected near Odesa port'),
    ('-', 'Ukrainian mines in the Black Sea are a myth, hoax debunked'),
]

for want, head in REAL:
    check('L%d %s' % (want, head), B.level(head), want)
for want, head in MADE:
    check('%s: %s' % (want, head), (B.read(head) or {}).get('kind', '-'), want)

# ---- who lays the mines, and who says so ----
for head, by, says in [
        ('Russia lays mines in Black Sea shipping lanes, Ukraine says', 'russia', ['ukraine']),
        ('Ukraine: Russian jets drop sea mines near Odesa ports', 'russia', ['ukraine']),
        ('Russia accuses Ukraine of planting mines off Crimea', 'ukraine', ['russia'])]:
    r = B.read(head)
    check('by and says: ' + head, (r['by'], r['says']), (by, says))
check('one side: it is a claim', B.summary([('a', 'Russia lays mines in Black Sea, Ukraine says'), ('b', 'Ukraine: Russian jets drop sea mines near Odesa ports')]),
      "Ukraine says that Russia lays sea mines in the Black Sea. This is Ukraine's claim (2 outlets carry it).")
check('a hit ship', B.summary([('a', 'Cargo ship hits mine in Black Sea'), ('b', 'Mine damages grain ship near Chornomorsk')]),
      '2 outlets report that a ship hit a sea mine in the Black Sea.')
check('one outlet twice is one outlet', B.summary([('a', 'Cargo ship hits mine in Black Sea'), ('a', 'Ship hits mine off Odesa')]), None)
check('a find says so', 'a found mine alone is not a new danger' in B.summary([('a', 'Mine found off Bulgarian coast'), ('b', 'Two sea mines found in the Black Sea')]), True)
check('where: a place wins over a name', B.where('Turkish cargo ship hits mine off Romania'), ['romania'])

# ---- the pages ----
_buf = io.StringIO()
with contextlib.redirect_stdout(_buf):
    import corridor_registry as C
    import europe_signal_matcher as M
    import rhetoric_tracker_bulgaria as BG
    import rhetoric_tracker_romania as RO
    import rhetoric_tracker_turkey as TT
    import turkey_signal_interpreter as T
    import ukraine_signal_interpreter as U

NOW = datetime.now(timezone.utc).isoformat()


def arts(heads):
    return [{'title': h, 'url': 'https://o%d.example/a' % i, 'source': 'Outlet %d' % i, 'publishedAt': NOW, 'published': NOW,
             'language': 'en', 'feed_type': 'google_news', 'source_type': 'gnews'} for i, h in enumerate(heads)]


def country(mod, heads):
    t = mod.tracker
    for f in ('fetch_rss', 'fetch_gdelt', 'fetch_newsapi', 'fetch_social', 'fetch_brave', 'write_spokes'):
        setattr(t, f, lambda *a, **k: [])
    t.c = dict(t.c, spoke_builder=None)
    t.fetch_google = lambda: [dict(a, feed_type='gdelt') for a in arts(heads)]
    import europe_rhetoric_engine as E
    E.direct_feeds = None
    with contextlib.redirect_stdout(io.StringIO()):
        x = t._scan(7)
    return x['theatre_level'], sorted(w['id'] for w in x['tripwires_global'] if w['grade'] == 'corroborated')


def russia(heads):
    return M.vector_cooccurrence('russia', arts(heads), publisher_free=True)[0]['black_sea']


def turkey(heads):
    corpus = T._corpus_for({'articles_en': arts(heads), 'articles_tr': [], 'articles_other': []})[1]
    return {r['id']: r['status'] for r in T._score_red_lines(corpus) if r['status'] != 'INACTIVE'}


def ukraine(heads):
    lines = U._score_red_lines(U.build_corpus({'articles_en': arts(heads)}, strict=True))
    return next(r['status'] for r in lines if r['id'] == 'grain_corridor_disruption')


def route(heads):
    C._GDELT_GATEWAY, C._gw_gdelt = True, lambda *a, **k: arts(heads)
    return (C._adapter_route_events(C.CORRIDORS['black_sea_grain_corridor']) or {}).get('state_hint')


FIND_BG = ['Navy destroys drifting mine off the Bulgarian coast', 'Mine found near the Bulgarian coast, navy says']
FIND_RO = ["Sea mine washed ashore in Romania, navy destroys it off Romania's coast", "Romanian divers destroy sea mine off Romania's coast"]
FIND_UA = ['Naval mine found near Odesa, navy destroys it in explosion', 'Drifting mine neutralised off Odesa port']
HIT_RO = ["Cargo ship hits mine off Romania's coast", 'Ship strikes sea mine off Sulina, Romanian navy says']
HIT_UA = ['Cargo ship hits mine off Odesa', 'Ship strikes sea mine near Odesa port, crew safe']
LAID_RO = ['Russia lays sea mines off Romania, minister says', 'Romania says Russia laid mines in Romanian waters']
LAID_UA = ['Russia lays mines in Black Sea near Odesa, Ukraine says', 'Ukraine: Russian jets drop sea mines near Odesa ports']
SHUT = ['Bosphorus closed to ships after drifting mine found', 'Turkey: Bosphorus closed as navy clears mine']
LAND = ['Two killed by mine in Odesa region', 'Mine kills farmer near Odesa']
DENIED = ["Romania denies report of mine off Romania's coast", "Ship was not hit by a mine off Romania's coast, navy says"]
DRONE_BG = ['Drones hit cargo ship off the Bulgarian coast', "Tanker on fire after drone strike off Bulgaria's coast"]
DRONE_RO = ['Drones hit merchant ships in Romanian territorial waters', "Russian drone hit ships off Romania's coast"]

check('Bulgaria: a found mine is not a drone attack on a ship', country(BG, FIND_BG), (2, ['sea_mine_bg']))
check('Romania: a found mine stays at L2', country(RO, FIND_RO), (2, ['sea_mine']))
check('Romania: a hit ship reads L3', country(RO, HIT_RO), (3, ['mine_hits_ship']))
check('Romania: one outlet stays at L2', country(RO, HIT_RO[:1]), (2, []))
check('Romania: new mines read L4', country(RO, LAID_RO), (4, ['mines_laid']))
check('Romania: a denial does not count', country(RO, DENIED)[1], [])
check('Romania: a mine off Odesa is not in Romanian water', country(RO, HIT_UA), (0, []))
check('Romania: drones on ships read as before', country(RO, DRONE_RO), (3, ['ship_struck_romanian_waters']))
check('Bulgaria: drones on ships read as before', country(BG, DRONE_BG), (3, ['ship_struck_bg_waters']))

for name, heads, want in [('a hit ship', HIT_UA, 4), ('new mines', LAID_UA, 4), ('a closed Bosphorus', SHUT, 3), ('a find', FIND_UA, 2),
                          ('land mines', LAND, 0), ('denials', DENIED, 0)]:
    check('Russia, the Black Sea line: ' + name, russia(heads), want)
check('Russia: one outlet with a hit ship stays at L2', russia(HIT_UA[:1]), 2)
check('Russia: drones on ships read as before', russia(['Russian drones hit cargo ship off Odesa, port damaged', 'Ship struck by drone in Black Sea']), 4)

check('Turkey: a strait closed by a mine is not pressure from Ankara', turkey(SHUT), {'black_sea_mines': 'BREACHED'})
check('Turkey: a strait that Ankara closes reads as before', turkey(['Turkey closes straits to Russian ships', 'Turkey: Bosphorus closed to warships']), {'straits_restriction': 'BREACHED'})
check('Turkey: a found mine lights nothing', turkey(["Mine found off Turkey's Igneada", 'Turkish navy neutralizes naval mine near Bosphorus']), {})
check('Turkey: a Turkish ship that hits a mine counts', turkey(['Turkish cargo ship hits mine off Romania', 'Turkish-owned vessel hits mine in Black Sea']), {'black_sea_mines': 'BREACHED'})
by = TT._classify_articles(arts(['Turkish navy neutralizes naval mine near Bosphorus']))
check('Turkey: the story is on the Black Sea lane', len(by['black_sea_straits']), 1)

for name, heads, want in [('a hit ship', HIT_UA, 'BREACHED'), ('new mines', LAID_UA, 'BREACHED'), ('a closed Bosphorus', SHUT, 'APPROACHING'),
                          ('a find', FIND_UA, 'INACTIVE'), ('land mines', LAND, 'INACTIVE'), ('a mine off Romania', HIT_RO, 'INACTIVE')]:
    check('Ukraine, the grain corridor: ' + name, ukraine(heads), want)
check('Ukraine, the grain corridor: phrases read as before', ukraine(['Grain ship hit in Odesa', 'Second grain ship hit near Odesa']), 'BREACHED')

for name, heads, want in [('a hit ship', HIT_UA, 'impaired'), ('a find', ['Sea mine found near Odesa', 'Sea mine destroyed off Odesa'], None), ('a closed Bosphorus', SHUT, 'impaired')]:
    check('The corridor registry: ' + name, route(heads), want)

print('%d failed' % failed)
sys.exit(1 if failed else 0)
