"""
direct_feeds_list.py -- Asifah Analytics, Europe backend
v1.0.0 -- 27 December 2026

The free public feeds that direct_feeds.py reads when Google News refuses a search.

Each feed was opened on Dec 27 2026 and checked: it is the outlet's own address, it
had stories of the last few days, and the stories had links and dates. Left out:
sites that refuse automated reading, and sites that refuse this server (HTTP 403).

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
    'helsinki': {'name': 'Helsinki Times', 'url': 'https://www.helsinkitimes.com/?format=feed&type=rss', 'lang': 'en',
        'aka': ('helsinkitimes.com', 'helsinkitimes.fi')},
    'aje': {'name': 'Al Jazeera', 'url': 'https://www.aljazeera.com/xml/rss/all.xml', 'lang': 'en', 'region': True,
        'aka': ('aljazeera.com', 'Al Jazeera English')},
    'moldova1': {'name': 'Moldova 1', 'url': 'https://moldova1.md/rss', 'lang': 'ro',
        'aka': ('moldova1.md',)},
    'novinite': {'name': 'Novinite', 'url': 'https://www.novinite.com/services/news_rdf.php', 'lang': 'en',
        'aka': ('novinite.com', 'Novinite.com', 'Sofia News Agency')},
    'lsm': {'name': 'LSM', 'url': 'https://eng.lsm.lv/rss/', 'lang': 'en',
        'aka': ('eng.lsm.lv', 'lsm.lv', 'LSM.lv', 'Public Broadcasting of Latvia')},
}

COUNTRIES = {
    'romania': {
        'feeds': ['digi24', 'g4', 'romins'],
        'words': ['romania*', 'românia', 'românesc', 'român*', 'bucharest', 'bucurești', 'constanța', 'tulcea', 'galați', 'dan',
                  'mapn', 'nicușor dan', 'marea neagră', 'black sea']},
    'finland': {
        'feeds': ['helsinki', 'aje'],
        'words': ['finland*', 'finnish', 'finn*', 'helsinki', 'stubb', 'orpo', 'lappeenranta', 'kotka', 'suomi']},
    'moldova': {
        'feeds': ['moldova1'],
        'words': ['moldova*', 'moldoven*', 'chișinău', 'chisinau', 'sandu', 'transnistria*', 'tiraspol', 'găgăuzia', 'gagauzia']},
    'bulgaria': {
        'feeds': ['novinite'],
        'words': ['bulgaria*', 'sofia', 'varna', 'burgas', 'radev', 'lukoil', 'turkstream']},
    'baltics': {
        'feeds': ['lsm', 'aje'],
        'words': ['latvia*', 'riga', 'daugavpils', 'rinkēvičs', 'estonia*', 'tallinn', 'lithuania*', 'vilnius', 'baltic*',
                  'rail baltica']},
}
