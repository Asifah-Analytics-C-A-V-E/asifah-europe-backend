"""
Asifah Analytics - Romania Financial Pulse
==========================================
v1.0.0 -- Dec 23, 2026

Gives the Romania stability page what the rhetoric tracker and article feed
cannot: what MONEY thinks of Romania's position on the Russia front and its
budget squeeze. Same canonical Financial Pulse Card as the Romania, Russia,
Azerbaijan and Greece pages.

FOUR TILES (each answers a different question):
  1. EURRON - EUR/RON (EURRON=X). The National Bank of Romania manages the leu
              closely, so a sharp move is itself news. INVERTED polarity: a
              rising EUR/RON is a WEAKER leu.
  2. TLV    - Banca Transilvania (TLV.RO), Romania's largest bank: domestic
              credit and risk appetite.
  3. SNP    - OMV Petrom (SNP.RO): oil and gas, refining (Petrobrazi), and a
              partner in the Neptun Deep Black Sea gas field.
  4. SNG    - Romgaz (SNG.RO): state gas producer and Neptun Deep partner --
              the Black Sea energy read.
  No index tile: the Bucharest BET index has no Yahoo symbol we could confirm,
  so the three largest blue chips stand in for it.

DATA SOURCE:  Yahoo Finance chart API (free, no key). If Yahoo stops serving a
              symbol, its tile says "Unavailable" -- never a made-up number.
              The .RO symbols are unverified from the build sandbox; check the
              first scan in the logs.
ENDPOINT:     GET /api/europe/romania/financial-pulse   (?force=true, rate-limited)
CACHE:        Redis 'stability:romania:financial_pulse', 12h refresh.

No score: stability pages inform, rhetoric pages analyze.
"""
import os
import json
import threading
import time
import requests
from datetime import datetime, timezone, timedelta
from flask import jsonify, request

UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')

PULSE_VERSION       = '1.0.0'
CACHE_KEY           = 'stability:romania:financial_pulse'
SCAN_INTERVAL_HOURS = 12
FORCE_MIN_INTERVAL  = 600

_pulse_running = False
_pulse_lock    = threading.Lock()
_last_force    = {'ts': 0.0}

TILES = [
    # key,      ticker,     url-encoded,   name,                       inverted, note
    ('EURRON', 'EURRON=X', 'EURRON%3DX', 'EUR/RON',                   True,
     'INVERTED: rising EUR/RON = weaker leu. The central bank manages the leu closely, so a sharp move is news.'),
    ('TLV',    'TLV.RO',   'TLV.RO',     'Banca Transilvania',        False,
     'Largest bank: domestic credit and risk appetite.'),
    ('SNP',    'SNP.RO',   'SNP.RO',     'OMV Petrom',                False,
     'Oil, gas and refining; Neptun Deep Black Sea gas partner.'),
    ('SNG',    'SNG.RO',   'SNG.RO',     'Romgaz',                    False,
     'State gas producer and Neptun Deep partner: the Black Sea energy read.'),
]


# ============================================
# REDIS (Upstash REST)
# ============================================
def _redis_get(key):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        r = requests.get(f"{UPSTASH_REDIS_URL}/get/{key}",
                         headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"}, timeout=5)
        data = r.json()
        if data.get('result'):
            return json.loads(data['result'])
    except Exception as e:
        print(f"[Romania Pulse] Redis GET error: {str(e)[:80]}")
    return None


def _redis_set(key, value):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return False
    try:
        requests.post(UPSTASH_REDIS_URL,
                      headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}",
                               "Content-Type": "application/json"},
                      json=["SET", key, json.dumps(value, default=str)], timeout=5)
        return True
    except Exception as e:
        print(f"[Romania Pulse] Redis SET error: {str(e)[:80]}")
    return False


