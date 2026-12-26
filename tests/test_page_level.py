"""Run: python tests/test_page_level.py   (no network, no Redis)
The country page shows the level that the Europe page and the GPI use."""
import json, os, sys, threading
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
threading.Thread.start = lambda self: None
from flask import Flask, jsonify
import europe_regional_bluf as B
B._redis_get = lambda *a, **k: None
B._redis_set = lambda *a, **k: None

RAW = {
    'poland': {'success': True, 'alert_level': 'normal', 'vector_levels': {'hybrid_tempo': 3}, 'level_gate': {'level': 3}},
    'turkey': {'success': True, 'alert_level': 'elevated', 'theatre_level': 2},
    'armenia': {'success': True, 'alert_level': 'normal', 'theatre_level': 1},
    'moldova': {'success': True, 'alert_level': 'high', 'theatre_level': 3},
    'belarus': {'success': False, 'error': 'x'},
}
app = Flask('t')
for t, raw in RAW.items():
    app.add_url_rule('/api/rhetoric/' + t, t, lambda raw=raw: jsonify(raw))
    app.add_url_rule('/api/rhetoric/%s/summary' % t, t + 's', lambda raw=raw: jsonify(raw))
B.register_europe_bluf_routes(app)
c = app.test_client()
for t, raw in RAW.items():
    got = c.get('/api/rhetoric/' + t).get_json()
    want = None if t == 'belarus' else B._normalize_tracker_data(t, dict(raw))['levels']['threat']
    assert got.get('page_level') == want, (t, got.get('page_level'), want)
    assert {k: v for k, v in got.items() if k != 'page_level'} == raw, t
    assert 'page_level' not in c.get('/api/rhetoric/%s/summary' % t).get_json()
    print(t, got.get('page_level'))
assert c.get('/api/rhetoric/turkey').get_json()['page_level'] == 2
assert c.get('/api/rhetoric/moldova').get_json()['page_level'] == 3
print('ALL PASS')
