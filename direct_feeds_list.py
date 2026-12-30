"""
direct_feeds_list.py -- Asifah Analytics, Europe backend
v1.1.0 -- 30 December 2026: outlets that refuse this server are out, others are in their place
v1.0.0 -- 27 December 2026

The free public feeds that direct_feeds.py reads when Google News refuses a search.

Each feed was opened on Dec 27 2026 and checked: it is the outlet's own address, it
had stories of the last few days, and the stories had links and dates. Left out:
sites that refuse automated reading, and sites that refuse this server (HTTP 403).
Dec 30 2026, after three days of feed health: Helsinki Times refused all 9 checks (403).
Moldova, Bulgaria and the Baltic states had one outlet of their own each, so they get more.

FEEDS
  name    the outlet's own name, as it is counted
  aka     other names for the same outlet, so that it never counts twice
  region  True: the outlet covers many countries, so its headline must name this one
  lang    the feed's language

COUNTRIES
  feeds   read in this order
  words   a story counts only when one of these is in it. Whole words; a * ends an open word.
  local   more words, for the country's own outlets only: names that mean something else abroad
  without phrases to look past, such as "South Sudan" for Sudan
"""

BACKEND = 'europe'

FEEDS = {
    'digi24': {'name': 'Digi24', 'url': 'https://www.digi24.ro/rss', 'lang': 'ro',
        'aka': ('digi24.ro',)},
    'g4': {'name': 'G4Media', 'url': 'https://www.g4media.ro/feed', 'lang': 'ro',
        'aka': ('g4media.ro', 'G4Media.ro')},
    'romins': {'name': 'Romania Insider', 'url': 'https://www.romania-insider.com/feed', 'lang': 'en',
        'aka': ('romania-insider.com', 'Romania-Insider.com')},
    'kaleva': {'name': 'Kaleva', 'url': 'https://www.kaleva.fi/feedit/rss/managed-listing/rss-uusimmat/', 'lang': 'fi',
        'aka': ('kaleva.fi',)},
    'barents': {'name': 'The Barents Observer', 'url': 'https://www.thebarentsobserver.com/?lab_viewport=rss', 'lang': 'en', 'region': True,
        'aka': ('thebarentsobserver.com',)},
    'aje': {'name': 'Al Jazeera', 'url': 'https://www.aljazeera.com/xml/rss/all.xml', 'lang': 'en', 'region': True,
        'aka': ('aljazeera.com', 'Al Jazeera English')},
    'moldova1': {'name': 'Moldova 1', 'url': 'https://moldova1.md/rss', 'lang': 'ro',
        'aka': ('moldova1.md',)},
    'moldovalive': {'name': 'Moldova Live', 'url': 'https://moldovalive.md/feed/', 'lang': 'en',
        'aka': ('moldovalive.md',)},
    'unimedia': {'name': 'Unimedia', 'url': 'https://unimedia.info/rss/news.xml', 'lang': 'ro',
        'aka': ('unimedia.info',)},
    'novinite': {'name': 'Novinite', 'url': 'https://www.novinite.com/services/news_rdf.php', 'lang': 'en',
        'aka': ('novinite.com', 'Novinite.com', 'Sofia News Agency')},
    'mediapool': {'name': 'Mediapool', 'url': 'https://www.mediapool.bg/rss', 'lang': 'bg',
        'aka': ('mediapool.bg',)},
    'chasa24': {'name': '24 Chasa', 'url': 'https://www.24chasa.bg/rss', 'lang': 'bg',
        'aka': ('24chasa.bg', '24 часа')},
    'lsm': {'name': 'LSM', 'url': 'https://eng.lsm.lv/rss/', 'lang': 'en',
        'aka': ('eng.lsm.lv', 'lsm.lv', 'LSM.lv', 'Public Broadcasting of Latvia')},
    'bnn': {'name': 'Baltic News Network', 'url': 'https://bnn-news.com/feed', 'lang': 'en', 'region': True,
        'aka': ('bnn-news.com', 'BNN')},
}

COUNTRIES = {
    'romania': {
        'feeds': ['digi24', 'g4', 'romins'],
        'words': ['romania*', 'românia', 'românesc', 'român*', 'bucharest', 'bucurești', 'constanța', 'tulcea', 'galați', 'dan',
                  'mapn', 'nicușor dan', 'marea neagră', 'black sea']},
    'finland': {
        'feeds': ['kaleva', 'barents', 'aje'],
        'words': ['finland*', 'finnish', 'finn*', 'helsinki', 'stubb', 'orpo', 'lappeenranta', 'kotka', 'suomi', 'suome*',
                  'suomalai*'],
        'local': ['itäraja*', 'rajavartio*', 'puolustusvoim*']},
    'moldova': {
        'feeds': ['moldova1', 'moldovalive', 'unimedia'],
        'words': ['moldova*', 'moldoven*', 'chișinău', 'chisinau', 'sandu', 'transnistr*', 'tiraspol', 'găgăuzia', 'gagauzia']},
    'bulgaria': {
        'feeds': ['novinite', 'mediapool', 'chasa24'],
        'words': ['bulgaria*', 'sofia', 'varna', 'burgas', 'radev', 'lukoil', 'turkstream', 'българ*', 'софия',
                  'варна', 'бургас', 'радев*', 'лукойл']},
    'baltics': {
        'feeds': ['lsm', 'bnn', 'aje'],
        'words': ['latvia*', 'riga', 'daugavpils', 'rinkēvičs', 'estonia*', 'tallinn', 'lithuania*', 'vilnius', 'baltic*',
                  'rail baltica']},
}