# ============================================
# YAHOO (canonical sparkline helper)
# ============================================
def _fetch_yahoo_chart_with_sparkline(ticker, ticker_url_encoded=None):
    """Returns {price, change_pct, sparkline} or None. 24h delta from the last two
    sparkline closes (robust on weekends). Yahoo rejects bare scripts, so this
    keeps the browser-style User-Agent the other Financial Pulse modules use."""
    url = f'https://query1.finance.yahoo.com/v8/finance/chart/{ticker_url_encoded or ticker}'
    try:
        r = requests.get(url, params={'interval': '1d', 'range': '1mo'}, timeout=10,
                         headers={'User-Agent': 'Mozilla/5.0 (AsifahAnalytics/1.0)'})
        if r.status_code != 200:
            print(f'[Romania Pulse] Yahoo {ticker}: HTTP {r.status_code}')
            return None
        result = (r.json().get('chart', {}).get('result') or [{}])[0]
        meta = result.get('meta', {})
        spark = []
        ts = result.get('timestamp', []) or []
        closes = (result.get('indicators', {}).get('quote') or [{}])[0].get('close', []) or []
        for i, t in enumerate(ts):
            if i < len(closes) and closes[i] is not None:
                spark.append({'time': datetime.fromtimestamp(t, tz=timezone.utc).date().isoformat(),
                              'value': round(float(closes[i]), 4)})
        price = meta.get('regularMarketPrice')
        if price is None and spark:
            price = spark[-1]['value']
        prev = spark[-2]['value'] if len(spark) >= 2 else None
        if prev in (None, 0):
            prev = meta.get('previousClose') or meta.get('chartPreviousClose')
        if price is None or prev in (None, 0):
            return None
        return {'price': round(float(price), 4), 'change_pct': round((price - prev) / prev * 100, 3),
                'sparkline': spark}
    except Exception as e:
        print(f'[Romania Pulse] Yahoo fetch error for {ticker}: {str(e)[:120]}')
        return None


# ============================================
# MARKET STATUS / TIERS
# ============================================
def _bvb_market_status():
    """Bucharest Stock Exchange (BVB): 10:00-17:45 Bucharest time, Mon-Fri, pre-open 09:45.
    Bucharest is UTC+2 in winter, UTC+3 in summer (last Sunday Mar -> last Sunday Oct)."""
    now = datetime.now(timezone.utc)
    y = now.year

    def _last_sunday(month):
        d = datetime(y, month, 31 if month in (3, 10) else 30, tzinfo=timezone.utc)
        return d - timedelta(days=(d.weekday() + 1) % 7)
    summer = _last_sunday(3).replace(hour=1) <= now < _last_sunday(10).replace(hour=1)
    local = now + timedelta(hours=3 if summer else 2)
    if local.weekday() >= 5:
        return 'closed'
    m = local.hour * 60 + local.minute
    if m < 9 * 60 + 45:
        return 'closed'
    if m < 10 * 60:
        return 'pre-market'
    if m < 17 * 60 + 45:
        return 'open'
    if m < 18 * 60:
        return 'after-hours'
    return 'closed'


def _fx_market_status():
    now = datetime.now(timezone.utc)
    if (now.weekday() == 5 and now.hour >= 22) or (now.weekday() == 6 and now.hour < 22):
        return 'closed'
    return 'open'


def _aggregate(statuses):
    if all(s == 'open' for s in statuses):
        return 'open'
    if all(s == 'closed' for s in statuses):
        return 'closed'
    return 'partial' if any(s == 'open' for s in statuses) else 'closed'


def _fp_tier(chg, inverted=False):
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


def _empty_tile(name, ticker, status, note):
    return {'name': name, 'ticker': ticker, 'value': None, 'change_pct_24h': 0, 'trend': 'unknown',
            'tier': 'stable', 'source': 'Unavailable', 'market_status': status,
            'timestamp': datetime.now(timezone.utc).isoformat(), 'sparkline': [], 'note': note}


def _month_change(spark):
    if len(spark) >= 2 and spark[0]['value']:
        return round((spark[-1]['value'] - spark[0]['value']) / spark[0]['value'] * 100, 2)
    return None


