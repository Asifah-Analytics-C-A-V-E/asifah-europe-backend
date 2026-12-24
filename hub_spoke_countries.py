"""
hub_spoke_countries.py -- Asifah Analytics -- Europe backend
v1.0.0 -- 24 December 2026

China lines for the Europe trackers: what kind of tie each one is, and why it
matters. hub_spokes.py (shared) does the reading and grading, on articles each
tracker has already fetched.

`why` is shown to the reader under the headline. Facts checked 24 December
2026; a line that names a date should be read again when it ages.
"""
import hub_spokes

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
