"""Jan 1 2027: Euronews for Politico Europe, Polsat News for BBC Europe, Mediapool out.
No network: every feed is a stand-in. Headlines are real unless marked (made up)."""
import contextlib
import io
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
for k in list(os.environ):
    if 'REDIS' in k:
        os.environ.pop(k)

with contextlib.redirect_stdout(io.StringIO()):
    import direct_feeds_list
    import europe_feeds as F
    import rhetoric_tracker_belarus as B
    import rhetoric_tracker_hungary as H
    import rhetoric_tracker_poland as P
    import rhetoric_tracker_russia as R
    import rhetoric_tracker_ukraine as U
    import russia_front_spokes as S

OK = True


def check(name, got, want):
    global OK
    good = got == want
    OK &= good
    print('%s %s%s' % ('PASS' if good else 'FAIL', name, '' if good else ': got %r, want %r' % (got, want)))


# 1. the lists -------------------------------------------------------------
lists = {'belarus': [(f['name'], f['url']) for f in B.RSS_FEEDS],
         'ukraine': [(f['name'], f['url']) for f in U.RSS_FEEDS],
         'russia': [(f['name'], f['url']) for f in R.RSS_SOURCES.values()],
         'poland': [(f[1], f[0]) for f in P.RSS_FEEDS]}
with open(os.path.join(HERE, 'rhetoric_tracker_hungary.py'), encoding='utf-8') as fh:
    hungary = fh.read()
for t, feeds in lists.items():
    check(t + ' no longer asks Politico Europe or BBC Europe',
          [u for _, u in feeds if 'politico.eu' in u or 'bbci' in u], [])
check('Hungary no longer asks Politico Europe', 'politico.eu/feed' in hungary, False)
check('Hungary keeps one Euronews feed', hungary.count('https://www.euronews.com/rss'), 1)
for t in ('belarus', 'ukraine', 'russia'):
    check(t + ' reads Euronews once', [u for n, u in lists[t] if n == 'Euronews'], ['https://www.euronews.com/rss'])
check('Poland reads Polsat News', [u for n, u in lists['poland'] if n == 'Polsat News'],
      ['https://www.polsatnews.pl/rss/polska.xml'])
check('Mediapool is out', 'mediapool' in direct_feeds_list.FEEDS, False)
check('Bulgaria keeps two outlets of its own', direct_feeds_list.COUNTRIES['bulgaria']['feeds'], ['novinite', 'chasa24'])

# 2. one outlet, one name --------------------------------------------------
same = F.one_name([{'url': 'https://www.euronews.com/a', 'source': 'euronews.com'},
                   {'url': 'https://pl.euronews.com/a', 'source': {'name': 'GDELT (pol)', 'x': 1}},
                   {'url': 'https://www.polsatnews.pl/b', 'source': 'polsatnews.pl'},
                   {'url': 'https://noteuronews.com/c', 'source': 'noteuronews.com'}, {'source': 'x'}, None])
check('GDELT and the direct feed give one name', [a and a['source'] for a in same],
      ['Euronews', {'name': 'Euronews', 'x': 1}, 'Polsat News', 'noteuronews.com', 'x', None])

# 3. the Polish feed: what is kept -----------------------------------------
NOW = datetime.now(timezone.utc)
KEEP = ['MSZ reaguje na działania Rosji, przekazano notę protestacyjną. "Stanowczo potępiamy"',
        'Co dalej z polskimi żołnierzami w Libanie? Prezydent Karol Nawrocki zdecydował',
        '"Pilne" rozmowy Tuska z prezydentami Ukrainy i Finlandii. Omówiono sytuację bezpieczeństwa',
        'Szef BBN zażądał zapisu obrad rządu, w tle bazy USA. Jest odpowiedź z KPRM',
        '"Ma kompleks Polski". Ekspert o zachowaniu Putina. W tle incydent z dronem',
        'Trwa rosyjski atak na Ukrainę, wysłano alerty RCB. "Reaguj na sygnały alarmowe"']
DROP = ['Wyniki Lotto na 31 grudnia 2026. Sprawdź szczęśliwe liczby',
        'Turystę porwała lawina, dramatyczna akcja TOPR. Ratownicy mówią o "cudzie"',
        'Pijany 30-latek pomylił nie tylko mieszkania. Wezwano policję',
        'Sylwester z politykiem? Polacy wskazali swoich faworytów',
        'Bryczka wpadła do potoku. Groźny wypadek w Białym Dunajcu',
        'Podpalenie samochodu w Radomiu. Policja zatrzymała 30-latka',            # (made up) plain crime
        'Pierwsza rakieta świata wraca na kort. Świątek zagra w Australii']       # (made up) tennis


