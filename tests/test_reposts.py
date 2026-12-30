"""Run: python tests/test_reposts.py   (no network, no Redis)

Pressure Index 1.1.0 (Dec 27 2026): the same story posted again under a new
address counts once, and one news outlet adds at most OUTLET_CAP points.
"""
import ast, os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
import pressure_index as pi

fails = []
def check(name, got, want):
    if got != want:
        fails.append('%s: got %r, want %r' % (name, got, want))

# 1. Headline keys: the outlet's name and punctuation come off; short headlines never match.
G = "Latvia closes probe into Ghanaian student's death, finds no evidence of criminal wrongdoing \u2013 Ghanamma.com"
check('tail', pi.headline_key(G), pi.headline_key(G.split(' \u2013 ')[0]))
check('short', pi.headline_key('Live updates'), '')
check('colon kept', pi.headline_key('Israel strikes southern Lebanon village again: 3 killed') ==
      pi.headline_key('Israel strikes southern Lebanon village again: 5 killed'), False)
check('different stories', pi.headline_key('Finland says object it shot down was likely a Russian cruise missile') ==
      pi.headline_key('Finland reports new suspected Russian plane violation near Porvoo'), False)
check('repeats', pi.headline_repeats([{'title': G}, {'title': G}, {'title': 'Live updates'}, {'title': 'Live updates'},
                                      {'title': G.upper()}]), {1, 4})

# 2. relevant_articles is unchanged (a backend changes only when it calls the new helpers).
kept, off, rep = pi.relevant_articles([{'title': G, 'url': 'u/%d' % i} for i in range(5)], None)
check('relevant_articles unchanged', (len(kept), off, rep), (5, 0, 0))

# 3. Outlet cap: positive points above the cap scale down; calming stories and social posts stay.
vals, shares = pi.cap_outlets([('A', 4, False)] * 5 + [('A', -3, False), ('Bluesky', 0.3, True), ('B', 2, False)])
check('cap total', round(sum(v for v in vals[:5]), 6), 10.0)
check('calming kept', vals[5], -3.0)
check('social kept', vals[6], 0.3)
check('small outlet kept', vals[7], 2.0)
check('shares', shares, {'a': 0.5})

# 4. The Europe scan's fixed index, on a Latvia-like week: 60 copies of one story from one
#    site, 40 social posts, 20 different stories from four outlets.
src = open(os.path.join(ROOT, 'app.py')).read()
tree = ast.parse(src)
live = [n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') in ('PI_REPOST_FIX_LIVE', 'PI_OUTLET_CAP')]
consts = {n.targets[0].id: ast.literal_eval(n.value) for n in live}
check('fix is live (Dec 30 2026)', consts.get('PI_REPOST_FIX_LIVE'), True)
check('Europe outlet cap is 5', consts.get('PI_OUTLET_CAP'), 5.0)
ns = {'pressure_index': pi, 'PI_REPOST_FIX_LIVE': True, 'PI_OUTLET_CAP': consts.get('PI_OUTLET_CAP')}
for node in tree.body:
    if isinstance(node, ast.FunctionDef) and node.name in ('_momentum', '_repost_fixed_index'):
        exec(compile(ast.Module([node], []), 'app.py', 'exec'), ns)
arts, det = [], []
def add(title, src_, c, social=False):
    arts.append({'title': title, 'url': 'https://x/%d' % len(arts)})
    det.append({'title': title, 'source': src_, 'contribution': c, 'is_social_source': social, 'recent': True})
for i in range(60):
    add(G, 'ghanamma.com', 0.5)
for i in range(40):
    add('Bluesky post number %d about Riga and the weather today' % i, 'Bluesky', 0.3, True)
for i in range(20):
    add('Latvian news story number %d about the Saeima budget vote' % i, 'Outlet %d' % (i % 4), 0.6)
old_sum = sum(d['contribution'] for d in det)
fix = ns['_repost_fixed_index'](arts, det, 7, 25, 5, 0, 0, 0)
check('reposts dropped', fix['repeats_dropped'], 59)
check('outlet not capped after dedupe', fix['outlets_capped'], {})
old_index = pi.finalize(max(10.0, 25 + 5 + (old_sum * 1.0 + 0.4 + 4.0) * 0.8))
if not fix['probability'] < old_index:
    fails.append('fixed index %s not below old %s' % (fix['probability'], old_index))

# 5. A real week stays: twenty different stories from eight outlets lose nothing.
arts, det = [], []
for i in range(20):
    add('Russian drone crashes in eastern Latvia, story %d from the border' % i, 'Outlet %d' % (i % 8), 1.5)
fix = ns['_repost_fixed_index'](arts, det, 7, 25, 5, 0, 0, 0)
check('real week: nothing dropped', (fix['repeats_dropped'], fix['outlets_capped']), (0, {}))

# 6. With cap 5, one outlet that runs ten different stories adds 5 points, not 15.
arts, det = [], []
for i in range(10):
    add('Latvian site story number %d about the closed death probe in Riga' % i, 'One site', 1.5)
fix = ns['_repost_fixed_index'](arts, det, 7, 25, 5, 0, 0, 0)
check('one outlet capped at 5', fix['outlets_capped'], {'one site': round(5 / 15, 3)})

for f in fails:
    print('FAIL', f)
print('ALL PASS' if not fails else '%d failed' % len(fails))
sys.exit(1 if fails else 0)
