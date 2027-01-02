"""Dec 31 2026: the 48-hour New Year truce (Dec 30 23:01 to Jan 1 23:01, Kyiv time) was in the
Ukraine tracker's own articles, but no page said so. rhetoric_tracker_ukraine._truce_now() adds a
line of text; level_reasons.py v1.1.2 shows it for Ukraine, and for Russia from Ukraine's scan.
No level moves: the war floor (L4 until a truce holds 7 quiet days) is untouched."""
import os
import sys
import types
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Libraries the tracker uses only to fetch and serve; stand-ins where they are not installed.
for _m, _attrs in (('feedparser', {}), ('flask', {'jsonify': lambda *a, **k: None, 'request': None})):
    try:
        __import__(_m)
    except ImportError:
        sys.modules[_m] = types.ModuleType(_m)
        for _k, _v in _attrs.items():
            setattr(sys.modules[_m], _k, _v)
import level_reasons as LR  # noqa: E402
import rhetoric_tracker_ukraine as U  # noqa: E402

NOW = datetime(2026, 12, 31, 16, 0, tzinfo=timezone.utc)
FAILS = []


def check(name, got, want):
    ok = got == want
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ': got %r, want %r' % (got, want)))
    if not ok:
        FAILS.append(name)


def art(title, source, when='2026-12-31T10:00:00+00:00', **kw):
    return dict({'title': title, 'source': source, 'published': when, 'url': 'https://example.org/' + source.replace(' ', '')}, **kw)


LIVE = [  # headlines from the Ukraine scan of Dec 31 2026, 15:47 UTC
    art('New year ceasefire in Ukraine follows massive Russian strikes - The Times', 'The Times', '2026-12-31T08:47:00+00:00'),
    art("Child killed, 2 other people injured in Kharkiv as Russia violates New Year's ceasefire - The Kyiv Independent",
        'Kyiv Independent', '2026-12-31T13:34:51+00:00'),
    art('US European Command says it is helping monitor ceasefire between Ukraine and Russia',
        'Ukrainska Pravda (EN)', '2026-12-31T05:59:00+00:00'),
    art('Ukrainian forces regain more territory in 2026 than in previous 3 years altogether', 'Kyiv Independent'),
]