class Page:
    def __init__(self, code, titles=(), desc='', hours=2):
        self.status_code = code
        items = ''.join('<item><title>%s</title><link>https://www.polsatnews.pl/%d</link><description>%s</description>'
                        '<pubDate>%s</pubDate></item>' % (escape(t), i, escape(desc),
                                                          format_datetime(NOW - timedelta(hours=hours)))
                        for i, t in enumerate(titles))
        self.content = ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>x</title>%s'
                        '</channel></rss>' % items).encode()


def fetch(page, source='Polsat News', url='https://feed.example/x'):
    said, records = io.StringIO(), []
    P.requests.get, old = (lambda *a, **k: page), P.requests.get
    P._fh_record, old_rec = (lambda *a, **k: records.append(k)), P._fh_record
    P._fh_last__fetch_rss.clear()
    try:
        with contextlib.redirect_stdout(said):
            got = P._fetch_rss(url, source, 0.8)
    finally:
        P.requests.get, P._fh_record = old, old_rec
    return got, said.getvalue(), records


got, said, rec = fetch(Page(200, DROP * 3 + KEEP))
check('keeps the security stories, past the first 20', [a['title'] for a in got], KEEP)
check('drops lottery, crime, weather and tennis', [t for t in DROP if t in [a['title'] for a in got]], [])
check('files them as Polish, under the outlet name', {(a['lang'], a['source']) for a in got}, {('pol', 'Polsat News')})
check('the log says how many were kept', '6 kept of 27' in said, True)
got, _, _ = fetch(Page(200, ['Tusk o dronie - to była prowokacja Rosji']))               # (made up)
check('a dash in a headline is not a publisher', P._ER.outlet_of(got[0]), 'polsat news')
got, _, _ = fetch(Page(200, KEEP, hours=24 * 9))
check('old stories are dropped', got, [])

# 4. a refusal is recorded as one ------------------------------------------
got, said, rec = fetch(Page(403), 'Notes from Poland')
check('403: nothing read, and the log and feed health say so',
      (got, 'HTTP 403' in said, rec[0].get('http_status'), rec[0].get('items')), ([], True, 403, 0))
got, said, rec = fetch(Page(200, DROP))
check('200 with nothing on topic is not a refusal', (got, rec[0].get('http_status'), rec[0].get('items')), ([], 200, 0))

# 5. Polish headlines as events --------------------------------------------


def art(title, source, desc='', lang=None):
    a = {'title': title, 'source': source, 'description': desc, 'url': 'https://%s.example/1' % re.sub(r'\W', '', source)}
    if lang:
        a['lang'] = lang
    return a


def polsat(title, desc=''):
    return art(title, 'Polsat News', desc, 'pol')


def kind(*arts):
    e = P._poland_event(list(arts))
    return e and e['kind']


NFP_AIR = art('Russian drone crashed in Poland after airspace violation', 'Notes from Poland')    # (made up)
NFP_SAB = art('Poland arrests three over railway sabotage ordered by Russia', 'Notes from Poland')  # (made up)
# all made up, in the words such stories use
for t, d in (('Rosyjski dron spadł pod Zamościem', 'Dron naruszył polską przestrzeń powietrzną i spadł na pole.'),
             ('Obiekt wleciał nad Polskę od strony Białorusi', ''),
             ('Dron eksplodował na Lubelszczyźnie', 'Bezzałogowiec rozbił się w nocy na terytorium Polski.'),
             ('Dron nad Polską. Jest komunikat wojska', 'Doszło do naruszenia polskiej przestrzeni powietrznej.')):
    check('airspace event: ' + t, kind(NFP_AIR, polsat(t, d)), 'airspace')
for t, d in (('Dywersja na kolei. Trzy osoby zatrzymane', 'Działali na zlecenie rosyjskich służb.'),
             ('Podpalenie hali w Warszawie. Są zarzuty', 'Prokuratura: zlecenie przyszło z Rosji.')):
    check('sabotage event: ' + t, kind(NFP_SAB, polsat(t, d)), 'sabotage')
