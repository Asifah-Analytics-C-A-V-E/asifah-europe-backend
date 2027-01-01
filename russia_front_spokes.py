"""
Asifah Analytics -- Russia-front spokes  v1.0.0  (Dec 23 2026, Europe backend)

One small builder for every country on the Russia wheel's eastern front:
Poland and Belarus today, and the planned Romania, Baltics, Bulgaria and
Finland trackers next. Each tracker hands over the items it already fetched;
this module reads them, sets a GATED level, picks a sourced headline, and
writes spoke:russia:<country> for spoke_wheel_reader (and so the GPI).

WHY A SHARED BUILDER
  Poland's old fingerprint carried its 0-100 theatre score as `level`, which
  spoke_wheel_reader clamps to 5 -- so a busy news week would have read as
  L5 "Active Conflict". Belarus's level came straight from a volume band.
  Both break the house level rule:

    * news volume alone can lift a spoke to L2 at most;
    * L3 needs a change in what Russia DOES (drones or missiles crossing a
      border, reported by 2+ outlets) or two threads converging (2+ distinct
      kinds of pressure, each reported by 2+ outlets);
    * L4 needs the kinetic thread on 3+ outlets AND a second live thread, or
      the tracker's own black-swan flag (e.g. casualties).
    * Front-line spokes cap at L4. L5/L6 belong to principal actors.

  The shared gate the consistency review is proposing can replace
  `gated_level` later; the inputs here (item count, live threads, kinetic
  outlets) are the ones it will need.

Every lit spoke carries a real headline and outlet. No headline naming both
Russia and the country = no top_signal, and the reader says so honestly.
"""

import os
import re
import json
from datetime import datetime, timezone

import requests

VERSION = '1.2.0'   # Jan 1 2027: an item may name the threads it can light ('threads_only') | 1.1.0 Dec 24 2026: opt-in headline rule and excludes (Belarus first; defaults unchanged) | 1.0.2 Dec 23 2026: Finnish drone/missile words (drooni, lennokki, ohjus); (1.0.1) Romanian adjective forms
SPOKE_TTL = 30 * 3600            # scans run every ~12h; 30h survives one missed cycle
VOLUME_FOR_L2 = 5                # items naming Russia + country before volume reads L2
FRONT_CAP = 4

UPSTASH_REDIS_URL = os.environ.get('UPSTASH_REDIS_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN')

# Russia, in the languages the front-line trackers read (EN, PL, RU/UK, BE,
# RO, LT, LV, ET, FI, BG). Word-start matching so inflected forms count.
RUSSIA_RX = re.compile(
    r'\b(russia\w*|kremlin|moscow|putin|rosj\w*|rosyjsk\w*|moskw\w*|'
    r'росси\w*|российск\w*|кремл\w*|москв\w*|путин\w*|расі\w*|расійск\w*|'
    r'rusia\w*|rus[aă]\w*|rusesc\w*|ruseasc\w*|rusij\w*|rus[uų]\w*|krievij\w*|venemaa\w*|ven[aä]j[aä]\w*|'
    r'русия\w*|руск\w*)', re.I)

THREADS = {
    'kinetic': re.compile(
        r'\b(drones?|dron\w*|droon\w*|lennok\w*|ohjus\w*|дрон\w*|беспилотн\w*|bezpilot\w*|missiles?|rakiet\w*|ракет\w*|'
        r'kh-?101|shahed|geran\w*|airspace|przestrze\w* powietrzn\w*|spa[tţț]iul aerian|'
        r'incursion\w*|shot down|zestrzel\w*|scrambl\w*|fighter jets?|balloons?|balon\w*)', re.I),
    'sabotage': re.compile(
        r'\b(sabotage\w*|saboteur\w*|sabota\w*|dywersj\w*|диверс\w*|arson\w*|podpal\w*|'
        r'cyber-?attack\w*|hack\w*|espionage|spy|spies|szpieg\w*|шпион\w*|gru\b|cables?|kabel\w*|'
        r'undersea)', re.I),
    'border': re.compile(
        r'\b(border\w*|granic\w*|границ\w*|frontier\w*|migrants?|migrac\w*|weaponi[sz]ed migration|'
        r'instrumentali[sz]ed|fence)', re.I),
    'military': re.compile(
        r'\b(troops|exercis\w*|drills?|zapad|nuclear|ядерн\w*|oreshnik|орешник|iskander\w*|'
        r'deploy\w*|wojsk\w*|войск\w*|military build-?up|wagner|garrison\w*|mobili[sz]\w*)', re.I),
    'cognitive': re.compile(
        r'\b(disinformation|dezinformac\w*|дезинформ\w*|propaganda\w*|election interference|'
        r'influence operations?|trolls?|fake news|vote[- ]buying)', re.I),
}

