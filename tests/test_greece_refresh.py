"""Greece's saved scan never runs out while the server is up.
Run: python tests/test_greece_refresh.py   (no network, no waiting: the clock is simulated)

The loop is read from the tracker's own file and run against a clock that jumps."""
import ast
import os
from datetime import datetime, timedelta, timezone

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'rhetoric_tracker_greece.py')
SRC = open(PATH, encoding='utf-8').read()
WANT = {'_seconds_until_due', '_start_background_loop'}
NAMES = {'SCAN_INTERVAL_HOURS', 'SCAN_RETRY_SEC', 'RHETORIC_CACHE_TTL', 'RHETORIC_CACHE_KEY'}
CODE = [n for n in ast.parse(SRC).body if (isinstance(n, ast.FunctionDef) and n.name in WANT)
        or (isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') in NAMES)]
assert len(CODE) == 6
SCAN_SEC = 150


class Stop(Exception):
    pass


def run(hours, saved_age=None, fail=(), visits=()):
    """Simulate the server for some hours. Returns (hours with no saved scan, scan start times in hours)."""
    start = datetime(2026, 12, 28, tzinfo=timezone.utc)
    st = {'now': start, 'saved': None, 'until': start, 'empty': 0.0, 'scans': [], 'visits': sorted(visits)}

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return st['now']

    def save(at):
        st['saved'], st['until'] = {'scanned_at': at.isoformat()}, at + timedelta(hours=12)

    if saved_age is not None:
        save(start - timedelta(hours=saved_age))

    def pass_time(sec):
        end = st['now'] + timedelta(seconds=sec)
        while st['visits'] and start + timedelta(hours=st['visits'][0]) <= end:      # a page visit scans when nothing is saved
            at = start + timedelta(hours=st['visits'].pop(0))
            if at >= st['until']:
                st['empty'] += (at - max(st['until'], st['now'])).total_seconds()
                st['now'] = at
                save(at)
        if end > st['until']:
            st['empty'] += (end - max(st['until'], st['now'])).total_seconds()
        st['now'] = end
        if (end - start).total_seconds() >= hours * 3600:
            raise Stop

    def scan():
        st['scans'].append(round((st['now'] - start).total_seconds() / 3600, 2))
        n = len(st['scans'])
        pass_time(SCAN_SEC)
        if n not in fail:
            save(st['now'])

    class Thread:
        def __init__(self, target, daemon):
            self.target = target

        def start(self):
            try:
                self.target()
            except Stop:
                pass

    class T:
        sleep = staticmethod(pass_time)

    env = {'datetime': Clock, 'timezone': timezone, 'time': T, 'threading': type('th', (), {'Thread': Thread}),
           '_redis_get': lambda k: st['saved'] if st['now'] < st['until'] else None, '_bg_scan': scan, 'print': lambda *a: None}
    exec(compile(ast.Module(CODE, []), PATH, 'exec'), env)
    env['_start_background_loop']()
    return round(st['empty'] / 3600, 2), st['scans']


empty, scans = run(72)
assert empty < 0.1 and 11 <= len(scans) <= 12, (empty, scans)             # only the first scan after a cold start
print('ok  a cold start: %d scans in 72 hours, no gap after the first' % len(scans))

empty, scans = run(48, saved_age=11)                                      # a restart like Dec 28: the saved scan is old
assert empty == 0 and scans[0] < 0.1, (empty, scans)
print('ok  a restart with an old scan: scans at once, no gap')

empty, scans = run(5, saved_age=0.5)                                      # many restarts must not mean many scans
assert empty == 0 and scans == [], (empty, scans)
empty, scans = run(48, saved_age=0.5)
assert empty == 0 and scans[0] >= 5.5, (empty, scans)
print('ok  a restart with a fresh scan: no extra scan')

for gap in (1, 4, 7, 10):
    empty, scans = run(48, saved_age=gap)
    assert empty == 0, (gap, empty, scans)
empty, scans = run(48, saved_age=1, fail=(1, 2, 3))                       # three failed scans in a row
assert empty == 0 and scans[1] - scans[0] < 0.6, (empty, scans)
print('ok  a failed scan is tried again in about 30 minutes, before the saved one runs out')

empty, scans = run(48, fail=range(1, 999))                                # nothing can be saved: no storm of scans
assert len(scans) <= 11, scans
print('ok  storage is down: %d scans in 48 hours, not 96' % len(scans))

env = {'datetime': datetime, 'timezone': timezone}
exec(compile(ast.Module(CODE, []), PATH, 'exec'), env)
assert all(env['_seconds_until_due'](o) == 0 for o in (None, {}, {'scanned_at': ''}, {'scanned_at': 'x'}, {'scanned_at': 5}))
print('ok  a scan with no readable time counts as old')