for t, d in (('Podpalenie samochodu w Radomiu. 30-latek zatrzymany', 'Motywem był konflikt sąsiedzki.'),
             ('Dron nad Litwą. Poderwano myśliwce', 'Naruszył litewską przestrzeń powietrzną.'),
             ('Tusk ostrzega: dron może znów naruszyć polską przestrzeń powietrzną', ''),
             ('Wojsko kupuje drony', 'Umowa na polskie bezzałogowce.'),
             ('"Ma kompleks Polski". Ekspert o zachowaniu Putina. W tle incydent z dronem', '')):
    check('no event: ' + t, kind(NFP_AIR, NFP_SAB, polsat(t, d)), None)
check('one outlet twice is one outlet',
      kind(polsat('Dron spadł pod Zamościem', 'Dron naruszył polską przestrzeń powietrzną.'),
           polsat('Dron wleciał nad Polskę', '')), None)

# 5b. A denial is not an event -------------------------------------------------
# made up, in the words the Polish army and the papers use
NO = ['Nie było naruszenia polskiej przestrzeni powietrznej, informuje wojsko o dronie',
      'Dron przy granicy. Nie doszło do naruszenia polskiej przestrzeni powietrznej',
      'Rosyjski dron nie naruszył polskiej przestrzeni powietrznej',
      'Wojsko o dronie: nie stwierdzono naruszenia polskiej przestrzeni powietrznej',
      'Dron nad Bugiem. Naruszenia polskiej przestrzeni powietrznej nie odnotowano',
      'Wojsko zaprzecza, że dron naruszył polską przestrzeń powietrzną',
      'Dowództwo dementuje: dron nie wleciał nad Polskę',
      'Brak naruszenia polskiej przestrzeni powietrznej. Komunikat o dronach',
      'Drone near border: no violation of Polish airspace, army says',
      'Russian drone did not enter Polish airspace, military says',
      'Poland denies drone entered Polish airspace',
      'No Polish airspace violation after drone alert, army says',
      'Poland says no evidence that drone entered Polish airspace',
      "Drone didn't fly into Polish airspace, Warsaw says",
      'Poland rules out drone incursion after radar alert',
      'Polish airspace was not violated by drones, army says',
      'Wojsko: żaden dron nie naruszył polskiej przestrzeni powietrznej',
      'Żaden z dronów nie wleciał w polską przestrzeń powietrzną',
      'DORSZ: nie zaobserwowano naruszenia przestrzeni powietrznej RP',
      'Dron nad Białorusią. Wojsko: nie doszło do naruszenia przestrzeni powietrznej Polski',
      'Nie ma dowodów na to, że dron naruszył polską przestrzeń powietrzną',
      'Nie potwierdzono naruszenia polskiej przestrzeni powietrznej przez drona',
      'Szef MON: drony nie przekroczyły granicy, nie było naruszenia przestrzeni powietrznej',
      'Nie było wtargnięcia rosyjskiego drona w polską przestrzeń powietrzną',
      'Nie zarejestrowano żadnego naruszenia polskiej przestrzeni powietrznej. Drony nad Ukrainą',
      'Polska przestrzeń powietrzna nie została naruszona, drony spadły na Ukrainie',
      'Wojsko: rakieta nie wleciała w polską przestrzeń powietrzną',
      'Nieprawdą jest, że dron naruszył polską przestrzeń powietrzną',
      'No drones entered Polish airspace overnight, army says',
      'Polish military: no breach of airspace during Russian drone attack on Ukraine',
      'None of the drones entered Polish airspace, army says',
      'Polish army says drones did not cross into Poland, no airspace violation',
      'Poland: no airspace violations recorded during overnight drone attack',
      'Polish army denies drone incursion',
      'Reports that drone entered Polish airspace are false, army says',
      'Poland scrambles jets, no airspace violation reported after drone attack',
      'Polish airspace not violated during Russian drone strike',
      'Poland says there was no drone incursion',
      'Drone did not cross into Poland, says army']
for t in NO:
    a = polsat(t) if re.search('[ąćęłńóśźżŚŻ]|Brak', t) else art(t, 'TVP World')
    check('denial, no event: ' + t, kind(a, dict(a, source='Notes from Poland', url='https://nfp.example/2')), None)
    check('denial, no thread: ' + t, P._only_denies(a), True)