THREAD_WORDS = {
    'kinetic': 'drones or missiles crossing the border',
    'sabotage': 'sabotage, spying or cyberattacks',
    'border': 'pressure at the border',
    'military': 'Russian military moves',
    'cognitive': 'disinformation and influence campaigns',
}


def _text(item):
    return ' '.join(str(item.get(k) or '') for k in ('title', 'description', 'text')).strip()


def _outlet(item):
    o = item.get('source') or item.get('outlet') or item.get('channel') or ''
    if isinstance(o, dict):
        o = o.get('name') or o.get('title') or ''
    return str(o).strip()


def _cut(text, n):
    t = ' '.join(str(text or '').split())
    if len(t) <= n:
        return t
    cut = t[:n].rsplit(' ', 1)[0].rstrip(',;:')
    return cut + '\u2026'


def _story_text(item):
    """Dec 24 2026: the headline without the publisher's name, plus the body with
    the publisher's name taken out (evidence_rules.match_text), so "... - The
    Moscow Times" or "... - Belarus Today" never names Russia or the country."""
    try:
        import evidence_rules as _ER
        return (_ER.match_text(item, fields=('description', 'text')).strip(),
                _ER.headline_of(item))
    except Exception:
        return _text(item), str(item.get('title') or '')


def read_front(items, country_rx, headline_rule=False, exclude_rx=None):
    """Count what the items say about Russia and this country.

    Returns the evidence the gate needs: matching items, distinct outlets per
    thread, and the candidate headlines. Pure function, no I/O.

    headline_rule (Dec 24 2026, opt-in, the Asia #37 lesson): the text is the
    story without the publisher's name, and an item lights a THREAD (the L3+
    path) only when its headline names this country. It still counts toward
    volume. exclude_rx: items it matches light no thread (a prisoner swap held
    in Belarus is not Belarusian pressure)."""
    matched, outlets = [], {k: set() for k in THREADS}
    for it in items or []:
        if not isinstance(it, dict):
            continue
        if headline_rule:
            txt, head = _story_text(it)
        else:
            txt, head = _text(it), None
        if not txt or not RUSSIA_RX.search(txt) or not country_rx.search(txt):
            continue
        threads = [k for k, rx in THREADS.items() if rx.search(txt)]
        if headline_rule and not country_rx.search(head or ''):
            threads = []
        if exclude_rx is not None and exclude_rx.search(txt):
            threads = []
        if it.get('threads_only') is not None:
            threads = [k for k in threads if k in it['threads_only']]
        src = _outlet(it) or 'unnamed source'
        for k in threads:
            outlets[k].add(src.lower())
        matched.append({'item': it, 'threads': threads, 'outlet': src})
    return {
        'items': matched,
        'count': len(matched),
        'outlets': {k: sorted(v) for k, v in outlets.items()},
        'live': sorted(k for k, v in outlets.items() if len(v) >= 2),
    }


