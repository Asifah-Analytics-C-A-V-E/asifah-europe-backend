"""Run: python tests/test_level_reasons.py   (no network, no Redis)

A reason never gives one subject as two lines of news (first seen on Qatar, Dec 27 2026)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import level_reasons as lr

# Moldova's level comes from how much news there is, so it can stand above both of
# these lines, and both are about Russia.
STORY = {'title': 'Russian drones cross into Moldova, police say', 'source': 'a paper'}
moldova = {'actor_summaries': {'russia_inbound': {'level': 2, 'top_articles': [STORY]}},
           'russia_pressure': {'level': 2}}
r = lr.build('moldova', moldova, 3)
assert r['level'] == 3 and r['basis'] == 'converging'
assert r['reason'] == 'The level comes from news on Russian pressure on Moldova.', r['reason']

# No tracker can say one subject twice, whichever two of its lines are lit.
pairs = 0
for key in lr.TOPICS:
    if ':' not in key:
        continue
    t, a = key.split(':', 1)
    for other in [k.split(':', 1)[1] for k in lr.TOPICS if k.startswith(t + ':') and k != key]:
        got = lr.build(t, {'vector_levels': {a: 3, other: 3}}, 4)
        if got and got['basis'] == 'converging':
            pairs += 1
            assert len(set(got['topics'])) == len(got['topics']) == (2 if 'Two lines' in got['reason'] else 1), got['reason']
assert pairs > 100
print('ok  %d pairs of lines, no subject named twice' % pairs)
