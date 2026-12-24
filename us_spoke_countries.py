"""
us_spoke_countries.py -- Asifah Analytics -- Europe backend
v1.0.0 -- 24 December 2026

US lines for the European, Caucasus and Kazakhstan trackers: what kind of tie
each one is, and why it matters. The engine countries (UK, Romania, Bulgaria,
Finland) pass their own relationship and `why`. us_spokes.py (shared) does the
reading and grading, on articles each tracker has already fetched.

`why` is shown to the reader under the headline. Facts checked 24 December
2026; a line that names a date should be read again when it ages.
"""
import us_spokes

COUNTRIES = {
    'greenland': {
        'node_class': 'inbound_target',
        'why': ('Greenland and Denmark both approved a US defense pact in November 2026 that lets Washington build two '
                'more bases. Danish sovereignty stays. Watch for US talk of \u201ccontrol\u201d that goes past the pact.'),
    },
    'poland': {
        'node_class': 'guarantor_ally',
        'why': ('Poland hosts the largest US force on NATO\u2019s eastern flank. If that number moves, every country '
                'bordering Russia reads it as a signal.'),
    },
    'lithuania': {
        'node_class': 'guarantor_ally',
        'why': ('US troops have rotated through Lithuania since 2019, and Washington put that rotation under review in '
                '2026. Lithuania guards the Baltics\u2019 only land link to the rest of NATO.'),
    },
    'latvia': {
        'node_class': 'guarantor_ally',
        'why': ('Latvia borders Russia and Belarus and depends on the US commitment to NATO. What to watch is whether '
                'US forces and defense funding there grow or shrink.'),
    },
    'estonia': {
        'node_class': 'guarantor_ally',
        'why': ('US forces train in Estonia, which faces Russia across the river at Narva. Their staying or leaving is '
                'the clearest sign of how firm the US guarantee is.'),
    },
    'turkey': {
        'node_class': 'guarantor_ally',
        'why': ('T\u00fcrkiye is a NATO ally under US defense sanctions for buying Russian S-400 missiles. The US says '
                'Ankara has agreed to give them up. If it does, F-35 sales reopen and Moscow loses a wedge.'),
    },
    'greece': {
        'node_class': 'guarantor_ally',
        'why': ('Greece hosts the US Navy at Souda Bay and moves US cargo and gas north through Alexandroupoli. That '
                'route supplies NATO\u2019s Black Sea flank without passing T\u00fcrkiye\u2019s straits.'),
    },
    'moldova': {
        'node_class': 'energy_partner',
        'why': ('US money helps Moldova get off Russian gas and power. Energy has been Moscow\u2019s main lever on '
                'Chisinau, so US support there is a security question too.'),
    },
    'belarus': {
        'node_class': 'sanctions_bargain',
        'why': ('Washington has eased sanctions on Minsk as it freed political prisoners. In December 2026 Lukashenko '
                'said releases stop until US promises are met, starting with reopening the US embassy.'),
    },
    'kazakhstan': {
        'node_class': 'minerals_partner',
        'why': ('The US wants Kazakhstan\u2019s tungsten, uranium and other critical minerals so it relies less on China. '
                'Astana uses that interest to balance Moscow and Beijing.'),
    },
    'armenia': {
        'node_class': 'corridor_anchor',
        'why': ('The US holds 74% of the company building the TRIPP transit route across southern Armenia. It would '
                'link T\u00fcrkiye and Azerbaijan and bypass both Russia and Iran.'),
    },
    'azerbaijan': {
        'node_class': 'broker', 'mediates': True,
        'lines': {'talks': 'The US is brokering between Azerbaijan and Armenia.'},
        'why': ('Washington is the broker of the Azerbaijan-Armenia peace deal and backs the transit route it depends '
                'on. That puts the US on Iran\u2019s northern border, in a region Moscow used to referee.'),
    },
    'cyprus': {
        'node_class': 'security_partner',
        'why': ('Washington lifted its arms embargo and uses Cyprus for training and evacuations. The island is the '
                'closest EU ground to Lebanon, Israel and Syria.'),
    },
    'hungary': {
        'node_class': 'opposition_channel',
        'why': ('Washington\u2019s closest tie in Budapest was Viktor Orb\u00e1n, who lost power in April 2026. Watch whether US '
                'interest moves to the new government or stays with him.'),
    },
}


def run(country, articles, **extra):
    """Write spoke:us:<country>. Returns the payload, or None. Never raises."""
    try:
        cfg = dict(COUNTRIES.get(country, {}), **extra)
        return us_spokes.update(country, articles, source='rhetoric_tracker_%s' % country, **cfg)
    except Exception as e:
        print('[US spokes] %s skipped: %s' % (country, str(e)[:120]))
        return None