YES = ['Dron naruszył polską przestrzeń, nie odnaleziono szczątków',
       'Dron naruszył polską przestrzeń powietrzną. Nie ma rannych',
       'Dron nie tylko naruszył polską przestrzeń powietrzną, ale i spadł na dom',
       'Nie pierwszy dron, który naruszył polską przestrzeń powietrzną',
       'Wojsko nie zestrzeliło drona, który naruszył polską przestrzeń powietrzną',
       'Kreml zaprzecza, że dron naruszył polską przestrzeń powietrzną',
       'Drone entered Polish airspace, no damage found',
       'No injuries after drone entered Polish airspace',
       'Not the first drone incursion into Polish airspace this month',
       'Poland denies shooting down drone that entered Polish airspace',
       'Russia denies drone entered Polish airspace',
       'Russian drone did not violate Polish airspace, says Kremlin',
       'Drone crashed in Poland, army did not detect it',
       'Nie ma wątpliwości, że rosyjski dron naruszył polską przestrzeń powietrzną',
       'Nie wiadomo, skąd wleciał dron nad Polskę',
       'Dron, który naruszył polską przestrzeń powietrzną, nie był uzbrojony',
       'Dron wleciał nad Polskę, wojsko nie wykryło go na czas',
       'Rosyjskie drony naruszyły polską przestrzeń powietrzną. Tusk: nie damy się zastraszyć',
       'Dron naruszył polską przestrzeń powietrzną, nie doszło do wybuchu',
       'Drone entered Polish airspace, did not explode, army says',
       'No doubt Russian drone violated Polish airspace, Tusk says',
       'Drones that entered Polish airspace were not armed',
       'Drone entered Polish airspace but did not cross into Germany',
       'Poland does not rule out drone incursion was deliberate',
       'Poland rejects Russian denial over drone incursion',
       'Army failed to stop drone that entered Polish airspace',
       'Drone entered Polish airspace, no evidence of sabotage',
       'Poland says drone incursion was no accident',
       'Drone incursion into Poland not an accident, Tusk says',
       'Poland did not shoot down drone that entered Polish airspace']
for t in YES:
    a = polsat(t) if re.search('[ąćęłńóśźż]', t) else art(t, 'TVP World')
    check('still an event: ' + t, kind(a, dict(a, source='Notes from Poland', url='https://nfp.example/2')), 'airspace')
    check('still lights a thread: ' + t, P._only_denies(a), False)
check('the body can deny what the headline leaves open',
      kind(*[art('Drone alert in eastern Poland', s, 'The army said the drone did not enter Polish airspace.')
             for s in ('TVP World', 'Notes from Poland')]), None)
check('a denial in the body of a real event changes nothing',
      kind(*[art('Drone crashed in Poland', s, 'A second drone did not enter Polish airspace.')
             for s in ('TVP World', 'Notes from Poland')]), 'airspace')
for t, want in (('Poland rules out sabotage in rail fire, two people detained', None),
                ('Poland does not rule out sabotage, two people detained', 'sabotage'),
                ('Polska: to nie był akt dywersji. Dwie osoby zatrzymane', None),
                ('Polska prokuratura nie wyklucza dywersji. Dwie osoby zatrzymane', 'sabotage')):
    check('sabotage: ' + t, kind(*[art(t, s) for s in ('TVP World', 'Notes from Poland')]), want)
said = []
P._build_front_spoke, real_spoke = (lambda *a, **k: said.extend(a[2]) or {}), P._build_front_spoke
P._write_front_spoke, real_write = (lambda s: None), P._write_front_spoke
P._write_russia_spoke({}, [polsat(NO[2]), polsat(YES[0])], [], [])
P._build_front_spoke, P._write_front_spoke = real_spoke, real_write
check('the Russia wheel gets the denial marked', [i.get('threads_only') for i in said], [(), None])

# 6. Poland's own army does not light a Russia thread ----------------------
home = dict(polsat('Rosyjski dron nad Polską. Wojsko wydało komunikat', 'Służby przy granicy.'),
            threads_only=P.POLISH_FEED_THREADS)
ev = S.read_front([home], P._POLAND_SPOKE_RX, headline_rule=True)
check('a Polish story lights drones only', {k for k, v in ev['outlets'].items() if v}, {'kinetic'})
free = {k: v for k, v in home.items() if k != 'threads_only'}
check('without the mark nothing changes for others',
      {k for k, v in S.read_front([free], P._POLAND_SPOKE_RX, headline_rule=True)['outlets'].items() if v},
      {'kinetic', 'military', 'border'})

print('ALL PASSED' if OK else 'SOME FAILED')
sys.exit(0 if OK else 1)
