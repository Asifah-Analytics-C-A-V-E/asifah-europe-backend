"""
greenland_lines.py -- Asifah Analytics -- Europe backend
v1.1.0 -- 31 December 2026

WHO SAID WHAT ABOUT GREENLAND THIS WEEK, IN LINES A GENERAL READER CAN FOLLOW.

WHY IT EXISTS (the Dec 31 2026 check)
  On December 29, one day after the US strike on Cuba, the US president said
  "Greenland is ours". The tracker did not see it: its lines were fixed phrases
  ("trump greenland", "greenland deal") and headlines are never written that way.
  Of about 35 headlines on the subject that week the phrases caught 5, and none of
  Denmark's. Four stories on Greenland's own budget and staff counted as pushback.

WHAT IT DOES
  Reads the HEADLINE of each story the tracker already has and puts it on one or
  more lines: a claim of ownership, a threat of force, an offer to buy, tariffs,
  US bases and visits, pushback, defense steps by Denmark and NATO, independence,
  minerals, Russia, China, and Cuba and Greenland named together.
    LIT    two or more outlets this week
    WATCH  one outlet
    QUIET  none
  English, Danish and Greenlandic wording.

  One statement counts once, however many outlets carry it: headlines that report
  a claim within STATEMENT_GAP_HOURS of each other are one statement.

WHAT IT NEVER DOES
  Words never lift Greenland above L3 (see "The level rule" at the end).
  It makes no fetch, no Redis call and costs nothing.
  It fails quietly: a problem here must never stop a scan.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re
from datetime import datetime, timedelta, timezone

import evidence_rules as _ER

__version__ = '1.1.0'   # the level rule

WINDOW_DAYS = 7
STATEMENT_GAP_HOURS = 48
SHOWN = 3
_US_EAST = timedelta(hours=5)   # a claim made in the US evening is dated by the US day, not the UTC one
_SOCIAL = {'x', 'facebook', 'instagram', 'truthsocial', 'reddit', 'bluesky', 'youtube', 'tiktok', 'threads'}


def _rx(p):
    return re.compile(p, re.I)


# ── Who and what is named ───────────────────────────────────────────────
_GL = r"(?:greenland\w*|gr[øo]nl[aæ]nd\w*|nuuk|pituffik|narsarsuaq|mestersvig|kalaallit nunaa\w*|groenlandi?a?)"
GREENLAND = _rx(r"\b%s\b" % _GL)
# Greenland's government and leaders, when the headline does not name the island
_NUUK = (r"(?:greenland(?:ers?|ic)?|nuuk|naalakkersuisut|inatsisartut|jens[- ]frederik nielsen|nielsen|m[uú]te(?: b\.?)? egede|egede|motzfeldt|"
         r"gr[øo]nlands? (?:regeringsleder|landsstyreformand|regering|premierminister)|gr[øo]nlandske? \w+)")
_CPH = (r"(?:denmark|danish|danes?|copenhagen|frederiksen|mette f\b|l[øo]kke|danmark|dansk\w*|k[øo]benhavn|statsminister\w*|folketing\w*)")
_ALLIES = r"(?:europe(?:an)?s?|e\.?u\.?|nato|nordics?|norway|sweden|finland|iceland|france|french|macron|germany|merz|britain|uk|starmer|canada|allies)"
_US_CASED = re.compile(r"(?<![A-Za-z.])(?:U\.S\.A?\.?|USA?)(?![A-Za-z])")
_US_WORDS = (r"(?:trump\w*|vance|rubio|hegseth|waltz|landry|leavitt|stephen miller|white house|washington|pentagon|"
             r"united states|americans?|state department|det hvide hus|amerikansk\w*)")
_US = _rx(r"\b%s(?:['’]s)?\b" % _US_WORDS)
CUBA = _rx(r"\b(?:cuba\w*|havana|kuba)\b")

# ── What is said ────────────────────────────────────────────────────────
_OWN = [
    r"\b(?:total|full|complete|permanent|absolute)\w* (?:and \w+ )?control\b", r"\btotal kontrol\b", r"\bpermanent kontrol\b",
    r"\b%s\b(?:,? \w+){0,2} (?:is|er|now) (?:now |nu )?(?:['’‘\"“”]? ?)?(?:ours|vores|american|amerikansk)\b" % _GL,
    r"\b%s is (?:ours|mine)\b" % _GL,
    r"(?<!denmark )(?<!danmark )(?<!greenlanders )\b(?:got|have|has|had|own|owns|control|controls|fået|ejer|har|taken|secured|won) (?:now |nu )?(?:total |full |permanent )?(?:control (?:of|over) )?%s\b" % _GL,
    r"\b%s\b.{0,20}\b(?:forever|for ever|for evigt)\b" % _GL, r"\b(?:forever|for evigt)\b.{0,20}\b%s\b" % _GL,
    r"\b%s (?:should|will|would|must|could|b[øo]r|skal|vil) (?:soon )?(?:be|become|v[æe]re|blive) (?:\w+ ){0,2}?(?:ours|vores|american|amerikansk|part of (?:the )?(?:us|u\.s\.|usa|united states|america))\b" % _GL,
    # "The 51st state" counts, also as a joke: Nuuk and Copenhagen have to answer it either way.
    r"\b5[1-9](?:st|nd|rd|th) state\b", r"\b5[1-9]\.? (?:amerikanske )?(?:del)?stat\b",
    r"\bbelongs? to (?:the )?(?:us|u\.s\.|usa|united states|america)\b", r"\bclaims? (?:about|on|over|to|of) (?:owning )?%s\b" % _GL,
    r"\b%s(?:['’]s)? (?:control |ownership )?claims?\b" % _GL, r"\bownership of %s\b" % _GL,
    r"\b%s ownership\b" % _GL, r"\bneeds? %s\b" % _GL, r"\baim\w* (?:for|at) (?:control|ownership)\b",
    r"\b(?:us|u\.s\.|american) (?:control|ownership) (?:of|over) %s\b" % _GL,
    r"\b(?:press\w*|push\w*|bid|campaign|demands?)\b.{0,25}\b(?:annex\w*|take ?over|own|control)\b.{0,20}\b%s\b" % _GL,
    r"\btrumps? (?:control |ownership )?claims?\b.{0,40}\bcontrol\b", r"\bkalaallit nunaat\b.{0,40}\bpig(?:aarput|igaa)",
]
OWN = [_rx(p) for p in _OWN]
# A claim needs a US claimant: "Russia pushes fiction of full US control" is Moscow's story.
CLAIMANT = _rx(r"\b(?:trump\w*|vance|rubio|hegseth|waltz|landry|leavitt|stephen miller|white house|(?:us|u\.s\.|washington) (?:again )?(?:claims?|says?|insists?|wants?)|det hvide hus)\b")
OTHER_TELLS = _rx(r"^\W*(?:russia\w*|kremlin|moscow|china|beijing|rusland|kina)\b")
_REJECT = (r"(?:reject\w*|den(?:y|ies|ied)|rebuk\w*|hits? back|hit back|slaps? down|push(?:es|ed)? back|pushback|rebuff\w*|refut\w*|refus\w*|"
           r"turn(?:s|ed) down|declin\w*|condemn\w*|disput\w*|contradict\w*|corrects?|dismiss\w*|protest\w*|not for sale|"
           r"(?:does|do|will|can) ?not (?:have|belong|be|own|become)|doesn['’]t (?:have|belong|own)|(?:won['’]t|will not|never) (?:be|become|give|get|own|have|take)|can(?:['’]t|not| not) be bought|(?:not |un)acceptable|"
           r"urges? \w+ to stop|(?:tells?|told|asks?) \w+ to stop|"
           r"belongs? to (?:its|the|greenland'?s?) (?:own )?(?:people|inhabitants)|belongs? to (?:greenlanders|itself|us greenlanders)|(?:is )?for greenlanders|tilh[øo]rer (?:gr[øo]nl[æa]nderne|det gr[øo]nlandske folk)|"
           r"no,? thank(?:s| you)|(?:says?|say) no\b(?! (?:to )?(?:plans?|decision|deal))|not now and not forever|must be respected|respect (?:our|its|danish|greenland\w*)|hands off|nobody owns|go home|turn(?:s|ed)? (?:their|its|his) backs?|demonstrat\w* against|boo(?:s|ed)?|snub\w*|denounc\w*|slam\w*|stop the threats?|no more|red line|"
           r"(?:stand|stands|united|unite) (?:\w+ )?against|stop (?:the |u\.?s\.? |his )?(?:\w+ ){0,3}threats?|oppos(?:e|es|ed)|"
           r"afvis\w*|modangreb|ikke til salg|vil aldrig|vil ikke|aldrig eje|h[øo]rer op|v[æe]lger danmark|tilh[øo]rer ikke|protesterer|siger nej|ejer os ikke|stop truslerne|"
           r"pigilinngis\w*|piginngil\w*|tuniniagaanngil\w*|akuerinngil\w*|sikuinnaanngil\w*)")
REJECT = _rx(r"\b%s" % _REJECT)
SUBJECT_REJECTS = _rx(r"\b(?:%s|%s|%s|(?:its |the )?(?:prime minister|premier|leader|pm))\b.{0,70}\b%s" % (_NUUK, _CPH, _ALLIES, _REJECT))
# "A US takeover would end NATO, Denmark says" is a warning to Washington, not a US threat.
WARNS_US = _rx(r"^\W*(?:%s|%s|%s)\b.{0,60}\b(?:says?|said|warns?|threatens?|tells?|siger|advarer)\b.{0,80}\b(?:would|if|hvis|vil)\b" % (_NUUK, _CPH, _ALLIES))
# Whose words the headline carries. "Russia ready to respond to US weapons in Greenland" is
# Moscow speaking, and "Denmark urges Trump to stop" is Copenhagen, so neither is a US line.
OTHERS_SPEAK = _rx(r"^\W*(?:'[^']+': )?(?:(?:pms?|leaders?|premiers?|prime ministers?|ministers?) of )?(?:%s|%s|%s|russia\w*|kremlin|moscow|china|beijing|rusland|kina)\b(?! ?:).{0,60}?"
                   r"\b(?:says?|said|warns?|urges?|tells?|calls?|accuses?|denounc\w*|reject\w*|ready to|respond\w*|stands?|hits? back|rebuk\w*|slams?|siger|advarer)\b" % (_NUUK, _CPH, _ALLIES))
REJECTION_DRAWN = _rx(r"\b(?:pushback|rebuke|rejection|protests?|condemnation|backlash) (?:from|by|in) (?:the )?(?:%s|%s|%s|prime minister|premier)" % (_NUUK, _CPH, _ALLIES))
# "Frederiksen: sovereignty must be respected" and "sovereignty is not negotiable"
SOVEREIGNTY = _rx(r"\b(?:sovereignty|self-determination|suver[æe]nitet|selvbestemmelse)\b.{0,50}\b(?:must|not negotiable|respected|respekteres|til forhandling)\b")

_FORCE = (r"(?:(?:military|force)\b.{0,30}\b(?:an? option|on the table|off the table)|militar(?:y|ily) (?:force|options?|action|operation|means|takeover)|by force|use(?: of)? force|force to (?:take|seize)|invad\w*|invasion|seiz\w*|"
          r"annex\w*|(?:take|taking|takes) (?:over )?(?:control of )?%s|takeover|one way or (?:another|the other)|the (?:hard|easy) way|"
          r"milit[æe]r\w* (?:magt|midler)|med magt|invader\w*|annekter\w*|overtage\w*)") % _GL
FORCE = _rx(r"\b%s" % _FORCE)
FORCE_THREAT = _rx(
    r"\b(?:threat\w*|vows?|warns?|orders?|says?|tells?|insists?|suggests?|doubles? down|pledges?|wants?|will|plans?|prepar\w*|weigh\w*|consider\w*|discuss\w*|mull\w*|"
    r"(?:won['’]t|will not|wouldn['’]t|would not|refuses? to|does(?: not|n['’]t)|declines? to|not) rul(?:e|ing) out|(?:isn['’]t|is not|not) off the table|"
    r"truer|vil|udelukker ikke|afviser ikke)\b")
# "Takeover" and "annex" alone are a claim. With a threat, or with troops, they are a threat of seizure.
SOFT_TAKE = _rx(r"\b(?:takeover|take over|annex\w*|overtage\w*|annekter\w*)\b")
HARD_TAKE = _rx(r"\b(?:militar\w*|milit[æe]r\w*|by force|use(?: of)? force|force|invad\w*|invasion|seiz\w*|one way or|hard way|easy way|threat\w*|vows?|truer|med magt)\b")
# "Troops arrive as Trump eyes a takeover": the story is the troops.
ASIDE = _rx(r"\b(?:as|over|amid|after) (?:%s|us|u\.s\.)(?:'s)?\b(?! (?:press|push))" % _US_WORDS)
OLD_THREAT = _rx(r"\bafter (?:\w+'?s? ){1,3}threats?\b")
NOT_RULED_OUT = _rx(r"\b(?:won['’]t|will not|wouldn['’]t|would not|refus\w* to|does(?: not|n['’]t)|declin\w* to|not) rul(?:e|ing) out\b|\b(?:isn['’]t|is not|not) off the table\b|\budelukker ikke\b|\bafviser ikke\b")
FORCE_OFF = _rx(
    r"\b(?:rul(?:es|ed|ing) out|down ?plays?|(?<!not )(?<!n't )off the table|won['’]t use|will not use|not use force|no (?:plans?|intention)|drop(?:s|ped)|back(?:s|ed)? (?:off|down)|walks? back|"
    r"udelukker (?!ikke)|unlikely|not worried|no (?:risk|threat)|changes? nothing|ændrer ikke)\b")
_PAST = _rx(r"\b(?:feared|had (?:planned|prepared|feared)|prepared for|contingency|abduct\w*|kidnap\w*|anniversary|a year (?:ago|after)|year in review|"
            r"in review|most-read|most read|that defined|of 2026|in 2026|headaches|looking back|timeline|explained|explainer|what (?:is|to know)|"
            r"overblik|tilbageblik|in january|i januar|prediction market|odds|poll(?:s|ing)?|movie|film|book|trailer|satire|podcast)\b")
# "Vance to visit Pituffik in January" is still ahead, so a month in it is no look back.
_AHEAD = _rx(r"\b(?:to|will|plans? to|set to|due to|skal|vil) (?:soon )?(?:visit|travel|fly|arrive|land|send|deploy|open|build|expand|move|bes[øo]ge|sende|[åa]bne)\b")
_ASKS = _rx(r"\?\s*$|^\s*(?:could|would|will|can|should|might|why|how|what|who|kan|vil|hvorfor|hvordan|hvad)\b")
BUY = _rx(r"\b(?:buy(?:ing)?|purchas\w*|acquir\w*|acquisition|k[øo]be|offer for|offers? (?:to|for)|price for)\b")
BUY_ACTOR = _rx(r"\b%s\b.{0,60}\b(?:buy|buying|purchas\w*|acquir\w*|offer\w*|k[øo]be|pay|paying|payments?|cash)\b.{0,60}\b%s\b" % (_US_WORDS, _GL))
TRADE = _rx(r"\b(?:tariffs?|sanctions?|import tax|trade war|told(?:satser|en|krig)|told p[åa]|straftold|sanktioner)\b")
TRADE_OFF = _rx(r"\b(?:drop(?:s|ped)?|cancel\w*|lift(?:s|ed)?|scrap\w*|suspend\w*|back(?:s|ed)? (?:off|down)|rul(?:es|ed) out|walks? back|ends?|avoid\w*)\b")

_MOVE = (r"(?:bases?|troops|soldiers|forces|marines|fighter jets?|f-?35s?|warships?|icebreakers?|radars?|military (?:presence|build-?up)|missile (?:defen[cs]e|shield)|golden dome|"
         r"consulate|hospital (?:ship|boat)|medical mission|(?:names?|appoints?|sends?|new) (?:\w+ ){0,3}envoy|envoy (?:to|visits?|lands?|meets?|headed|heads)|delegation|visits?|visited|arriv\w*|deploy\w*|inspect\w*|ambassador|lands? in|base\w*|soldater|bes[øo]g\w*|konsulat\w*|udsending)")
# The US must come before the move: "European troops arrive as US-Denmark talks fail" is Europe's step.
US_MOVE = _rx(r"(?:\b%s|(?<![a-z])(?:us|u\.s\.a?\.?|usa))(?:['’]s)?[\s-].{0,60}?\b(?:%s|footprint)\b" % (_US_WORDS, _MOVE))
DEFENSE_ACTOR = _rx(r"\b(?:%s|%s|%s|forsvar\w*|arktisk kommando|joint arctic command|arctic sentry|rangers?|sirius)\b" % (_CPH, _ALLIES, _NUUK))
DEFENSE_STEP = _rx(
    r"\b(?:creat\w*|establish\w*|set(?:s|ting)? up|form(?:s|ed)?|sen(?:d|ds|t)|deploy\w*|launch\w*|arriv\w*|reinforc\w*|strengthen\w*|boost\w*|expand\w*|buy(?:s|ing)?|orders?|invest\w*|"
    r"ramp\w* up|increas\w*|more|new|ny|nye|opret\w*|styrk\w*|sender|udvid\w*|pilot)\b")
DEFENSE_THING = _rx(
    r"\b(?:ranger\w*|troops|soldiers|frigates?|warships?|patrol\w*|exercises?|drills?|military|defen[cs]e|defen[cs]es|army|navy|aircraft|drones|radar|infrastructure|presence|training|"
    r"arctic (?:command|sentry|endurance|preparedness)|forsvar\w*|enhed\w*|fregat\w*|soldater|milit[æe]r\w*|forst[æe]rkning\w*|[øo]velse\w*|unit)\b")
INDEPENDENCE = _rx(r"\b(?:independen(?:ce|t)|referendum|secession|break(?:s|ing)? (?:away|with denmark)|selvst[æe]ndighed\w*|uafh[æe]ngig\w*|l[øo]srivelse|folkeafstemning|"
                   r"naleraq|namminersulivi\w*|namminiilivi\w*)\b")
MINERALS = _rx(r"\b(?:rare[- ]earths?|minerals?|(?<!is )(?<!is now )mines?|mining|miners?|uranium|zinc|graphite|gold|kvanefjeld|kuannersuit|tanbreez|critical metals|r[åa]stof\w*|"
               r"sj[æe]ldne jordarter|minedrift|oil and gas|oil exploration|drilling)\b")
RUSSIA = _rx(r"\b(?:russian?s?|kremlin|putin\w*|moscow|peskov|lavrov|medvedev|zakharova|rusland\w*|russisk\w*|moskva|northern fleet|nordfl[åa]den)\b")
CHINA = _rx(r"\b(?:china\w*|chinese|beijing|xi jinping|kina\w*|kinesisk\w*)\b")
# "Greenland Mines urges buyers to lock in non-Chinese supply" is a company's sales pitch, not Beijing's words.
_CN = r"(?:china(?:'s)?|chinese|beijing(?:'s)?|xi jinping|kina|kinesisk\w*)"
CHINA_ACTS = _rx(r"(?:^\W*%s\b(?!-)|(?<!non-)\b%s\b(?: \w+){0,4}? (?:says?|said|warns?|urges?|calls?|accuses?|rejects?|denies|slams?|condemns?|responds?|tells?|wants?|seeks?|eyes|bids?|invests?|buys?|offers?|signs?|sends?|plans?|siger|advarer)\b)" % (_CN, _CN))
DANES_ON_CUBA = _rx(r"\b(?:%s|%s)\b" % (_CPH, r"greenland\w*|naalakkersuisut|nuuk|egede|gr[øo]nl[aæ]nd\w*"))
_HOME_NEWS = _rx(r"\b(?:cop|police|football|handball|weather|storm|recipe|cruise|tourism|eclipse|shares|stocks?|snapchat)\b")


_US_FIRST = _rx(r"\W*(?:%s)\b" % _US_WORDS)


def _paper(outlet):
    """One paper, one count: "crooksandliars.com:443" and "Crooks and Liars" are the same outlet."""
    o = re.sub(r':\d+$', '', str(outlet or '').lower().strip())
    o = re.sub(r'^(?:www|m|amp)\.', '', o)
    o = re.sub(r'\.(?:co|com|org|net)\.[a-z]{2}$|\.[a-z]{2,4}$', '', o) if ' ' not in o else re.sub(r'\.com\b', '', o)
    return re.sub(r'^the(?=[a-z0-9])|[^a-z0-9\u00c0-\uffff]+', '', re.sub(r'^the ', '', o))


def _named_us(head):
    return bool(_US.search(head) or _US_CASED.search(head))


def read_headline(head):
    """The lines one headline belongs on. Pure: headline in, set of ids out."""
    head = re.sub(r'\s+', ' ', str(head or '')).replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"').strip()
    plain = head.replace('"', '').replace("'ours'", 'ours').replace(" 'total control'", ' total control').replace("'we got", 'we got')
    out = set()
    if not plain:
        return out
    plain = re.sub(r"(?<!\w)'|'(?!\w)", '', plain)      # US 'controls' Greenland
    # "Trump says he will control Greenland. Is he right?" is a report with a question after it.
    plain = re.sub(r"([.:!])\s+[^.:?!]{2,40}\?\s*$", r"\1", plain)
    gl, us, cuba = bool(GREENLAND.search(plain)), _named_us(plain), bool(CUBA.search(plain))
    if cuba and DANES_ON_CUBA.search(plain):
        out.add('cuba_link')
    if not gl or _HOME_NEWS.search(plain):
        return out
    past, asks = bool(_PAST.search(plain)) and not _AHEAD.search(plain), bool(_ASKS.search(plain))
    rejects = bool((us or OWN_any(plain)) and (SUBJECT_REJECTS.search(plain) or REJECTION_DRAWN.search(plain)) or SOVEREIGNTY.search(plain)
                   or _rx(r"\bnot for sale\b|\bikke til salg\b|\bbelongs? to (?:greenlanders|itself|(?:its|the|greenland'?s?) (?:own )?people)|\btilh[øo]rer (?:gr[øo]nl[æa]nderne|det gr[øo]nlandske folk)").search(plain))
    if us and FORCE.search(plain) and WARNS_US.search(plain):
        rejects = True
    if rejects:
        out.add('pushback')
    subject_us = _named_us(re.split(r"\b%s\b" % REJECT.pattern, plain, maxsplit=1)[0]) if rejects else us
    if us and OWN_any(plain) and not past and not asks:
        # "Greenland says the US does not have total control" is the answer, not the claim
        if CLAIMANT.search(plain) and not OTHER_TELLS.search(plain) and (not rejects or REJECTION_DRAWN.search(plain) or (subject_us and re.match(r"\W*(?:\w+ ){0,3}?trump", plain, re.I))):
            out.add('us_claim')
    theirs = bool(OTHERS_SPEAK.search(plain))
    if us and not past and not asks and not rejects and not theirs:
        if BUY_ACTOR.search(plain) and not NOT_RULED_OUT.search(plain) and not _rx(r"\b(?:drop(?:s|ped)|rul(?:es|ed) out|no plans?|won't)\b").search(plain) \
                and (FORCE_OFF.search(plain) or not _rx(r"\b(?:military|by force|invad\w*|seiz\w*)\b").search(plain)):
            out.add('us_offer')
        elif SOFT_TAKE.search(plain) and not HARD_TAKE.search(plain) and not NOT_RULED_OUT.search(plain):
            if CLAIMANT.search(plain) and not ASIDE.search(plain) and not FORCE_OFF.search(plain) and not OTHER_TELLS.search(plain):
                out.add('us_claim')
        elif not OLD_THREAT.search(plain) and FORCE.search(plain) and FORCE_THREAT.search(plain) and (NOT_RULED_OUT.search(plain) or not FORCE_OFF.search(plain)) and not TRADE.search(plain) \
                and 'us_claim' not in out:
            out.add('us_force')
    if us and TRADE.search(plain) and not TRADE_OFF.search(plain) and not past and not asks:
        out.add('us_trade')
    if us and US_MOVE.search(plain) and not past and not asks and not rejects and not theirs and not (out & {'us_claim', 'us_force'}):
        out.add('us_moves')
    if not _US_FIRST.match(plain) and DEFENSE_STEP.search(plain) and DEFENSE_THING.search(plain) and DEFENSE_ACTOR.search(plain) and not past and not asks and not (out & {'us_moves', 'us_claim', 'us_force', 'us_offer'}):
        out.add('defense')
    if INDEPENDENCE.search(plain) and not cuba and not past and not asks:
        out.add('independence')
    if MINERALS.search(plain) and not asks:
        out.add('minerals')
    if RUSSIA.search(plain) and not past and not asks:
        out.add('russia')
    if CHINA.search(plain) and CHINA_ACTS.search(plain) and not past and not asks:
        out.add('china')
    return out


def OWN_any(text):
    return any(rx.search(text) for rx in OWN)


# ── What each line is and what a lit line means ─────────────────────────
LINES = [
    ('us_claim', 'US claims of ownership or control',
     'The US president says that Greenland is American or under US control. The 2026 defense pact says that it is not.',
     {'Denmark': 'It must answer each time, or the claim starts to look accepted.',
      'NATO': 'One ally claims land that belongs to another ally.',
      'The Arctic': 'Other states can point to the words when they press their own claims.',
      'The world': 'If a treaty can be read as ownership, other small states trust such treaties less.'}),
    ('us_force', 'Threats of force or seizure',
     'A US official threatens to take Greenland by force, or refuses to rule it out.',
     {'Denmark': 'It sends troops to the island, as it did in January 2026.',
      'NATO': 'No plan exists for one member attacking another. Greenland\u2019s leader says that it would end the alliance.',
      'The Arctic': 'Allied ships and aircraft watch each other and not Russia.',
      'The world': 'Borders become something that a stronger friend can change.'}),
    ('us_offer', 'Offers to buy', 'The US offers or plans to buy Greenland.',
     {'Denmark': 'It refused US offers in 1946 and in 2019.', 'NATO': 'It is pressure, but it is not a threat.',
      'The Arctic': 'The offer treats land and people as property.', 'The world': 'The last purchase like it was in 1917, when the US bought the Virgin Islands from Denmark.'}),
    ('us_trade', 'Tariffs or sanctions over Greenland',
     'Washington uses trade to get its way on Greenland. In January 2026 it announced tariffs on eight allies, then dropped them.',
     {'Denmark': 'Its exporters pay for a dispute about land.', 'NATO': 'Allies that send troops to Greenland can be punished for it.',
      'The Arctic': 'Mining and shipping projects wait.', 'The world': 'European exporters lose money, and the EU can answer with its own tariffs.'}),
    ('us_moves', 'US bases, troops and visits',
     'US forces or officials move in Greenland. The pact allows two more bases, at Narsarsuaq and Mestersvig.',
     {'Denmark': 'It checks each move against the pact.', 'NATO': 'More eyes on Russian submarines, if the allies agree on the plan.',
      'The Arctic': 'Russia has said that it will answer new bases.', 'The world': 'Moves inside the pact are routine. A move outside it is a warning.'}),
    ('pushback', 'Greenland, Denmark and allies say no',
     'Leaders in Nuuk, Copenhagen or Europe reject a US claim or demand.',
     {'Denmark': 'Copenhagen and Nuuk speak with one voice.', 'NATO': 'Allies pick a side in public.',
      'The Arctic': 'The pact stays the rule book.', 'The world': 'A quiet week after a loud claim is worth noting too.'}),
    ('defense', 'Danish and NATO defense steps',
     'Denmark, Greenland or NATO adds forces, ships or watch posts in Greenland.',
     {'Denmark': 'It shows that it can guard the island itself.', 'NATO': 'It answers the US argument that Denmark cannot guard Greenland.',
      'The Arctic': 'More patrols mean more contact with Russian forces.', 'The world': 'Money moves from other fronts, Ukraine included.'}),
    ('independence', 'The independence question',
     'Greenland debates leaving the Kingdom of Denmark. The law gives its people that choice.',
     {'Denmark': 'It would lose its place in the Arctic.', 'NATO': 'The pact says that an independent Greenland stays in NATO and keeps the US bases.',
      'The Arctic': 'A new state of about 57,000 people would sit on a main sea and air route.', 'The world': 'Large powers would compete to be its first partner.'}),
    ('minerals', 'Rare earths and mining',
     'News on who may dig in Greenland. The island has rare earths that weapons, cars and wind turbines need.',
     {'Denmark': 'Nuuk decides, not Copenhagen.', 'NATO': 'Members want metals that China does not control.',
      'The Arctic': 'Mines need ports, power and workers that do not exist yet.', 'The world': 'China leads this market. A new source would weaken its hold.'}),
    ('russia', 'What Russia says', 'Moscow speaks about Greenland or answers a move there.',
     {'Denmark': 'Moscow says in public that the island is Danish.', 'NATO': 'Russia gains when allies argue.',
      'The Arctic': 'Russia has said that it will take \u201cmilitary-technical\u201d steps if Greenland is armed against it.', 'The world': 'Moscow can use the US claim to excuse its own.'}),
    ('china', 'What China says', 'Beijing speaks about Greenland, or Chinese firms try to enter.',
     {'Denmark': 'The pact lets it screen investors from outside NATO and the EU.', 'NATO': 'China is one of the reasons that Washington gives.',
      'The Arctic': 'China calls itself a \u201cnear-Arctic state\u201d.', 'The world': 'Beijing watches how allies react when a large power claims an island.'}),
    ('cuba_link', 'Cuba and Greenland, named together',
     'Officials or outlets in Denmark or Greenland react to the US strike on Cuba of December 28, 2026, or connect it to Greenland.',
     {'Denmark': 'It told the US that the strike broke the UN Charter. The same rule protects Greenland.', 'NATO': 'EU states did not all agree on Cuba. That makes one answer on Greenland harder.',
      'The Arctic': 'Greenland\u2019s foreign minister says that the pact protects the island.', 'The world': 'The fear is a pattern: Venezuela, then Cuba, then somewhere else.'}),
]
_LABEL = {i: l for i, l, _w, _m in LINES}

# The main statements of 2026. Dates do not change, so this is a dated record, read
# at the source on the day in RECORD_AS_OF. It is background and is never scored.
RECORD_AS_OF = '2026-12-31'
RECORD = [
    ('2026-12-29', 'Donald Trump', 'said \u201cwe got Greenland\u201d and \u201cGreenland is ours\u201d to Latin American leaders, one day after the US struck Cuba',
     'Full transcript', 'https://singjupost.com/full-transcript-of-president-trump-hosts-shield-of-americas-security-summit-at-mar-a-lago/'),
    ('2026-12-29', 'The office of Greenland\u2019s premier', 'said \u201cNo, the US does NOT have \u2018total control\u2019 of Greenland\u201d',
     'Newsweek', 'https://www.newsweek.com/greenland-trump-total-control-12889659'),
    ('2026-12-28', 'M\u00fate B. Egede, Greenland\u2019s foreign minister', 'called the Cuba strike a breach of international law, and said that Greenland has no reason to worry because the pact is binding',
     'Sermitsiaq', 'https://www.sermitsiaq.ag/samfund/naalakkersuisut-ser-med-bekymring-pa-usas-angreb-pa-cuba-folkeretten-skal-overholdes/2462358'),
    ('2026-12-28', 'Lars L\u00f8kke Rasmussen, Denmark\u2019s foreign minister', 'said that the US attack on Cuba does not follow international law or the UN Charter',
     'The Copenhagen Post', 'https://cphpost.dk/2026-12-28/news/round-up/denmark-says-us-attack-on-cuba-violates-international-law/'),
    ('2026-12-24', 'Donald Trump', 'told US troops \u201cnow we have total control\u201d of Greenland',
     'The Express Tribune', 'https://tribune.com.pk/story/2647369/trump-claims-greenland-deal-gives-us-total-control'),
    ('2026-12-16', 'Jens-Frederik Nielsen, Greenland\u2019s premier', 'answered \u201cGreenland does not belong to the U.S. Not now and not forever\u201d',
     '2paragraphs', 'https://2paragraphs.com/2026/12/trump-says-we-have-greenland-now-forever-greenlands-prime-minister-not-now-and-not-forever/'),
    ('2026-12-15', 'Donald Trump', 'said \u201cWe have Greenland now. Forever\u201d after the G20 summit',
     '2paragraphs', 'https://2paragraphs.com/2026/12/trump-says-we-have-greenland-now-forever-greenlands-prime-minister-not-now-and-not-forever/'),
    ('2026-12-06', 'Vladislav Maslennikov, Russian foreign ministry', 'said that the pact expands what the US military may do on the island and in its waters',
     'The Eastern Herald', 'https://easternherald.com/2026/12/06/russia-says-us-denmark-greenland-deal-opens-door-to-new-bases/'),
    ('2026-09-22', 'The US, Denmark and Greenland', 'signed a defense pact that keeps Danish sovereignty and lets the US add two bases',
     'The Defense Post', 'https://thedefensepost.com/2026/12/28/inside-greenlands-role-in-us-and-nato-defense/'),
    ('2026-01-21', 'Donald Trump', 'said \u201cI won\u2019t use force\u201d at Davos and dropped the tariffs',
     'Al Jazeera', 'https://www.aljazeera.com/news/2026/1/21/trump-nixes-european-tariff-threats-over-greenland-after-nato-chief-talks'),
    ('2026-01-17', 'Donald Trump', 'announced a 10% tariff on eight European countries that opposed US control of Greenland',
     'PBS', 'https://www.pbs.org/newshour/world/trump-announces-a-10-tariff-on-8-european-countries-for-opposing-u-s-control-of-greenland'),
    ('2026-01-16', 'Dmitry Peskov, Kremlin spokesman', 'said that Russia sees Greenland as \u201ca territory of the Kingdom of Denmark\u201d',
     'Anadolu', 'https://www.aa.com.tr/en/world/kremlin-says-russia-considers-greenland-part-of-denmark/3801299'),
    ('2026-01-12', 'Mao Ning, Chinese foreign ministry', 'said that the US should not use other countries \u201cas a pretext\u201d for its own interests',
     'Military.com', 'https://www.military.com/daily-news/2026/01/12/china-says-us-shouldnt-use-other-countries-pretext-pursue-its-interests-greenland.html'),
    ('2026-01-06', 'The White House', 'said that it was discussing a \u201crange of options\u201d to acquire Greenland, military force included',
     'CBS News', 'https://www.cbsnews.com/news/donroe-doctrine-greenland-cuba-colombia-canada-panama-canal-iran/'),
]


# ── Reading a scan ──────────────────────────────────────────────────────
def _when(a):
    raw = str(a.get('published') or '').strip()
    if not raw:
        return None
    m = re.match(r'^(\d{4})(\d\d)(\d\d)T?(\d\d)?(\d\d)?', raw)
    try:
        if m:
            d = datetime(int(m[1]), int(m[2]), int(m[3]), int(m[4] or 0), int(m[5] or 0), tzinfo=timezone.utc)
        else:
            d = datetime.fromisoformat(raw.replace('Z', '+00:00'))
    except Exception:
        try:
            from email.utils import parsedate_to_datetime
            d = parsedate_to_datetime(raw)
        except Exception:
            return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def _day(d):
    return '%s %d' % (d.strftime('%B'), d.day) if d else ''


def _statements(stories):
    """One statement counts once: a gap of STATEMENT_GAP_HOURS starts a new one."""
    groups = []
    for s in sorted((s for s in stories if s['_t']), key=lambda s: s['_t']):
        if groups and s['_t'] - groups[-1][-1]['_t'] <= timedelta(hours=STATEMENT_GAP_HOURS):
            groups[-1].append(s)
        else:
            groups.append([s])
    return groups


_SAYS_IT = _rx(r"\b(?:says?|said|claims?|claimed|boasts?|boasting|repeats?|insists?|declares?|tells?|told|brags?|siger|hævder|gentager)\b|\btrump(?: on \w+)?\s*:")


def read(articles, now=None):
    """-> the statement lines of this scan (see the module docstring)."""
    now = now or datetime.now(timezone.utc)
    rows, seen = {i: [] for i, *_ in LINES}, set()
    for a in articles or []:
        if not isinstance(a, dict):
            continue
        head = _ER.headline_of(a).strip()
        t = _when(a)
        if not head or (t and (t < now - timedelta(days=WINDOW_DAYS + 1) or t > now + timedelta(days=1))):
            continue
        outlet = _paper(_ER.outlet_of(a))
        shown = str(a.get('source') or outlet)
        if ' - ' in str(a.get('title') or ''):
            shown = str(a['title']).rsplit(' - ', 1)[1].strip()
        key = (re.sub(r'\W+', '', head.lower())[:120], outlet)
        if key in seen:
            continue
        seen.add(key)
        for i in read_headline(head):
            rows[i].append({'title': head[:220], 'outlet': shown, 'url': a.get('url') or '', 'published': t.isoformat() if t else '',
                            '_t': t, '_o': outlet, '_social': outlet in _SOCIAL})
    out = []
    for i, label, what, means in LINES:
        st = rows[i]
        outlets = {s['_o'] for s in st if not s['_social'] and s['_o'] not in ('', 'unknown')}
        state = 'lit' if len(outlets) >= 2 else 'watch' if st else 'quiet'
        best = _best(i, st)
        row = {'id': i, 'label': label, 'what': what, 'state': state, 'outlets': len(outlets), 'stories': len(st),
               'means': [{'who': k, 'text': v} for k, v in means.items()],
               'all': st, 'items': [{k: v for k, v in s.items() if not k.startswith('_')} for s in best[:SHOWN]]}
        if i == 'us_claim':
            said = [g for g in _statements([s for s in st if _SAYS_IT.search(s['title'])]) if len({s['_o'] for s in g}) >= 2]
            row['statements'] = [{'first_reported': g[0]['published'], 'last_reported': g[-1]['published'], 'day': _day(g[0]['_t'] - _US_EAST), 'outlets': len({s['_o'] for s in g})} for g in said]
        out.append(row)
    order = {'lit': 0, 'watch': 1, 'quiet': 2}
    rank = {i: n for n, (i, *_r) in enumerate(LINES)}
    out.sort(key=lambda r: (order[r['state']], rank[r['id']]))
    result = {'version': __version__, 'as_of': now.isoformat(), 'window_days': WINDOW_DAYS, 'lines': out,
              'lit': sum(r['state'] == 'lit' for r in out),
              'record_as_of': RECORD_AS_OF,
              'record': [{'date': d, 'who': w, 'said': s, 'outlet': o, 'url': u} for d, w, s, o, u in RECORD]}
    result['lead'], result['read'] = _words(result)
    return result


def _line(result, i):
    return next((r for r in result['lines'] if r['id'] == i), {'state': 'quiet', 'items': [], 'outlets': 0})


# A headline that insults, or that a reader could not repeat at work, is never quoted.
_LOUD = _rx(r"\*\*|\b(?:mad|insane|clueless\w*|rambling|slurs?|meltdown|unhinged|emperor|idiot\w*|dementia|boast\w*|brag\w*|crooks)\b|!")


_HOME_VOICE = _rx(r"^\W*(?:%s|%s)\b" % (_CPH, _NUUK))


def _best(row_id, stories):
    """The story that explains a line best: it says the thing itself, from a news
    outlet, in calm words; then the newest."""
    def key(s):
        t = s['title']
        if row_id == 'cuba_link':          # the words of Denmark or Greenland come before a US headline
            return (s['_social'], bool(_LOUD.search(t)), not _HOME_VOICE.search(t), -(s['_t'].timestamp() if s['_t'] else 0))
        direct = {'us_claim': bool(_SAYS_IT.search(t)),
                  'pushback': bool(OWN_any(t) or SOVEREIGNTY.search(t) or re.search(r'not for sale|ikke til salg|not belong', t, re.I))}.get(row_id, True)
        return (s['_social'], bool(_LOUD.search(t)), not direct, -(s['_t'].timestamp() if s['_t'] else 0))
    return sorted(stories, key=key)


def _quote(row):
    it = (row.get('items') or [{}])[0]
    if not it.get('title'):
        return ''
    t = _when({'published': it.get('published')})
    return '\u201c%s\u201d (%s%s)' % (re.sub(r'\s+[-|]\s+[\w. ]{2,24}$', '', it['title']).replace('\u201c', '\u2018').replace('\u201d', '\u2019').replace('"', '\u2019'), it['outlet'],
                                  ', ' + _day(t) if t else '')


def _join(parts):
    return parts[0] if len(parts) == 1 else ', '.join(parts[:-1]) + ' and ' + parts[-1]


def _words(result):
    """Answer first, short plain sentences. -> (one line, the paragraph under it)"""
    claim, force, trade = _line(result, 'us_claim'), _line(result, 'us_force'), _line(result, 'us_trade')
    push, cuba, defense = _line(result, 'pushback'), _line(result, 'cuba_link'), _line(result, 'defense')
    lit = lambda r: r['state'] == 'lit'
    if lit(force):
        lead = 'The US is again threatening to take Greenland by force or seizure.'
    elif lit(trade):
        lead = 'The US is again using trade to press Denmark over Greenland.'
    elif lit(claim) and lit(push):
        lead = 'The US again claims Greenland, and Greenland or its allies say no.'
    elif lit(claim):
        lead = 'The US again claims that Greenland is under its control.'
    elif lit(push):
        lead = 'Greenland or its allies are pushing back on Washington this week.'
    else:
        lead = 'No new US claim or threat over Greenland is confirmed by two outlets this week.'
    body = []
    if lit(force):
        body.append('One report: %s.' % _quote(force))
    if lit(trade):
        body.append('On trade, one report is %s.' % _quote(trade))
    if lit(claim):
        n = [s['day'] for s in claim.get('statements') or []]
        if len(n) >= 2:
            body.append('Outlets reported %d separate claims. The first reports came on %s.' % (len(n), _join(n)))
        body.append('One report: %s.' % _quote(claim))
    if lit(push):
        body.append('The answer: %s.' % _quote(push))
    if lit(claim) or lit(push):
        body.append('The 2026 defense pact gives the US room for bases. It does not give the US ownership, and Danish sovereignty stays.')
    if not lit(force) and not lit(trade):
        body.append('No threat of force or tariffs is confirmed by two outlets this week. That is the difference from January 2026, when the US made both threats and then dropped them.')
    if lit(cuba) and _HOME_VOICE.search(cuba['items'][0]['title']):
        body.append('After the US strike on Cuba, leaders and outlets in Denmark and Greenland spoke out: %s.' % _quote(cuba))
    if lit(defense):
        body.append('Denmark and its allies are adding defenses: %s.' % _quote(defense))
    return lead, ' '.join(body)


def public(r):
    """The lines without the working rows."""
    return {**r, 'lines': [{k: v for k, v in row.items() if k != 'all'} for row in r['lines']]}


def attach(result, articles, now=None, claims=None):
    """Add statement_lines to a scan. The words only: the level rule is apply_levels. Never raises."""
    try:
        lines = public(read(articles, now=now))
        why = standing(claims, _line(lines, 'us_claim')['state'] != 'lit')
        lines.update({'claim_days': CLAIM_DAYS, 'claims': claims or [], 'standing': why})
        if why:
            lines['read'] = why + ' ' + lines['read']
        result['statement_lines'] = lines
    except Exception as e:
        print('[Greenland lines] skipped: %s' % str(e)[:120])
    return result


# ── The level rule (Dec 31 2026) ────────────────────────────────────────
# Claims count for CLAIM_DAYS, threats and acts for the week of the scan.
#   L0  no US claim on two outlets in 30 days
#   L1  one claim in 30 days, or an offer to buy this week
#   L2  two or more separate claims in 30 days, and Nuuk, Copenhagen or an ally says no in public
#   L3  a threat of force, seizure or tariffs. Words stop here.
#   L4  an act on two outlets: US forces take ground, tariffs over Greenland take
#       effect, or Denmark calls in NATO under Article 4 or 5
# One statement counts once. A headline about what would happen is not an act.
ACT = [_rx(p) for p in (
    r"\b(?:us|u\.s\.|usa|american|trump)\b.{0,30}\b(?:seizes?|seized|annexes|annexed|occup(?:y|ies|ied)|captures?|captured|invades?|invaded|takes over|took over) (?:control (?:of|over) )?(?:the )?(?:capital of |parts? of |all of )?%s(?:'s)?(?: (?:airport|port|capital|parliament|government|island))?(?=\s*(?:$|[,.;:-]|as\b|after\b|in\b|amid\b|despite\b|and\b|with\b|from\b|by\b|days\b|hours\b|weeks\b|overnight\b|today\b|tonight\b|early\b|late\b|while\b|without\b|on\b|at\b|to\b))" % _GL,
    r"\b(?:us|u\.s\.|american) (?:troops|forces|marines|soldiers)\b.{0,20}\b(?:storm|seize|occupy|enter|land (?:in|on)|landed (?:in|on)|take|took)\b.{0,30}\b(?:nuuk|capital|airport|parliament|without (?:consent|permission|approval))\b",
    # A tariff counts only when it is over Greenland: "Trump tariffs on EU begin, Greenland exporters worry" is trade news.
    r"\b(?:tariffs?|sanctions?)\b(?=.{0,80}\b(?:over|about|for (?:opposing|backing|blocking|defending|supporting)|because of|linked to|tied to)\b.{0,40}\b%s\b|(?<=greenland tariffs)|(?<=greenland sanctions)).{0,90}\b(?:takes? effect|took effect|in force|in effect|kicks? in|kicked in|begins?|began)\b" % _GL,
    r"\b(?:denmark|danish|copenhagen|danmark)\b.{0,30}\b(?:invokes?|invoked|triggers?|triggered|calls? for|requests?)\b.{0,30}\barticle (?:4|5|four|five)\b")]
NOT_YET = _rx(r"\b(?:if|would|could|may|might|should|will|to|threat\w*|fears?|warns?|plans?|plot\w*|option\w*|says? it|wants?|predicts?|vows?|unless|before|avoid\w*|not|never|no|hvis|vil)\b")


# History, an agreed drill or a visit under the pact is not an act against Greenland.
NOT_NOW = _rx(r"\b(?:1[5-9]\d\d|20[01]\d|202[0-5]|world war|wwii|ww2|cold war|histor\w*|anniversary|drills?|exercises?|training|simulat\w*|war ?games?|film|movie|novel|satire)\b")
AGREED = _rx(r"\b(?:joint|jointly|visit\w*|tour\w*|port call|parade|ceremony|agreed|agreement|under (?:the |a )?(?:\d{4} )?(?:\w+ )?(?:pact|deal|treaty)|invited?|invitation|"
             r"at (?:denmark|nuuk|copenhagen|greenland)'?s? (?:request|invitation)|alongside|together with|rescue\w*|with (?:danish|greenlandic|allied|nato)|welcom\w*)\b")
TAKEN = _rx(r"\b(?:seiz\w*|annex\w*|invad\w*|captur\w*|storm\w*|tariffs?|sanctions?|article (?:4|5|four|five))\b")


def is_act(head):
    """True when a headline says that the US has acted against Greenland or Denmark."""
    head = re.sub(r"[\u2018\u2019]", "'", str(head or ''))
    m = GREENLAND.search(head) and next((x for x in (rx.search(head) for rx in ACT) if x), None)
    return bool(m) and not (_PAST.search(head) or NOT_NOW.search(head) or (AGREED.search(head) and not TAKEN.search(head)) or _ASKS.search(head) or NOT_YET.search(head[:m.end()]))


def acts(articles, now=None):
    """-> {'outlets': [...], 'count': n, 'title': ...} for an act on two outlets this week, or None."""
    now = now or datetime.now(timezone.utc)
    outs, first = {}, None
    for a in articles or []:
        head, t = _ER.headline_of(a), _when(a)
        if t and t < now - timedelta(days=WINDOW_DAYS + 1) or not is_act(head):
            continue
        o = _paper(_ER.outlet_of(a))
        if o and o != 'unknown' and o not in _SOCIAL:
            outs[o], first = head, first or head
    return {'outlets': sorted(outs), 'count': len(outs), 'title': first} if len(outs) >= 2 else None


_NUUK_RX = _rx(r"\b%s\b" % _NUUK)
_DANE_RX = _rx(r"\b%s\b" % _CPH)
_RAW = {0: 0, 1: 22, 2: 42, 3: 62, 4: 80}        # a raw score in the middle of each band
FLOOR = {0: 0, 1: 12, 2: 28, 3: 45, 4: 65}       # the tracker's own composite thresholds


def _voices(row, rx):
    st = [s for s in row.get('all') or [] if rx.search(s['title'])]
    return len({s['_o'] for s in st if not s['_social'] and s['_o'] not in ('', 'unknown')})


CLAIM_DAYS = 30
CLAIMS_KEY = 'greenland:us_claims'
# The claims of December 2026, read at the sources on December 31. They start the list,
# so the count is right from the first scan. Each was answered with a public no.
FIRST_CLAIMS = [
    {'first': '2026-12-15T18:00:00+00:00', 'last': '2026-12-16T18:00:00+00:00', 'answered': True, 'outlets': 2,
     'title': 'Trump Says \u201cWe Have Greenland Now. Forever\u201d', 'outlet': '2paragraphs',
     'url': 'https://2paragraphs.com/2026/12/trump-says-we-have-greenland-now-forever-greenlands-prime-minister-not-now-and-not-forever/'},
    {'first': '2026-12-24T23:53:00+00:00', 'last': '2026-12-26T00:00:00+00:00', 'answered': True, 'outlets': 9,
     'title': 'Trump claims Greenland deal gives US \u2018total control\u2019', 'outlet': 'The Express Tribune',
     'url': 'https://tribune.com.pk/story/2647369/trump-claims-greenland-deal-gives-us-total-control'},
    {'first': '2026-12-30T01:36:00+00:00', 'last': '2026-12-31T15:15:00+00:00', 'answered': True, 'outlets': 3,
     'title': 'Trump repeats false claim that US owns Greenland', 'outlet': 'The Independent', 'url': ''},
]


def remember(result, stored, now=None):
    """The claims of the last CLAIM_DAYS: the saved list plus this scan's. Pure.
    A claim within STATEMENT_GAP_HOURS of a saved one is the same claim."""
    now = now or datetime.now(timezone.utc)
    gap, kept = timedelta(hours=STATEMENT_GAP_HOURS), []
    for c in (stored if isinstance(stored, list) else FIRST_CLAIMS):
        if isinstance(c, dict) and _when({'published': c.get('first')}) and _when({'published': c.get('last')}):
            kept.append(dict(c))
    claim, push = _line(result, 'us_claim'), _line(result, 'pushback')
    answered = push['state'] == 'lit'
    for s in claim.get('statements') or []:
        a, b = _when({'published': s['first_reported']}), _when({'published': s.get('last_reported') or s['first_reported']})
        same = next((c for c in kept if a <= _when({'published': c['last']}) + gap and b >= _when({'published': c['first']}) - gap), None)
        if same:
            same.update({'first': min(a, _when({'published': same['first']})).isoformat(), 'last': max(b, _when({'published': same['last']})).isoformat(),
                         'outlets': max(int(same.get('outlets') or 0), s['outlets']), 'answered': bool(same.get('answered')) or answered})
        else:
            best = (_best('us_claim', [x for x in claim.get('all') or [] if x['_t'] and a <= x['_t'] <= b]) or [{}])[0]
            kept.append({'first': a.isoformat(), 'last': b.isoformat(), 'outlets': s['outlets'], 'answered': answered,
                         'title': best.get('title') or '', 'outlet': best.get('outlet') or '', 'url': best.get('url') or ''})
    kept = [c for c in kept if now - timedelta(days=CLAIM_DAYS) <= _when({'published': c['first']}) <= now + timedelta(days=1)]
    return sorted(kept, key=lambda c: c['first'])


def claim_day(c):
    return _day(_when({'published': c['first']}) - _US_EAST)


def standing(claims, week_is_quiet):
    """The sentence that says why the level stays up when the week itself is quiet."""
    if not claims or not week_is_quiet:
        return ''
    days = _join([claim_day(c) for c in claims])
    if len(claims) >= 2:
        return 'The level counts US claims for %d days. The last ones were on %s, and Greenland, Denmark or an ally said no.' % (CLAIM_DAYS, days)
    return 'The level counts US claims for %d days. The last one was on %s.' % (CLAIM_DAYS, days)


def levels(result, act=None, claims=None):
    """-> {actor: level} for the week, from the lines.
    US        1 = one claim in 30 days or an offer to buy on two outlets; 2 = two or
              more separate claims in 30 days that Nuuk, Copenhagen or an ally rejects in public;
              3 = a threat of force, seizure or tariffs over Greenland
    Greenland, Denmark   1 = it answers on two outlets; 2 = it answers a US level of 2
              or more; Denmark also 1 for a defense step"""
    lit = {r['id'] for r in result['lines'] if r['state'] == 'lit'}
    claim, push = _line(result, 'us_claim'), _line(result, 'pushback')
    if claims is None:
        claims = [{'answered': push['state'] == 'lit'} for _ in claim.get('statements') or []]
    n, answered = len(claims), push['state'] == 'lit' or any(c.get('answered') for c in claims)
    us = 4 if act else 3 if lit & {'us_force', 'us_trade'} else 2 if n >= 2 and answered else 1 if n or lit & {'us_claim', 'us_offer'} else 0
    out = {'us_pressure': us}
    for actor, rx in (('greenland_inuit', _NUUK_RX), ('denmark_nato', _DANE_RX)):
        answers = _voices(push, rx) >= 2
        out[actor] = (2 if us >= 2 else 1) if answers else 0
    if not out['denmark_nato'] and 'defense' in lit:
        out['denmark_nato'] = 1
    return out


def apply_levels(actor_scores, result, ladder, act=None, claims=None):
    """Put the levels on the actor cards. The phrase count stays as phrase_level."""
    lv = levels(result, act, claims)
    lit = lambda i: next((r for r in result['lines'] if r['id'] == i and r['state'] == 'lit'), None)
    push = lit('pushback')
    story = {'us_pressure': next((_best(r['id'], r['all']) for r in map(lit, ('us_force', 'us_trade', 'us_claim', 'us_offer')) if r), []),
             'greenland_inuit': _best('pushback', [s for s in (push or {}).get('all') or [] if _NUUK_RX.search(s['title'])]),
             'denmark_nato': _best('pushback', [s for s in (push or {}).get('all') or [] if _DANE_RX.search(s['title'])]) or _best('defense', (lit('defense') or {}).get('all') or [])}
    if not story['us_pressure'] and claims:      # a quiet week inside the 30 days: show the claims that hold the level
        story['us_pressure'] = [{'title': c['title'], 'url': c.get('url') or '', 'published': c['first'], 'outlet': c.get('outlet') or ''}
                                for c in reversed(claims) if c.get('title')]
    for actor, level in lv.items():
        a = actor_scores.get(actor)
        if not a:
            continue
        a['phrase_level'], a['phrase_raw'] = a.get('level', 0), a.get('raw_score', 0)
        a.update({'level': level, 'raw_score': _RAW[level], 'label': ladder[level]['label'], 'escalation_level': level,
                  'escalation_label': ladder[level]['label'], 'escalation_color': ladder[level]['color'], 'basis': 'statement lines'})
        a.update({'description': ladder[level]['description'], 'article_hits': len(story[actor]), 'keyword_hits': len(story[actor]),
                  'outlet_count': len({_paper(s['outlet']) for s in story[actor]}), 'telegram_hits': 0, 'top_articles': []})
        if level:
            a['evidence'] = 'corroborated'      # each lit line stands on two outlets
            a['top_articles'] = [{'title': s['title'], 'url': s['url'], 'published': s['published'], 'source': s['outlet'],
                                  'matched_keywords': []} for s in story[actor][:5]]
    return lv
