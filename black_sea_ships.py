"""
black_sea_ships.py -- Asifah Analytics
v1.0.0 -- 1 January 2027

DRONES AND MISSILES THAT HIT SHIPS off Romania and Bulgaria, read from the headline.

Two faults this file answers:
1. The pages had a short list of phrases. "Drones struck two ships off the coast of Bulgaria; one sank" read as
   nothing, and a proposal that says "off the Bulgarian coast" read as a hit.
2. Google News sometimes gives an old story a new date. On 1 January 2027 two October stories about ships off Bulgaria
   stood in the scan with dates of 28 and 31 December, and one about Romania with 30 December. Read by words alone,
   the two would have raised Bulgaria to L3.

hit(headline)               True when the headline reports that a drone or a missile hit a ship.
where(headline)             the country whose water it names ('romania', 'bulgaria', ...).
new_hits(articles, country) the stories that count as NEW: three outlets inside 48 hours, or one story whose date does
                            not come from Google News, and the other stories within three days of it. A real attack
                            fills dozens of outlets in hours; an old story that comes back with a new date is alone.
The two-outlet check for L3 is the caller's, as before. Sea mines are not read here (black_sea_mines.py).
Six languages: English, Ukrainian, Russian, Turkish, Romanian, Bulgarian. No network, and nothing here raises an error.
"""

import re
from datetime import datetime, timedelta, timezone

import black_sea_mines as _B
from recency_gate import parse_published

__version__ = '1.0.0'

BURST_OUTLETS, BURST_HOURS, NEAR_HOURS, OLD_LINK_DAYS = 3, 48, 72, 10

_rx, _clean = _B._rx, _B._clean

_WEAPON = _rx(r"\b(?:drones?|uavs?|usvs?|missiles?|rockets?)\b|\bдрон\w*|\b(?:морськ|морск)\w* дрон\w*|\bбпла\b|\b(?:безпілот|беспилот|безпилот)\w*|\bракет\w*|\bdron\w*|\brachet\w*|\bs?iha\w*|\bfuze\w*")
_SHIP = _rx(r"\b" + _B._TRADE + r"\b|\bfreighter\b|\b(?:bulk|lpg|container|cargo) (?:carrier|ship|vessel)s?\b|\b(?:контеинеровоз|корабоплавателн|плавателн|суден)\w*|\bcargobot\w*|\bvapoare\w*")
_ATTACKED = _rx(r"\b(?:struck|attack(?:s|ed)?|strikes?|bombed|torpedoed|drone-(?:hit|struck)|hit by)\b|\bударен\w*|\bудариха\b|\bпоразен\w*|\bпоразих\w*|\bатак\w*|\bураж\w*|\bуразил\w*|\bатаков\w*|\batac\w*|\blovit\w*|\bsaldiri\w*|\bvurul\w*")
_HURT = _rx(
    r"\b(?:hits?|struck|strikes?|attack(?:s|ed)?|sinks?|sank|sunk|sinking|sinkings|capsiz\w*|damag\w*|ablaze|on fire|burn(?:s|ing|ed)?|fire|drone-hit|targeted)\b",
    r"\b(?:удар\w*|порази\w*|поразен\w*|потън\w*|потъва\w*|атак\w*|взрив\w*|подпал\w*|пожар\w*|урази\w*|ураж\w*|вдари\w*|затону\w*|тоне|тонет|пошкод\w*|поврежд\w*|влучи\w*|попал\w*|загор\w*|спалах\w*)\b",
    r"\b(?:lovi\w*|atac\w*|scufund\w*|avari\w*|incendi\w*|flacari|foc|vur\w*|saldir\w*|batt\w*|batir\w*|batti|hasar\w*|yangin\w*|isabet)\b")
# The act itself: "drones hit 3 ships", "ship sinks after a drone attack". It counts even beside a reaction.
_ACT = _rx(
    r"\b(?:drones?|missiles?|uavs?)\b(?: [\w'-]+){0,3}? (?:hits?|struck|sink|sank|sunk|damaged?|attacked|set)\b",
    r"\b(?:drones?|missiles?|uavs?) strikes?(?: (?!on\b|near\b|in\b|off\b|against\b|endanger)[\w'-]+){0,3}? " + _B._TRADE + r"\b",
    r"\b" + _B._TRADE + r"\b(?: (?!escort|shield|protect)[\w'-]+){0,5}? (?:hit|struck|sunk|sinks?|sank|attacked|damaged|ablaze|capsizes|on fire)\b",
    r"\b(?:дрон|безпілот|беспилот|безпилот)\w*(?: \S+){0,4}? (?:удари|порази|атаку|урази|вдари|атакова|потопи)\w*",
    r"\b(?:ударен|поразен|потън|потъна|затону|уражен|атакован|lovit|atacat|scufundat|vurul|batti)\w*")
