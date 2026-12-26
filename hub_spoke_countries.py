"""
hub_spoke_countries.py -- Asifah Analytics -- Europe backend
v1.1.0 -- 24 December 2026

China lines for the Europe trackers: what kind of tie each one is, and why it
matters. hub_spokes.py (shared) does the reading and grading, on articles each
tracker has already fetched.

`why` is shown to the reader under the headline. Facts checked 24 December
2026; a line that names a date should be read again when it ages.
"""
import hub_spokes

# Ukraine is part of Russia's story, so the shared reader does not treat it as
# somebody else. For threats and trade curbs it has to be: "China's export
# controls are hurting Ukraine's war effort more than Russia's" and "Ukraine
# accuses China of arming Russia" were both read as China and Russia at odds.
# Kept here so hub_spokes.py stays identical on every backend.
_QUARREL = ('penalties', 'friction')


def _between_the_two(name, unit, hub_rx, here, ukraine):
    """True when a curb or a threat in this line is not Ukraine's own act and
    does not fall on Ukraine first."""
    for rx in hub_spokes._T[name]:
        for m in rx.finditer(unit):
            before, after = unit[max(0, m.start() - 45):m.start()], unit[m.end():]
            last = lambda r: max([x.end() for x in r.finditer(before)], default=-1)
            first = lambda r: min([x.start() for x in r.finditer(after)], default=10 ** 6)
            did = last(ukraine) > max(last(hub_rx), last(here))
            hit = first(ukraine) < min(first(hub_rx), first(here))
            if not did and not hit:
                return True
    return False


if not getattr(hub_spokes, '_ukraine_apart', False):
    _shared_threads_in = hub_spokes._threads_in

    def _threads_in(unit, hub_rx, here, others, hostile, *more):
        found = _shared_threads_in(unit, hub_rx, here, others, hostile, *more)
        ukraine = hub_spokes._COUNTRY.get('ukraine')
        if ukraine is None or here is not hub_spokes._COUNTRY.get('russia') or hub_rx is not hub_spokes.HUBS.get('china'):
            return found
        if not ukraine.search(unit):
            return found
        return {t for t in found if t not in _QUARREL or _between_the_two(t, unit, hub_rx, here, ukraine)}

    hub_spokes._threads_in = _threads_in
    hub_spokes._ukraine_apart = True

LINES = {
    ('china', 'russia'): {
        'node_class': 'peer',
        'why': ('China buys Russian oil and gas and sells parts that keep Russia’s arms factories running. Without '
                'that trade, Moscow would find the war in Ukraine far harder to sustain.'),
    },
    ('china', 'poland'): {
        'node_class': 'corridor_anchor',
        'why': ('Most rail freight from China to the EU enters through Poland. When Warsaw shut its Belarus border in '
                'September 2025, it gave Beijing a reason to care about Belarus’s behavior.'),
    },
    ('china', 'hungary'): {
        'node_class': 'investment_partner',
        'why': ('Chinese battery and electric car plants made Hungary Beijing\u2019s main base inside the EU. The '
                'government that took office in 2026 is reviewing the deals behind them.'),
    },
    ('china', 'greenland'): {
        'node_class': 'resource_interest',
        'why': ('Chinese firms have long wanted Greenland’s rare earths, which would tighten Beijing’s grip on a '
                'market it already leads. Denmark and the US have pushed to keep them out.'),
    },
}


def run(hub, country, articles, **extra):
    """Write spoke:<hub>:<country>. Returns the payload, or None. Never raises."""
    try:
        cfg = dict(LINES.get((hub, country), {}), **extra)
        return hub_spokes.update(hub, country, articles, source=extra.get('source') or 'hub_spoke_countries', **{k: v for k, v in cfg.items() if k != 'source'})
    except Exception as e:
        print('[Hub spokes] %s:%s skipped: %s' % (hub, country, str(e)[:120]))
        return None