# ============================================
# BUILD
# ============================================
def _top_indicator(tiles):
    """One plain sentence on what money is saying about Bucharest this month."""
    fx = tiles.get('EURRON') or {}
    tlv = tiles.get('TLV') or {}
    sng = tiles.get('SNG') or {}
    live = [t for t in tiles.values() if t.get('value') is not None]
    if not live:
        return 'Markets unread this cycle -- the price feed did not answer (unread, not calm).'
    fx_m, tlv_m, sng_m = fx.get('change_30d'), tlv.get('change_30d'), sng.get('change_30d')
    parts = []
    if fx_m is not None:
        # The leu moves in small steps; 1% in a month is a big move for it.
        if fx_m <= -1.0:
            parts.append(f'the leu is firmer on the month (EUR/RON {fx_m:+.1f}%)')
        elif fx_m >= 1.0:
            parts.append(f'the leu is weaker on the month (EUR/RON {fx_m:+.1f}%)')
        else:
            parts.append(f'the leu is steady (EUR/RON {fx_m:+.1f}% on the month)')
    if tlv_m is not None:
        parts.append(f'Banca Transilvania {tlv_m:+.1f}%')
    if sng_m is not None and abs(sng_m) >= 5:
        parts.append(f'Romgaz, the Black Sea gas producer, {sng_m:+.1f}%')
    if not parts:
        return 'Markets partly read this cycle -- see the tiles.'
    stress = (fx_m or 0) >= 2 or (tlv_m or 0) <= -7
    lead = 'Money is nervous about Bucharest: ' if stress else 'Money is calm about Bucharest: '
    return lead + ', '.join(parts) + '.'


def run_romania_pulse_scan():
    fx_status, bvb_status = _fx_market_status(), _bvb_market_status()
    tiles = {}
    for key, ticker, enc, name, inverted, note in TILES:
        status = fx_status if key == 'EURRON' else bvb_status
        d = _fetch_yahoo_chart_with_sparkline(ticker, enc)
        if not d:
            tiles[key] = _empty_tile(name, ticker, status, note)
            continue
        chg = d['change_pct']
        tiles[key] = {
            'name': name, 'ticker': ticker, 'value': round(d['price'], 2), 'change_pct_24h': chg,
            'change_30d': _month_change(d['sparkline']),
            'trend': 'rising' if chg > 0.3 else ('falling' if chg < -0.3 else 'flat'),
            'tier': _fp_tier(chg, inverted=inverted), 'inverted': inverted,
            'source': 'Yahoo Finance', 'market_status': status,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'sparkline': d['sparkline'], 'note': note,
        }
    pulse = {
        'country': 'RO', 'card_label': 'Romania Financial Pulse',
        'tiles': tiles, 'tile_order': [t[0] for t in TILES],
        'market_status': _aggregate([fx_status, bvb_status]),
        'updated_at': datetime.now(timezone.utc).isoformat(),
        'disclaimer': 'Open-source market prices; estimative and convergence-framed -- not prediction.',
    }
    result = {'success': True, 'financial_pulse': pulse, 'top_indicator': _top_indicator(tiles),
              'tiles_live': sum(1 for t in tiles.values() if t.get('value') is not None),
              'scanned_at': datetime.now(timezone.utc).isoformat(), 'version': PULSE_VERSION}
    _redis_set(CACHE_KEY, result)
    print(f"[Romania Pulse] Scan complete -- {result['tiles_live']}/4 tiles live")
    return result


def _background_loop():
    time.sleep(120)
    while True:
        try:
            run_romania_pulse_scan()
        except Exception as e:
            print(f"[Romania Pulse] Background refresh error: {str(e)[:80]}")
        time.sleep(SCAN_INTERVAL_HOURS * 3600)


def start_romania_pulse_refresh():
    threading.Thread(target=_background_loop, daemon=True, name='RomaniaPulse').start()
    print("[Romania Pulse] Background refresh thread started")


def register_romania_financial_endpoints(app):

    @app.route('/api/europe/romania/financial-pulse', methods=['GET'])
    def romania_financial_pulse():
        force = request.args.get('force', 'false').lower() in ('true', '1', 'yes')
        if force and time.time() - _last_force['ts'] < FORCE_MIN_INTERVAL:
            force = False
        if force:
            _last_force['ts'] = time.time()
        if not force:
            cached = _redis_get(CACHE_KEY)
            if cached:
                cached['from_cache'] = True
                return jsonify(cached)
        global _pulse_running
        with _pulse_lock:
            if _pulse_running:
                cached = _redis_get(CACHE_KEY)
                if cached:
                    cached['from_cache'] = True
                    cached['scan_in_progress'] = True
                    return jsonify(cached)
                return jsonify({'success': False, 'error': 'Scan in progress'}), 202
            _pulse_running = True
        try:
            return jsonify(run_romania_pulse_scan())
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)[:200]}), 500
        finally:
            with _pulse_lock:
                _pulse_running = False

    start_romania_pulse_refresh()
    print("[Romania Pulse] Endpoint registered: /api/europe/romania/financial-pulse")