# Later talk about the attacks: totals, analysis, plans. It never counts.
_LOOK_BACK = _rx(
    r"\b(?:why|how|what (?:we|happened|is)|analysis|explain\w*|campaign|surg(?:e|es|ing)|mount(?:s|ing)?|keeps?|deadliest|dangerous|since (?:january|february|march|april|may|june|july|august|september|october|november|december|the start)|reach(?:es|ed)? \d+|in a year|this year|retrospective|timeline|a month (?:ago|after|later)|weeks? (?:ago|after|later)|months? (?:ago|after|later)|turn(?:s|ed)? the|drone war|war on|body of|bodies of|found dead|laid to rest|funeral|reach(?:es|ed) (?:[\w'-]+ ){0,2}port|towed|repatriat\w*)\b",
    r"\b(?:retrospectiv\w*|bilant\w*|intr-un an|cat de periculoas\w*|cine ii|cine raspunde|de ce|ce spun\w* expert\w*|gasit\w* (?:mort|fara viata))\b",
    r"\b(?:защо|какво се знае|превръщат|поправк\w*|над \d+ удара|почему|чому|що відомо|что известно|з початку року|с начала года|хронолог\w*|понад \d+ (?:удар|суд)\w*)\b|\b(?:neden|nasil|yilin basindan)\b")
_REACTION = _rx(
    r"\b(?:propos\w*|plans?|meeting|summit|talks?|urg(?:es|ed|ing)|calls? (?:for|on)|condemn\w*|blam(?:es|ed|ing)|accus\w*|proof|evidence|outcry|warn\w*|fears?|risks?|divid\w*|divisions?|shield|protect\w*|patrol\w*|reinforc\w*|sends?|respon\w*|insur\w*|investigat\w*|escort\w*|defen[cs]\w*|equipment|test(?:s|ed)?|raises?|could|may|might|would|threat\w*)\b",
    r"\b(?:предлага\w*|среща|щит|осъжда\w*|обвин\w*|доказателств\w*|прокуратур\w*|отказа да|предупре\w*|застрах\w*|зустріч|засуд\w*|звинува\w*|захист\w*|встреч\w*|осуд\w*|защит\w*|може|можуть|могут|может)\b",
    r"\b(?:propun\w*|intalnire|condamn\w*|acuz\w*|dovez\w*|avertiz\w*|protej\w*|ar putea|toplanti\w*|kinad\w*|sucla\w*|uyar\w*)\b")
_NO = _rx(
    r"\b(?:den(?:y|ies|ied)|false|fake|hoax|ruled? out|rules out|no (?:drones?|ships?|attack|damage|sign of)|not (?:by |hit by |a |due to )?(?:a )?(?:drones?|missiles?|attack\w*)|was not|were not|miss(?:es|ed)|narrowly|near miss|repel\w*|thwart\w*|foil\w*|avert\w*|shot down|shoots? down|intercept\w*)\b",
    r"\b(?:отрича\w*|отрече|опроверг\w*|отрица\w*|спросту\w*|заперечу\w*|не (?:е|са|беше|бяха|был|была|были|був|було|було) (?:\S+ )?(?:удар\w*|атак\w*|пораз\w*|ураж\w*|дрон\w*)|няма (?:\S+ )?(?:удар\w*|поразен\w*)|свали\w*|збит\w*|сбит\w*)\b",
    r"\b(?:neaga|dezminte|nu (?:a|au) fost|fals\w*|dobora\w*|yalanla\w*|dusurul\w*)\b")
_WEATHER = _rx(r"\b(?:storms?|waves?|reef|rocks?|collision|collid\w*|ran aground|runs? aground|engine|буря|шторм\w*|furtuna|firtina\w*)\b")

