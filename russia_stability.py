"""
Asifah Analytics — Russia Stability Index Backend
Europe Backend Module
v1.3.0 — Nov 3 2026 (v1.2.0 June 1 2026, Financial Pulse Card upgrade)

ANALYTICAL FRAME:
Russia's stability is measured on an INVERTED scale from its peer autocracies —
because Russia is simultaneously a nuclear power, a sanctions-pressured economy,
an active belligerent, and an information-suppressed state. Standard stability
metrics break down. This tracker answers:

  1. Is the war economy sustainable? (sanctions bite, ruble health, oil revenue)
  2. Is internal cohesion holding? (protests, brain drain, ethnic minority pressure)
  3. Is leadership unified? (silovik consensus, Kremlin signals, succession signals)
  4. Is the military pressure escalating or de-escalating? (reads from rhetoric fingerprint)
  5. Is global alignment strengthening or weakening Russia's position?

STABILITY SCORE: 0-100 (higher = MORE stable)
  Labels:
    80-100  Consolidated    — authoritarian control maintained, war ongoing but managed
    60-79   Managed Tension — economic/social pressure building, no systemic risk
    40-59   Elevated Stress — multiple vectors under pressure, cracks visible
    20-39   Systemic Pressure — structural instability, leadership cohesion at risk
    0-19    Crisis Risk     — mobilization, succession, or collapse signals present

VECTORS (5):
  sanctions_economy   25%  — ruble, Brent/Urals, MOEX, inflation signals
  military_posture    25%  — reads Russia rhetoric tracker fingerprint from Redis
  internal_cohesion   20%  — protests, arrests, brain drain, minority casualty signals
  leadership          15%  — Kremlin unity, silovik signals, succession risk
  global_alignment    15%  — China-Russia axis, BRICS, sanctions evasion signals

LIVE DATA SOURCES:
  Ruble/USD:    open.er-api.com (free, no key) — for scoring vector
  USD/RUB:      Yahoo Finance RUB=X (free, no key) — for Financial Pulse Card sparkline
  Brent Crude:  Yahoo Finance BZ=F (free, no key)
  Urals proxy:  Calculated synthetic = Brent - $12 baseline (Argus Media est.)
  MOEX Index:   Yahoo Finance IMOEX.ME (v1.2.0 SWAPPED from Alpha Vantage)
  MOEX Stock:   Yahoo Finance MOEX.ME — exchange operator (4th tile, structural integrity)
  Articles:     NewsAPI + GDELT
  Commodity:    europe:commodity:russia (populated by Europe proxy from ME backend)

REDIS KEYS:
  Cache:    stability:russia:latest
  History:  stability:russia:history
  Reads:    rhetoric:crosstheater:fingerprints (written by Russia rhetoric tracker)
  Reads:    europe:commodity:russia (Phase 4 Gold Standard, written by Europe proxy)

ENDPOINTS:
  GET /api/stability/russia
  GET /api/stability/russia/summary
  GET /api/stability/russia/history

CHANGELOG:
  v1.0.0 (2026-04-11): Initial build
  v1.1.0 (2026-05-06): Phase 4 Gold Standard — commodity-aware
  v1.2.0 (2026-06-01): Financial Pulse Card upgrade
                       - SWAPPED MOEX from Alpha Vantage → Yahoo (IMOEX.ME)
                       - ADDED MOEX.ME (exchange operator stock) as 4th tile
                       - ADDED canonical Financial Pulse payload assembly
                       - ADDED sparkline-derived 24h math for Yahoo fetches
                       - ADDED per-tile market_status (MOEX hours UTC+3)
                       - PRESERVED full v1.1.0 stability scoring logic untouched
  v1.3.0 (2026-11-03): Evidence + freshness pass (step 14)
                       - Article vectors obey the platform corroboration rule: one
                         article could set leadership L3 ("putin health") and pull
                         the score down 9 points. Now L3+ needs 2 outlets; one
                         outlet tops out at L2 (europe_signal_matcher).
                       - GDELT through gdelt_gateway (was direct, outside the
                         circuit breaker); publisher = domain.
                       - /history read a Redis LIST with GET (always empty) -> LRANGE.
                       - Stale reference data re-dated: CBR key rate 14% (held Oct 23
                         2026; it read "21%, 2024-10"), casualties ~1.5M killed and
                         wounded (UK MoD, Sep 2026; it read "300,000+"), Belousov /
                         Shoigu added to the leadership roster, peace-talks line.
                       - top_indicator: one plain-language line for russia.html.
                       - ?force=true rate-limited (10 min).

COPYRIGHT 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import json
import threading
import time
import requests
from datetime import datetime, timezone, timedelta
from market_day_change import futures_previous_close as _futures_previous_close
from flask import jsonify, request

try:
    from europe_signal_matcher import corroborated_vector as _corroborated
except Exception:
    _corroborated = None
try:
    from gdelt_gateway import gdelt_fetch as _gw_fetch
except Exception:
    _gw_fetch = None

STABILITY_VERSION = '1.3.0'
_last_force = {'ts': 0.0}
FORCE_MIN_INTERVAL = 600

# ============================================
# CONFIG
# ============================================
UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
NEWSAPI_KEY         = os.environ.get('NEWSAPI_KEY')
ALPHA_VANTAGE_KEY   = os.environ.get('ALPHA_VANTAGE_KEY')

CACHE_KEY                 = 'stability:russia:latest'
HISTORY_KEY               = 'stability:russia:history'
CROSSTHEATER_KEY          = 'rhetoric:crosstheater:fingerprints'
COMMODITY_PROXY_REDIS_KEY = 'europe:commodity:russia'  # Phase 4 Gold Standard

SCAN_INTERVAL_HOURS = 12

_stability_running  = False
_stability_lock     = threading.Lock()


# ============================================
# STABILITY LABELS
# ============================================
def _stability_label(score):
    if score >= 80: return ('Consolidated',       '#22c55e')
    if score >= 60: return ('Managed Tension',    '#f59e0b')
    if score >= 40: return ('Elevated Stress',    '#f97316')
    if score >= 20: return ('Systemic Pressure',  '#ef4444')
    return               ('Crisis Risk',          '#dc2626')


# ============================================
# STATIC REFERENCE DATA
# ============================================
RUSSIA_LEADERSHIP = [
    {
        'name':      'Vladimir Putin',
        'role':      'President',
        'flag':      '🇷🇺',
        'since':     '2000',
        'note':      'Longest-serving Russian/Soviet leader since Stalin. ICC arrest warrant March 2023.',
        'risk_note': 'ICC warrant — unlawful deportation of Ukrainian children',
        'data_as_of': '2026-12-19',   # role re-confirmed in news of this date (Dec 2026 review)
    },
    {
        'name':      'Mikhail Mishustin',
        'role':      'Prime Minister',
        'flag':      '🇷🇺',
        'since':     '2020',
        'note':      'Technocrat managing wartime economy. Budget reoriented to defense.',
        'risk_note': None,
        'data_as_of': '2026-12-16',   # role re-confirmed in news of this date (Dec 2026 review)
    },
    {
        'name':      'Sergei Lavrov',
        'role':      'Foreign Minister',
        'flag':      '🇷🇺',
        'since':     '2004',
        'note':      'Primary diplomatic face internationally. Statements reflect Kremlin policy directly.',
        'risk_note': None,
        'data_as_of': '2026-12-05',   # role re-confirmed in news of this date (Dec 2026 review)
    },
    {
        'name':      'Andrei Belousov',
        'role':      'Defence Minister',
        'flag':      '🇷🇺',
        'since':     '2024',
        'note':      'Economist installed in May 2024 to run the war economy behind the army -- procurement, cost, output.',
        'risk_note': None,
        'data_as_of': '2026-12-17',   # role re-confirmed in news of this date (Dec 2026 review)
    },
    {
        'name':      'Sergei Shoigu',
        'role':      'Security Council Secretary',
        'flag':      '🇷🇺',
        'since':     '2024',
        'note':      'Moved from Defence to the Security Council in May 2024 as deputies faced corruption arrests.',
        'risk_note': None,
        'data_as_of': '2026-12-22',   # role re-confirmed in news of this date (Dec 2026 review)
    },
    {
        'name':      'Valery Gerasimov',
        'role':      'Chief of General Staff',
        'flag':      '🇷🇺',
        'since':     '2012',
        'note':      'Chief of the General Staff since Nov 2012 and overall commander in Ukraine since Jan 2023. Survived the Prigozhin mutiny.',
        'risk_note': 'Position historically volatile — Ukraine setbacks reshuffle military leadership',
        'data_as_of': '2026-12-18',   # role re-confirmed in news of this date (Dec 2026 review)
    },
    {
        'name':      'Nikolai Patrushev',
        'role':      'Presidential Aide / Maritime Board Chair',
        'flag':      '🇷🇺',
        'since':     'May 2024',
        'note':      'Hardline security ideologue and long-time Putin ally. Security Council secretary until May 2024; now oversees shipbuilding and maritime policy.',
        'risk_note': None,
        'data_as_of': '2026-12-08',   # role re-confirmed in news of this date (Dec 2026 review)
    },
    {
        'name':      'Dmitry Medvedev',
        'role':      'Dep. Security Council Chair',
        'flag':      '🇷🇺',
        'since':     '2020',
        'note':      'Primary Kremlin nuclear rhetoric instrument. Re-elected leader of the ruling party, United Russia, in Dec 2026.',
        'risk_note': '📡 Asifah tracks Medvedev rhetoric as nuclear coercion proxy',
        'data_as_of': '2026-12-07',   # role re-confirmed in news of this date (Dec 2026 review)
    },
]

STATIC_ECONOMIC = {
    'defense_spending_gdp_pct': {'value': '7.5%', 'note': '2025 military burden; ~$190B, +5.9% real vs 2024. Highest since Cold War', 'source': 'SIPRI Military Expenditure Database (Apr 2026)', 'source_url': 'https://www.sipri.org/sites/default/files/2026-04/2604_milex_2025.pdf', 'data_as_of': '2026-04-27'},
    'frozen_reserves_usd':      {'value': '~$300B', 'note': 'Frozen in Western jurisdictions', 'source': 'EU/G7/US Treasury', 'source_url': 'https://www.treasury.gov/resource-center/sanctions', 'data_as_of': '2024'},
    'g7_oil_price_cap':         {'value': '$44.10/bbl', 'note': 'EU cap (dynamic mechanism, cut from the original G7 $60 level); frozen for 12 months in the EU 21st package, Jul 23 2026. Russia sells above it via shadow fleet', 'source': 'European Commission / EU Council', 'source_url': 'https://finance.ec.europa.eu/news/new-dynamic-mechanism-lower-price-cap-russian-crude-oil-4410-barrel-2026-01-15_en', 'data_as_of': '2026-07-23'},
    'cbr_key_rate':             {'value': '14%', 'note': 'Held Dec 18 2026 (peak 21% in late 2024); annual inflation ~7.8% (Dec 14, CBR estimate); CBR signalled it may consider a hike', 'source': 'Central Bank of Russia', 'source_url': 'https://www.cbr.ru/eng/hd_base/keyrate/', 'data_as_of': '2026-12-18'},
    'swift_status':             {'value': 'EXCLUDED', 'note': 'Major banks disconnected Feb 2022', 'source': 'EU Council', 'source_url': 'https://www.consilium.europa.eu/', 'data_as_of': '2022-02'},
    'brain_drain_estimate':     {'value': '500K–1M', 'note': 'Emigrated since Feb 2022, disproportionately tech-skilled', 'source': 'Novaya Gazeta / academic est.', 'source_url': 'https://novayagazeta.ru/', 'data_as_of': '2024'},
    'china_trade_bilateral':    {'value': '$228B/yr', 'note': 'Russia\'s primary trading partner, replacing Western goods. 2025 turnover $228.1B, down 6.9% y/y (first fall since 2020)', 'source': 'China General Administration of Customs (via TASS)', 'source_url': 'https://tass.com/economy/2070849', 'data_as_of': '2026-01-14'},
}

STATIC_WAR_STATUS = {
    'territory_held_pct':       {'value': '~18%', 'note': 'of Ukraine incl. Crimea', 'source': 'ISW', 'source_url': 'https://www.understandingwar.org/', 'data_as_of': '2026-04'},
    'estimated_casualties':     {'value': '~1.5 million', 'note': 'Killed + wounded since Feb 2022 (rounded)', 'source': 'UK Ministry of Defence', 'source_url': 'https://www.gov.uk/government/organisations/ministry-of-defence', 'data_as_of': '2026-09'},
    'peace_talks':              {'value': 'Abu Dhabi round', 'note': 'Trilateral US-Russia-Ukraine round planned for the first half of November', 'source': 'Kremlin / Al Jazeera', 'source_url': 'https://www.aljazeera.com/news/2026/10/23/russia-ukraine-talks-planned-for-november-in-uae-kremlin', 'data_as_of': '2026-10-23'},
    'icc_warrant_status':       {'value': 'ACTIVE', 'note': 'Putin + Lvova-Belova, March 2023', 'source': 'ICC', 'source_url': 'https://www.icc-cpi.int/', 'data_as_of': '2023-03'},
    'active_front_km':          {'value': '~1,000 km', 'note': 'Contact line Zaporizhzhia to Kharkiv', 'source': 'ISW', 'source_url': 'https://www.understandingwar.org/', 'data_as_of': '2026-04'},
    'partial_mobilization_called': {'value': '~300,000', 'note': 'Sept 2022 partial mobilization', 'source': 'Russian govt / RUSI', 'source_url': 'https://www.rusi.org/', 'data_as_of': '2022-09'},
}


# ============================================
# REDIS HELPERS
# ============================================
def _redis_get(key):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        resp = requests.get(
            f"{UPSTASH_REDIS_URL}/get/{key}",
            headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
            timeout=5
        )
        data = resp.json()
        if data.get('result'):
            return json.loads(data['result'])
    except Exception as e:
        print(f"[Russia Stability] Redis GET error: {str(e)[:80]}")
    return None


def _redis_set(key, value):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return False
    try:
        requests.post(
            UPSTASH_REDIS_URL,
            headers={
                "Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}",
                "Content-Type": "application/json"
            },
            json=["SET", key, json.dumps(value, default=str)],
            timeout=5
        )
        return True
    except Exception as e:
        print(f"[Russia Stability] Redis SET error: {str(e)[:80]}")
    return False


def _redis_lpush_trim(key, value, max_len=336):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return
    try:
        payload = json.dumps(value, default=str)
        for cmd in [
            ["LPUSH", key, payload],
            ["LTRIM", key, 0, max_len - 1],
        ]:
            requests.post(
                UPSTASH_REDIS_URL,
                headers={
                    "Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}",
                    "Content-Type": "application/json"
                },
                json=cmd,
                timeout=5
            )
    except Exception as e:
        print(f"[Russia Stability] Redis LPUSH error: {str(e)[:80]}")


# ============================================
# COMMODITY PRESSURE READER (Phase 4 Gold Standard — May 6 2026)
# ============================================
# Russia stability backend lives on the Europe deployment, so we read
# commodity data from the Europe proxy's Redis cache (europe:commodity:russia).
# The proxy refreshes from ME backend every 12 hours.
#
# IMPORTANT: For Russia we apply NO stability score penalty (Option A policy).
# Russia's commodity activity is a LEVERAGE signal, not a regime stress signal.
# Producer-side surge = export revenue + geopolitical leverage = positive for
# Russian regime cohesion (war financing, sanctions evasion). Tracking these
# as informational signals only — they flow into BLUF/GPI as leverage indicators.
def _read_russia_commodity_pressure():
    """
    Read commodity-pressure data for Russia from the Europe proxy's Redis cache.
    The Europe proxy (commodity_proxy_europe.py) writes here every 12h after
    fetching from ME backend's /api/commodity-pressure/russia endpoint.

    Returns the proxy's full payload shape:
        {
            'success':              bool,
            'commodity_pressure':   float,
            'alert_level':          str,           # normal|elevated|high|surge
            'commodity_summaries':  list,          # tiles with sparklines
            'top_signals':          list,
            'prose':                str,
            'has_live_data':        bool,
            'profile_count':        int,
            ...
        }
    Returns None if cache cold or any error.
    """
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return None
    try:
        resp = requests.get(
            f"{UPSTASH_REDIS_URL}/get/{COMMODITY_PROXY_REDIS_KEY}",
            headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
            timeout=5
        )
        data = resp.json()
        if not data.get('result'):
            return None
        bundle = json.loads(data['result'])
        if not isinstance(bundle, dict):
            return None
        return bundle
    except Exception as e:
        print(f"[Russia Commodity] Read error (non-fatal): {str(e)[:120]}")
        return None


# ============================================
# LIVE MARKET DATA FETCHERS
# ============================================

def _fetch_yahoo_chart_with_sparkline(ticker, ticker_url_encoded=None):
    """
    v1.2.0 canonical Yahoo helper (mirrors Saudi/Nigeria pattern).

    Returns dict with:
      - price (latest)
      - change_pct_24h (sparkline-derived, robust on weekends/holidays)
      - sparkline (30-day list of {time, value})
    Returns None on error.

    SPARKLINE-DERIVED 24H MATH:
      previousClose can equal chartPreviousClose on weekends — both fields
      drift to chart-range-start. We instead use sparkline[-1] vs sparkline[-2]
      for the 24h delta, which is always the last two trading days.
    """
    if ticker_url_encoded is None:
        ticker_url_encoded = ticker
    url = f'https://query1.finance.yahoo.com/v8/finance/chart/{ticker_url_encoded}'
    try:
        r = requests.get(
            url,
            params={'interval': '1d', 'range': '1mo'},
            timeout=10,
            headers={'User-Agent': 'Mozilla/5.0 (AsifahAnalytics/1.0)'},
        )
        if r.status_code != 200:
            return None
        data = r.json()
        result = (data.get('chart', {}).get('result') or [{}])[0]
        meta = result.get('meta', {})

        # Build sparkline FIRST so we can derive prev_close from it
        sparkline = []
        try:
            timestamps = result.get('timestamp', []) or []
            closes = (result.get('indicators', {}).get('quote') or [{}])[0].get('close', []) or []
            for i, ts in enumerate(timestamps):
                if i < len(closes) and closes[i] is not None:
                    sparkline.append({
                        'time':  datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat(),
                        'value': round(float(closes[i]), 4),
                    })
        except Exception:
            pass

        price = meta.get('regularMarketPrice')
        if price is None and sparkline:
            price = sparkline[-1]['value']

        # Sparkline-derived 24h delta
        prev_close = None
        if len(sparkline) >= 2:
            prev_close = sparkline[-2]['value']
        if prev_close in (None, 0):
            prev_close = meta.get('previousClose') or meta.get('chartPreviousClose')
        # Dec 24 2026: futures compare within one contract month (market_day_change.py).
        if str(ticker).endswith('=F'):
            prev_close = _futures_previous_close(ticker) or prev_close

        if price is None or prev_close in (None, 0):
            return None
        change_pct = ((price - prev_close) / prev_close) * 100

        return {
            'price':      round(float(price), 4),
            'change_pct': round(change_pct, 3),
            'sparkline':  sparkline,
        }
    except Exception as e:
        print(f'[Russia Stability] Yahoo fetch error for {ticker}: {str(e)[:120]}')
        return None


# ============================================
# MARKET STATUS HELPERS (per-tile)
# ============================================

def _moex_market_status():
    """
    Moscow Exchange (MOEX) trading hours.
    Main session: 10:00-18:50 Moscow time (UTC+3, no DST since 2011).
    Pre-market: 09:50-10:00, Evening session: 19:00-23:50.
    Returns 'open' / 'closed' / 'pre-market' / 'after-hours'.
    """
    now = datetime.now(timezone.utc)
    moscow = now + timedelta(hours=3)
    weekday = moscow.weekday()  # Mon=0 ... Sun=6
    if weekday >= 5:
        return 'closed'
    h, m = moscow.hour, moscow.minute
    minutes = h * 60 + m
    pre_open  = 9 * 60 + 50    # 09:50
    open_min  = 10 * 60         # 10:00
    close_min = 18 * 60 + 50    # 18:50
    eve_open  = 19 * 60         # 19:00 (evening session)
    eve_close = 23 * 60 + 50    # 23:50
    if minutes < pre_open:
        return 'closed'
    elif minutes < open_min:
        return 'pre-market'
    elif minutes < close_min:
        return 'open'
    elif minutes < eve_open:
        return 'after-hours'
    elif minutes < eve_close:
        return 'open'  # evening session counts as open
    else:
        return 'closed'


def _brent_market_status():
    """
    ICE Brent trades Mon-Fri effectively 24/5 (Sun 22:00 UTC → Sat 22:00 UTC).
    """
    now = datetime.now(timezone.utc)
    weekday = now.weekday()
    h = now.hour
    if weekday == 5 and h >= 22:    # Sat 22:00+ = closed
        return 'closed'
    if weekday == 6 and h < 22:     # Sun before 22:00 UTC = closed
        return 'closed'
    return 'open'


def _fx_market_status():
    """USD/RUB FX market — effectively 24/5 like Brent."""
    return _brent_market_status()


def _aggregate_market_status(statuses):
    """Combine per-tile statuses into a single card-level status."""
    if all(s == 'open' for s in statuses):
        return 'open'
    if all(s == 'closed' for s in statuses):
        return 'closed'
    if any(s == 'pre-market' for s in statuses):
        return 'pre-market'
    if any(s == 'after-hours' for s in statuses):
        return 'after-hours'
    if any(s == 'open' for s in statuses):
        return 'partial'
    return 'closed'


# ============================================
# TIER LOGIC (polarity-aware, for Financial Pulse card tiles)
# ============================================

def _fp_tier(chg, inverted=False):
    """
    Financial Pulse tile tier — color band.
      Standard polarity (IMOEX, MOEX.ME, Brent): rising = good
      Inverted polarity (USD/RUB):                rising = bad (weaker ruble)
    Tiers: rally / stable / warning / stress
    """
    if chg is None:
        return 'stable'
    c = -chg if inverted else chg
    if c <= -2:
        return 'stress'
    if c <= -1:
        return 'warning'
    if c >= 2:
        return 'rally'
    return 'stable'


def _fetch_ruble_usd():
    """
    Fetch live Ruble/USD from open.er-api.com (free, no key).
    Returns (rate, status) where status = 'stable' | 'warning' | 'stress'.

    Ruble thresholds (historical context):
      Pre-war 2022:  ~75 RUB/USD (baseline)
      Post-sanctions: 80-90 RUB/USD (warning — capital controls holding)
      Stress zone:   >90 RUB/USD (sanctions biting through controls)
      Crisis zone:   >100 RUB/USD (March 2022 peak was ~140)
    """
    try:
        resp = requests.get(
            'https://open.er-api.com/v6/latest/USD',
            timeout=(5, 10)
        )
        if resp.status_code == 200:
            data = resp.json()
            rate = data.get('rates', {}).get('RUB')
            if rate:
                if rate >= 100:
                    status = 'crisis'
                elif rate >= 90:
                    status = 'stress'
                elif rate >= 80:
                    status = 'warning'
                else:
                    status = 'stable'
                print(f"[Russia Stability] Ruble/USD: {rate:.2f} ({status})")
                return round(rate, 2), status
    except Exception as e:
        print(f"[Russia Stability] Ruble/USD fetch error: {str(e)[:80]}")
    return None, 'unknown'


def _fetch_brent_price():
    """
    Fetch live Brent crude from Yahoo Finance (BZ=F). Free, no key.
    Returns (price, change_pct, status).

    Brent context for Russia:
      Russia's budget breaks even around $60-70/bbl (varies by year).
      G7 price cap is $60/bbl. Shadow fleet allows selling above cap.
      High Brent = MORE revenue for Russia (inverted vs. China).
      Very low Brent (<$60) = budget stress, sanctions more effective.
    """
    try:
        resp = requests.get(
            'https://query1.finance.yahoo.com/v8/finance/chart/BZ=F',
            headers={'User-Agent': 'Mozilla/5.0 AsifahAnalytics/1.0'},
            timeout=(5, 10)
        )
        if resp.status_code == 200:
            data = resp.json()
            meta = data.get('chart', {}).get('result', [{}])[0].get('meta', {})
            price = meta.get('regularMarketPrice') or meta.get('previousClose')
            prev  = meta.get('chartPreviousClose') or meta.get('previousClose')
            if price:
                change_pct = round(((price - prev) / prev) * 100, 2) if prev and prev != 0 else 0.0
                # For Russia: low price = stress (less revenue)
                if price < 60:
                    status = 'stress'    # Below G7 cap — sanctions maximally effective
                elif price < 70:
                    status = 'warning'   # Near budget breakeven
                else:
                    status = 'elevated'  # Russia earning above breakeven
                print(f"[Russia Stability] Brent: ${price:.2f} ({change_pct:+.2f}%, {status})")
                return round(price, 2), change_pct, status
    except Exception as e:
        print(f"[Russia Stability] Brent fetch error: {str(e)[:80]}")
    return None, 0.0, 'unknown'


def _fetch_urals_discount(brent_price):
    """
    Estimate Urals crude discount vs. Brent.
    Since Urals isn't freely available, we use a documented proxy:
    - Pre-2022: ~$2-3 discount to Brent (normal quality differential)
    - 2022-2023: $25-35 discount (sanctions shock)
    - 2024-2026: ~$10-18 discount (shadow fleet adapted, China/India buying)

    Returns (urals_est, discount, note).
    Source: Argus Media / Bloomberg commodity tracking.
    """
    if not brent_price:
        return None, None, 'Brent unavailable'
    # Current estimated discount range (April 2026)
    estimated_discount = 12.0  # Updated manually — Argus Media
    urals_est = round(brent_price - estimated_discount, 2)
    note = f'~${estimated_discount:.0f} discount to Brent · Argus Media est. Apr 2026'
    print(f"[Russia Stability] Urals est: ${urals_est:.2f} (Brent ${brent_price:.2f} - ${estimated_discount:.0f} discount)")
    return urals_est, estimated_discount, note


def _fetch_moex_index():
    """
    Fetch MOEX Russia Index (IMOEX) — v1.2.0 SWAPPED from Alpha Vantage → Yahoo.

    Why the swap (May 2026):
      - Alpha Vantage free tier = 25 calls/day, often rate-limited
      - Yahoo Finance carries IMOEX.ME cleanly with sparkline data
      - Same pattern as Saudi (TASI), Nigeria (NGN/USD), Brent

    MOEX context:
      Pre-war 2022:  ~3,800 points (baseline)
      March 2022:    ~2,200 (sanctions shock bottom)
      Recovery 2023-24: ~3,000-3,500 (war economy adaptation)
      Stress level:  <2,500

    Returns (price, status) — preserves v1.1.0 shape for stability scoring.
    Sparkline + change_pct collected separately via _fetch_moex_index_full().
    """
    full = _fetch_moex_index_full()
    if full and full.get('value') is not None:
        price_f = full['value']
        if price_f < 2500:
            status = 'stress'
        elif price_f < 3000:
            status = 'warning'
        else:
            status = 'stable'
        print(f"[Russia Stability] MOEX (Yahoo IMOEX.ME): {price_f:.0f} ({full['change_pct_24h']:+.2f}%, {status})")
        return round(price_f, 0), status
    return None, 'unknown'


def _fetch_moex_index_full():
    """
    Fetch full MOEX Russia Index payload (Yahoo IMOEX.ME) with sparkline.
    Used by Financial Pulse Card. Returns dict or None on failure.
    """
    try:
        data = _fetch_yahoo_chart_with_sparkline('IMOEX.ME', 'IMOEX.ME')
        if data is None:
            return None
        return {
            'value':          round(data['price'], 2),
            'change_pct_24h': data['change_pct'],
            'sparkline':      data['sparkline'],
            'source':         'Yahoo Finance',
            'timestamp':      datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        print(f"[Russia Stability] MOEX index full fetch error: {str(e)[:80]}")
        return None


def _fetch_moex_stock_full():
    """
    Fetch Moscow Exchange OPERATOR stock (MOEX.ME) with sparkline.

    WHY THIS TILE (analytical justification for 4th tile):
      MOEX-the-company benefits from trading volume on its platform regardless
      of direction. Its revenue is (1) trading fees on every transaction,
      (2) interest income on client float, (3) listing fees. So MOEX-stock
      is a unique meta-signal of STRUCTURAL INTEGRITY:
        - Up = financial machinery operating "normally" (volumes flowing)
        - Down = capital flight, bank runs, exchange dysfunction
      Independent signal from IMOEX-the-index (which is directional).
    """
    try:
        data = _fetch_yahoo_chart_with_sparkline('MOEX.ME', 'MOEX.ME')
        if data is None:
            return None
        return {
            'value':          round(data['price'], 2),
            'change_pct_24h': data['change_pct'],
            'sparkline':      data['sparkline'],
            'source':         'Yahoo Finance (exchange operator stock)',
            'timestamp':      datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        print(f"[Russia Stability] MOEX.ME stock fetch error: {str(e)[:80]}")
        return None


def _fetch_ruble_usd_full():
    """
    Fetch USD/RUB with sparkline (Yahoo RUB=X) — for Financial Pulse.
    NOTE: er-api.com (used by _fetch_ruble_usd) doesn't expose sparkline,
    so we use Yahoo for the Financial Pulse tile. Returns dict or None.
    """
    try:
        data = _fetch_yahoo_chart_with_sparkline('RUB=X', 'RUB%3DX')
        if data is None:
            return None
        return {
            'value':          round(data['price'], 2),
            'change_pct_24h': data['change_pct'],
            'sparkline':      data['sparkline'],
            'source':         'Yahoo Finance',
            'timestamp':      datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        print(f"[Russia Stability] USD/RUB full fetch error: {str(e)[:80]}")
        return None


def _fetch_brent_full():
    """
    Fetch Brent crude full payload with sparkline (Yahoo BZ=F).
    Mirrors Saudi/Nigeria pattern. Used by Financial Pulse Card.
    """
    try:
        data = _fetch_yahoo_chart_with_sparkline('BZ=F', 'BZ%3DF')
        if data is None:
            return None
        return {
            'value':          round(data['price'], 2),
            'change_pct_24h': data['change_pct'],
            'sparkline':      data['sparkline'],
            'source':         'Yahoo Finance (ICE Brent)',
            'timestamp':      datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        print(f"[Russia Stability] Brent full fetch error: {str(e)[:80]}")
        return None


# ============================================
# FINANCIAL PULSE CARD ASSEMBLY (v1.2.0)
# ============================================

def _build_financial_pulse(ruble_full, brent_full, urals_est, urals_discount, moex_index_full, moex_stock_full):
    """
    Assemble the canonical Financial Pulse Card payload for Russia.

    Four tiles:
      1. IMOEX        — domestic equity sentiment under sanctions isolation
      2. USD/RUB      — ruble FX stress / sanction effectiveness (INVERTED polarity)
      3. Brent+Urals  — Russian state oil revenue baseline (Urals inline)
      4. MOEX.ME      — structural integrity of capital market infrastructure

    Each tile answers a DIFFERENT analytical question. None redundant.
    """
    moex_status   = _moex_market_status()
    brent_status  = _brent_market_status()
    fx_status     = _fx_market_status()
    # MOEX.ME (stock) trades same hours as MOEX (index)
    moex_stock_status = moex_status

    tiles = {}

    # ── Tile 1: IMOEX Index ──
    if moex_index_full:
        tiles['IMOEX'] = {
            'name':            'MOEX Russia Index',
            'ticker':          'IMOEX.ME',
            'value':           moex_index_full.get('value'),
            'change_pct_24h':  moex_index_full.get('change_pct_24h'),
            'trend':           'rising' if (moex_index_full.get('change_pct_24h') or 0) > 0.3 else ('falling' if (moex_index_full.get('change_pct_24h') or 0) < -0.3 else 'flat'),
            'tier':            _fp_tier(moex_index_full.get('change_pct_24h')),
            'source':          moex_index_full.get('source'),
            'market_status':   moex_status,
            'timestamp':       moex_index_full.get('timestamp'),
            'sparkline':       moex_index_full.get('sparkline', []),
            'note':            'Domestic equity sentiment — sanctions-isolated market',
        }
    else:
        tiles['IMOEX'] = _empty_tile('MOEX Russia Index', 'IMOEX.ME', moex_status, 'Domestic equity sentiment — sanctions-isolated market')

    # ── Tile 2: USD/RUB (INVERTED polarity — rising = weaker ruble) ──
    if ruble_full:
        tiles['RUBUSD'] = {
            'name':            'USD/RUB',
            'ticker':          'RUB=X',
            'value':           ruble_full.get('value'),
            'change_pct_24h':  ruble_full.get('change_pct_24h'),
            'trend':           'rising' if (ruble_full.get('change_pct_24h') or 0) > 0.3 else ('falling' if (ruble_full.get('change_pct_24h') or 0) < -0.3 else 'flat'),
            'tier':            _fp_tier(ruble_full.get('change_pct_24h'), inverted=True),
            'source':          ruble_full.get('source'),
            'market_status':   fx_status,
            'timestamp':       ruble_full.get('timestamp'),
            'sparkline':       ruble_full.get('sparkline', []),
            'note':            'INVERTED polarity: rising USD/RUB = weaker ruble = sanctions biting',
        }
    else:
        tiles['RUBUSD'] = _empty_tile('USD/RUB', 'RUB=X', fx_status, 'Ruble FX stress')

    # ── Tile 3: Brent Crude + Urals discount inline ──
    if brent_full:
        tiles['BRENT'] = {
            'name':            'Brent Crude',
            'ticker':          'BZ=F',
            'value':           brent_full.get('value'),
            'change_pct_24h':  brent_full.get('change_pct_24h'),
            'trend':           'rising' if (brent_full.get('change_pct_24h') or 0) > 0.3 else ('falling' if (brent_full.get('change_pct_24h') or 0) < -0.3 else 'flat'),
            'tier':            _fp_tier(brent_full.get('change_pct_24h')),
            'source':          brent_full.get('source'),
            'market_status':   brent_status,
            'timestamp':       brent_full.get('timestamp'),
            'sparkline':       brent_full.get('sparkline', []),
            'note':            'Russian state oil revenue baseline',
            # Urals discount inline — Russia-specific signature signal
            'urals_est':           urals_est,
            'urals_discount':      urals_discount,
            'urals_discount_note': f'Urals discount to Brent: ~${urals_discount:.0f}/bbl · Argus Media est. Apr 2026' if urals_discount else None,
        }
    else:
        tiles['BRENT'] = _empty_tile('Brent Crude', 'BZ=F', brent_status, 'Russian state oil revenue baseline')

    # ── Tile 4: MOEX.ME (exchange operator stock) ──
    if moex_stock_full:
        tiles['MOEXSTOCK'] = {
            'name':            'MOEX Exchange (Operator)',
            'ticker':          'MOEX.ME',
            'value':           moex_stock_full.get('value'),
            'change_pct_24h':  moex_stock_full.get('change_pct_24h'),
            'trend':           'rising' if (moex_stock_full.get('change_pct_24h') or 0) > 0.3 else ('falling' if (moex_stock_full.get('change_pct_24h') or 0) < -0.3 else 'flat'),
            'tier':            _fp_tier(moex_stock_full.get('change_pct_24h')),
            'source':          moex_stock_full.get('source'),
            'market_status':   moex_stock_status,
            'timestamp':       moex_stock_full.get('timestamp'),
            'sparkline':       moex_stock_full.get('sparkline', []),
            'note':            'Structural integrity of Russian capital market infrastructure',
        }
    else:
        tiles['MOEXSTOCK'] = _empty_tile('MOEX Exchange (Operator)', 'MOEX.ME', moex_stock_status, 'Structural integrity signal')

    agg_status = _aggregate_market_status([moex_status, fx_status, brent_status, moex_stock_status])

    return {
        'country':         'RU',
        'card_label':      'Russia Financial Pulse',
        'last_refreshed':  datetime.now(timezone.utc).isoformat(),
        'market_status':   agg_status,
        'tiles':           tiles,
    }


def _empty_tile(name, ticker, market_status, note):
    """Shell tile when fetcher fails — keeps shape consistent."""
    return {
        'name':            name,
        'ticker':          ticker,
        'value':           None,
        'change_pct_24h':  0,
        'trend':           'unknown',
        'tier':            'stable',
        'source':          'Unavailable',
        'market_status':   market_status,
        'timestamp':       datetime.now(timezone.utc).isoformat(),
        'sparkline':       [],
        'note':            note,
    }


def _get_sanctions_economy_level(ruble_rate, ruble_status, brent_price, brent_status, moex_index, moex_status):
    """
    Convert live economic indicators into an instability level (0-5).
    Higher = more economic instability = lower stability score.

    Russia's economic stability paradox:
    - High Brent = GOOD for Russia (inverted vs. China)
    - Weak ruble = BAD (sanctions biting through capital controls)
    - Low MOEX = BAD (domestic capital flight / business confidence collapse)
    """
    level = 0

    # Ruble signal (primary)
    if ruble_status == 'crisis':
        level += 3
        print(f"[Russia Stability] Ruble crisis: +3 ({ruble_rate} RUB/USD)")
    elif ruble_status == 'stress':
        level += 2
        print(f"[Russia Stability] Ruble stress: +2 ({ruble_rate} RUB/USD)")
    elif ruble_status == 'warning':
        level += 1
        print(f"[Russia Stability] Ruble warning: +1 ({ruble_rate} RUB/USD)")

    # Brent signal (inverted — low Brent = bad for Russia)
    if brent_status == 'stress':
        level += 2
        print(f"[Russia Stability] Brent below G7 cap: +2 (${brent_price:.2f})")
    elif brent_status == 'warning':
        level += 1
        print(f"[Russia Stability] Brent near breakeven: +1 (${brent_price:.2f})")

    # MOEX signal
    if moex_status == 'stress':
        level += 1
        print(f"[Russia Stability] MOEX stress: +1")
    elif moex_status == 'warning':
        level += 0  # Warning alone not enough — Russia restricts market anyway

    return min(5, level)


# ============================================
# RHETORIC FINGERPRINT READER
# ============================================
def _read_rhetoric_fingerprint():
    """
    Read Russia signals from cross-theater Redis fingerprint.
    Written by rhetoric_tracker_russia.py every 12 hours.
    Returns (military_level, nuclear_level, hybrid_level, arctic_level, ukraine_level).
    """
    try:
        fingerprint = _redis_get(CROSSTHEATER_KEY) or {}
        russia = fingerprint.get('russia', {})
        mil_level     = russia.get('russia_military_level', 0)
        nuclear_level = russia.get('nuclear_level', 0)
        hybrid_level  = russia.get('hybrid_level', 0)
        arctic_level  = russia.get('arctic_level', 0)
        ukraine_level = russia.get('ukraine_level', 0)
        print(f"[Russia Stability] Rhetoric fingerprint: mil={mil_level}, nuc={nuclear_level}, "
              f"hyb={hybrid_level}, arc={arctic_level}, ukr={ukraine_level}")
        return mil_level, nuclear_level, hybrid_level, arctic_level, ukraine_level
    except Exception as e:
        print(f"[Russia Stability] Fingerprint read error: {str(e)[:80]}")
        return 0, 0, 0, 0, 0


# ============================================
# ARTICLE FETCHING + KEYWORD SCORING
# ============================================

KEYWORD_VECTORS = {

    'internal_cohesion': {
        # High signals = LOWER cohesion = LOWER stability
        3: [
            'russia mass protest', 'russia uprising', 'russia revolt',
            'russia anti-war riot', 'russia mutiny soldiers',
            'russia regional separatism', 'buryatia dagestan protest',
            'wagner mutiny russia', 'russia military refuses orders',
            'russia soldiers surrender mass',
        ],
        2: [
            'russia anti-war protest', 'russia demonstration',
            'russia arrested protesters', 'russia detained dissent',
            'russia civil unrest', 'russia draft protest',
            'russia desertion soldiers', 'russia military morale',
            'russia brain drain exodus', 'russians flee mobilization',
            'russia opposition arrested', 'navalny supporters',
            'russia ethnic minority protests', 'buryatia casualties',
        ],
        1: [
            'russia protest', 'russia dissent', 'russia unrest',
            'russia opposition', 'russia soldiers refuse',
            'russia emigrants', 'russia emigration',
        ],
    },

    'leadership': {
        # High signals = LOWER leadership stability
        3: [
            'putin health', 'putin successor', 'russia leadership crisis',
            'kremlin power struggle', 'silovik conflict',
            'russia coup attempt', 'russia leadership change',
            'gerasimov fired', 'russia minister arrested',
            'kremlin infighting', 'russia elite conflict',
        ],
        2: [
            'kremlin succession', 'russia leadership uncertainty',
            'putin isolated', 'russia oligarch arrested',
            'kremlin purge', 'russia official fired',
            'medvedev contradicts putin', 'russia elite flee',
            'russia billionaire dead', 'russia oligarch death',
        ],
        1: [
            'kremlin', 'putin statement', 'russia government',
            'russia leadership', 'lavrov', 'patrushev',
        ],
    },

    'global_alignment': {
        # High signals = WEAKER alignment (worse for Russia)
        3: [
            'china cuts russia support', 'india stops russian oil',
            'russia isolated completely', 'brics collapse russia',
            'china sanctions russia', 'russia loses ally',
            'north korea stops russia', 'russia arms embargo',
        ],
        2: [
            'russia sanctions tighten', 'russia secondary sanctions',
            'india reduces russia oil', 'turkey restricts russia',
            'russia payment problems china', 'russia yuan problems',
            'russia shadow fleet seized', 'russia oil tanker seized',
        ],
        1: [
            'russia sanctions', 'russia isolated', 'russia china',
            'russia india oil', 'russia brics', 'russia yuan',
            'russia shadow fleet', 'russia oil cap',
        ],
    },
}


def _fetch_newsapi_articles(query, days=3, max_results=30):
    if not NEWSAPI_KEY:
        return []
    try:
        from_date = (datetime.now(timezone.utc) - timedelta(days=days)).strftime('%Y-%m-%d')
        resp = requests.get(
            'https://newsapi.org/v2/everything',
            params={
                'q':        query,
                'from':     from_date,
                'language': 'en',
                'sortBy':   'relevancy',
                'pageSize': max_results,
                'apiKey':   NEWSAPI_KEY,
            },
            timeout=(5, 15)
        )
        if resp.status_code == 200:
            articles = resp.json().get('articles', [])
            print(f"[Russia Stability] NewsAPI '{query[:40]}': {len(articles)} articles")
            return articles
    except Exception as e:
        print(f"[Russia Stability] NewsAPI error: {str(e)[:80]}")
    return []


def _fetch_gdelt_articles(query, language='eng', days=3, max_records=25):
    if _gw_fetch:
        try:
            raw = _gw_fetch(query, language=language, timespan=f'{days}d', maxrecords=max_records,
                            label=f'russia-stability/{language}') or []
            out = []
            for a in raw:
                url = a.get('url', '') or ''
                host = url.split('/')[2].replace('www.', '') if url.count('/') >= 2 and '//' in url else ''
                src = a.get('source') if isinstance(a.get('source'), str) else ''
                dom = a.get('domain') or src or host
                out.append({'title': a.get('title', ''), 'url': url, 'domain': dom,
                            'seendate': a.get('published', ''), 'source': {'name': dom}})
            print(f"[Russia Stability] GDELT(gw) '{query[:40]}': {len(out)} articles")
            return out
        except Exception as e:
            print(f"[Russia Stability] GDELT gateway error: {str(e)[:80]}")
            return []
    try:
        params = {
            'query':      query,
            'mode':       'artlist',
            'maxrecords': max_records,
            'timespan':   f'{days}d',
            'format':     'json',
            'sourcelang': language,
        }
        resp = requests.get(
            'https://api.gdeltproject.org/api/v2/doc/doc',
            params=params,
            timeout=(5, 15)
        )
        if resp.status_code == 429:
            print(f"[Russia Stability] GDELT 429 rate limit — skipping: {query[:40]}")
            return []
        if resp.status_code == 200:
            articles = resp.json().get('articles', [])
            print(f"[Russia Stability] GDELT '{query[:40]}': {len(articles)} articles")
            time.sleep(0.5)
            return articles
    except Exception as e:
        print(f"[Russia Stability] GDELT error: {str(e)[:80]}")
    return []


def _score_vector_from_articles(articles, keyword_dict):
    """Score articles against a keyword vector. Returns level 0-5.
    v1.3.0: corroboration rule -- L3+ needs two outlets; one outlet tops out
    at L2. Falls back to the old single-article read only if the matcher is
    missing."""
    if _corroborated:
        try:
            lvl, _phrase, _n = _corroborated(articles, keyword_dict)
            return lvl
        except Exception as e:
            print(f"[Russia Stability] matcher error, literal fallback: {str(e)[:80]}")
    max_level = 0
    for art in articles:
        title = (art.get('title') or art.get('name') or '').lower()
        desc  = (art.get('description') or art.get('url') or '').lower()
        text  = f"{title} {desc}"
        for level in sorted(keyword_dict.keys(), reverse=True):
            for kw in keyword_dict[level]:
                if kw.lower() in text:
                    max_level = max(max_level, level)
                    break
    return max_level


# ============================================
# STABILITY SCORE COMPUTATION
# ============================================

_VECTOR_WORDS = {
    'sanctions_economy': 'the war economy (ruble, oil, MOEX)',
    'military_posture':  'military posture (read from the rhetoric tracker)',
    'internal_cohesion': 'internal cohesion (protest, desertion, emigration)',
    'leadership':        'the leadership (elite cohesion, succession)',
    'global_alignment':  'global alignment (China/India buyers, sanctions)',
}


def _top_indicator(score, label, vector_levels, ruble, brent, n_articles):
    """One plain-language line: the weakest vector, no score or band (Dec 21 2026)."""
    worst = max(vector_levels.items(), key=lambda kv: (kv[1], kv[0] != 'military_posture'))
    others = {k: v for k, v in vector_levels.items() if k != 'military_posture'}
    worst_civil = max(others.items(), key=lambda kv: kv[1]) if others else worst
    money = []
    if ruble:
        money.append(f'ruble {ruble:.0f}/$')
    if brent:
        money.append(f'Brent ${brent:.0f}')
    money_txt = (' (' + ', '.join(money) + ')') if money else ''
    if worst_civil[1] >= 3:
        line = (f"Russia: the war is priced in; the strain showing this cycle is "
                f"{_VECTOR_WORDS[worst_civil[0]]} at L{worst_civil[1]}{money_txt}.")
    else:
        line = (f"Russia: the war is priced in and no home-front vector is above "
                f"L2{money_txt} -- the system is absorbing the cost, not cracking.")
    if n_articles < 15:
        line = 'Thin read -- ' + line
    return line


def _compute_stability_score(vector_levels):
    """
    Compute composite stability score 0-100.
    Higher = MORE stable (inverted from instability).

    Weights:
      sanctions_economy  25%
      military_posture   25%
      internal_cohesion  20%
      leadership         15%
      global_alignment   15%
    """
    weights = {
        'sanctions_economy': 0.25,
        'military_posture':  0.25,
        'internal_cohesion': 0.20,
        'leadership':        0.15,
        'global_alignment':  0.15,
    }

    instability = sum(
        vector_levels.get(k, 0) * w * 20   # 20 = 100 / 5 levels
        for k, w in weights.items()
    )

    stability = max(0, min(100, round(100 - instability)))

    # Convergence penalty: 3+ vectors at L3+ means -10
    elevated = sum(1 for v in vector_levels.values() if v >= 3)
    if elevated >= 3:
        stability = max(0, stability - 10)
        print(f"[Russia Stability] Convergence penalty: {elevated} vectors at L3+")

    return stability


# ============================================
# MAIN SCAN
# ============================================

def run_russia_stability_scan():
    """Full Russia stability scan. Returns result dict."""
    scan_start = time.time()
    print(f"\n[Russia Stability] Starting scan at {datetime.now(timezone.utc).isoformat()}")

    # ── 1. LIVE MARKET DATA ──
    ruble_rate, ruble_status                    = _fetch_ruble_usd()
    brent_price, brent_change_pct, brent_status = _fetch_brent_price()
    urals_est, urals_discount, urals_note       = _fetch_urals_discount(brent_price)
    moex_index, moex_status                     = _fetch_moex_index()

    # ── 1b. FINANCIAL PULSE DATA (v1.2.0) ──
    # Additional full-payload fetchers with sparklines for the canonical
    # Financial Pulse Card. These are separate from the scoring-vector
    # fetchers above to avoid disturbing the analytical logic.
    ruble_full      = _fetch_ruble_usd_full()
    brent_full      = _fetch_brent_full()
    moex_index_full = _fetch_moex_index_full()
    moex_stock_full = _fetch_moex_stock_full()
    financial_pulse = _build_financial_pulse(
        ruble_full, brent_full, urals_est, urals_discount,
        moex_index_full, moex_stock_full
    )

    # ── 2. RHETORIC FINGERPRINT ──
    mil_level, nuclear_level, hybrid_level, arctic_level, ukraine_level = _read_rhetoric_fingerprint()

    # ── 3. SANCTIONS / ECONOMY VECTOR ──
    econ_level = _get_sanctions_economy_level(
        ruble_rate, ruble_status,
        brent_price, brent_status,
        moex_index, moex_status
    )

    # ── 4. MILITARY POSTURE VECTOR ──
    # Derived from rhetoric tracker fingerprint — already scored
    # Nuclear signaling at L3+ adds extra instability
    military_posture_level = max(mil_level, min(5, nuclear_level + 1 if nuclear_level >= 3 else mil_level))
    print(f"[Russia Stability] Military posture level: {military_posture_level}")

    # ── 5. ARTICLE-BASED VECTORS ──
    all_articles = []

    newsapi_queries = [
        ('Russia protest dissent anti-war unrest domestic',    'internal_cohesion'),
        ('Russia brain drain emigration exodus mobilization',  'internal_cohesion'),
        ('Putin health Kremlin succession leadership crisis',  'leadership'),
        ('Russia oligarch Kremlin purge silovik conflict',     'leadership'),
        ('Russia China sanctions India oil BRICS alignment',   'global_alignment'),
        ('Russia shadow fleet oil tanker sanctions evade',     'global_alignment'),
        ('Russia Ukraine war frontline Zaporizhzhia Kherson',  'sanctions_economy'),
        ('Russia ruble inflation economy wartime budget',      'sanctions_economy'),
        ('Russia military posture NATO nuclear Gerasimov',     'sanctions_economy'),
    ]

    article_buckets = {k: [] for k in KEYWORD_VECTORS.keys()}
    article_buckets['sanctions_economy'] = []   # Live market signals bucket

    articles_en     = []   # English articles for frontend tab
    articles_ru     = []   # Russian-language articles for frontend tab
    articles_reddit = []   # Reddit articles for frontend tab

    for query, bucket in newsapi_queries:
        fetched = _fetch_newsapi_articles(query, days=5)
        for a in fetched:
            a['language'] = 'en'
        all_articles.extend(fetched)
        article_buckets[bucket].extend(fetched)
        articles_en.extend(fetched)

    # GDELT for Russian-language signals
    gdelt_queries = [
        ('Россия протест оппозиция арест', 'internal_cohesion', 'rus'),
        ('Путин Кремль руководство преемник', 'leadership', 'rus'),
        ('Россия Китай санкции обход', 'global_alignment', 'rus'),
        ('Россия война Украина фронт', 'sanctions_economy', 'rus'),
        ('Россия экономика санкции инфляция рубль', 'sanctions_economy', 'rus'),
        ('Russia domestic unrest dissent protest', 'internal_cohesion', 'eng'),
        ('Russia sanctions economy inflation ruble', 'sanctions_economy', 'eng'),
        ('Russia Ukraine war ceasefire frontline 2026', 'sanctions_economy', 'eng'),
        ('Russia NATO military posture nuclear signaling', 'sanctions_economy', 'eng'),
    ]

    for query, bucket, lang in gdelt_queries:
        fetched = _fetch_gdelt_articles(query, language=lang, days=5)
        lang_tag = 'ru' if lang == 'rus' else 'en'
        for a in fetched:
            a['language'] = lang_tag
        all_articles.extend(fetched)
        article_buckets[bucket].extend(fetched)
        if lang_tag == 'ru':
            articles_ru.extend(fetched)
        else:
            articles_en.extend(fetched)

    # Reddit via GDELT
    reddit_queries = [
        'site:reddit.com Russia Ukraine war',
        'site:reddit.com Russia sanctions economy',
        'site:reddit.com Russia military Kremlin Putin',
    ]
    for rq in reddit_queries:
        fetched = _fetch_gdelt_articles(rq, language='eng', days=7)
        for a in fetched:
            a['language'] = 'reddit'
        all_articles.extend(fetched)
        articles_reddit.extend(fetched)

    # Score article-based vectors
    cohesion_level   = _score_vector_from_articles(article_buckets['internal_cohesion'], KEYWORD_VECTORS['internal_cohesion'])
    leadership_level = _score_vector_from_articles(article_buckets['leadership'],        KEYWORD_VECTORS['leadership'])
    alignment_level  = _score_vector_from_articles(article_buckets['global_alignment'],  KEYWORD_VECTORS['global_alignment'])

    print(f"[Russia Stability] Vectors: econ={econ_level}, mil={military_posture_level}, "
          f"cohesion={cohesion_level}, leadership={leadership_level}, alignment={alignment_level}")

    # ── 6. COMPOSITE SCORE ──
    vector_levels = {
        'sanctions_economy': econ_level,
        'military_posture':  military_posture_level,
        'internal_cohesion': cohesion_level,
        'leadership':        leadership_level,
        'global_alignment':  alignment_level,
    }

    stability_score = _compute_stability_score(vector_levels)
    label, color    = _stability_label(stability_score)

    scan_time = round(time.time() - scan_start, 1)
    scanned_at = datetime.now(timezone.utc).isoformat()

    top_indicator = _top_indicator(stability_score, label, vector_levels, ruble_rate, brent_price,
                                   len(all_articles))

    print(f"[Russia Stability] Score: {stability_score} ({label}) in {scan_time}s, "
          f"{len(all_articles)} articles")

    result = {
        'success':              True,
        'country':              'Russia',
        'stability_score':      stability_score,
        'stability_label':      label,
        'stability_color':      color,

        # Vector levels
        'econ_level':           econ_level,
        'military_level':       military_posture_level,
        'cohesion_level':       cohesion_level,
        'leadership_level':     leadership_level,
        'alignment_level':      alignment_level,

        # Rhetoric tracker fingerprint pass-through
        'nuclear_level':        nuclear_level,
        'arctic_level':         arctic_level,
        'hybrid_level':         hybrid_level,
        'ukraine_level':        ukraine_level,

        # Live market data
        'ruble_usd':            ruble_rate,
        'ruble_status':         ruble_status,
        'brent_price':          brent_price,
        'brent_change_pct':     brent_change_pct,
        'brent_status':         brent_status,
        'urals_est':            urals_est,
        'urals_discount':       urals_discount,
        'urals_note':           urals_note,
        'moex_index':           moex_index,
        'moex_status':           moex_status,

        # v1.2.0 Financial Pulse Card payload (canonical 4-tile structure)
        'financial_pulse':       financial_pulse,

        # Static reference data
        'static_economic':      STATIC_ECONOMIC,
        'war_status':           STATIC_WAR_STATUS,
        'leadership':           RUSSIA_LEADERSHIP,

        # Articles by language for frontend tabs
        'articles_en':          articles_en[:25],
        'articles_ru':          articles_ru[:25],
        'articles_reddit':      articles_reddit[:25],

        # Metadata
        'total_articles':       len(all_articles),
        'scan_time_seconds':    scan_time,
        'scanned_at':           scanned_at,
        'from_cache':           False,
        'top_indicator':        top_indicator,
        'thin_read':            len(all_articles) < 15,
        'version':              STABILITY_VERSION,
    }

    # Cache to Redis
    _redis_set(CACHE_KEY, result)
    _redis_lpush_trim(HISTORY_KEY, {
        'stability_score':  stability_score,
        'econ_level':       econ_level,
        'military_level':   military_posture_level,
        'cohesion_level':   cohesion_level,
        'leadership_level': leadership_level,
        'alignment_level':  alignment_level,
        'ruble_usd':        ruble_rate,
        'brent_price':      brent_price,
        'moex_index':       moex_index,
        'scanned_at':       scanned_at,
    })

    return result


# ============================================
# BACKGROUND REFRESH
# ============================================

def _background_loop():
    """Background thread: boot delay then refresh every SCAN_INTERVAL_HOURS."""
    time.sleep(90)  # Boot delay — let other modules initialize first
    while True:
        try:
            print("[Russia Stability] Background refresh starting...")
            run_russia_stability_scan()
        except Exception as e:
            print(f"[Russia Stability] Background refresh error: {str(e)[:80]}")
        time.sleep(SCAN_INTERVAL_HOURS * 3600)


def start_russia_stability_refresh():
    t = threading.Thread(target=_background_loop, daemon=True)
    t.start()
    print("[Russia Stability] Background refresh thread started")


# ============================================
# FLASK ENDPOINTS
# ============================================

def register_russia_stability_endpoints(app):

    @app.route('/api/stability/russia', methods=['GET'])
    def russia_stability():
        """
        Russia Stability Index — composite score across 5 vectors.
        ?force=true bypasses cache and runs a fresh scan.
        """
        force = request.args.get('force', 'false').lower() in ('true', '1', 'yes')
        if force and time.time() - _last_force['ts'] < FORCE_MIN_INTERVAL:
            force = False          # v1.3.0: rate-limited -- serve the cache
        if force:
            _last_force['ts'] = time.time()

        if not force:
            cached = _redis_get(CACHE_KEY)
            if cached:
                cached['from_cache'] = True
                return jsonify(cached)

        global _stability_running
        with _stability_lock:
            if _stability_running:
                cached = _redis_get(CACHE_KEY)
                if cached:
                    cached['from_cache'] = True
                    cached['scan_in_progress'] = True
                    return jsonify(cached)
                return jsonify({'success': False, 'error': 'Scan in progress'}), 202
            _stability_running = True

        try:
            result = run_russia_stability_scan()
            return jsonify(result)
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)[:200]}), 500
        finally:
            with _stability_lock:
                _stability_running = False

    @app.route('/api/stability/russia/summary', methods=['GET'])
    def russia_stability_summary():
        """Lightweight summary for the russia.html stability card."""
        cached = _redis_get(CACHE_KEY)
        if not cached:
            return jsonify({
                'success': False,
                'error':   'No data yet — run /api/stability/russia?force=true first'
            }), 404

        # Phase 4 Gold Standard — surface commodity pressure for frontend BLUF context
        # Note: frontend uses /api/europe/commodity/russia directly for the card; this
        # field is for backend consumers (regional BLUF, GPI) that read summary endpoint.
        commodity_pressure_data = _read_russia_commodity_pressure()

        return jsonify({
            'success':          True,
            'stability_score':  cached.get('stability_score', 0),
            'stability_label':  cached.get('stability_label', 'Unknown'),
            'stability_color':  cached.get('stability_color', '#6b7280'),
            'econ_level':       cached.get('econ_level', 0),
            'military_level':   cached.get('military_level', 0),
            'cohesion_level':   cached.get('cohesion_level', 0),
            'leadership_level': cached.get('leadership_level', 0),
            'alignment_level':  cached.get('alignment_level', 0),
            'nuclear_level':    cached.get('nuclear_level', 0),
            'ruble_usd':        cached.get('ruble_usd'),
            'ruble_status':     cached.get('ruble_status', 'unknown'),
            'brent_price':      cached.get('brent_price'),
            'brent_change_pct': cached.get('brent_change_pct', 0),
            'brent_status':     cached.get('brent_status', 'unknown'),
            'urals_est':        cached.get('urals_est'),
            'urals_discount':   cached.get('urals_discount'),
            'urals_note':       cached.get('urals_note', ''),
            'moex_index':       cached.get('moex_index'),
            'moex_status':      cached.get('moex_status', 'unknown'),
            'leadership':       cached.get('leadership', RUSSIA_LEADERSHIP),
            'total_articles':   cached.get('total_articles', 0),
            'scanned_at':       cached.get('scanned_at', ''),
            # Phase 4 Gold Standard commodity exposure (always populated when proxy has data)
            'commodity_pressure': commodity_pressure_data,
            # v1.2.0 Financial Pulse Card payload (4 tiles: IMOEX + USD/RUB + Brent+Urals + MOEX.ME)
            'financial_pulse':  cached.get('financial_pulse'),
            'top_indicator':    cached.get('top_indicator', ''),
            'thin_read':        cached.get('thin_read', False),
            'war_status':       cached.get('war_status', STATIC_WAR_STATUS),
            'static_economic':  cached.get('static_economic', STATIC_ECONOMIC),
            'version':          STABILITY_VERSION,
        })

    @app.route('/api/stability/russia/history', methods=['GET'])
    def russia_stability_history():
        """Return stability score history for trend chart."""
        # v1.3.0: history is a Redis LIST (LPUSH) -- GET on a list fails, which
        # is why this endpoint always returned []. Read it with LRANGE.
        history = []
        try:
            if UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN:
                r = requests.get(f"{UPSTASH_REDIS_URL}/lrange/{HISTORY_KEY}/0/119",
                                 headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"}, timeout=5)
                for item in (r.json().get('result') or []):
                    try:
                        e = json.loads(item)
                        if isinstance(e, dict):
                            history.append(e)
                    except Exception:
                        pass
        except Exception as e:
            print(f"[Russia Stability] history read error: {str(e)[:80]}")
        history.reverse()
        return jsonify({
            'success': True,
            'count':   len(history),
            'history': history,
            'entries': history,
        })

    # Start background refresh thread
    start_russia_stability_refresh()

    print("[Russia Stability] Endpoints registered: "
          "/api/stability/russia, /api/stability/russia/summary, /api/stability/russia/history")
