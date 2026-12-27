"""Run: python tests/test_greece_types.py   (no network)

Every Greece signal says what type of pressure it is, so the GPI does not default to kinetic."""
import ast, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import greece_signal_interpreter as g

# The tracker needs flask, so its list of events is read from the file.
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
KINDS = next(ast.literal_eval(n.value) for n in ast.parse(open(os.path.join(HERE, 'rhetoric_tracker_greece.py'), encoding='utf-8').read()).body
             if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'SEVERITY_LABEL')
TYPES = {'kinetic', 'economic', 'diplomatic', 'humanitarian', 'governance'}


def types(**scan):
    got = g.build_top_signals(scan)
    assert got and all(s.get('pressure_type') in TYPES for s in got), got
    assert all('level' not in s for s in got)                     # no signal gains a level
    return {s['category']: s['pressure_type'] for s in got}


assert set(g.VECTOR_PRESSURE) == set(g.VECTORS) and set(g.VECTOR_PRESSURE.values()) <= TYPES
assert g.KINETIC_KINDS <= set(KINDS)
assert types(turkey_axis_level=2) == {'turkey_axis': 'diplomatic'}                        # Dec 27 2026
assert types(migration_frontline_level=2, migration_corroboration={'active': True}) == {'migration_frontline': 'humanitarian'}
assert types(domestic_pressure_level=1) == {'domestic_pressure': 'governance'}
assert types(turkey_axis_level=2, military_corroboration={'active': True})['military_corroboration'] == 'kinetic'
for kind in KINDS:
    sev = {'level': 3, 'kinds': [kind], 'labels': [KINDS[kind]], 'outlets': ['a', 'b']}
    assert types(severity_path=sev)['severity_path'] == ('kinetic' if kind in g.KINETIC_KINDS else 'diplomatic'), kind
print('ok  every Greece signal states its type, and none gains a level')