_AT = {
    'bulgaria': _rx(
        r"\bbulgaria(?:'?s|n)? (?:exclusive economic|economic zone|eez|territorial|black sea)|\b(?:off|near|in) (?:the (?:coast|shores?|waters) of )?bulgaria(?:'?s|n)?\b(?! (?:bank|parliament))",
        r"\b(?:краи|до|от|близо до|източно от|мили от) (?:\S+ )?(?:българи\w*|българск\w+|шабла|бяла|калиакра|варна|бургас|крапец|нос калиакра|нос шабла)\b|\bнаш(?:и|ите) води\b|\bбългарск\w+ (?:\S+ )?(?:зона|води)\b",
        r"\b(?:берег\w*|побереж\w*|узбереж\w*|вод\w*|біля|коло|поблизу|возле|близ|у|недалеко от|неподалік) (?:\S+ )?болгар\w*|\bbulgaristan (?:acik|kiyi|sular|munhasir)\w*|\b(?:apele|coasta|largul|langa) bulgar\w*"),
    'romania': _rx(
        r"\bromania(?:'?s|n)? (?:exclusive economic|economic zone|eez|territorial|black sea)|\b(?:off|near|in) (?:the (?:coast|shores?|waters) of )?romania(?:'?s|n)?\b(?! (?:bank|parliament))",
        r"\b(?:берег\w*|побереж\w*|узбереж\w*|вод\w*|краи|до|біля|коло|поблизу|возле|близ|у|недалеко от|неподалік) (?:\S+ )?(?:румун|румын|румън)\w*",
        r"\bromanya (?:acik|kiyi|sular|karasular)\w*|\b(?:apele|ape|coasta|coastele|largul|langa|apropierea|aproape de) (?:teritoriale )?(?:ale )?(?:romani\w*|romanes\w*|sulina|constanta|barei? sulina|bara sulina)\b|\bsulin\w*|\bсул[іи]н\w*"),
}


def where(headline):
    """A named coast, port or zone first. "Three Black Sea ships struck by drones, Romania says" names only a speaker:
    then it is that country, when no other coast is named."""
    h = _clean(headline)
    got = [c for c in _AT if _AT[c].search(h)] + [c for c in _B.place(h) if c not in _AT or not _AT[c].search(h)]
    if got:
        return got
    if _B._BLACK_SEA.search(h):
        named = [c for c, rx in _B._NAMED.items() if c not in ('russia', 'ukraine') and rx.search(h)]
        return named if len(named) == 1 else []
    return []


def hit(headline):
    try:
        h = _clean(headline)
        if _B.about(h) and not _WEAPON.search(h):
            return False
        if not _SHIP.search(h) or not _HURT.search(h) or not (_WEAPON.search(h) or _ATTACKED.search(h)):
            return False
        if _LOOK_BACK.search(h) or _NO.search(h) or _B._OLD.search(h) or _B._DRILL.search(h):
            return False
        if _WEATHER.search(h) and not _WEAPON.search(h):
            return False
        return bool(_ACT.search(h)) or not _REACTION.search(h)
    except Exception:
        return False


_LINK_DAY = re.compile(r"/(20\d\d)[/-]?(0[1-9]|1[0-2])(?:[/-]?(0[1-9]|[12]\d|3[01]))?[/-]")


def _head(a):
    return str(a.get('title') or '').split('\n')[0]


def _old_link(url, now):
    m = _LINK_DAY.search(url)
    if not m:
        return False
    try:
        last = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3) or 28), tzinfo=timezone.utc)
    except ValueError:
        return False
    return now - last > timedelta(days=OLD_LINK_DAYS)


def serious_mine(country):
    """A mine event that reads L3 or more in this country's water."""
    return lambda h: ((_B.near(h, country) or {}).get('level') or 0) >= 3


def new_hits(articles, country, outlet_of, now=None, reports=None):
    """ids (id(article)) of the stories that report a NEW hit in this country's water. See the top of the file.
    reports(headline) -> True picks another kind of story (the trackers pass serious mine events)."""
    reports = reports or (lambda h: hit(h) and country in where(h))
    now = now or datetime.now(timezone.utc)
    seen = []
    for a in articles or []:
        try:
            if not reports(_head(a)):
                continue
            url = str(a.get('url') or a.get('link') or '')
            when = parse_published(a.get('published') or a.get('publishedAt'), now)
            if when is None or _old_link(url, now):
                continue
            google = 'news.google.com' in url or a.get('feed_type') == 'google_news'
            seen.append((when, outlet_of(a), not google, id(a)))
        except Exception:
            continue
    anchors = [when for when, _, own_date, _ in seen if own_date]
    for when, _, _, _ in seen:
        near = {o for w, o, _, _ in seen if timedelta(0) <= w - when <= timedelta(hours=BURST_HOURS)}
        if len(near) >= BURST_OUTLETS:
            anchors.append(when)
    near = timedelta(hours=NEAR_HOURS)
    return {i for when, _, _, i in seen if any(abs(when - x) <= near for x in anchors)}