def main():
    tn = U._truce_now(LIVE, now=NOW)
    check('truce found in the live headlines', bool(tn), True)
    tn = tn or {}
    check('three outlets', len(tn.get('outlets') or []), 3)
    check('named as the New Year truce', tn.get('name'), 'New Year')
    check('breach reported', len(tn.get('breach_outlets') or []), 1)
    check('line ends with the war rule', (tn.get('line') or '').endswith('Ukraine stays at L4 until a truce holds for 7 quiet days.'), True)
    print('   ' + (tn.get('line') or ''))
    check('no level change: the floor lift still does not fire', U._war_floor_lift(LIVE, now=NOW)[0], False)
    check('one outlet is not enough', U._truce_now(LIVE[:1], now=NOW), None)
    check('a proposal is not a truce',
          U._truce_now([art('Russia proposes Easter truce in Ukraine', 'Reuters'),
                        art('Kremlin could offer holiday truce to Ukraine', 'AP')], now=NOW), None)
    check('an old truce is not this week',
          U._truce_now([art('Christmas truce begins in Ukraine', 'Reuters', '2026-12-23T21:00:00+00:00'),
                        art('Russia and Ukraine Christmas ceasefire takes effect', 'AP', '2026-12-23T21:30:00+00:00')], now=NOW), None)

    ukr = {'theatre_level': 4, 'war_floor': {'floor': 4, 'truce_now': tn},
           'level_gate': {'level': 4, 'raw_level': 4, 'floor': 4},
           'actors': {'russian_forces_in_ukraine': {'level': 4, 'name': 'Russian Forces in Ukraine',
                                                    'top_articles': [art('Russian drone strike hits Kharkiv', 'Kyiv Independent')]}}}
    rus = {'theatre_level': 4, 'ground_ops_level': 4, 'level_gate': {'level': 4, 'raw_level': 4}}
    out = LR.build_region({'ukraine': (ukr, 4, 'Ukraine'), 'russia': (rus, 4, 'Russia')}, now=NOW)
    u, r = out.get('ukraine') or {}, out.get('russia') or {}
    print('   ' + u.get('text', ''))
    print('   ' + r.get('text', ''))
    check('Ukraine: floor line kept', 'Russia\u2019s war on Ukraine keeps it at L4 or higher.' in u.get('reason', ''), True)
    check('Ukraine: truce line shown', tn.get('line', '') in u.get('reason', ''), True)
    check('Ukraine: level unchanged', u.get('level'), 4)
    check('Russia: floor line', r.get('reason', '').startswith('Its war on Ukraine keeps Russia at L4 or higher.'), True)
    check('Russia: truce line from the Ukraine scan', 'The truce does not change Russia\u2019s level.' in r.get('reason', ''), True)
    check('Russia: no reason that cites no story', 'The level comes from news on' in r.get('reason', ''), False)
    check('Russia: level unchanged', r.get('level'), 4)
    r2 = LR.build('russia', dict(rus), 4, 'Russia', now=NOW)
    check('Russia without a truce: floor line only', r2.get('reason'), 'Its war on Ukraine keeps Russia at L4 or higher.')
    r3 = LR.build('russia', {'theatre_level': 2, 'ground_ops_level': 2}, 2, 'Russia', now=NOW)
    check('Russia below L4: no floor line', 'keeps Russia at L4' in (r3 or {}).get('reason', ''), False)
    u2 = LR.build('ukraine', dict(ukr, war_floor={'floor': 4}), 4, 'Ukraine', now=NOW)
    check('Ukraine without a truce: no truce line', 'truce' in u2.get('reason', ''), False)

    # Jan 2 2027: a truce that is over is told as over.
    J2 = datetime(2027, 1, 2, 9, 0, tzinfo=timezone.utc)
    jan = [art("Russia violates New Year's ceasefire, officials say of Ukraine front", 'Kyiv Independent', '2027-01-01T12:00:00+00:00'),
           art('New Year truce in Ukraine: what we know', 'BBC', '2027-01-01T08:00:00+00:00'),
           art('Ukraine reports breaches during New Year ceasefire with Russia', 'BBC', '2027-01-01T13:00:00+00:00')]
    over = U._truce_now(jan, now=J2) or {}
    print('   ' + over.get('line', ''))
    check('after its announced end the New Year truce is over', over.get('line', '').startswith('The New Year truce between Russia and Ukraine ended on January 1. '), True)
    check('no outlet is named for an end that it did not report', '(' in over.get('line', ''), False)
    check('breaches are told in the past', 'reported breaches of it in Russia\u2019s war on Ukraine.' in over.get('line', ''), True)
    check('the war rule stays', over.get('line', '').endswith('Ukraine stays at L4 until a truce holds for 7 quiet days.'), True)
    check('no level change', U._war_floor_lift(jan, now=J2)[0], False)
    check('an hour before its end it still runs', 'this week' in U._truce_now(jan, now=datetime(2027, 1, 1, 20, 0, tzinfo=timezone.utc))['line'], True)
    xmas = [art('Christmas truce begins in Ukraine', 'Reuters', '2027-01-06T01:00:00+00:00'),
            art('Russia and Ukraine Christmas ceasefire takes effect', 'AP', '2027-01-06T02:00:00+00:00')]
    J6 = datetime(2027, 1, 6, 9, 0, tzinfo=timezone.utc)
    check('a new truce is running', 'a short Christmas truce this week' in (U._truce_now(xmas, now=J6) or {}).get('line', ''), True)
    both = xmas + [art('Two weeks after New Year truce in Ukraine, a look back', 'BBC', '2027-01-05T12:00:00+00:00'),
                   art('New Year ceasefire in Ukraine was broken, report finds', 'DW', '2027-01-05T12:00:00+00:00')]
    check('... also next to late reports on the old one', 'a short Christmas truce this week' in (U._truce_now(both, now=J6) or {}).get('line', ''), True)
    J8 = datetime(2027, 1, 8, 9, 0, tzinfo=timezone.utc)
    done = [art('Christmas truce in Ukraine ends', 'Reuters', '2027-01-07T22:00:00+00:00'),
            art('Strikes resume in Ukraine as Christmas ceasefire expires', 'AP', '2027-01-07T23:00:00+00:00')]
    check('two outlets say that it ended', 'The Christmas truce between Russia and Ukraine has ended, ' in (U._truce_now(done, now=J8) or {}).get('line', ''), True)
    check('one outlet does not end it', (U._truce_now([done[0], art('Christmas ceasefire holds in Ukraine', 'AP', '2027-01-07T20:00:00+00:00')], now=J8) or {}).get('over'), None)
    check('"ends only if" does not end it', (U._truce_now([
        art('Kremlin: Christmas truce in Ukraine ends only if Kyiv attacks', 'Reuters', '2027-01-07T10:00:00+00:00'),
        art('Christmas truce in Ukraine ends in six hours', 'AP', '2027-01-07T12:00:00+00:00')], now=J8) or {}).get('over'), None)
    ur = LR.build_region({'ukraine': (dict(ukr, war_floor={'floor': 4, 'truce_now': over}), 4, 'Ukraine'), 'russia': (rus, 4, 'Russia')}, now=J2)
    check('Ukraine\u2019s page says that it ended', 'ended on January 1' in ur['ukraine']['reason'], True)
    check('Russia\u2019s page too', 'Its end does not change Russia\u2019s level.' in ur['russia']['reason'], True)
    check('the levels stay', (ur['ukraine']['level'], ur['russia']['level']), (4, 4))
    print('%d failed' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