def gated_level(evidence, black_swan=False, cap=FRONT_CAP):
    """The house level rule. Returns (level, basis)."""
    n = evidence.get('count', 0)
    live = evidence.get('live') or []
    kinetic_n = len((evidence.get('outlets') or {}).get('kinetic') or [])
    try:   # Dec 23 2026: one rule for every tracker lives in level_gate.py
        import level_gate
        return level_gate.rule_level(n, live, kinetic_n, black_swan=black_swan, cap=cap,
                                     volume_for_l2=VOLUME_FOR_L2)
    except ImportError:
        pass
    if black_swan:
        return min(cap, 4), 'tracker black-swan flag (e.g. casualties)'
    if kinetic_n >= 3 and len(live) >= 2:
        return min(cap, 4), 'kinetic incident on %d outlets plus %s' % (
            kinetic_n, ', '.join(k for k in live if k != 'kinetic'))
    if 'kinetic' in live:
        return min(cap, 3), 'kinetic incident reported by %d outlets' % kinetic_n
    if len(live) >= 2:
        return min(cap, 3), 'converging threads: %s' % ', '.join(live)
    if n >= VOLUME_FOR_L2:
        return 2, 'volume only (%d items) -- volume tops out at L2' % n
    if n >= 1:
        return 1, 'rhetoric present (%d items)' % n
    return 0, 'no item named Russia and this country this cycle'


def pick_headline(evidence, display, country_rx):
    """Best headline that names BOTH Russia and the country in its title.

    Kinetic first, then any live thread, then anything. Falls back to items
    whose description names them only when no title does. '' when none."""
    live = set(evidence.get('live') or [])

    def rank(m):
        th = set(m['threads'])
        return (0 if 'kinetic' in th and 'kinetic' in live else
                1 if th & live else 2 if th else 3)

    def both_in_title(m):
        t = str(m['item'].get('title') or '')
        return bool(RUSSIA_RX.search(t) and country_rx.search(t))

    pool = sorted(evidence.get('items') or [], key=rank)
    best = next((m for m in pool if both_in_title(m)), None)
    if not best:
        return ''
    title = _cut(best['item'].get('title', ''), 140)
    outlet = best['outlet']
    return _cut('%s: "%s"%s' % (display, title, (' (%s)' % outlet) if outlet else ''), 220)


def why_line(base, evidence):
    """Reader-facing: the plain standing sentence, then what is live now."""
    live = [THREAD_WORDS[k] for k in (evidence.get('live') or []) if k in THREAD_WORDS]
    if not live:
        return _cut(base, 240)
    if len(live) == 1:
        now = live[0]
    else:
        now = ', '.join(live[:-1]) + ' and ' + live[-1]
    return _cut('%s Several outlets now report %s.' % (base, now), 240)


def build_spoke(country, display, items, country_rx, node_class, relationship, why_base,
                black_swan=False, thin_read=False, source='', version='', cap=FRONT_CAP,
                headline_rule=False, exclude_rx=None):
    ev = read_front(items, country_rx, headline_rule=headline_rule, exclude_rx=exclude_rx)
    level, basis = gated_level(ev, black_swan=black_swan, cap=cap)
    return {
        'ts': datetime.now(timezone.utc).isoformat(),
        'hub': 'russia', 'spoke': country, 'node_class': node_class,
        'level': level, 'basis': basis,
        'live_threads': ev['live'],
        'thread_outlets': {k: len(v) for k, v in ev['outlets'].items() if v},
        'item_count': ev['count'],
        'top_signal': pick_headline(ev, display, country_rx),
        'why': why_line(why_base, ev),
        'relationship': relationship,
        'thin_read': bool(thin_read),
        'source': source, 'version': version, 'builder': 'russia_front_spokes ' + VERSION,
    }


def write_spoke(spoke, ttl=SPOKE_TTL):
    """SET spoke:russia:<country> with a TTL. Returns True on success."""
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    key = 'spoke:russia:%s' % spoke.get('spoke')
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN,
                                   'Content-Type': 'application/json'},
                          json=['SET', key, json.dumps(spoke, default=str), 'EX', int(ttl)],
                          timeout=10)
        ok = r.status_code == 200
        print('[Russia front] %s L%s (%s)%s' % (key, spoke.get('level'), spoke.get('basis'),
                                                '' if ok else ' -- WRITE FAILED'))
        return ok
    except Exception as e:
        print('[Russia front] %s write error: %s' % (key, str(e)[:100]))
        return False
