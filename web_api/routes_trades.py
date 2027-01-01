import os
import sys
import time
import json
import math
import asyncio
import threading
import sqlite3
import requests
import logging
logging.getLogger('matplotlib.font_manager').setLevel(logging.ERROR)
logger = logging.getLogger(__name__)

BINANCE_SESSION = requests.Session()

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STOCK_DB_PATH = os.path.join(ROOT_DIR, "data", "stock_daily_cache.db")

from flask import Blueprint, request, jsonify, make_response, g, send_file, redirect
from concurrent.futures import ThreadPoolExecutor, TimeoutError
import database
import utils_gcp
def is_us_market_open():
    """Checks if the US stock market is currently open (9:30 AM - 4:00 PM Eastern Time, Monday-Friday)."""
    import datetime
    import pytz
    try:
        tz_et = pytz.timezone('US/Eastern')
        now_et = datetime.datetime.now(tz_et)
        # 0 = Monday, ..., 4 = Friday
        if now_et.weekday() >= 5:
            return False
        market_start = now_et.replace(hour=9, minute=30, second=0, microsecond=0)
        market_end = now_et.replace(hour=16, minute=0, second=0, microsecond=0)
        return market_start <= now_et <= market_end
    except Exception as e:
        print(f"Error checking market hours: {e}")
        return True # Default to True so updates aren't blocked if timezone check fails

def time_until_us_market_opens():
    """Returns the total seconds until the US stock market next opens (9:30 AM ET on the next valid trading day)."""
    import datetime
    import pytz
    tz_et = pytz.timezone('US/Eastern')
    now_et = datetime.datetime.now(tz_et)
    
    market_start = now_et.replace(hour=9, minute=30, second=0, microsecond=0)
    
    # If it's a weekday and before 9:30 AM today, market opens later today
    if now_et.weekday() < 5 and now_et < market_start:
        return (market_start - now_et).total_seconds()
        
    # Otherwise, find the next valid weekday at 9:30 AM
    next_day = now_et + datetime.timedelta(days=1)
    while next_day.weekday() >= 5: # Skip weekends
        next_day += datetime.timedelta(days=1)
        
    next_market_start = next_day.replace(hour=9, minute=30, second=0, microsecond=0)
    return (next_market_start - now_et).total_seconds()

def is_stock(symbol):
    """Determines if a symbol is a stock ticker."""
    symbol_str = str(symbol).upper()
    return symbol_str and "/" not in symbol_str and ":" not in symbol_str and "USDT" not in symbol_str
from web_api.auth import require_auth
from web_api.cache import RESPONSE_CACHE, RESPONSE_CACHE_LOCK, CACHE_TTL_SECONDS

trades_bp = Blueprint('trades', __name__)

# Global thread pool for executing slow exchange API queries with timeouts
THREAD_POOL = ThreadPoolExecutor(max_workers=20)

def run_with_timeout(func, timeout_sec, fallback):
    try:
        future = THREAD_POOL.submit(func)
        return future.result(timeout=timeout_sec)
    except TimeoutError:
        return fallback
    except Exception as e:
        logger.debug(f"run_with_timeout error: {e}")
        return fallback

# Module-level variable to prevent concurrent background updates for active signals
SIGNALS_ACTIVE_UPDATING = False
SIGNALS_ACTIVE_UPDATING_LOCK = threading.RLock()

# Module-level variable to prevent concurrent background updates for free stats
STATS_FREE_UPDATING = False
STATS_FREE_UPDATING_LOCK = threading.RLock()

# Per-key guards for stale-while-revalidate background refreshes
_STATS_UPDATING = set()
_STATS_UPDATING_LOCK = threading.Lock()
_BAL_HIST_UPDATING = set()
_BAL_HIST_UPDATING_LOCK = threading.Lock()

def _get_telegram_user(web_user):
    """If the web user has linked a Telegram chat ID, load the bot's User record."""
    tg_id = web_user.get("telegram_chat_id")
    if tg_id:
        try:
            return database.get_user(int(tg_id))
        except Exception as e:
            pass
    return None

def _set_coinbase_sandbox_if_needed(client, exchange_id, tg_user, web_user):
    if exchange_id in ('coinbase', 'coinbaseexchange'):
        cb_sandbox = None
        if tg_user:
            cb_sandbox = tg_user.get("coinbase_sandbox")
        if cb_sandbox is None and web_user:
            cb_sandbox = web_user.get("coinbase_sandbox")
        # Only enable sandbox if EXPLICITLY set to true — never default to sandbox
        if cb_sandbox in (1, True, '1', 'true', 'True'):
            if exchange_id == 'coinbase':
                client.urls['api']['rest'] = 'https://api-sandbox.coinbase.com'
        else:
            pass

@trades_bp.route('/api/user/profile', methods=['GET'])
@require_auth
def profile():
    user = g.user
    # Mask password hashes and raw sensitive keys for the response payload
    user.pop("password_hash", None)
    
    # Convert enabled_symbols string back to array
    def_syms = "BTC,ETH,SOL,DOGE,ADA,LINK,DOT,ZEC,PEPE,BNB,NEAR,SUI,NOT,TAO,ONDO,ENA,FET,WIF"
    syms = user.get("enabled_symbols") or def_syms
    user["enabled_symbols"] = syms.split(",") if isinstance(syms, str) else syms
    
    # Determine premium level
    now = int(time.time())
    tg_user = _get_telegram_user(user)
    
    web_premium_expiry = user.get("premium_expiry") or 0
    bot_premium_expiry = (tg_user.get("premium_expiry") or 0) if tg_user else 0
    max_expiry = max(web_premium_expiry, bot_premium_expiry)
    
    super_admin_id = utils_gcp.get_secret("SUPER_ADMIN_ID")
    is_super_admin = False
    if super_admin_id:
        try:
            super_admin_id = int(super_admin_id)
            if user.get("telegram_chat_id") == super_admin_id or (tg_user and tg_user.get("telegram_chat_id") == super_admin_id):
                is_super_admin = True
        except ValueError:
            pass
            
    is_admin = user.get("is_admin", False) or (tg_user and tg_user.get("is_admin", False)) or is_super_admin
    user["is_premium"] = max_expiry > now or is_admin
    
    # Merge active strategies from bot user
    user["active_crypto_strategy"] = (tg_user or {}).get("active_crypto_strategy") or user.get("active_crypto_strategy", "Mean Reversion Scalper")
    user["active_stock_strategy"] = (tg_user or {}).get("active_stock_strategy") or user.get("active_stock_strategy", "Sherpa Velocity Pullback")
    
    # Sync hide_dollars setting from Telegram user if linked, otherwise default to True
    if tg_user:
        user["hide_dollars"] = bool(tg_user.get("hide_dollars") if tg_user.get("hide_dollars") is not None else True)
    else:
        user["hide_dollars"] = bool(user.get("hide_dollars") if user.get("hide_dollars") is not None else True)
    
    # Indicate if keys are configured (masking the actual keys)
    user["has_exchange_keys"] = bool((tg_user or {}).get("api_key") or user.get("api_key"))
    user["has_alpaca_keys"] = bool((tg_user or {}).get("alpaca_api_key") or user.get("alpaca_api_key"))
    
    if tg_user and tg_user.get("api_key"):
        user["exchange_id"] = tg_user.get("exchange_id", "blofin")
    else:
        user["exchange_id"] = user.get("exchange_id", "blofin")
    user["alpaca_endpoint"] = user.get("alpaca_endpoint") or (tg_user or {}).get("alpaca_endpoint")
    
    # Fetch recruits for referral UI
    recruit_list = []
    if tg_user:
        try:
            with database.db_session() as conn:
                c = conn.cursor()
                c.execute("SELECT full_name, username, telegram_chat_id FROM Users WHERE referred_by = ?", (tg_user["telegram_chat_id"],))
                recruit_list = [dict(rec) for rec in c.fetchall()]
        except Exception as e:
            print(f"Could not load recruits: {e}")
    user["recruit_list"] = recruit_list
    
    # Fetch payments count
    payments_count = 0
    try:
        from db_adapter import USE_POSTGRES
        with database.db_session() as conn:
            c = conn.cursor()
            if USE_POSTGRES:
                c.execute("SELECT COUNT(*) FROM ProcessedPayments WHERE user_id = %s", (user["id"],))
            else:
                c.execute("SELECT COUNT(*) FROM ProcessedPayments WHERE user_id = ?", (user["id"],))
            row = c.fetchone()
            if row:
                payments_count = row[0]
    except Exception as e:
        print(f"Could not load payments count: {e}")
    user["payments_count"] = payments_count
    
    user["disabled_strategies"] = database.get_disabled_strategies()

    user["server_time"] = now
    return jsonify(user), 200

def get_balance_internal(user, segment=None, bypass_cache=False):
    user_id = user["id"]
    now = time.time()
    cache_key = ("balance", user_id, segment)
    with RESPONSE_CACHE_LOCK:
        if not bypass_cache and cache_key in RESPONSE_CACHE:
            expiry, cached_data = RESPONSE_CACHE[cache_key]
            if now < expiry:
                return cached_data

    tg_user = _get_telegram_user(user)
    
    merged_user = {}
    if user:
        merged_user.update(user)
    if tg_user:
        for k, v in tg_user.items():
            if v is not None and v != "":
                merged_user[k] = v
                
    db_has_open = bool(merged_user.get("has_open_positions"))

    balance_crypto = 0.0
    balance_stock = 0.0
    stock_auth_success = False
            
    # Query live Stock balance (Alpaca)
    alpaca_key = merged_user.get("alpaca_api_key")
    alpaca_secret = merged_user.get("alpaca_api_secret")
    alpaca_endpoint = merged_user.get("alpaca_endpoint")
    alpaca_user = {
        "alpaca_api_key": alpaca_key,
        "alpaca_api_secret": alpaca_secret,
        "alpaca_endpoint": alpaca_endpoint
    }
    
    if (not segment or segment == 'stock') and alpaca_key and alpaca_secret:
        def fetch_stock_balance():
            res = database.make_alpaca_request(alpaca_user, "GET", "/v2/account")
            return (float(res.get("portfolio_value", 0.0)), True)
        
        balance_stock, stock_auth_success = run_with_timeout(fetch_stock_balance, 6.0, (0.0, False))
            
    if segment == 'crypto':
        response_data = {
            "crypto_balance": balance_crypto,
            "stock_balance": 0.0,
            "total_balance": balance_crypto
        }
    elif segment == 'stock':
        response_data = {
            "crypto_balance": 0.0,
            "stock_balance": balance_stock,
            "total_balance": balance_stock
        }
    else:
        response_data = {
            "crypto_balance": balance_crypto,
            "stock_balance": balance_stock,
            "total_balance": balance_crypto + balance_stock
        }
    
    with RESPONSE_CACHE_LOCK:
        if segment == 'crypto':
            ttl = 900
        elif segment == 'stock':
            ttl = 900 if is_us_market_open() else time_until_us_market_opens()
        else:
            ttl_stock = 900 if is_us_market_open() else time_until_us_market_opens()
            ttl = min(900, ttl_stock)
            
        RESPONSE_CACHE[cache_key] = (now + ttl, response_data)
        
    return response_data

@trades_bp.route('/api/user/balance', methods=['GET'])
@require_auth
def get_balance():
    user = g.user
    segment = request.args.get("segment") # 'crypto' or 'stock'
    bypass_cache = request.args.get("bypass_cache", "false").lower() == "true"
    data = get_balance_internal(user, segment, bypass_cache)
    return jsonify(data), 200

def get_stats_internal(user, segment=None, bypass_cache=False):
    user_id = user["id"]
    now = time.time()
    cache_key = ("stats", user_id, segment)
    db_has_open = bool(user.get("has_open_positions"))

    # Stale-while-revalidate fast path (no global lock held across SQLite/DB I/O)
    if not bypass_cache:
        expiry, cached_data, is_fresh = RESPONSE_CACHE.get_with_stale(cache_key)
        if cached_data is not None:
            if segment == 'stock':
                is_stale_crypto = False
            else:
                cache_crypto_open = cached_data.get("crypto", {}).get("open_positions", 0) > 0
                is_stale_crypto = db_has_open != cache_crypto_open

            if is_fresh and not is_stale_crypto:
                return cached_data

            # Serve stale stats immediately and refresh in background
            def _bg_refresh_stats(u_copy=dict(user), seg=segment, ckey=cache_key):
                try:
                    get_stats_internal(u_copy, seg, bypass_cache=True)
                except Exception as e:
                    logger.debug(f"Background stats refresh error: {e}")
                finally:
                    with _STATS_UPDATING_LOCK:
                        _STATS_UPDATING.discard(ckey)

            with _STATS_UPDATING_LOCK:
                if cache_key not in _STATS_UPDATING:
                    _STATS_UPDATING.add(cache_key)
                    threading.Thread(target=_bg_refresh_stats, daemon=True).start()
            return cached_data

    tg_user = _get_telegram_user(user) or user
    
    merged_user = {}
    if user:
        merged_user.update(user)
    if tg_user:
        for k, v in tg_user.items():
            if v is not None and v != "":
                merged_user[k] = v
                
    db_has_open = bool(merged_user.get("has_open_positions"))
    
    # 1. Crypto Stats (Decommissioned - Zeroed)
    crypto_wins = 0
    crypto_losses = 0
    crypto_total = 0
    crypto_win_rate = 0.0
    crypto_equity = 0.0
    crypto_cum_pnl = 0.0
    crypto_unrealized = 0.0
    crypto_open_count = 0
    crypto_overall_pnl = 0.0
    crypto_overall_pnl_pct = 0.0
    
    # 2. Stock Stats (never fabricate a fake $10,000 balance if Alpaca fetch fails/times out)
    stock_equity = 0.0
    stock_start_equity = 0.0
    stock_unrealized = 0.0
    stock_open_count = 0
    stock_closed_count = 0
    stock_wins = 0
    stock_losses = 0
    
    stock_api_key = merged_user.get("alpaca_api_key")
    stock_api_secret = merged_user.get("alpaca_api_secret")
    stock_fetch_succeeded = False

    if (not segment or segment == 'stock') and stock_api_key and stock_api_secret:
        try:
            eq = 0.0
            start_eq = merged_user.get("alpaca_start_equity")
            unreal = 0.0
            open_c = 0

            # Reuse fresh cached open_trades if available to avoid duplicate Alpaca /v2/positions call
            cached_open_trades = None
            if not bypass_cache:
                for ot_seg in (None, 'stock'):
                    _, ot_data, ot_fresh = RESPONSE_CACHE.get_with_stale(("open_trades", user_id, ot_seg))
                    if ot_fresh and isinstance(ot_data, list):
                        cached_open_trades = [t for t in ot_data if t.get("type") == "stock" and not str(t.get("id", "")).startswith("local-")]
                        break

            # Direct concurrent submit (no redundant outer run_with_timeout thread layer)
            f_acc = THREAD_POOL.submit(database.make_alpaca_request, merged_user, "GET", "/v2/account")
            f_pos = None if cached_open_trades is not None else THREAD_POOL.submit(database.make_alpaca_request, merged_user, "GET", "/v2/positions")

            acc = f_acc.result(timeout=8.0)
            if acc:
                eq = float(acc.get("equity", 0) or acc.get("portfolio_value", 0))

            if not start_eq:
                try:
                    portfolio_hist = database.make_alpaca_request(merged_user, "GET", "/v2/account/portfolio/history", params={"period": "all", "timeframe": "1D"})
                    if portfolio_hist and portfolio_hist.get("base_value") is not None:
                        start_eq = float(portfolio_hist["base_value"])
                    elif portfolio_hist and portfolio_hist.get("equity") and len(portfolio_hist["equity"]) > 0:
                        start_eq = float(portfolio_hist["equity"][0])
                except Exception as hist_err:
                    print(f"Error fetching Alpaca portfolio history starting equity: {hist_err}")

                if not start_eq or start_eq <= 0:
                    start_eq = eq or 0.0

                if start_eq and start_eq > 0:
                    try:
                        with database.db_session() as conn:
                            c = conn.cursor()
                            if merged_user.get("telegram_chat_id"):
                                c.execute("UPDATE Users SET alpaca_start_equity = ? WHERE telegram_chat_id = ?", (start_eq, merged_user["telegram_chat_id"]))
                            c.execute("UPDATE WebUsers SET alpaca_start_equity = ? WHERE id = ?", (start_eq, user_id))
                            conn.commit()
                    except Exception as db_save_err:
                        print(f"Error saving alpaca_start_equity: {db_save_err}")

            if cached_open_trades is not None:
                open_c = len(cached_open_trades)
                unreal = sum(float(t.get("unrealized_pnl", 0) or 0) for t in cached_open_trades)
            elif f_pos is not None:
                positions = f_pos.result(timeout=8.0)
                if isinstance(positions, list):
                    open_c = len(positions)
                    unreal = sum(float(p.get("unrealized_pl", 0) or p.get("unrealized_intraday_pl", 0) or 0) for p in positions)

            stock_equity = eq
            stock_start_equity = float(start_eq or eq or 0.0)
            stock_unrealized = unreal
            stock_open_count = open_c
            stock_fetch_succeeded = bool(acc and eq > 0)
        except Exception as e:
            logger.debug(f"fetch_stock_stats error: {e}")

    # Calculate stock growth from starting base
    stock_overall_pnl = stock_equity - stock_start_equity
    stock_overall_pnl_pct = round((stock_overall_pnl / stock_start_equity) * 100, 2) if stock_start_equity > 0 else 0.0

    # Compute accurate Win/Loss stats from AlpacaActiveTrades in a single query
    if not segment or segment == 'stock':
        if tg_user.get("telegram_chat_id"):
            trade_chat_id = int(tg_user["telegram_chat_id"])
        else:
            trade_chat_id = int(user["id"]) + 1000000000

        try:
            with database.db_session() as conn:
                c = conn.cursor()
                c.execute(
                    "SELECT COALESCE(SUM(CASE WHEN pnl_raw > 0 THEN 1 ELSE 0 END), 0), "
                    "COALESCE(SUM(CASE WHEN pnl_raw <= 0 THEN 1 ELSE 0 END), 0) "
                    "FROM AlpacaActiveTrades WHERE telegram_chat_id = ? AND status = 'closed'",
                    (trade_chat_id,)
                )
                row = c.fetchone()
                stock_wins = int(row[0] or 0) if row else 0
                stock_losses = int(row[1] or 0) if row else 0
                stock_closed_count = stock_wins + stock_losses
        except Exception:
            stock_wins = 0
            stock_losses = 0
        
    stock_total_trades = stock_wins + stock_losses
    
    # If still 0, fallback to computing win rate from the latest history cache (filtering for stock symbols only)
    if (not segment or segment == 'stock') and stock_total_trades == 0:
        raw_cache = tg_user.get("history_cache") or user.get("history_cache")
        if raw_cache:
            try:
                import json
                cached = json.loads(raw_cache) if isinstance(raw_cache, str) else raw_cache
                for tr in cached:
                    if "symbol" in tr and is_stock(tr.get("symbol")): # Check if it's a valid stock trade object
                        pnl = float(tr.get("pnl_raw", 0) or tr.get("net_pnl", 0) or tr.get("pnl_pct", 0) or 0)
                        if pnl > 0: stock_wins += 1
                        else: stock_losses += 1
                stock_total_trades = stock_wins + stock_losses
            except: pass
            
    stock_win_rate = round((stock_wins / stock_total_trades) * 100, 1) if stock_total_trades > 0 else 0.0
    
    response_data = {
        "crypto": {
            "portfolio_value": crypto_equity,
            "overall_pnl": crypto_overall_pnl,
            "overall_pnl_pct": crypto_overall_pnl_pct,
            "wins": crypto_wins,
            "losses": crypto_losses,
            "total_trades": crypto_total,
            "win_rate": crypto_win_rate,
            "open_positions": crypto_open_count,
            "unrealized_pnl": crypto_unrealized
        },
        "stock": {
            "portfolio_value": stock_equity,
            "overall_pnl": stock_overall_pnl,
            "overall_pnl_pct": stock_overall_pnl_pct,
            "wins": stock_wins,
            "losses": stock_losses,
            "total_trades": stock_total_trades,
            "win_rate": stock_win_rate,
            "open_positions": stock_open_count,
            "unrealized_pnl": stock_unrealized,
            "closed_trades": stock_closed_count
        },
        "active_crypto_strategy": tg_user.get("active_crypto_strategy") or "Mean Reversion Scalper",
        "active_stock_strategy": tg_user.get("active_stock_strategy") or "Sherpa Velocity Pullback"
    }
    
    # Filter response if segment is specified
    if segment == 'crypto':
        response_data.pop("stock", None)
    elif segment == 'stock':
        response_data.pop("crypto", None)
        
    # Never cache a timed-out Alpaca fallback (+0%) into RESPONSE_CACHE!
    should_cache = True
    if (not segment or segment == 'stock') and stock_api_key and stock_api_secret and not stock_fetch_succeeded:
        should_cache = False

    if should_cache:
        with RESPONSE_CACHE_LOCK:
            if segment == 'crypto' or (not segment and 'stock' not in response_data):
                ttl = 900
            elif segment == 'stock' or (not segment and 'crypto' not in response_data):
                ttl = 900 if is_us_market_open() else time_until_us_market_opens()
            else:
                ttl_stock = 900 if is_us_market_open() else time_until_us_market_opens()
                ttl = min(900, ttl_stock)
                
            RESPONSE_CACHE[cache_key] = (now + ttl, response_data)
        
    return response_data

@trades_bp.route('/api/user/stats', methods=['GET'])
@require_auth
def get_stats():
    user = g.user
    segment = request.args.get("segment") # 'crypto' or 'stock'
    bypass_cache = request.args.get("bypass_cache", "false").lower() == "true"
    data = get_stats_internal(user, segment, bypass_cache)
    return jsonify(data), 200

def simulate_theoretical_portfolio_detailed(
    closed_trades,
    open_trades=None,
    starting_balance=1000.0,
    risk_pct=2.0,
    leverage=1.0,
):
    """
    Chronologically replay closed and open TheoreticalTrades from starting_balance
    with a strict concurrent cash/buying-power cap (default 1.0x cash account)
    and proper realization on close_time.

    Returns (realized_pct, unrealized_pct).
    """
    from collections import defaultdict
    from datetime import datetime, timezone

    equity = float(starting_balance)
    r_pct = float(risk_pct) if risk_pct and float(risk_pct) > 0 else 2.0
    lev = float(leverage) if leverage and float(leverage) > 0 else 1.0

    opens_by_day = defaultdict(list)
    closes_by_day = defaultdict(list)
    days_set = set()

    def _day_key(ts, fallback_idx):
        try:
            ts_int = int(ts or 0)
            if ts_int > 0:
                return datetime.fromtimestamp(ts_int, timezone.utc).strftime("%Y-%m-%d")
        except Exception:
            pass
        return f"0000-00-{fallback_idx:06d}"

    for idx, tr in enumerate(closed_trades or []):
        tid = ("c", tr.get("id", idx))
        o_day = _day_key(tr.get("open_time"), idx)
        c_day = _day_key(tr.get("close_time") or tr.get("open_time"), idx)
        opens_by_day[o_day].append((tid, tr))
        closes_by_day[c_day].append((tid, tr))
        days_set.add(o_day)
        days_set.add(c_day)

    open_lookup = {}
    for idx, tr in enumerate(open_trades or []):
        tid = ("o", tr.get("id", idx))
        o_day = _day_key(tr.get("open_time"), 900000 + idx)
        opens_by_day[o_day].append((tid, tr))
        days_set.add(o_day)
        open_lookup[tid] = tr

    deployed = 0.0
    pos_map = {}

    def _settle_trade(tid, tr):
        nonlocal equity, deployed
        pos_notional = pos_map.pop(tid)
        deployed = max(0.0, deployed - pos_notional)
        entry = float(tr.get("entry_price") or 0.0)
        tp = float(tr.get("tp_price") or 0.0)
        sl = float(tr.get("sl_price") or 0.0)
        pnl_pct_val = float(tr.get("pnl_pct") or 0.0)
        side = str(tr.get("side") or "LONG").upper()
        is_short = side in ("SHORT", "SELL", "S")
        sl_dist = abs(entry - sl) / entry if (entry > 0 and sl > 0) else 0.07
        sl_dist = max(0.01, min(0.50, sl_dist))

        if pnl_pct_val != 0.0:
            ret_pct = pnl_pct_val / 100.0
        else:
            st = str(tr.get("status") or "").lower()
            if "tp" in st or "win" in st or "target" in st:
                ret_pct = ((entry - tp) / entry) if (is_short and tp > 0) else (((tp - entry) / entry) if tp > 0 else 0.0)
            elif "sl" in st or "loss" in st or "stop" in st:
                ret_pct = -sl_dist
            else:
                ret_pct = 0.0

        equity += pos_notional * ret_pct

    for day in sorted(days_set):
        # 1. Settle trades closing today that were already open from prior days
        same_day_closes = []
        for tid, tr in closes_by_day.get(day, []):
            if tid in pos_map:
                _settle_trade(tid, tr)
            else:
                same_day_closes.append((tid, tr))

        # 2. Allocate available buying power across today's new entries (strict concurrent cap)
        cands = opens_by_day.get(day, [])
        if cands and equity > 0:
            avail_bp = max(0.0, equity * lev - deployed)
            if avail_bp > 1e-6:
                desired = []
                for tid, tr in cands:
                    entry = float(tr.get("entry_price") or 0.0)
                    sl = float(tr.get("sl_price") or 0.0)
                    if entry <= 0:
                        continue
                    sl_dist = abs(entry - sl) / entry if sl > 0 else 0.07
                    sl_dist = max(0.01, min(0.50, sl_dist))
                    want = min(equity * lev, (equity * (r_pct / 100.0)) / sl_dist)
                    desired.append((tid, want))
                total_want = sum(w for _, w in desired)
                if total_want > 0:
                    scale = min(1.0, avail_bp / total_want)
                    for tid, want in desired:
                        alloc = want * scale
                        if alloc > 0:
                            pos_map[tid] = alloc
                            deployed += alloc

        # 3. Settle any trade that opened and closed on the same day
        for tid, tr in same_day_closes:
            if tid in pos_map:
                _settle_trade(tid, tr)

    realized_pct = round(((equity - starting_balance) / starting_balance) * 100.0, 2)

    unrealized_pnl = 0.0
    for tid, tr in open_lookup.items():
        alloc = pos_map.get(tid, 0.0)
        entry = float(tr.get("entry_price") or 0.0)
        current = float(tr.get("current_price") or entry)
        if alloc <= 0 or entry <= 0:
            continue
        side = str(tr.get("side") or "LONG").upper()
        is_short = side in ("SHORT", "SELL", "S")
        ret_pct = ((entry - current) / entry) if is_short else ((current - entry) / entry)
        unrealized_pnl += alloc * ret_pct

    unrealized_pct = round((unrealized_pnl / equity) * 100.0, 2) if equity > 0 else 0.0
    return realized_pct, unrealized_pct


def simulate_theoretical_portfolio(closed_trades, starting_balance=1000.0, risk_pct=2.0):
    """Replay closed TheoreticalTrades chronologically from $1,000 starting equity with strict 1x cash-account cap & compounding."""
    realized_pct, _ = simulate_theoretical_portfolio_detailed(
        closed_trades, open_trades=None, starting_balance=starting_balance, risk_pct=risk_pct, leverage=1.0
    )
    return realized_pct

def format_stats_for_risk(raw_data, target_risk=2.0):
    if not raw_data or "strategies" not in raw_data:
        return raw_data
    eff_risk = float(target_risk) if target_risk and float(target_risk) > 0 else 2.0
    scale = eff_risk / 2.0
    scaled_strategies = []
    for s in raw_data.get("strategies", []):
        sc = dict(s)
        closed_replay = sc.pop("_closed_replay", None)
        open_replay = sc.pop("_open_replay", None)
        if isinstance(closed_replay, list) and len(closed_replay) > 0:
            realized_pct, unrealized_pct = simulate_theoretical_portfolio_detailed(
                closed_replay, open_trades=open_replay, starting_balance=1000.0, risk_pct=eff_risk, leverage=1.0
            )
            sc["realized_pct"] = realized_pct
            if isinstance(open_replay, list):
                sc["unrealized_pct"] = unrealized_pct
            else:
                base_unrealized = float(s.get("unrealized_pct") or 0.0)
                sc["unrealized_pct"] = round(base_unrealized * scale, 2)
        else:
            base_realized = float(s.get("realized_pct") or 0.0)
            sc["realized_pct"] = round(base_realized * scale, 2)
            base_unrealized = float(s.get("unrealized_pct") or 0.0)
            sc["unrealized_pct"] = round(base_unrealized * scale, 2)
        sc["risk_pct"] = eff_risk
        scaled_strategies.append(sc)
    return {
        "total_open": raw_data.get("total_open", 0),
        "strategies": scaled_strategies
    }

def get_free_stats_internal(bypass_cache=False, user_risk=2.0):
    global STATS_FREE_UPDATING
    cache_key = "stats_free_v3"
    now = time.time()
    
    cached_data = None
    has_cache = False
    is_expired = True
    
    with RESPONSE_CACHE_LOCK:
        if cache_key in RESPONSE_CACHE:
            expiry, cached_data = RESPONSE_CACHE[cache_key]
            has_cache = True
            is_expired = bypass_cache or (now >= expiry)
            
    if has_cache and not bypass_cache:
        if is_expired:
            with STATS_FREE_UPDATING_LOCK:
                if not STATS_FREE_UPDATING:
                    STATS_FREE_UPDATING = True
                    threading.Thread(target=_update_free_stats_cache).start()
        return format_stats_for_risk(cached_data, user_risk)

    if bypass_cache or not has_cache:
        fresh = _update_free_stats_cache()
        if fresh:
            return format_stats_for_risk(fresh, user_risk)
        if has_cache:
            return format_stats_for_risk(cached_data, user_risk)

    # Fallback placeholder only if DB/API computation failed completely
    disabled = database.get_disabled_strategies()
    strategy_names = [s for s in ["Sherpa Velocity Pullback"] if s not in disabled]
    fallback = {
        "total_open": 0,
        "strategies": [
            {
                "name": "AI Recommendations Autopilot",
                "win_rate": 63.0,
                "wins": 0,
                "losses": 0,
                "realized_pct": 0.0,
                "unrealized_pct": 0.0,
                "active_count": 0,
                "active_trades": [],
                "risk_pct": 2.0
            }
        ] + [{"name": s, "win_rate": 0.0, "wins": 0, "losses": 0, "realized_pct": 0.0, "unrealized_pct": 0.0, "active_count": 0, "active_trades": [], "risk_pct": 2.0} for s in strategy_names]
    }
    return format_stats_for_risk(fallback, user_risk)

def get_active_signals_internal(bypass_cache=False):
    global SIGNALS_ACTIVE_UPDATING
    cache_key = "signals_active"
    legacy_strats = {"Mean Reversion Scalper", "Valkyrie Elite Scalper"}

    # Single lock-free cache check (never call DB while holding RESPONSE_CACHE_LOCK)
    _, cached_data, is_fresh = RESPONSE_CACHE.get_with_stale(cache_key)
    if not bypass_cache and cached_data is not None and is_fresh:
        disabled = database.get_disabled_strategies()
        return [s for s in cached_data if s.get("strategy") not in disabled and s.get("strategy") not in legacy_strats]

    # Cache is empty, expired, or force refresh requested. Trigger background update if not running.
    with SIGNALS_ACTIVE_UPDATING_LOCK:
        if not SIGNALS_ACTIVE_UPDATING:
            SIGNALS_ACTIVE_UPDATING = True
            threading.Thread(target=_update_active_signals_cache, daemon=True).start()

    # If the cache had expired data, return it immediately while it refreshes in the background
    if cached_data is not None:
        disabled = database.get_disabled_strategies()
        return [s for s in cached_data if s.get("strategy") not in disabled and s.get("strategy") not in legacy_strats]

    # Fallback query if no cache exists
    with database.db_session() as conn:
        c = conn.cursor()
        c.execute("SELECT id, symbol, strategy, side, entry_price, tp_price, sl_price, open_time, status FROM TheoreticalTrades WHERE status = 'open' AND strategy = 'Sherpa Velocity Pullback' ORDER BY open_time DESC")
        rows = c.fetchall()
        signals = []
        for r in rows:
            signals.append({
                "id": r[0], "symbol": r[1], "strategy": r[2], "side": r[3],
                "entry_price": r[4], "tp_price": r[5], "sl_price": r[6],
                "open_time": r[7], "status": r[8]
            })
    return signals

def get_balance_history_internal(user_id, bypass_cache=False):
    cache_key = ("balance_history", user_id)
    now = time.time()
    if not bypass_cache:
        _, cached_hist, is_fresh = RESPONSE_CACHE.get_with_stale(cache_key)
        if cached_hist is not None:
            if is_fresh:
                return cached_hist
            def _bg_refresh_hist(uid=user_id, ckey=cache_key):
                try:
                    get_balance_history_internal(uid, bypass_cache=True)
                except Exception as e:
                    logger.debug(f"Background balance_history refresh error: {e}")
                finally:
                    with _BAL_HIST_UPDATING_LOCK:
                        _BAL_HIST_UPDATING.discard(ckey)
            with _BAL_HIST_UPDATING_LOCK:
                if cache_key not in _BAL_HIST_UPDATING:
                    _BAL_HIST_UPDATING.add(cache_key)
                    threading.Thread(target=_bg_refresh_hist, daemon=True).start()
            return cached_hist

    with database.db_session() as conn:
        c = conn.cursor()
        c.execute('SELECT timestamp, encrypted_stock_balance FROM PortfolioBalanceHistory WHERE user_id = ? ORDER BY timestamp ASC', (user_id,))
        rows = c.fetchall()
        
    history = []
    for r in rows:
        try:
            stock = float(database.decrypt(r[1])) if r[1] else 0
        except Exception:
            stock = 0
            
        history.append({
            "timestamp": r[0],
            "crypto": 0,
            "stock": stock
        })

    RESPONSE_CACHE[cache_key] = (now + 900, history)
    return history

@trades_bp.route('/api/user/dashboard-summary', methods=['GET'])
@require_auth
def get_dashboard_summary():
    user = g.user
    bypass_cache = request.args.get("bypass_cache", "false").lower() == "true"
    user_risk = float(user.get("stock_risk_pct") or 2.0)
    tg_user = _get_telegram_user(user)
    has_alpaca = bool(
        (user.get("alpaca_api_key") and user.get("alpaca_api_secret"))
        or (tg_user and tg_user.get("alpaca_api_key") and tg_user.get("alpaca_api_secret"))
    )

    # Execute only necessary US Equities I/O calls concurrently:
    # - Derive stock_balance directly from stock_stats (avoids duplicate Alpaca /v2/account call)
    # - Skip free_stats when user already has Alpaca linked (WebUsers OR Telegram Users)
    f_stock_stats = THREAD_POOL.submit(get_stats_internal, user, 'stock', bypass_cache)
    f_bal_hist = THREAD_POOL.submit(get_balance_history_internal, user["id"], bypass_cache)
    f_active_sigs = THREAD_POOL.submit(get_active_signals_internal, bypass_cache)
    f_free_stats = None if has_alpaca else THREAD_POOL.submit(get_free_stats_internal, bypass_cache, user_risk)

    stock_stats_res = f_stock_stats.result()
    stock_bal_val = float((stock_stats_res.get("stock") or {}).get("portfolio_value", 0.0))

    return jsonify({
        "crypto_balance": {"crypto_balance": 0.0, "total_balance": 0.0},
        "stock_balance": {
            "crypto_balance": 0.0,
            "stock_balance": stock_bal_val,
            "total_balance": stock_bal_val
        },
        "crypto_stats": {"crypto": {"portfolio_value": 0.0, "overall_pnl": 0.0, "overall_pnl_pct": 0.0, "wins": 0, "losses": 0, "total_trades": 0, "win_rate": 0.0, "open_positions": 0, "unrealized_pnl": 0.0}},
        "stock_stats": stock_stats_res,
        "balance_history": f_bal_hist.result(),
        "free_stats": f_free_stats.result() if f_free_stats is not None else {"total_open": 0, "strategies": []},
        "active_signals": f_active_sigs.result()
    }), 200

@trades_bp.route('/api/trades/open', methods=['GET'])
@require_auth
def get_open_trades():
    user = g.user
    user_id = user["id"]
    segment = request.args.get("segment") # 'crypto' or 'stock'
    bypass_cache = request.args.get("bypass_cache", "false").lower() == "true"
    
    # Check cache BEFORE loading user credentials from DB!
    now = time.time()
    cache_key = ("open_trades", user_id, segment)
    db_has_open = bool(user.get("has_open_positions"))
    with RESPONSE_CACHE_LOCK:
        if not bypass_cache and cache_key in RESPONSE_CACHE:
            expiry, cached_data = RESPONSE_CACHE[cache_key]
            
            # Smart Cache Invalidation: db_has_open ONLY tracks crypto.
            if segment == 'stock':
                is_stale = False
            elif segment == 'crypto':
                cache_crypto_open = len(cached_data) > 0
                is_stale = db_has_open != cache_crypto_open
            else:
                cache_crypto_open = len([t for t in cached_data if t.get('type') == 'crypto']) > 0
                is_stale = db_has_open != cache_crypto_open
            
            if now < expiry and not is_stale:
                return jsonify(cached_data), 200

    open_positions = []
    tg_user = _get_telegram_user(user)
    
    # Merge credentials from both WebUsers and Telegram bot Users table
    merged_user = {}
    if user:
        merged_user.update(user)
    if tg_user:
        for k, v in tg_user.items():
            if v is not None and v != "":
                merged_user[k] = v
                
    db_has_open = bool(merged_user.get("has_open_positions"))

    # Determine the chat_id to use for Alpaca trade queries
    if tg_user:
        trade_chat_id = user["telegram_chat_id"]
    else:
        trade_chat_id = user["id"] + 1000000000
    
    # 1. Fetch live Alpaca Stock Trades
    alpaca_key = merged_user.get("alpaca_api_key")
    alpaca_secret = merged_user.get("alpaca_api_secret")
    
    if (not segment or segment == 'stock') and alpaca_key and alpaca_secret:
        def fetch_alpaca_open_trades():
            trades = []
            positions = database.make_alpaca_request(merged_user, "GET", "/v2/positions")
            if isinstance(positions, list) and positions:
                # Batch-load open DB metadata in a single session (avoids N+1 queries and unnecessary /v2/orders calls)
                active_meta = {}
                theo_meta = {}
                ai_rec_meta = {}
                try:
                    with database.db_session() as conn:
                        c = conn.cursor()
                        c.execute("SELECT symbol, tp_price, sl_price, open_time, strategy FROM AlpacaActiveTrades WHERE status = 'open'")
                        for row in c.fetchall():
                            if row[0] and row[0] not in active_meta:
                                active_meta[row[0]] = row
                        c.execute("SELECT symbol, tp_price, sl_price, open_time, strategy FROM TheoreticalTrades WHERE status = 'open' AND tp_price > 0 AND sl_price > 0")
                        for row in c.fetchall():
                            if row[0] and row[0] not in theo_meta:
                                theo_meta[row[0]] = row
                        pos_syms = list({str(p.get("symbol") or "").upper() for p in positions if p.get("symbol")})
                        if pos_syms:
                            placeholders = ",".join(["?"] * len(pos_syms))
                            c.execute(f"""
                                SELECT symbol, rationale, metrics_summary, estimated_timeframe, status, created_at
                                FROM AIRecommendations
                                WHERE LOWER(category) = 'stock' AND UPPER(symbol) IN ({placeholders})
                                ORDER BY CASE WHEN status = 'active' THEN 0 ELSE 1 END, created_at DESC
                            """, tuple(pos_syms))
                            for row in c.fetchall():
                                s_u = str(row[0] or "").upper()
                                if s_u and s_u not in ai_rec_meta:
                                    raw_rat = str(row[1] or "").strip()
                                    # Strip any internal close/rescan footer so the original AI thesis stays clean
                                    clean_rat = raw_rat.split("\n\n[")[0].strip()
                                    ai_rec_meta[s_u] = {
                                        "rationale": clean_rat,
                                        "metrics_summary": str(row[2] or "").strip(),
                                        "estimated_timeframe": str(row[3] or "").strip(),
                                    }
                except Exception as db_err:
                    print(f"Alpaca DB batch lookup error: {db_err}")

                # Only fetch /v2/orders if at least one position is missing open_time in local DB
                closed_orders_map = {}
                needs_order_lookup = any(
                    not (active_meta.get(p.get("symbol")) and active_meta[p.get("symbol")][3])
                    and not (theo_meta.get(p.get("symbol")) and theo_meta[p.get("symbol")][3])
                    for p in positions
                )
                if needs_order_lookup:
                    try:
                        recent_orders = database.make_alpaca_request(
                            merged_user,
                            "GET",
                            "/v2/orders",
                            params={"status": "closed", "limit": 50}
                        )
                        if isinstance(recent_orders, list):
                            for o in recent_orders:
                                sym = o.get("symbol")
                                if sym and sym not in closed_orders_map:
                                    closed_orders_map[sym] = o
                    except Exception as ord_err:
                        print(f"Error fetching recent closed orders for open_time lookup: {ord_err}")

                default_strat = merged_user.get("active_stock_strategy", "Sherpa Velocity Pullback")
                for p in positions:
                    sym = p.get("symbol")
                    tp_price = 0.0
                    sl_price = 0.0
                    open_time = 0
                    strategy = default_strat

                    row = active_meta.get(sym)
                    if row:
                        tp_price = float(row[1] or 0.0)
                        sl_price = float(row[2] or 0.0)
                        open_time = int(row[3] or 0)
                        strategy = row[4] or default_strat
                    else:
                        row_t = theo_meta.get(sym)
                        if row_t:
                            tp_price = float(row_t[1] or 0.0)
                            sl_price = float(row_t[2] or 0.0)
                            open_time = int(row_t[3] or 0)
                            strategy = row_t[4] or default_strat

                    if open_time == 0:
                        o = closed_orders_map.get(p.get("symbol"))
                        if o:
                            from datetime import datetime
                            dt_str = str(o.get("filled_at", ""))
                            if dt_str:
                                try:
                                    z_fixed = dt_str.replace("Z", "+00:00")
                                    open_time = int(datetime.fromisoformat(z_fixed).timestamp())
                                except Exception:
                                    try:
                                        cleaned = dt_str.split(".")[0].replace("Z", "").replace("T", " ")
                                        open_time = int(datetime.strptime(cleaned, "%Y-%m-%d %H:%M:%S").timestamp())
                                    except Exception:
                                        pass

                    qty_val = float(p.get("qty", 0))
                    mark_val = float(p.get("current_price", 0))
                    market_val = float(p.get("market_value") or (qty_val * mark_val))
                    strat_low = str(strategy or "").lower()
                    is_ai_pick = ("ai" in strat_low) or ("recommendation" in strat_low)
                    ai_info = ai_rec_meta.get(str(sym or "").upper()) if is_ai_pick else None
                    trades.append({
                        "id": p.get("asset_id", f"alpaca-{p.get('symbol')}"),
                        "type": "stock",
                        "symbol": p.get("symbol"),
                        "side": p.get("side", "long").upper(),
                        "qty": qty_val,
                        "entry_price": float(p.get("avg_entry_price", 0)),
                        "mark_price": mark_val,
                        "market_value": market_val,
                        "unrealized_pnl": float(p.get("unrealized_pl", 0)),
                        "roe": float(p.get("unrealized_plpc", 0)) * 100,
                        "tp_price": tp_price,
                        "sl_price": sl_price,
                        "open_time": open_time,
                        "strategy": strategy,
                        "source": "ai_pick" if is_ai_pick else "strategy",
                        "ai_rationale": ai_info["rationale"] if ai_info else "",
                        "ai_metrics_summary": ai_info["metrics_summary"] if ai_info else "",
                        "ai_timeframe": ai_info["estimated_timeframe"] if ai_info else "",
                    })
            return trades

        alpaca_open_trades = run_with_timeout(fetch_alpaca_open_trades, 6.0, [])
        open_positions.extend(alpaca_open_trades)
            
        # Add fallback for internal tracking
        try:
            tg_id = tg_user.get("telegram_chat_id") if tg_user else user.get("id")
            local_alpaca_trades = database.get_open_alpaca_trades_by_user(tg_id)
            for t in local_alpaca_trades:
                if not any(p.get("symbol") == t.get("symbol") for p in open_positions):
                    local_qty = float(t.get("qty", 0))
                    local_entry = float(t.get("entry_price", 0))
                    open_positions.append({
                        "id": f"local-{t.get('id')}",
                        "type": "stock",
                        "symbol": t.get("symbol"),
                        "side": "LONG",
                        "qty": local_qty,
                        "entry_price": local_entry,
                        "mark_price": local_entry,
                        "market_value": local_qty * local_entry,
                        "unrealized_pnl": 0.0,
                        "roe": 0.0,
                        "tp_price": float(t.get("tp_price", 0.0) or 0.0),
                        "sl_price": float(t.get("sl_price", 0.0) or 0.0),
                        "open_time": int(t.get("open_time", 0) or 0),
                        "strategy": merged_user.get("active_stock_strategy", "Sherpa Velocity Pullback")
                    })
        except Exception as e:
            print(f"Alpaca local fallback error: {e}")
        
    with RESPONSE_CACHE_LOCK:
        has_stock = len(open_positions) > 0
        ttl = 60 if is_us_market_open() else min(120, time_until_us_market_opens())
        RESPONSE_CACHE[cache_key] = (now + ttl, open_positions)
        
    return jsonify(open_positions), 200

@trades_bp.route('/api/trades/history', methods=['GET'])
@require_auth
def get_trades_history():
    user = g.user
    limit = int(request.args.get("limit", 10))
    bypass_cache = request.args.get("bypass_cache", "false").lower() == "true"
    tg_user = _get_telegram_user(user)
    
    if tg_user and user.get("telegram_chat_id"):
        trade_chat_id = int(user["telegram_chat_id"])
    else:
        trade_chat_id = int(user["id"]) + 1000000000
    
    history = []
    
    if not bypass_cache:
        # 1. Try the history_cache from the WebUsers table first
        raw_cache = user.get("history_cache")
        if not raw_cache:
            try:
                with database.db_session() as conn:
                    c = conn.cursor()
                    c.execute("SELECT history_cache FROM WebUsers WHERE id = ?", (user.get("id"),))
                    row = c.fetchone()
                    if row and row[0]:
                        raw_cache = row[0]
            except Exception as e:
                pass
                
        if raw_cache:
            try:
                cached = json.loads(raw_cache) if isinstance(raw_cache, str) else raw_cache
                for tr in cached:
                    is_stk = is_stock(tr.get("symbol", ""))
                    tr["type"] = "stock" if is_stk else "crypto"
                    
                    # Normalize PnL fields for frontend
                    tr["pnl_raw"] = float(tr.get("pnl_raw") or tr.get("net_pnl") or tr.get("realizedPnl") or 0)
                    tr["pnl_pct"] = float(tr.get("pnl_pct") or tr.get("roe_val") or tr.get("percentage") or 0)
                    if "close_time" not in tr and "timestamp" in tr:
                        tr["close_time"] = tr["timestamp"]
                    
                    history.append(tr)
            except Exception as e:
                pass

        # 2. Try the history_cache from the Telegram bot's Users table if empty
        if not history and tg_user:
            raw_cache_tg = tg_user.get("history_cache")
            
            if raw_cache_tg:
                try:
                    cached = json.loads(raw_cache_tg) if isinstance(raw_cache_tg, str) else raw_cache_tg
                    for tr in cached:
                        is_stk = is_stock(tr.get("symbol", ""))
                        tr["type"] = "stock" if is_stk else "crypto"
                        tr["pnl_raw"] = float(tr.get("pnl_raw") or tr.get("net_pnl") or tr.get("realizedPnl") or 0)
                        tr["pnl_pct"] = float(tr.get("pnl_pct") or tr.get("roe_val") or tr.get("percentage") or 0)
                        if "close_time" not in tr and "timestamp" in tr:
                            tr["close_time"] = tr["timestamp"]
                        history.append(tr)
                except Exception as e:
                    pass
            
            # Fallback: query the DB directly
            if not history:
                try:
                    with database.db_session() as conn:
                        c = conn.cursor()
                        c.execute("SELECT history_cache FROM Users WHERE telegram_chat_id = ?", (trade_chat_id,))
                        row = c.fetchone()
                        if row and row[0]:
                            cached = json.loads(row[0])
                            for tr in cached:
                                is_stk = is_stock(tr.get("symbol", ""))
                                tr["type"] = "stock" if is_stk else "crypto"
                                tr["pnl_raw"] = float(tr.get("pnl_raw") or tr.get("net_pnl") or tr.get("realizedPnl") or 0)
                                tr["pnl_pct"] = float(tr.get("pnl_pct") or tr.get("roe_val") or tr.get("percentage") or 0)
                                if "close_time" not in tr and "timestamp" in tr:
                                    tr["close_time"] = tr["timestamp"]
                                history.append(tr)
                except Exception as e:
                    pass
        
    # Fallback: fetch directly from CCXT
    if not history or bypass_cache:
        # Merge credentials
        merged_user = {}
        if user:
            merged_user.update(user)
        if tg_user:
            for k, v in tg_user.items():
                if v is not None and v != "":
                    merged_user[k] = v
                    
        crypto_api_key = merged_user.get("api_key")
        crypto_api_secret = merged_user.get("api_secret")
        crypto_exchange_id = merged_user.get("exchange_id", "blofin")
        
        if crypto_api_key and crypto_api_secret:
            try:
                import ccxt.async_support as ccxt_async
                import live_bot_multi
                
                async def fetch_my_trades_async():
                    client = database.get_exchange_client(merged_user, is_async=True)
                    client.timeout = 10000
                    try:
                        await client.load_markets()
                        
                        # Filter to only the user's enabled symbols if defined
                        enabled_symbols = []
                        user_symbols_raw = (tg_user or {}).get("enabled_symbols") or user.get("enabled_symbols")
                        if user_symbols_raw:
                            if isinstance(user_symbols_raw, list):
                                enabled_symbols = user_symbols_raw
                            else:
                                enabled_symbols = str(user_symbols_raw).split(",")
                        
                        symbols_to_check = [sym for sym in live_bot_multi.SYMBOLS if sym.split("/")[0] in enabled_symbols]
                        if not symbols_to_check:
                            symbols_to_check = live_bot_multi.SYMBOLS
                            
                        sem = asyncio.Semaphore(2) # rate limit protection
                        
                        if crypto_exchange_id == 'coinbase':
                            # Coinbase: fetch all fills then pair buy->sell as a round-trip trade.
                            # Coinbase uses 'buy' for opening a long and 'sell' for closing it.
                            # process_exchange_trades_for_symbol doesn't handle this correctly because
                            # Coinbase fills don't have positionSide in info.
                            since = int((time.time() - 90 * 86400) * 1000) # 90 days ago
                            all_fills = await client.fetch_my_trades(None, since=since, limit=500)
                            # print(f"[DEBUG] Coinbase FIFO: Fetched {len(all_fills)} fills total from the last 90 days.", flush=True)
                            # Build a map from Coinbase market base -> canonical symbol name
                            base_to_sym = {sym.split('/')[0].upper(): sym for sym in symbols_to_check}
                            # Group fills by their exact exchange symbol (e.g. 'ETH/USD:USD-301220')
                            fills_by_sym = {}
                            for fill in all_fills:
                                t_sym = fill.get('symbol', '')
                                if not t_sym or ':' not in t_sym:  # skip spot fills
                                    continue
                                trade_base = t_sym.split('/')[0].upper()
                                canonical_sym = base_to_sym.get(trade_base)
                                if not canonical_sym:
                                    continue
                                fills_by_sym.setdefault(t_sym, {"canonical": canonical_sym, "fills": []})
                                fills_by_sym[t_sym]["fills"].append(fill)
                            
                            results = []
                            for exch_sym, grp in fills_by_sym.items():
                                canonical_sym = grp["canonical"]
                                # Sort fills by timestamp ascending
                                sorted_fills = sorted(grp["fills"], key=lambda x: x.get('timestamp', 0))
                                # print(f"[DEBUG] Coinbase FIFO: Processing {len(sorted_fills)} fills for symbol {exch_sym} (canonical={canonical_sym})", flush=True)
                                buy_stack = []  # stack for longs
                                sell_stack = [] # stack for shorts
                                
                                contract_size = 1.0
                                try:
                                    market = client.market(exch_sym)
                                    contract_size = float(market.get('contractSize', 1.0))
                                except:
                                    pass
                                    
                                for fill in sorted_fills:
                                    side = str(fill.get('side', '')).lower()
                                    qty = float(fill.get('amount') or fill.get('filled') or 0)
                                    price = float(fill.get('price') or 0)
                                    fee = float((fill.get('fee') or {}).get('cost') or 0)
                                    ts = fill.get('timestamp', 0)
                                    
                                    if side == 'buy':
                                        while qty > 0 and sell_stack:
                                            opener = sell_stack[0]
                                            closed_qty = min(opener['qty'], qty)
                                            gross_pnl = (opener['price'] - price) * closed_qty * contract_size
                                            opener_fee_share = opener['fee'] * (closed_qty / opener['qty'])
                                            opener['fee'] -= opener_fee_share
                                            fill_fee_share = fee * (closed_qty / qty)
                                            total_fee = opener_fee_share + fill_fee_share
                                            net_pnl = gross_pnl - total_fee
                                            
                                            initial_margin = (opener['price'] * closed_qty * contract_size) / 20
                                            roe_val = (net_pnl / initial_margin) * 100 if initial_margin > 0 else 0
                                            
                                            results.append({
                                                "type": "crypto",
                                                "symbol": canonical_sym,
                                                "side": "s",
                                                "timestamp": ts,
                                                "net_pnl": net_pnl,
                                                "price": price,
                                                "roe_val": roe_val,
                                                "entry_price": opener['price'],
                                                "close_price": price,
                                            })
                                            
                                            opener['qty'] -= closed_qty
                                            qty -= closed_qty
                                            if opener['qty'] <= 0:
                                                sell_stack.pop(0)
                                        if qty > 0:
                                            buy_stack.append({'qty': qty, 'price': price, 'fee': fee, 'ts': ts})
                                            
                                    elif side == 'sell':
                                        while qty > 0 and buy_stack:
                                            opener = buy_stack[0]
                                            closed_qty = min(opener['qty'], qty)
                                            gross_pnl = (price - opener['price']) * closed_qty * contract_size
                                            opener_fee_share = opener['fee'] * (closed_qty / opener['qty'])
                                            opener['fee'] -= opener_fee_share
                                            fill_fee_share = fee * (closed_qty / qty)
                                            total_fee = opener_fee_share + fill_fee_share
                                            net_pnl = gross_pnl - total_fee
                                            
                                            initial_margin = (opener['price'] * closed_qty * contract_size) / 20
                                            roe_val = (net_pnl / initial_margin) * 100 if initial_margin > 0 else 0
                                            
                                            results.append({
                                                "type": "crypto",
                                                "symbol": canonical_sym,
                                                "side": "l",
                                                "timestamp": ts,
                                                "net_pnl": net_pnl,
                                                "price": price,
                                                "roe_val": roe_val,
                                                "entry_price": opener['price'],
                                                "close_price": price,
                                            })
                                            
                                            opener['qty'] -= closed_qty
                                            qty -= closed_qty
                                            if opener['qty'] <= 0:
                                                buy_stack.pop(0)
                                        if qty > 0:
                                            sell_stack.append({'qty': qty, 'price': price, 'fee': fee, 'ts': ts})
                            return results
                        else:
                            async def fetch_sym_history(sym):
                                try:
                                    norm_sym = database.normalize_symbol(sym, crypto_exchange_id, client=client)
                                    if norm_sym not in client.markets:
                                        return []
                                    since = int((time.time() - 90 * 86400) * 1000) # 90 days ago
                                    async with sem:
                                        await asyncio.sleep(0.1) # tiny throttle delay to respect rate limits
                                        trades = await client.fetch_my_trades(norm_sym, since=since, limit=50)
                                    processed = database.process_exchange_trades_for_symbol(trades, crypto_exchange_id)
                                    results = []
                                    for p in processed:
                                        t = p["trade"]
                                        qty = float(t.get('amount') or t.get('filled') or 0)
                                        price = float(t.get('price') or 0)
                                        contract_size = 1.0
                                        try:
                                            market = client.market(norm_sym)
                                            contract_size = float(market.get('contractSize', 1.0))
                                        except:
                                            pass
                                        initial_margin = (price * qty * contract_size) / 20
                                        roe_val = (p["net_pnl"] / initial_margin) * 100 if initial_margin > 0 else 0
                                        results.append({
                                            "type": "crypto",
                                            "symbol": sym,
                                            "side": "l" if str(t.get('side')).lower() == 'sell' else "s",
                                            "timestamp": t.get('timestamp', 0),
                                            "net_pnl": p["net_pnl"],
                                            "price": price,
                                            "roe_val": roe_val,
                                            "entry_price": price,
                                            "close_price": price
                                        })
                                    return results
                                except Exception as e:
                                    # print(f"[DEBUG] fetch_sym_history error for {sym}: {e}", flush=True)
                                    import traceback
                                    traceback.print_exc()
                                    return []
                            
                            all_results = await asyncio.gather(*(fetch_sym_history(sym) for sym in symbols_to_check))
                            return [item for sublist in all_results for item in sublist]
                    finally:
                        await client.close()

                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    ccxt_trades = loop.run_until_complete(fetch_my_trades_async())
                    history.extend(ccxt_trades)
                    
                    if ccxt_trades:
                        try:
                            last_50 = sorted(ccxt_trades, key=lambda x: x.get('timestamp', 0), reverse=True)[:50]
                            if tg_user:
                                database.set_history_cache(trade_chat_id, last_50)
                            else:
                                database.set_history_cache(None, last_50, web_user_id=user.get('id'))
                        except Exception as cache_err:
                            pass
                finally:
                    loop.close()
            except Exception as e:
                # print(f"[DEBUG] get_trades_history outer exception: {e}", flush=True)
                import traceback
                traceback.print_exc()
                futures_type = (tg_user.get("bingx_futures_type") if tg_user else None) or user.get("bingx_futures_type", "standard")
                type_desc = f" ({futures_type} Futures)" if crypto_exchange_id == 'bingx' else ""
            
    # 2. Fetch stock history
    try:
        alpaca_history = database.get_closed_alpaca_trades_by_user(trade_chat_id, limit)
        
        # Merge credentials from WebUsers and Telegram Users to ensure we have correct keys & endpoint
        merged_user = {}
        if user:
            merged_user.update(user)
        if tg_user:
            for k, v in tg_user.items():
                if v is not None and v != "":
                    merged_user[k] = v
                    
        if not alpaca_history and (merged_user.get("alpaca_api_key") and merged_user.get("alpaca_api_secret")):
            try:
                orders = database.make_alpaca_request(merged_user, "GET", "/v2/orders", params={"status": "closed", "limit": 40})
                if isinstance(orders, list):
                    for o in orders:
                        qty = float(o.get("filled_qty", 0) or 0)
                        if qty > 0 and o.get("side") == "sell":
                            price = float(o.get("filled_avg_price", 0))
                            entry = price * 0.95
                            for prev in orders:
                                if prev["symbol"] == o["symbol"] and prev["side"] == "buy":
                                    entry = float(prev.get("filled_avg_price", price))
                                    break
                            pnl_raw = (price - entry) * qty
                            pnl_pct = ((price - entry) / entry) * 100 if entry > 0 else 0
                            try:
                                from datetime import datetime
                                dt_str = str(o.get("filled_at", "")).split(".")[0].replace("Z", "")
                                ts = int(datetime.strptime(dt_str, "%Y-%m-%dT%H:%M:%S").timestamp() * 1000) if dt_str else 0
                            except: ts = 0
                            alpaca_history.append({
                                "symbol": o.get("symbol", ""),
                                "close_timestamp": ts,
                                "pnl_raw": pnl_raw,
                                "pnl_pct": pnl_pct,
                                "close_price": price,
                                "entry_price": entry
                            })
            except Exception as e:
                pass
                        
        for tr in alpaca_history:
            if not any(h.get("symbol") == tr.get("symbol") and h.get("timestamp") == tr.get("close_timestamp", 0) for h in history):
                tr["type"] = "stock"
                tr["net_pnl"] = tr.get("pnl_raw", 0)
                tr["mark_price"] = tr.get("close_price", tr.get("entry_price", 0))
                tr["side"] = "LONG"
                tr["timestamp"] = tr.get("close_timestamp", tr.get("close_time", 0))
                history.append(tr)
    except Exception as e:
        pass
        
    # Sort history by timestamp descending
    history.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
    
    return jsonify(history), 200

def _close_alpaca_position_sync(user, tg_user, chat_id, symbol):
    """
    Lightweight, synchronous Alpaca position close for POST /api/trades/close.
    Avoids importing bot.handlers.trading (ccxt/telegram/matplotlib) inside Gunicorn workers.
    """
    sym = str(symbol or "").upper().strip()
    if not sym:
        return False, "Symbol required."

    merged = {}
    if user:
        merged.update(user)
    if tg_user:
        for k, v in tg_user.items():
            if v is not None and v != "":
                merged[k] = v

    if not merged.get("alpaca_api_key") or not merged.get("alpaca_api_secret"):
        return False, "Alpaca API keys are missing. Please connect your Alpaca account in Settings."

    # Fetch live position first to get accurate entry price & qty
    live_entry = 0.0
    live_qty = 0.0
    live_price = 0.0
    try:
        pos = database.make_alpaca_request(merged, "GET", f"/v2/positions/{sym}")
        if isinstance(pos, dict):
            live_entry = float(pos.get("avg_entry_price") or 0)
            live_qty = float(pos.get("qty") or 0)
            live_price = float(pos.get("current_price") or 0)
    except Exception as pos_err:
        err_l = str(pos_err).lower()
        if "404" in err_l or "position does not exist" in err_l:
            # Already closed on Alpaca — reconcile any open local DB rows cleanly
            open_rows = database.get_open_alpaca_trades_by_user(chat_id, web_user_id=user.get("id"))
            for tr in open_rows:
                if str(tr.get("symbol") or "").upper() == sym:
                    ep = float(tr.get("entry_price") or 0)
                    database.close_alpaca_trade(tr["id"], int(time.time() * 1000), ep, 0.0, 0.0)
            return True, f"Position {sym} was already closed on Alpaca; local tracking synced."

    # Liquidate position via DELETE /v2/positions/{sym}?cancel_orders=true so open orders don't block liquidation
    close_res = database.make_alpaca_request(merged, "DELETE", f"/v2/positions/{sym}", params={"cancel_orders": "true"})
    actual_exit = live_price
    actual_qty = live_qty
    order_id = None
    order_status = ""
    if isinstance(close_res, dict):
        fill_p = float(close_res.get("filled_avg_price") or 0)
        fill_q = float(close_res.get("filled_qty") or 0)
        order_id = close_res.get("id")
        order_status = str(close_res.get("status") or "").lower()
        if fill_p > 0:
            actual_exit = fill_p
        if fill_q > 0:
            actual_qty = fill_q

    # Verify if order is queued (e.g., market closed) vs filled
    queued_statuses = {"accepted", "pending_new", "new", "accepted_for_bidding"}
    is_queued = order_status in queued_statuses and (not isinstance(close_res, dict) or float(close_res.get("filled_qty") or 0) <= 0)

    now_ms = int(time.time() * 1000)
    open_rows = database.get_open_alpaca_trades_by_user(chat_id, web_user_id=user.get("id"))
    matched = [tr for tr in open_rows if str(tr.get("symbol") or "").upper() == sym]
    for tr in matched:
        ep = live_entry or float(tr.get("entry_price") or 0)
        q = actual_qty or float(tr.get("qty") or 0)
        exit_p = actual_exit or ep
        pnl_raw = (exit_p - ep) * q if ep > 0 else 0.0
        pnl_pct = ((exit_p - ep) / ep) * 100 if ep > 0 else 0.0
        database.close_alpaca_trade(tr["id"], now_ms, exit_p, pnl_raw, pnl_pct)

    # Background fill-price sync if Alpaca hasn't populated filled_avg_price yet (0ms added to HTTP response)
    if order_id and matched and (not isinstance(close_res, dict) or float(close_res.get("filled_avg_price") or 0) <= 0):
        matched_ids = [(tr["id"], live_entry or float(tr.get("entry_price") or 0), actual_qty or float(tr.get("qty") or 0)) for tr in matched]
        def _sync_close_fill():
            try:
                time.sleep(1.0)
                polled = database.make_alpaca_request(merged, "GET", f"/v2/orders/{order_id}")
                if isinstance(polled, dict):
                    fp = float(polled.get("filled_avg_price") or 0)
                    fq = float(polled.get("filled_qty") or 0)
                    if fp > 0:
                        for tid, ep, q_fb in matched_ids:
                            q_use = fq if fq > 0 else q_fb
                            pr = (fp - ep) * q_use if ep > 0 else 0.0
                            pp = ((fp - ep) / ep) * 100 if ep > 0 else 0.0
                            database.close_alpaca_trade(tid, now_ms, fp, pr, pp)
            except Exception:
                pass
        THREAD_POOL.submit(_sync_close_fill)

    if is_queued:
        return True, f"Liquidation order for {sym} submitted to Alpaca (status: {order_status}). It will fill at market execution."

    return True, f"Closed {sym} position on Alpaca ({actual_qty} shares @ ${actual_exit:.2f})."


@trades_bp.route('/api/trades/close', methods=['POST'])
@require_auth
def close_trade():
    data = request.json or {}
    trade_id = data.get("id")
    symbol = data.get("symbol")
    
    if not trade_id:
        return jsonify({"error": "Trade ID required"}), 400
    if not symbol:
        return jsonify({"error": "Symbol required"}), 400
        
    user = g.user
    tg_user = _get_telegram_user(user)
    if tg_user:
        chat_id = user["telegram_chat_id"]
    else:
        chat_id = user["id"] + 1000000000
        
    try:
        success, msg = _close_alpaca_position_sync(user, tg_user, chat_id, symbol)
        
        if success:
            try:
                from web_api.cache import RESPONSE_CACHE
                RESPONSE_CACHE.clear_user_cache(user.get("id"))
                if chat_id:
                    RESPONSE_CACHE.clear_user_cache(chat_id)
            except Exception as ce:
                print(f"Error clearing cache on close_trade: {ce}")
            return jsonify({"message": msg}), 200
        else:
            return jsonify({"error": msg}), 400
    except Exception as e:
        user_info = f"Web User: {user.get('id')} ({user.get('email', 'None')}), TG: {chat_id}"
        from utils_error import send_telegram_alert
        send_telegram_alert(f"Trade Close Error [{user_info}]", e)
        return jsonify({"error": f"Failed to execute exchange order: {str(e)}"}), 500

@trades_bp.route('/api/trades/panic', methods=['POST'])
@require_auth
def panic_close():
    """Liquidate all open Alpaca positions and cancel all open orders."""
    user = g.user
    tg_user = _get_telegram_user(user)
    merged = _get_merged_alpaca_user(user, tg_user)
    if not merged.get("alpaca_api_key") or not merged.get("alpaca_api_secret"):
        return jsonify({"error": "No Alpaca API keys configured."}), 400

    chat_id = user["telegram_chat_id"] if tg_user else (user["id"] + 1000000000)
    try:
        res = database.make_alpaca_request(merged, "DELETE", "/v2/positions", params={"cancel_orders": "true"})
        from web_api.cache import RESPONSE_CACHE
        RESPONSE_CACHE.clear_user_cache(user.get("id"))
        if chat_id:
            RESPONSE_CACHE.clear_user_cache(chat_id)
        return jsonify({"message": "Liquidation orders submitted to Alpaca for all open positions.", "result": res}), 200
    except Exception as e:
        return jsonify({"error": f"Alpaca panic liquidation failed: {str(e)}"}), 500

@trades_bp.route('/api/charts/<filename>', methods=['GET'])
def get_chart(filename):
    from flask import send_from_directory
    results_dir = os.path.join(os.getcwd(), "results")
    safe_name = os.path.basename(filename)
    filepath = os.path.join(results_dir, safe_name)
    if safe_name == filename and os.path.isfile(filepath):
        ext = safe_name.rsplit('.', 1)[-1].lower()
        mimetype = 'image/webp' if ext == 'webp' else 'image/png'
        return send_from_directory(results_dir, safe_name, mimetype=mimetype)
        
    import base64
    pixel = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=")
    response = make_response(pixel)
    response.headers.set('Content-Type', 'image/png')
    return response

@trades_bp.route('/api/backtest/run', methods=['POST'])
@require_auth
def run_backtest():
    import pandas as pd
    import numpy as np
    data = request.json or {}
    strategy = data.get("strategy", "Mean Reversion Scalper")
    capital = float(data.get("capital", 10000.0))
    risk_pct = float(data.get("risk_pct", 2.0))
    period_str = data.get("period", "Last 1 Year")
    
    years = 1
    if "3 Years" in period_str:
        years = 3
    elif "5 Years" in period_str:
        years = 5
        
    from datetime import datetime, timedelta
    end_dt = datetime.now()
    start_dt = end_dt - timedelta(days=years*365)
    
    user = g.user
    user_id = user.get("email") or str(user.get("id"))
    
    try:
        cache_path = "data/precalculated_trades.json"
        if not os.path.exists(cache_path):
            return jsonify({"error": "Precalculated trades cache file not found."}), 500
            
        with open(cache_path, "r") as f:
            all_trades = json.load(f)
            
        strategy_trades = [t for t in all_trades if t["strategy"] == strategy]
        
        # Support running backtest for custom AI strategies
        if not strategy_trades:
            with database.db_session() as conn:
                c = conn.cursor()
                c.execute("SELECT strategy_config, asset_type, timeframe FROM UserStrategies WHERE name = ? AND (user_id = ? OR sharing_status = 'approved')", (strategy, g.user["id"]))
                custom_row = c.fetchone()
                
            if custom_row and custom_row[0]:
                custom_cfg = json.loads(custom_row[0])
                asset_type = custom_row[1] or custom_cfg.get("asset_type", "crypto")
                timeframe = custom_row[2] or custom_cfg.get("timeframe", "1h")
                
                from web_api.routes_custom_strategies import load_historical_data
                from custom_strategy_interpreter import CustomStrategyInterpreter, run_combined_backtest
                
                data_dict = load_historical_data(asset_type=asset_type, timeframe=timeframe)
                interpreter = CustomStrategyInterpreter(custom_cfg)
                
                res = run_combined_backtest(
                    data_dict,
                    interpreter,
                    risk_pct=risk_pct / 100.0,
                    initial_cash=capital,
                    leverage=20.0 if asset_type == "crypto" else 1.6
                )
                
                metrics = res.get("metrics", {})
                pnl_pct = float(metrics.get("pnl_pct", 0.0))
                win_rate = float(metrics.get("win_rate", 0.0))
                total_trades = int(metrics.get("total_trades", 0))
                max_dd = float(metrics.get("max_dd_pct", 0.0))
                profit_factor = float(metrics.get("profit_factor", 1.0))
                net_pnl = capital * (pnl_pct / 100.0)
                
                # Generate equity curve chart URI
                eq_list = res.get("equity_curve") or []
                img_base64 = ""
                if eq_list:
                    df_eq = pd.DataFrame(eq_list)
                    if "date" in df_eq.columns:
                        df_eq["date"] = pd.to_datetime(df_eq["date"])
                        df_eq = df_eq.set_index("date")
                        
                    from matplotlib.figure import Figure
                    fig = Figure(figsize=(8, 4), facecolor="#0B0E14")
                    ax = fig.add_subplot(111)
                    ax.set_facecolor("#0B0E14")
                    ax.plot(df_eq.index, df_eq["equity"], color="#00E5FF", linewidth=1.5)
                    ax.set_title(f"{strategy} - Equity Curve", color="white", fontsize=10)
                    ax.tick_params(colors="gray")
                    for spine in ax.spines.values():
                        spine.set_color("#2A2E39")
                    import io, base64
                    fig.tight_layout()
                    buf = io.BytesIO()
                    fig.savefig(buf, format="png", dpi=95, facecolor="#0B0E14")
                    buf.seek(0)
                    img_base64 = base64.b64encode(buf.read()).decode("utf-8")
                
                chart_data_uri = f"data:image/png;base64,{img_base64}" if img_base64 else ""

                return jsonify({
                    "status": "success",
                    "result": {
                        "strategy": strategy,
                        "win_rate": round(win_rate, 1),
                        "total_trades": total_trades,
                        "net_pnl": round(net_pnl, 2),
                        "pnl_pct": round(pnl_pct, 2),
                        "profit_factor": round(profit_factor, 2),
                        "max_drawdown": round(max_dd, 1),
                        "chart_url": chart_data_uri,
                        "risk_pct": risk_pct,
                        "capital": capital
                    }
                }), 200
            else:
                return jsonify({"error": f"No baseline trades found for strategy {strategy}."}), 400
            
        from datetime import datetime
        for t in strategy_trades:
            t["entry_dt"] = datetime.fromisoformat(t["entry_date"])
            t["exit_dt"] = datetime.fromisoformat(t["exit_date"])
            
        strategy_trades = [t for t in strategy_trades if t["entry_dt"] >= start_dt]
        strategy_trades.sort(key=lambda x: x["entry_dt"])
        
        events = []
        for idx, t in enumerate(strategy_trades):
            events.append({"type": "entry", "date": t["entry_dt"], "trade_idx": idx})
            events.append({"type": "exit", "date": t["exit_dt"], "trade_idx": idx})
            
        events.sort(key=lambda x: (x["date"], 0 if x["type"] == "exit" else 1))
        
        risk_decimal = risk_pct / 100.0
        is_crypto = strategy_trades[0]["type"] == "crypto"
        TAKER_FEE = 0.0006
        FEE_RATE = 0.0005 if not is_crypto else 0.001
        LEVERAGE = 20.0 if is_crypto else 1.6
        
        # Set default R:R
        rr_ratio = data.get("rr_ratio", 1.5)
        
        active_positions = {}
        equity_history = []
        drawdown_history = []
        wins = 0
        losses = 0
        max_equity = capital
        max_dd = 0.0
        
        if is_crypto:
            equity = capital
            for ev in events:
                t_idx = ev["trade_idx"]
                t = strategy_trades[t_idx]
                
                if ev["type"] == "entry":
                    risk_amt = equity * risk_decimal
                    size = min(risk_amt / t["sl_dist"], (equity * LEVERAGE) / t["entry_price"])
                    
                    active_positions[t_idx] = {
                        "size": size,
                        "risk_amt": risk_amt
                    }
                    equity -= t["entry_price"] * size * TAKER_FEE
                    
                elif ev["type"] == "exit":
                    pos = active_positions.pop(t_idx, None)
                    if pos:
                        size = pos["size"]
                        risk_amt = pos["risk_amt"]
                        pnl = risk_amt * t["rr_ratio"] if t["win"] else -risk_amt
                        exit_fee = t["exit_price"] * size * t["fee_rate"]
                        
                        equity += pnl - exit_fee
                        equity_history.append((ev["date"], equity))
                        
                        max_equity = max(max_equity, equity)
                        dd = (max_equity - equity) / max_equity * 100
                        max_dd = max(max_dd, dd)
                        drawdown_history.append((ev["date"], -dd))
                        
                        if t["win"]:
                            wins += 1
                        else:
                            losses += 1
        else:
            # Run the actual backtest directly from the database to get 100% exact results!
            from stock_backtester_daily import run_backtest, load_data_from_db
            data_dict = load_data_from_db()
            
            engine_strategy = "SuperTrend_Pullback"
            if strategy == "Sherpa Velocity Pullback":
                engine_strategy = "Velocity_Pullback"
                
            slippage_per_side_pct = data.get("slippage_pct")
            try:
                eff_fee_rate = float(slippage_per_side_pct) / 100.0 if slippage_per_side_pct is not None else 0.0005
                eff_fee_rate = max(0.0, min(0.02, eff_fee_rate))
            except (ValueError, TypeError):
                eff_fee_rate = 0.0005

            best_params = {
                "rsi_period": 4,
                "rsi_entry": 26,
                "rsi_exit": 75,
                "atr_sl_mult": 3.0,
                "trend_ema": "ema_200",
                "long_only": True,
                "mode": "LONG",
                "leverage": 1.0,
                "fee_rate": eff_fee_rate,  # 0.05% per side (0.10% RT) realistic market-open slippage ($0 commission)
                "rr_ratio": 1.6
            }
            if engine_strategy == "Velocity_Pullback":
                best_params["rsi_entry"] = 15
                best_params["rsi_exit"] = 70
                
            h_df, t_df, metrics = run_backtest(
                data_dict,
                engine_strategy,
                best_params,
                verbose=False,
                initial_cash=capital,
                pct_per_trade=risk_decimal,
                start_date=start_dt.strftime("%Y-%m-%d"),
                end_date=end_dt.strftime("%Y-%m-%d")
            )
            
            if not metrics:
                return jsonify({"error": "Backtest engine failed to execute trades. Starting balance or risk is too low, or no signals were generated."}), 400
            
            final_equity = metrics["final_equity"]
            pnl_pct = metrics["total_pnl_pct"]
            total_trades = metrics["total_trades"]
            win_rate = metrics["win_rate"]
            sharpe = metrics["sharpe_ratio"]
            max_dd = metrics["max_dd_pct"]
            
            df_eq = h_df[["equity"]]
            
            # Calculate drawdown curve for plot
            peak = h_df['equity'].cummax()
            df_dd = pd.DataFrame(-((peak - h_df['equity']) / peak * 100))
            df_dd.columns = ["drawdown"]
            
        if is_crypto:
            if not equity_history:
                return jsonify({"error": "Backtest engine failed to execute trades. Starting balance or risk is too low."}), 400
                
            df_eq = pd.DataFrame(equity_history, columns=["date", "equity"]).set_index("date")
            df_dd = pd.DataFrame(drawdown_history, columns=["date", "drawdown"]).set_index("date")
            
            final_equity = df_eq["equity"].iloc[-1]
            pnl_pct = (final_equity - capital) / capital * 100
            total_trades = wins + losses
            win_rate = (wins / total_trades * 100) if total_trades > 0 else 0.0
            
            daily_returns = df_eq["equity"].resample('D').last().pct_change(fill_method=None).dropna()
            if len(daily_returns) > 1:
                sharpe = (daily_returns.mean() / (daily_returns.std() + 1e-10)) * np.sqrt(365 if is_crypto else 252)
            else:
                sharpe = 0.0
            max_dd = round(abs(df_dd["drawdown"].min()), 1) if not df_dd.empty else 0.0
            
        from matplotlib.figure import Figure
        import matplotlib.gridspec as gridspec
        
        fig = Figure(figsize=(8, 6.5), facecolor="#0B0E14")
        gs = gridspec.GridSpec(2, 1, height_ratios=[3, 1])
        ax1 = fig.add_subplot(gs[0])
        ax2 = fig.add_subplot(gs[1])
        
        ax1.set_facecolor("#0B0E14")
        ax2.set_facecolor("#0B0E14")
        
        theme_color = "#00E5FF" if strategy == "Sherpa Velocity Pullback" else "cyan"
        ax1.plot(df_eq.index, df_eq["equity"], color=theme_color, linewidth=2)
        title_years = f"{years}-Year"
        ax1.set_title(f"Sherpa {title_years} Audit: {user_id}", color="white", fontsize=16, fontweight="bold", pad=15)
        ax1.tick_params(colors="white")
        ax1.grid(True, color="#3a4b5c", alpha=0.3, linestyle=":")
        
        ax1.text(0.02, 0.9, f"Sharpe: {sharpe:.2f}", transform=ax1.transAxes, color=theme_color, fontweight='bold', bbox=dict(facecolor='#0B0E14', alpha=0.8, edgecolor=theme_color))
        ax1.text(0.02, 0.05, f"Start: ${capital:,.2f}", transform=ax1.transAxes, color='white', fontweight='bold', bbox=dict(facecolor='#0B0E14', alpha=0.8, edgecolor='white'))
        ax1.text(0.98, 0.9, f"Final: ${final_equity:,.2f}", transform=ax1.transAxes, color='#39FF14' if final_equity >= capital else 'red', fontweight='bold', ha='right', bbox=dict(facecolor='#0B0E14', alpha=0.8, edgecolor='#39FF14' if final_equity >= capital else 'red'))
        
        ax2.fill_between(df_dd.index, df_dd["drawdown"], 0, color="red", alpha=0.15)
        ax2.plot(df_dd.index, df_dd["drawdown"], color="red", linewidth=0.8)
        ax2.tick_params(colors="white")
        ax2.set_facecolor("#0B0E14")
        ax2.set_title("Drawdown (%)", color="white", fontsize=10)
        ax2.set_ylabel("Drawdown (%)", color="white")
        ax2.set_ylim(-100, 5)
        ax2.grid(True, color="#3a4b5c", alpha=0.3, linestyle=":")
        
        if not df_dd.empty:
            max_dd_date = df_dd["drawdown"].idxmin()
            min_dd_val = df_dd["drawdown"].min()
            ax2.annotate(f"Peak DD: {abs(min_dd_val):.1f}%", 
                          xy=(max_dd_date, min_dd_val), 
                          xytext=(0, -25), 
                          textcoords="offset points", 
                          ha='center', 
                          color="white", 
                          fontweight='bold',
                          bbox=dict(facecolor='#0B0E14', alpha=0.8, edgecolor='red'),
                          arrowprops=dict(arrowstyle='->', color='red'))
                          
        fig.patch.set_facecolor("#0B0E14")
        import io
        import base64

        fig.tight_layout()
        
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=95, facecolor="#0B0E14")
        buf.seek(0)
        img_base64 = base64.b64encode(buf.read()).decode("utf-8")
        chart_data_uri = f"data:image/png;base64,{img_base64}"
        
        max_dd = round(abs(df_dd["drawdown"].min()), 1) if not df_dd.empty else 0.0

        return jsonify({
            "status": "success",
            "result": {
                "strategy": strategy,
                "win_rate": round(win_rate, 1),
                "total_trades": total_trades,
                "net_pnl": final_equity - capital,
                "pnl_pct": round(pnl_pct, 2),
                "profit_factor": round(sharpe, 2),
                "max_drawdown": max_dd,
                "chart_url": chart_data_uri,
                "risk_pct": risk_pct,
                "capital": capital
            }
        }), 200
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Backtest engine error: {str(e)}"}), 500

def _update_active_signals_cache():
    global SIGNALS_ACTIVE_UPDATING
    try:
        import sqlite3
        
        with database.db_session() as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM TheoreticalTrades WHERE status = 'open' AND strategy = 'Sherpa Velocity Pullback' ORDER BY open_time DESC LIMIT 50")
            rows = c.fetchall()
            signals = [dict(r) for r in rows]
        
        disabled = database.get_disabled_strategies()
        signals = [s for s in signals if s.get("strategy") not in disabled]
        
        try:
            sys_key = os.getenv("ALPACA_API_KEY") or utils_gcp.get_secret("ALPACA_API_KEY")
            sys_sec = os.getenv("ALPACA_API_SECRET") or utils_gcp.get_secret("ALPACA_API_SECRET")
            sys_user = {"alpaca_api_key": sys_key, "alpaca_api_secret": sys_sec}
        except Exception:
            sys_user = {}

        async def fetch_all_prices(sigs):
            import aiohttp
            stock_syms = [sig.get("symbol", "") for sig in sigs if sig.get("symbol")]
            def has_cache(sym):
                try:
                    with sqlite3.connect(STOCK_DB_PATH) as conn:
                        c = conn.cursor()
                        c.execute("SELECT 1 FROM StockDailyData WHERE symbol = ? LIMIT 1", (sym,))
                        return c.fetchone() is not None
                except Exception:
                    return False

            uncached_stocks = [s for s in stock_syms if not has_cache(s)]
            prices = {}

            async with aiohttp.ClientSession() as session:
                if stock_syms and sys_user.get("alpaca_api_key") and (is_us_market_open() or uncached_stocks):
                    try:
                        sym_str = ",".join(stock_syms)
                        url = f"https://data.alpaca.markets/v2/stocks/snapshots?symbols={sym_str}"
                        headers = {
                            "APCA-API-KEY-ID": sys_user.get("alpaca_api_key"),
                            "APCA-API-SECRET-KEY": sys_user.get("alpaca_api_secret")
                        }
                        async with session.get(url, headers=headers, timeout=10) as resp:
                            if resp.status == 200:
                                data = await resp.json()
                                for sym in stock_syms:
                                    if sym in data:
                                        snap = data[sym]
                                        if snap.get("latestTrade") and snap["latestTrade"].get("p"):
                                            prices[sym] = float(snap["latestTrade"]["p"])
                                        elif snap.get("dailyBar") and snap["dailyBar"].get("c"):
                                            prices[sym] = float(snap["dailyBar"]["c"])
                                        elif snap.get("prevDailyBar") and snap["prevDailyBar"].get("c"):
                                            prices[sym] = float(snap["prevDailyBar"]["c"])
                    except Exception as e:
                        print(f"Error fetching Alpaca snapshots: {e}")

            for sym in stock_syms:
                if sym not in prices:
                    if is_us_market_open() or not has_cache(sym):
                        try:
                            import yfinance as yf
                            ticker = yf.Ticker(sym)
                            info = ticker.fast_info
                            if 'lastPrice' in info and info['lastPrice'] is not None and not math.isnan(info['lastPrice']):
                                prices[sym] = float(info['lastPrice'])
                            else:
                                hist = ticker.history(period="1d")
                                if not hist.empty:
                                    prices[sym] = float(hist['Close'].iloc[-1])
                        except Exception as yf_err:
                            print(f"yfinance fallback failed for {sym}: {yf_err}")
                    
                    if sym not in prices:
                        try:
                            with sqlite3.connect(STOCK_DB_PATH) as conn2:
                                c2 = conn2.cursor()
                                c2.execute("SELECT close FROM StockDailyData WHERE symbol = ? ORDER BY date DESC LIMIT 1", (sym,))
                                row = c2.fetchone()
                                if row: prices[sym] = float(row[0])
                                else: prices[sym] = 0.0
                        except Exception as db_err:
                            print(f"Error reading fallback price for {sym} from daily cache: {db_err}")
                            prices[sym] = 0.0

            return [prices.get(sig.get("symbol", ""), 0.0) for sig in sigs]

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            current_prices = loop.run_until_complete(fetch_all_prices(signals))
        except Exception as e:
            print(f"Error in concurrent fetch: {e}")
            current_prices = [0.0] * len(signals)
        finally:
            loop.close()

        for idx, sig in enumerate(signals):
            sym = sig.get("symbol", "")
            entry = sig.get("entry_price", 0)
            side = str(sig.get("side", "LONG")).upper()
            is_long = side in ['BUY', 'LONG', 'L']
            pos_size = sig.get("position_size") or 1000

            current = current_prices[idx]
            if current <= 0 and sig.get("current_price"):
                current = float(sig.get("current_price"))

            if current > 0 and entry > 0:
                pnl_raw = current - entry if is_long else entry - current
                pnl_pct = (pnl_raw / entry) * 100
                pnl_val = pos_size * (pnl_pct / 100)
                
                sig["pnl_pct"] = pnl_pct
                sig["pnl_usdt"] = pnl_val
                sig["current_price"] = current
            else:
                sig["pnl_pct"] = 0.0
                sig["pnl_usdt"] = 0.0
                sig["current_price"] = entry
            
        cache_key = "signals_active"
        with RESPONSE_CACHE_LOCK:
            if is_us_market_open():
                ttl = 900
            else:
                ttl = time_until_us_market_opens()
            RESPONSE_CACHE[cache_key] = (time.time() + ttl, signals)
        return signals
    except Exception as e:
        import traceback
        print(f"[CACHE ERROR] Failed to update active signals cache: {e}")
        traceback.print_exc()
        return []
    finally:
        with SIGNALS_ACTIVE_UPDATING_LOCK:
            SIGNALS_ACTIVE_UPDATING = False

@trades_bp.route('/api/signals/active', methods=['GET'])
def get_active_signals():
    global SIGNALS_ACTIVE_UPDATING
    cache_key = "signals_active"
    now = time.time()
    legacy_strats = {"Mean Reversion Scalper", "Valkyrie Elite Scalper", "AI Recommendations Autopilot", "AI Recommendation"}
    
    force_refresh = request.args.get('force') == 'true'
    
    # Quick lock check: If we have cached active signals, return them
    if not force_refresh:
        with RESPONSE_CACHE_LOCK:
            if cache_key in RESPONSE_CACHE:
                expiry, cached_data = RESPONSE_CACHE[cache_key]
                if now < expiry:
                    disabled = database.get_disabled_strategies()
                    filtered_data = [s for s in cached_data if s.get("strategy") not in disabled and s.get("strategy") not in legacy_strats]
                    return jsonify(filtered_data), 200
                
    # Cache is empty, expired, or force refresh requested. Trigger background update if not running.
    with SIGNALS_ACTIVE_UPDATING_LOCK:
        is_updating = SIGNALS_ACTIVE_UPDATING
        if not is_updating:
            SIGNALS_ACTIVE_UPDATING = True
            threading.Thread(target=_update_active_signals_cache).start()
            is_updating = True
            
    if force_refresh:
        # Wait up to 5 seconds for the background thread to finish
        for _ in range(10):
            if not SIGNALS_ACTIVE_UPDATING:
                break
            time.sleep(0.5)
            
    # If the cache had expired data, return it immediately while it refreshes in the background
    with RESPONSE_CACHE_LOCK:
        if cache_key in RESPONSE_CACHE:
            expiry, cached_data = RESPONSE_CACHE[cache_key]
            disabled = database.get_disabled_strategies()
            filtered_data = [s for s in cached_data if s.get("strategy") not in disabled and s.get("strategy") not in legacy_strats]
            return jsonify(filtered_data), 200
            
    # Cache is completely empty. Fetch from DB
    try:
        with database.db_session() as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM TheoreticalTrades WHERE status = 'open' AND strategy = 'Sherpa Velocity Pullback' ORDER BY open_time DESC LIMIT 50")
            rows = c.fetchall()
            signals = [dict(r) for r in rows]
            disabled = database.get_disabled_strategies()
            signals = [s for s in signals if s.get("strategy") not in disabled and s.get("strategy") not in legacy_strats]
            for s in signals:
                s["pnl_pct"] = None
                s["pnl_usdt"] = None
    except Exception:
        signals = []
        
    with RESPONSE_CACHE_LOCK:
        if is_us_market_open():
            ttl = 900
        else:
            ttl = time_until_us_market_opens()
        RESPONSE_CACHE[cache_key] = (now + ttl, signals)
        
    return jsonify(signals), 200

@trades_bp.route('/api/signals/closed', methods=['GET'])
def get_closed_signals():
    cache_key = ("signals_closed", "global")
    now = time.time()
    expiry, cached_data = RESPONSE_CACHE.get(cache_key, (0, None))
    if cached_data is not None and now < expiry:
        return jsonify(cached_data), 200

    legacy_strats = {"Mean Reversion Scalper", "Valkyrie Elite Scalper", "AI Recommendations Autopilot", "AI Recommendation"}
    with database.db_session() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM TheoreticalTrades WHERE status != 'open' AND strategy = 'Sherpa Velocity Pullback' ORDER BY close_time DESC LIMIT 50")
        stock_rows = c.fetchall()
        
    signals = []
    for r in stock_rows:
        d = dict(r)
        if d.get("strategy") not in legacy_strats:
            signals.append(d)

    signals.sort(key=lambda x: x.get('close_time', 0), reverse=True)
    
    disabled = database.get_disabled_strategies()
    signals = [s for s in signals if s.get("strategy") not in disabled and s.get("strategy") not in legacy_strats]
    RESPONSE_CACHE[cache_key] = (now + 60, signals)
    return jsonify(signals), 200

def _update_free_stats_cache():
    global STATS_FREE_UPDATING
    try:
        import sqlite3
        disabled = database.get_disabled_strategies()
        strategy_names = [s for s in ["Sherpa Velocity Pullback"] if s not in disabled]
        open_sim_trades = [t for t in database.get_open_theoretical_trades() if t.get('strategy') == 'Sherpa Velocity Pullback']
        
        strategy_open_trades = {s: [] for s in strategy_names}
        for t in open_sim_trades:
            strat = t.get('strategy', '')
            if strat in strategy_open_trades:
                strategy_open_trades[strat].append(t)
                
        stock_syms = list(set([t['symbol'] for t in open_sim_trades if t.get('symbol')]))
        live_prices = {}
        
        if stock_syms:
            try:
                alpaca_key = utils_gcp.get_secret("ALPACA_API_KEY")
                alpaca_secret = utils_gcp.get_secret("ALPACA_API_SECRET")
                if alpaca_key and alpaca_secret:
                    headers = {"APCA-API-KEY-ID": alpaca_key, "APCA-API-SECRET-KEY": alpaca_secret}
                    sym_str = ",".join(stock_syms)
                    resp = requests.get(f"https://data.alpaca.markets/v2/stocks/snapshots?symbols={sym_str}", headers=headers, timeout=10)
                    if resp.status_code == 200:
                        for sym, snapshot in resp.json().items():
                            live_prices[sym] = snapshot.get('latestTrade', {}).get('p', 0.0)
            except Exception as e:
                print(f"Error fetching Alpaca prices: {e}")
                    
            for sym in stock_syms:
                if sym not in live_prices:
                    try:
                        with sqlite3.connect(STOCK_DB_PATH) as conn2:
                            c2 = conn2.cursor()
                            c2.execute("SELECT close FROM StockDailyData WHERE symbol = ? ORDER BY date DESC LIMIT 1", (sym,))
                            row = c2.fetchone()
                            if row:
                                live_prices[sym] = float(row[0])
                            else:
                                live_prices[sym] = 0.0
                    except Exception as db_err:
                        print(f"Error reading fallback price for {sym} from daily cache: {db_err}")
                        live_prices[sym] = 0.0
                
        stats_data = []
        starting_capital = 1000.0
        
        for name in strategy_names:
            s_stats = database.get_theoretical_stats_by_strategy(name)
            closed_replay = database.get_closed_theoretical_trades_for_replay(name)
            open_trades = strategy_open_trades[name]

            open_replay = []
            for t in open_trades:
                sym = t.get("symbol") or ""
                entry = float(t.get("entry_price") or 0.0)
                current = float(live_prices.get(sym, entry) or entry)
                open_replay.append({
                    "id": int(t.get("id") or 0),
                    "symbol": str(sym),
                    "entry_price": entry,
                    "sl_price": float(t.get("sl_price") or 0.0),
                    "side": str(t.get("side") or "LONG"),
                    "open_time": int(t.get("open_time") or 0),
                    "current_price": current,
                })

            if closed_replay:
                realized_pct, unrealized_pct = simulate_theoretical_portfolio_detailed(
                    closed_replay,
                    open_trades=open_replay,
                    starting_balance=starting_capital,
                    risk_pct=2.0,
                    leverage=1.0,
                )
            else:
                realized_pct = (s_stats['cumulative_pnl'] / starting_capital) * 100
                unrealized_pnl = 0.0
                for t in open_trades:
                    sym = t['symbol']
                    entry = t['entry_price']
                    pos_size = t['position_size']
                    side = str(t['side']).lower()
                    current = live_prices.get(sym, entry)

                    is_long = side in ['buy', 'long', 'l']
                    pnl_raw = current - entry if is_long else entry - current
                    pnl_val = pos_size * (pnl_raw / entry) if entry > 0 else 0.0
                    unrealized_pnl += pnl_val

                unrealized_pct = (unrealized_pnl / starting_capital) * 100

            stats_data.append({
                "name": name,
                "win_rate": s_stats['win_rate'],
                "wins": s_stats['wins'],
                "losses": s_stats['losses'],
                "realized_pct": realized_pct,
                "unrealized_pct": unrealized_pct,
                "active_count": len(open_trades),
                "active_trades": [],
                "_closed_replay": closed_replay,
                "_open_replay": open_replay,
            })

        total_active = sum(s["active_count"] for s in stats_data)
        response_data = {
            "total_open": total_active,
            "strategies": stats_data
        }
        
        cache_key = "stats_free_v3"
        with RESPONSE_CACHE_LOCK:
            RESPONSE_CACHE[cache_key] = (time.time() + 900, response_data)  # Cache for 15 minutes
        return response_data
    except Exception as e:
        import traceback
        print(f"[CACHE ERROR] Failed to update free stats cache: {e}")
        traceback.print_exc()
        return None
    finally:
        with STATS_FREE_UPDATING_LOCK:
            STATS_FREE_UPDATING = False

@trades_bp.route('/api/stats/free', methods=['GET'])
def get_free_stats():
    bypass_cache = request.args.get("bypass_cache", "false").lower() == "true"
    risk_param = request.args.get("risk")
    user_risk = None
    if risk_param:
        try:
            val = float(risk_param)
            if val > 0:
                user_risk = val
        except (ValueError, TypeError):
            pass

    if user_risk is None:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]
            try:
                from firebase_admin import auth as firebase_auth
                from web_api.db_web import get_web_user_by_email
                decoded_token = firebase_auth.verify_id_token(token)
                email = decoded_token.get("email")
                if email:
                    u = get_web_user_by_email(email)
                    if u and u.get("stock_risk_pct") is not None:
                        val = float(u["stock_risk_pct"])
                        if val > 0:
                            user_risk = val
            except Exception:
                pass

    if user_risk is None:
        user_risk = 2.0

    stats = get_free_stats_internal(bypass_cache=bypass_cache, user_risk=user_risk)
    return jsonify(stats), 200

@trades_bp.route('/api/share/card', methods=['GET'])
@require_auth
def share_card():
    import media_gen
    card_type = request.args.get("type", "stats") # stats, trade, signal
    user = g.user
    ref_id = user.get("telegram_chat_id") or user.get("id")
    ref_link = user.get("invite_link") or f"https://bot.metaversesherpa.io/login?ref={ref_id}"
    hide_dollars = user.get("hide_dollars", True)
    
    
    # Custom query parameters override for individual trade / signal sharing
    symbol = request.args.get("symbol")
    side = request.args.get("side", "LONG")
    
    try:
        roe = float(request.args.get("roe", 0.0))
        entry = float(request.args.get("entry", 0.0))
        mark = float(request.args.get("mark", 0.0))
        pnl_usdt = float(request.args.get("pnl_usdt", 0.0))
    except ValueError:
        return jsonify({"error": "Invalid numeric parameter"}), 400

    if card_type == "stats":
        tab = request.args.get("tab", "crypto") # crypto, stock, free
        
        if tab == "free":
            # Check for pre-computed query parameters first
            param_overall = request.args.get("overall_pnl_pct")
            param_daily = request.args.get("daily_pnl_pct")
            param_win_rate = request.args.get("win_rate")
            param_total = request.args.get("total_trades")
            strategy_name = request.args.get("strategy")
            title_str = strategy_name if strategy_name else "TRADING PERFORMANCE"
            
            if all(v is not None for v in [param_overall, param_daily, param_win_rate, param_total]):
                try:
                    card_path = media_gen.generate_stats_card(
                        float(param_overall), float(param_daily), float(param_win_rate), int(param_total),
                        user_id=str(ref_id), ref_link=ref_link, title_text=title_str
                    )
                    if card_path and os.path.exists(card_path):
                        return send_file(card_path, mimetype="image/jpeg", as_attachment=False)
                except Exception as pe:
                    print(f"[SHARE] Error generating card with parameters: {pe}")
            
            # Bot theoretical/free signals stats
            strategy_name = request.args.get("strategy")
            if strategy_name:
                stats = database.get_theoretical_stats_by_strategy(strategy_name)
                overall_pnl = (stats.get("cumulative_pnl", 0.0) / 1000.0) * 100
                
                with database.db_session() as conn:
                    c = conn.cursor()
                    one_day_ago = int(time.time() - 86400)
                    c.execute("SELECT SUM(pnl_usdt) FROM TheoreticalTrades WHERE strategy = ? AND status != 'open' AND close_time >= ?", (strategy_name, one_day_ago))
                    daily_pnl_usdt = c.fetchone()[0] or 0.0
                    daily_pnl = (daily_pnl_usdt / 1000.0) * 100
                
                win_rate = stats.get("win_rate", 0.0)
                total_trades = stats.get("total_trades", 0)
                title_str = strategy_name
            else:
                stats = database.get_theoretical_stats()
                current_balance = stats.get("current_balance", 1000.0)
                overall_pnl = ((current_balance - 1000.0) / 1000.0) * 100
                
                with database.db_session() as conn:
                    c = conn.cursor()
                    one_day_ago = int(time.time() - 86400)
                    c.execute("SELECT SUM(pnl_usdt) FROM TheoreticalTrades WHERE status != 'open' AND close_time >= ?", (one_day_ago,))
                    daily_pnl_usdt = c.fetchone()[0] or 0.0
                    daily_pnl = (daily_pnl_usdt / 1000.0) * 100
                    
                win_rate = stats.get("win_rate", 0.0)
                total_trades = stats.get("total_trades", 0)
                title_str = "TRADING PERFORMANCE"
            
            # Free signals performance card is public/educational, show $ values
            card_path = media_gen.generate_stats_card(
                overall_pnl, daily_pnl, win_rate, total_trades,
                user_id=str(ref_id), ref_link=ref_link, title_text=title_str
            )
        else:
            # Stats for user's connected accounts
            tg_user = _get_telegram_user(user) or user
            
            if tab == "crypto":
                # Check for pre-computed query parameters first
                param_overall = request.args.get("overall_pnl_pct")
                param_daily = request.args.get("daily_pnl_pct")
                param_win_rate = request.args.get("win_rate")
                param_total = request.args.get("total_trades")
                
                
                if all(v is not None for v in [param_overall, param_daily, param_win_rate, param_total]):
                    try:
                        card_path = media_gen.generate_stats_card(
                            float(param_overall), float(param_daily), float(param_win_rate), int(param_total),
                            user_id=str(ref_id), ref_link=ref_link
                        )
                        if card_path and os.path.exists(card_path):
                            return send_file(card_path, mimetype="image/jpeg", as_attachment=False)
                    except Exception as pe:
                        print(f"[SHARE] Error generating card with parameters: {pe}", flush=True)
                
                # Fallback to live fetching
                crypto_wins = tg_user.get("wins", tg_user.get("total_wins", 0)) or 0
                crypto_losses = tg_user.get("losses", tg_user.get("total_losses", 0)) or 0
                crypto_total = crypto_wins + crypto_losses
                crypto_win_rate = (crypto_wins / crypto_total) * 100 if crypto_total > 0 else 0.0
                crypto_equity = tg_user.get("equity", 1000.0) or 1000.0
                crypto_cum_pnl = tg_user.get("cum_pnl", tg_user.get("cumulative_pnl", 0.0)) or 0.0
                
                # Fetch live crypto balance / unrealized if API key exists
                crypto_unrealized = 0.0
                if tg_user and tg_user.get("api_key"):
                    crypto_api_key = tg_user.get("api_key")
                    crypto_api_secret = tg_user.get("api_secret")
                    crypto_api_password = tg_user.get("api_password") or ""
                    crypto_exchange_id = tg_user.get("exchange_id", "blofin")
                else:
                    crypto_api_key = user.get("api_key")
                    crypto_api_secret = user.get("api_secret")
                    crypto_api_password = user.get("api_password") or ""
                    crypto_exchange_id = user.get("exchange_id", "blofin")
                
                # Merge credentials
                merged_user = {}
                if user:
                    merged_user.update(user)
                if tg_user:
                    for k, v in tg_user.items():
                        if v is not None and v != "":
                            merged_user[k] = v
                crypto_api_key = merged_user.get("api_key")
                crypto_api_secret = merged_user.get("api_secret")
                
                realized_daily_pnl = 0.0
                if crypto_api_key and crypto_api_secret:
                    try:
                        client = database.get_exchange_client(merged_user, is_async=False)
                        client.timeout = 3000
                        try:
                            try:
                                positions = client.fetch_positions()
                            except Exception:
                                positions = []
                            for p in positions:
                                contracts = float(p.get("contracts", 0) or 0)
                                if contracts != 0:
                                    crypto_unrealized += float(p.get("unrealizedPnl", 0) or 0)
                        finally:
                            try: client.close()
                            except: pass
                    except Exception as ce:
                        futures_type = tg_user.get("bingx_futures_type", "standard")
                        type_desc = f" ({futures_type} Futures)" if crypto_exchange_id == 'bingx' else ""
                        print(f"[SHARE] Crypto live error for {crypto_exchange_id}{type_desc}: {ce}", flush=True)
                        
                overall_pnl = crypto_cum_pnl + crypto_unrealized
                overall_pnl_pct = (overall_pnl / crypto_equity) * 100 if crypto_equity > 0 else 0.0
                
                daily_pnl = realized_daily_pnl + crypto_unrealized
                daily_pnl_pct = (daily_pnl / crypto_equity) * 100 if crypto_equity > 0 else 0.0
                
                card_path = media_gen.generate_stats_card(
                    overall_pnl_pct, daily_pnl_pct, crypto_win_rate, crypto_total,
                    user_id=str(ref_id), ref_link=ref_link
                )
            else:
                # Check for pre-computed query parameters first
                param_overall = request.args.get("overall_pnl_pct")
                param_daily = request.args.get("daily_pnl_pct")
                param_win_rate = request.args.get("win_rate")
                param_total = request.args.get("total_trades")
                
                if all(v is not None for v in [param_overall, param_daily, param_win_rate, param_total]):
                    try:
                        card_path = media_gen.generate_stats_card(
                            float(param_overall), float(param_daily), float(param_win_rate), int(param_total),
                            user_id=str(ref_id), ref_link=ref_link
                        )
                        if card_path and os.path.exists(card_path):
                            return send_file(card_path, mimetype="image/jpeg", as_attachment=False)
                    except Exception as pe:
                        print(f"[SHARE] Error generating card with parameters: {pe}")

                # Stock Stats
                stock_equity = 0.0
                stock_start_equity = 0.0
                stock_last_equity = 0.0
                
                stock_api_key = tg_user.get("alpaca_api_key")
                stock_api_secret = tg_user.get("alpaca_api_secret")
                
                if stock_api_key and stock_api_secret:
                    try:
                        acc = database.make_alpaca_request(tg_user, "GET", "/v2/account")
                        if acc:
                            stock_equity = float(acc.get("equity", 0) or acc.get("portfolio_value", 0))
                            stock_last_equity = float(acc.get("last_equity", 0) or stock_equity)
                            
                        transfers = database.make_alpaca_request(tg_user, "GET", "/v2/account/activities/TRANS", params={"direction": "asc"})
                        if isinstance(transfers, list) and len(transfers) > 0:
                            net_deposits = 0.0
                            for t in transfers:
                                if t.get("status") in ["COMPLETE", "complete", "EXECUTED", "executed"]:
                                    net_deposits += float(t.get("net_amount", 0) or 0)
                            if net_deposits > 0:
                                stock_start_equity = net_deposits
                            else:
                                stock_start_equity = tg_user.get("alpaca_start_equity", 10000.0) or 10000.0
                        else:
                            stock_start_equity = tg_user.get("alpaca_start_equity", 10000.0) or 10000.0
                    except Exception as se:
                        print(f"[SHARE] Stock live error: {se}")
                        
                overall_stock_pnl = stock_equity - stock_start_equity
                overall_stock_pnl_pct = (overall_stock_pnl / stock_start_equity) * 100 if stock_start_equity > 0 else 0.0
                
                stock_daily_pnl = stock_equity - stock_last_equity
                stock_daily_pnl_pct = (stock_daily_pnl / stock_last_equity) * 100 if stock_last_equity > 0 else 0.0
                
                if tg_user.get("telegram_chat_id"):
                    trade_chat_id = int(tg_user["telegram_chat_id"])
                else:
                    trade_chat_id = int(user["id"]) + 1000000000
                
                stock_wins = 0
                stock_losses = 0
                
                # Try to fetch actual closed orders from Alpaca API to compute wins/losses
                if stock_api_key and stock_api_secret:
                    try:
                        orders = database.make_alpaca_request(tg_user, "GET", "/v2/orders", params={"status": "closed", "limit": 100})
                        if isinstance(orders, list):
                            for o in orders:
                                qty = float(o.get("filled_qty", 0) or 0)
                                if qty > 0 and o.get("side") == "sell":
                                    price = float(o.get("filled_avg_price", 0))
                                    entry = price
                                    for prev in orders:
                                        if prev["symbol"] == o["symbol"] and prev["side"] == "buy":
                                            entry = float(prev.get("filled_avg_price", price))
                                            break
                                    pnl_raw = (price - entry) * qty
                                    if pnl_raw > 0:
                                        stock_wins += 1
                                    else:
                                        stock_losses += 1
                    except Exception as se:
                        print(f"[SHARE] Stock live error: {se}")
                
                # Fallback to database if still 0
                if stock_wins == 0 and stock_losses == 0:
                    try:
                        with database.db_session() as conn:
                            c = conn.cursor()
                            c.execute("SELECT COUNT(*) FROM AlpacaActiveTrades WHERE telegram_chat_id = ? AND status = 'closed' AND pnl_raw > 0", (trade_chat_id,))
                            stock_wins = c.fetchone()[0] or 0
                            c.execute("SELECT COUNT(*) FROM AlpacaActiveTrades WHERE telegram_chat_id = ? AND status = 'closed' AND pnl_raw <= 0", (trade_chat_id,))
                            stock_losses = c.fetchone()[0] or 0
                    except: pass
                
                stock_total = stock_wins + stock_losses
                stock_win_rate = (stock_wins / stock_total) * 100 if stock_total > 0 else 0.0
                
                card_path = media_gen.generate_stats_card(
                    overall_stock_pnl_pct, stock_daily_pnl_pct, stock_win_rate, stock_total,
                    user_id=str(ref_id), ref_link=ref_link
                )
    elif card_type in ["trade", "signal"]:
        if not symbol:
            return jsonify({"error": "Symbol is required"}), 400
            
        trade_type = request.args.get("trade_type") or request.args.get("asset_type")
        leverage_param = request.args.get("leverage")
        leverage = None
        if leverage_param is not None:
            try:
                leverage = float(leverage_param)
            except ValueError:
                leverage = None

        # Fallback: if leverage not explicitly provided for crypto, inspect user's open positions cache
        if leverage is None and trade_type != "stock":
            try:
                cache_key = ("open_trades", user.get("id"), "crypto")
                with RESPONSE_CACHE_LOCK:
                    if cache_key in RESPONSE_CACHE:
                        _, cached_trades = RESPONSE_CACHE[cache_key]
                        clean_search = symbol.split(':')[0].split('/')[0].split('-')[0].upper()
                        for t in cached_trades:
                            t_sym = str(t.get("symbol") or "").split(':')[0].split('/')[0].split('-')[0].upper()
                            if t_sym == clean_search and t.get("leverage") is not None:
                                leverage = float(t.get("leverage"))
                                break
            except Exception:
                pass

        card_path = media_gen.generate_pnl_card(
            symbol, side, roe, entry, mark,
            hide_dollars=hide_dollars,
            pnl_usdt=pnl_usdt,
            user_id=str(ref_id),
            ref_link=ref_link,
            leverage=leverage,
            trade_type=trade_type
        )
    else:
        return jsonify({"error": "Invalid card type"}), 400

    if card_path and os.path.exists(card_path):
        resp = make_response(send_file(card_path, mimetype="image/jpeg", as_attachment=False))
        resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        resp.headers["Pragma"] = "no-cache"
        resp.headers["Expires"] = "0"
        return resp
    else:
        return jsonify({"error": "Failed to generate card image"}), 500

CHART_MEM_CACHE = {}
CHART_MEM_CACHE_LOCK = threading.Lock()
CHART_RENDER_LOCK = threading.Lock()
CHART_OHLCV_CACHE = {}  # {symbol_tf: (expiry_ts, df)}
CHART_CACHE_TTL_SECONDS = 300  # 5 minutes
CHART_MAX_CACHE_SIZE = 200

def _fetch_stock_chart_ohlcv(symbol):
    """Fast, timeout-bounded daily OHLCV loader for stock charts: MemCache -> SQLite -> Alpaca Bars -> yfinance (5s cap)."""
    import pandas as pd
    sym = str(symbol or "").strip().upper()
    now_ts = time.time()
    cached = CHART_OHLCV_CACHE.get(sym)
    if cached and now_ts < cached[0]:
        return cached[1].copy()

    df_chart = None

    # 1. Local SQLite daily cache (short 2s timeout so a busy DB never blocks charts)
    try:
        if os.path.exists(STOCK_DB_PATH):
            conn = sqlite3.connect(STOCK_DB_PATH, timeout=2.0)
            try:
                df_tmp = pd.read_sql_query(
                    "SELECT * FROM StockDailyData WHERE symbol = ? ORDER BY date ASC",
                    conn,
                    params=(sym,),
                )
            finally:
                conn.close()
            if not df_tmp.empty:
                df_tmp['timestamp'] = pd.to_datetime(df_tmp['date']).astype('datetime64[ms]').astype('int64')
                df_chart = df_tmp.copy()
    except Exception as e:
        print(f"[Chart] SQLite stock cache skip for {sym}: {e}", flush=True)

    # 2. Primary network source: Alpaca Historical Daily Bars (~150ms, hard 5s timeout)
    if df_chart is None or len(df_chart) < 10:
        try:
            from datetime import datetime, timedelta
            api_key = os.getenv("ALPACA_API_KEY") or utils_gcp.get_secret("ALPACA_API_KEY")
            api_secret = os.getenv("ALPACA_API_SECRET") or utils_gcp.get_secret("ALPACA_API_SECRET")
            if api_key and api_secret:
                start_dt = (datetime.utcnow() - timedelta(days=140)).strftime("%Y-%m-%dT00:00:00Z")
                res = requests.get(
                    f"https://data.alpaca.markets/v2/stocks/{sym}/bars",
                    headers={
                        "APCA-API-KEY-ID": api_key,
                        "APCA-API-SECRET-KEY": api_secret,
                    },
                    params={
                        "timeframe": "1Day",
                        "start": start_dt,
                        "limit": 100,
                        "adjustment": "split",
                        "feed": "iex",
                    },
                    timeout=5,
                )
                if res.status_code == 200:
                    bars = res.json().get("bars") or []
                    if bars:
                        rows = []
                        for b in bars:
                            ts_ms = int(pd.to_datetime(b["t"]).value // 10**6)
                            rows.append({
                                "timestamp": ts_ms,
                                "open": float(b["o"]),
                                "high": float(b["h"]),
                                "low": float(b["l"]),
                                "close": float(b["c"]),
                                "volume": float(b.get("v", 0)),
                            })
                        df_chart = pd.DataFrame(rows)
        except Exception as e:
            print(f"[Chart] Alpaca bars fetch failed for {sym}: {e}", flush=True)

    # 3. Last-resort fallback: yfinance with a strict 5s timeout cap
    if df_chart is None or df_chart.empty:
        import concurrent.futures
        def _yf_fetch():
            import yfinance as yf
            yf_df = yf.Ticker(sym).history(period="3mo")
            if yf_df is None or yf_df.empty:
                return None
            yf_df = yf_df.reset_index()
            yf_df.columns = [c.lower() for c in yf_df.columns]
            if 'date' in yf_df.columns:
                yf_df.rename(columns={'date': 'timestamp'}, inplace=True)
            if 'datetime' in yf_df.columns:
                yf_df.rename(columns={'datetime': 'timestamp'}, inplace=True)
            yf_df['timestamp'] = pd.to_datetime(yf_df['timestamp'])
            if yf_df['timestamp'].dt.tz is not None:
                yf_df['timestamp'] = yf_df['timestamp'].dt.tz_convert('UTC').dt.tz_localize(None)
            yf_df['timestamp'] = yf_df['timestamp'].astype('datetime64[ms]').astype('int64')
            return yf_df

        ex = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        try:
            fut = ex.submit(_yf_fetch)
            df_chart = fut.result(timeout=5)
        except Exception as e:
            print(f"[Chart] yfinance fallback timed out/failed for {sym}: {e}", flush=True)
        finally:
            ex.shutdown(wait=False, cancel_futures=True)

    if df_chart is not None and not df_chart.empty:
        CHART_OHLCV_CACHE[sym] = (now_ts + 900, df_chart.copy())
        if len(CHART_OHLCV_CACHE) > 200:
            CHART_OHLCV_CACHE.pop(next(iter(CHART_OHLCV_CACHE)), None)

    return df_chart

@trades_bp.route('/api/trades/ohlcv', methods=['GET'])
def get_trade_ohlcv():
    """Lightweight JSON OHLCV endpoint for instant client-side candlestick charts (no matplotlib/PIL)."""
    symbol = (request.args.get("symbol") or "").strip().upper()
    if not symbol:
        return jsonify({"error": "Symbol required"}), 400

    limit = min(90, max(15, int(request.args.get("limit", 45))))
    df = _fetch_stock_chart_ohlcv(symbol)
    candles = []
    if df is not None and not df.empty:
        tail = df.tail(limit)
        for _, row in tail.iterrows():
            try:
                candles.append({
                    "t": int(row["timestamp"]),
                    "o": round(float(row["open"]), 4),
                    "h": round(float(row["high"]), 4),
                    "l": round(float(row["low"]), 4),
                    "c": round(float(row["close"]), 4),
                })
            except Exception:
                continue

    return jsonify({"symbol": symbol, "candles": candles}), 200

@trades_bp.route('/api/trades/chart', methods=['GET'])
def get_trade_chart():
    import pandas as pd
    symbol = request.args.get("symbol")
    try:
        entry = float(request.args.get("entry", 0.0))
        tp = float(request.args.get("tp", 0.0))
        sl = float(request.args.get("sl", 0.0))
        open_ts = int(request.args.get("open_ts", 0))
        current_price = float(request.args.get("current_price", 0.0))
    except ValueError:
        return "Invalid numeric parameters", 400
        
    side = request.args.get("side", "LONG").upper()
    if side in ["BUY", "LONG", "L"]:
        side = "LONG"
    elif side in ["SELL", "SHORT", "S"]:
        side = "SHORT"

    trade_type = request.args.get("type", "crypto")
    strategy = request.args.get("strategy", "")
    is_ai_rec = "ai" in strategy.lower() or "recommendation" in strategy.lower()
    timeframe = request.args.get("timeframe", "1D" if (is_ai_rec or trade_type == "stock") else "15M").upper()
    if is_ai_rec:
        strategy = ""  # Clean matching title and shared cache with recommendations page

    leverage_param = request.args.get("leverage", None)  # None = auto (20x crypto, 1x stock)
    leverage = float(leverage_param) if leverage_param is not None else None

    if not symbol:
        return "Symbol required", 400

    # Bucket current price to 1% intervals of entry price to maximize cache hits
    price_pct_bucket = round(current_price / entry, 2) if entry > 0 else 1.0
    
    # Time-bucket to 5-minute intervals
    time_bucket = int(time.time() // 300)
    
    cache_key = f"{symbol}_{entry}_{tp}_{sl}_{side}_{price_pct_bucket}_{time_bucket}_{strategy}_{timeframe}_{leverage}"
    
    with CHART_MEM_CACHE_LOCK:
        cached = CHART_MEM_CACHE.get(cache_key)
        if cached:
            expiry_ts, img_bytes = cached
            if time.time() < expiry_ts:
                import io
                return send_file(
                    io.BytesIO(img_bytes),
                    mimetype='image/jpeg',
                    as_attachment=False
                )

    try:
        import charting

        df_chart = None
        if trade_type == "stock":
            timeframe = "1D"
            df_chart = _fetch_stock_chart_ohlcv(symbol)
        else:
            interval = "1d" if timeframe == "1D" else "15m"
            try:
                # Sourcing OHLCV from Binance public API is fast (less than 1s) and avoids CCXT overhead
                base_sym = symbol.split("/")[0].split("-")[0].split(":")[0]
                clean_sym = f"{base_sym}USDT"
                endpoints = [
                    f"https://api.binance.com/api/v3/klines?symbol={clean_sym}&interval={interval}&limit=250",
                    f"https://api.binance.us/api/v3/klines?symbol={clean_sym}&interval={interval}&limit=250"
                ]
                klines_data = None
                for url in endpoints:
                    try:
                        resp = BINANCE_SESSION.get(url, timeout=3)
                        if resp.status_code == 200:
                            klines_data = resp.json()
                            break
                    except Exception:
                        continue
                
                if klines_data:
                    ohlcv = []
                    for item in klines_data:
                        ohlcv.append([
                            int(item[0]),
                            float(item[1]),
                            float(item[2]),
                            float(item[3]),
                            float(item[4]),
                            float(item[5])
                        ])
                    df_chart = pd.DataFrame(ohlcv, columns=["timestamp","open","high","low","close","volume"])
                else:
                    # Fallback to CCXT Blofin
                    import live_bot_multi
                    mdm = live_bot_multi.MarketDataManager()
                    mdm.exchange.timeout = 3000
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    try:
                        ccxt_timeframe = "1d" if timeframe == "1D" else "15m"
                        df_chart = loop.run_until_complete(mdm.fetch_ohlcv(f"{base_sym}/USDT", ccxt_timeframe))
                    finally:
                        loop.run_until_complete(mdm.close())
                    loop.close()
            except Exception as e:
                print(f"Error fetching OHLCV: {e}", flush=True)

        if (df_chart is None or df_chart.empty) and timeframe == "1D" and trade_type == "crypto":
            try:
                import yfinance as yf
                base_sym = symbol.split("/")[0].split("-")[0].split(":")[0]
                tkr = yf.Ticker(f"{base_sym}-USD")
                yf_df = tkr.history(period="3mo")
                if not yf_df.empty:
                    yf_df.reset_index(inplace=True)
                    yf_df.columns = [c.lower() for c in yf_df.columns]
                    if 'date' in yf_df.columns:
                        yf_df.rename(columns={'date': 'timestamp'}, inplace=True)
                    if 'datetime' in yf_df.columns:
                        yf_df.rename(columns={'datetime': 'timestamp'}, inplace=True)
                    yf_df['timestamp'] = pd.to_datetime(yf_df['timestamp'])
                    if yf_df['timestamp'].dt.tz is not None:
                        yf_df['timestamp'] = yf_df['timestamp'].dt.tz_convert('UTC').dt.tz_localize(None)
                    yf_df['timestamp'] = yf_df['timestamp'].astype('datetime64[ms]').astype('int64')
                    df_chart = yf_df
            except Exception as e:
                print(f"yfinance crypto fallback failed for chart: {e}", flush=True)

        if df_chart is None or df_chart.empty:
            dates = pd.date_range(end=pd.Timestamp.now(), periods=30, freq='D' if trade_type == "stock" else '15min')
            df_chart = pd.DataFrame({
                'timestamp': dates.astype('datetime64[ms]').astype('int64'),
                'open': [entry] * 30,
                'high': [entry * 1.01] * 30,
                'low': [entry * 0.99] * 30,
                'close': [entry] * 30,
                'volume': [1000] * 30
            })

        # Serialize matplotlib rendering across gthread workers to prevent pyplot thread-safety deadlocks
        with CHART_RENDER_LOCK:
            chart_file = charting.generate_trade_chart(
                symbol=symbol,
                df=df_chart,
                entry=entry,
                tp=tp,
                sl=sl,
                side=side,
                open_ts=open_ts,
                timeframe=timeframe,
                current_price=current_price,
                strategy=strategy,
                leverage=leverage
            )
            # Read the generated chart image bytes inside the lock before any concurrent overwrite
            with open(chart_file, 'rb') as f:
                img_bytes = f.read()
            
        # Save to memory cache and enforce cleanup/size-bounding
        ttl = 3600 if trade_type == "stock" else 900
        expiry_ts = time.time() + ttl
        with CHART_MEM_CACHE_LOCK:
            CHART_MEM_CACHE[cache_key] = (expiry_ts, img_bytes)
            
            # 1. Evict expired entries
            now = time.time()
            expired_keys = [k for k, v in CHART_MEM_CACHE.items() if now > v[0]]
            for k in expired_keys:
                CHART_MEM_CACHE.pop(k, None)
                
            # 2. Bound the cache size (evict oldest inserted)
            if len(CHART_MEM_CACHE) > CHART_MAX_CACHE_SIZE:
                oldest_keys = list(CHART_MEM_CACHE.keys())[:len(CHART_MEM_CACHE) - CHART_MAX_CACHE_SIZE]
                for k in oldest_keys:
                    CHART_MEM_CACHE.pop(k, None)
                    
        import io
        return send_file(io.BytesIO(img_bytes), mimetype='image/jpeg')
    except Exception as e:
        print(f"Error generating chart endpoint: {e}", flush=True)
        return f"Error: {str(e)}", 500

def _execute_manual_stock_trade_sync(user, tg_user, chat_id, trade_id):
    """
    Lightweight, synchronous Alpaca stock execution path for /api/user/manual-trade.
    Avoids importing bot.handlers.trading (which pulls in ccxt, telegram, matplotlib, etc.
    and causes OOM/swap thrashing + 504 timeouts on e2-micro Gunicorn workers).
    """
    t = database.get_theoretical_trade(trade_id)
    if not t:
        return False, "❌ Signal not found or expired."

    sym = str(t.get("symbol") or "").upper().strip()
    side = str(t.get("side") or "LONG").upper()
    tp_price = float(t.get("tp_price") or 0.0)
    sl_price = float(t.get("sl_price") or 0.0)
    if not sym:
        return False, "❌ Invalid signal symbol."

    merged = {}
    if user:
        merged.update(user)
    if tg_user:
        for k, v in tg_user.items():
            if v is not None and v != "":
                merged[k] = v

    api_key = merged.get("alpaca_api_key")
    api_secret = merged.get("alpaca_api_secret")
    if not api_key or not api_secret:
        return False, "❌ Alpaca API keys are missing. Please connect your Alpaca account in Settings."

    # 1-4. Run all 4 pre-order Alpaca reads concurrently in THREAD_POOL (<1s total)
    def _fetch_clock():
        try:
            return database.make_alpaca_request(merged, "GET", "/v2/clock")
        except Exception as clock_err:
            print(f"Alpaca /v2/clock check warning in manual_trade: {clock_err}")
            return None

    def _fetch_snapshot_price():
        try:
            headers = {
                "APCA-API-KEY-ID": api_key,
                "APCA-API-SECRET-KEY": api_secret,
            }
            snap_resp = requests.get(
                f"https://data.alpaca.markets/v2/stocks/snapshots?symbols={sym}&feed=iex",
                headers=headers,
                timeout=8,
            )
            if snap_resp.status_code == 200:
                snap = snap_resp.json().get(sym) or {}
                return float(
                    (snap.get("latestTrade") or {}).get("p")
                    or (snap.get("dailyBar") or {}).get("c")
                    or 0.0
                )
        except Exception as price_err:
            print(f"Alpaca snapshot price error for {sym}: {price_err}")
        return 0.0

    def _fetch_account():
        return database.make_alpaca_request(merged, "GET", "/v2/account")

    def _fetch_open_orders():
        try:
            return database.make_alpaca_request(merged, "GET", "/v2/orders", params={"status": "open", "symbols": sym})
        except Exception:
            return []

    f_clock = THREAD_POOL.submit(_fetch_clock)
    f_price = THREAD_POOL.submit(_fetch_snapshot_price)
    f_acc = THREAD_POOL.submit(_fetch_account)
    f_orders = THREAD_POOL.submit(_fetch_open_orders)

    clock = f_clock.result(timeout=8.0)
    if isinstance(clock, dict) and not clock.get("is_open", False):
        return False, "❌ Stock market is currently closed. Live stock trades can only be opened during market hours."

    current_price = f_price.result(timeout=9.0) or float(t.get("current_price") or t.get("entry_price") or 0.0)
    if current_price <= 0:
        return False, "❌ Failed to fetch the current market price. Cannot execute trade."

    # Validate SL / TP bounds
    orig_entry = float(t.get("entry_price") or 0.0)
    is_long = side in ("BUY", "LONG", "L")
    exec_side = "buy" if is_long else "sell"
    if is_long:
        if (sl_price > 0 and current_price <= sl_price) or (tp_price > 0 and current_price >= tp_price):
            return False, "⚠️ Price has already crossed the Stop Loss or Take Profit. Trade cancelled."
        live_sl_dist = (current_price - sl_price) if sl_price > 0 else (current_price * 0.07)
        orig_sl_dist = (orig_entry - sl_price) if (orig_entry > 0 and sl_price > 0 and orig_entry > sl_price) else 0.0
        sl_dist = max(live_sl_dist, orig_sl_dist)
    else:
        if (sl_price > 0 and current_price >= sl_price) or (tp_price > 0 and current_price <= tp_price):
            return False, "⚠️ Price has already crossed the Stop Loss or Take Profit. Trade cancelled."
        live_sl_dist = (sl_price - current_price) if sl_price > 0 else (current_price * 0.07)
        orig_sl_dist = (sl_price - orig_entry) if (orig_entry > 0 and sl_price > 0 and sl_price > orig_entry) else 0.0
        sl_dist = max(live_sl_dist, orig_sl_dist)

    if sl_dist <= 0:
        return False, "❌ Stop Loss distance calculation error. Cancelling trade."

    try:
        account = f_acc.result(timeout=8.0)
        is_healthy, health_reason = database.check_alpaca_account_health(account)
        if not is_healthy:
            return False, f"⚠️ {health_reason}"
        equity = float(account.get("equity") or account.get("portfolio_value") or 0.0)
        buying_power = float(account.get("buying_power") or account.get("cash") or equity)
    except Exception as acc_err:
        return False, f"❌ Failed to query Alpaca account: {acc_err}"

    user_risk = float(merged.get("stock_risk_pct") or 2.0) / 100.0
    risk_amt = equity * user_risk
    qty_risk = risk_amt / sl_dist if sl_dist > 0 else 0.0
    qty_margin = (buying_power * 0.98) / current_price if current_price > 0 else 0.0
    qty = round(min(qty_risk, qty_margin), 4)

    min_notional = 1.05
    if qty * current_price < 1.0:
        if buying_power * 0.98 >= min_notional:
            qty = round(min_notional / current_price, 4)
        else:
            return False, f"⚠️ Available buying power (${buying_power:.2f}) is too small to meet Alpaca's $1.00 minimum order requirement."

    if qty <= 0:
        return False, f"⚠️ Your allocated risk (${risk_amt:.2f}) or buying power (${buying_power:.2f}) is too small to open {sym}."

    open_orders = f_orders.result(timeout=8.0)
    if isinstance(open_orders, list) and len(open_orders) > 0:
        return False, f"⚠️ You already have an open pending Alpaca order for {sym}."

    # 6. Submit market order with idempotent client_order_id and resolve actual fill price
    client_oid = f"man_{sym}_{int(time.time())}_{chat_id}"[:48]
    order_payload = {
        "symbol": sym,
        "qty": str(qty),
        "side": exec_side,
        "type": "market",
        "time_in_force": "day",
        "client_order_id": client_oid,
    }
    try:
        order_res = database.make_alpaca_request(merged, "POST", "/v2/orders", json_data=order_payload)
        actual_entry = current_price
        actual_qty = qty
        order_id = None
        needs_fill_sync = False
        if isinstance(order_res, dict):
            fill_p = float(order_res.get("filled_avg_price") or 0)
            fill_q = float(order_res.get("filled_qty") or 0)
            order_id = order_res.get("id")
            if fill_p > 0:
                actual_entry = fill_p
            elif order_id:
                needs_fill_sync = True
            if fill_q > 0:
                actual_qty = fill_q

        trade_strategy = t.get("strategy") or ("AI Recommendation" if str(trade_id).startswith("rec_") else "Sherpa Velocity Pullback")
        open_ts = int(time.time() * 1000)
        database.add_alpaca_active_trade(
            chat_id=chat_id,
            symbol=sym,
            qty=actual_qty,
            entry_price=actual_entry,
            tp_price=tp_price,
            sl_price=sl_price,
            open_time=open_ts,
            web_user_id=user.get("id"),
            strategy=trade_strategy,
        )
        database.update_position_status(chat_id, True, web_user_id=user.get("id"))

        # Background fill-price sync (0ms added to HTTP response; also backed by WS trade_updates)
        if needs_fill_sync and order_id:
            def _sync_open_fill():
                try:
                    time.sleep(1.0)
                    polled = database.make_alpaca_request(merged, "GET", f"/v2/orders/{order_id}")
                    if isinstance(polled, dict):
                        fp = float(polled.get("filled_avg_price") or 0)
                        fq = float(polled.get("filled_qty") or 0)
                        if fp > 0:
                            open_rows = database.get_open_alpaca_trades_by_user(chat_id, web_user_id=user.get("id"))
                            for tr in open_rows:
                                if str(tr.get("symbol") or "").upper() == sym:
                                    database.update_alpaca_trade_fill(tr["id"], fp, fq if fq > 0 else None)
                except Exception:
                    pass
            THREAD_POOL.submit(_sync_open_fill)

        msg = (
            f"✅ Live Alpaca trade executed for {sym}: {actual_qty} shares @ ${actual_entry:.2f} "
            f"(TP ${tp_price:.2f} | SL ${sl_price:.2f})."
        )
        return True, msg
    except Exception as exec_err:
        return False, f"❌ Alpaca order failed for {sym}: {exec_err}"


@trades_bp.route('/api/user/manual-trade', methods=['POST'])
@require_auth
def manual_trade():
    user = g.user
    data = request.json or {}
    trade_id = data.get("signal_id")
    
    now = int(time.time())
    tg_user = _get_telegram_user(user)
    
    web_premium_expiry = user.get("premium_expiry") or 0
    bot_premium_expiry = (tg_user.get("premium_expiry") or 0) if tg_user else 0
    max_expiry = max(web_premium_expiry, bot_premium_expiry)
    
    is_super_admin = False
    super_admin_id = utils_gcp.get_secret("SUPER_ADMIN_ID")
    if super_admin_id:
        try:
            if user.get("telegram_chat_id") == int(super_admin_id) or (tg_user and tg_user.get("telegram_chat_id") == int(super_admin_id)):
                is_super_admin = True
        except ValueError:
            pass
            
    is_admin = user.get("is_admin", False) or (tg_user and tg_user.get("is_admin", False)) or is_super_admin
    is_premium = max_expiry > now or is_admin
    
    if not is_premium:
        return jsonify({"success": False, "error": "Premium required"}), 403
        
    chat_id = user.get("telegram_chat_id")
    if not chat_id:
        chat_id = user["id"] + 1000000000
        
    try:
        success, msg = _execute_manual_stock_trade_sync(user, tg_user, chat_id, trade_id)
        if success:
            try:
                from web_api.cache import RESPONSE_CACHE
                RESPONSE_CACHE.clear_user_cache(user.get("id"))
                if chat_id:
                    RESPONSE_CACHE.clear_user_cache(chat_id)
            except Exception as ce:
                print(f"Error clearing cache on manual_trade: {ce}")
        return jsonify({"success": success, "message": msg, "error": None if success else msg}), 200 if success else 400
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500


@trades_bp.route('/api/user/queue-trade', methods=['POST'])
@require_auth
def queue_trade():
    user = g.user
    data = request.json or {}
    signal_id = data.get("signal_id")
    action_type = data.get("action_type", "auto_execute")
    
    if not signal_id:
        return jsonify({"success": False, "error": "signal_id is required"}), 400
        
    t = database.get_theoretical_trade(signal_id)
    if not t or t.get('status') != 'open':
        return jsonify({"success": False, "error": "Signal is no longer active"}), 400
        
    import uuid
    import time
    token = str(uuid.uuid4())
    user_id = user.get("id") or user.get("telegram_chat_id")
    symbol = t.get("symbol")
    now = int(time.time())
    
    try:
        with database.db_session() as conn:
            c = conn.cursor()
            c.execute('''
                UPDATE PendingMarketOrders SET status = 'cancelled'
                WHERE user_id = ? AND signal_id = ? AND status = 'pending'
            ''', (user_id, str(signal_id)))
            c.execute('''
                INSERT INTO PendingMarketOrders (user_id, signal_id, symbol, action_type, token, status, created_at)
                VALUES (?, ?, ?, ?, ?, 'pending', ?)
            ''', (user_id, str(signal_id), symbol, action_type, token, now))
            conn.commit()
            
        action_msg = "scheduled to auto-execute when the market opens." if action_type == "auto_execute" else "set for an email reminder when the market opens."
        return jsonify({
            "success": True, 
            "message": f"✅ Trade for {symbol} has been {action_msg}"
        }), 200
    except Exception as e:
        print(f"Error queueing trade: {e}")
        return jsonify({"success": False, "error": "Internal server error"}), 500


@trades_bp.route('/api/user/pending-trades', methods=['GET'])
@require_auth
def get_pending_trades():
    user = g.user
    user_id = user.get("id") or user.get("telegram_chat_id")
    try:
        with database.db_session() as conn:
            c = conn.cursor()
            c.execute('''
                SELECT id, signal_id, symbol, action_type, created_at 
                FROM PendingMarketOrders 
                WHERE user_id = ? AND status = 'pending'
            ''', (user_id,))
            rows = [dict(r) for r in c.fetchall()]
        return jsonify({"success": True, "pending_trades": rows}), 200
    except Exception as e:
        print(f"Error fetching pending trades: {e}")
        return jsonify({"success": False, "error": "Internal server error"}), 500


@trades_bp.route('/api/user/cancel-pending-trade', methods=['POST'])
@require_auth
def cancel_pending_trade():
    user = g.user
    data = request.json or {}
    signal_id = data.get("signal_id")
    pending_id = data.get("pending_id")
    user_id = user.get("id") or user.get("telegram_chat_id")
    
    if not signal_id and not pending_id:
        return jsonify({"success": False, "error": "signal_id or pending_id required"}), 400
        
    try:
        with database.db_session() as conn:
            c = conn.cursor()
            if pending_id:
                c.execute('''
                    UPDATE PendingMarketOrders SET status = 'cancelled'
                    WHERE id = ? AND user_id = ? AND status = 'pending'
                ''', (pending_id, user_id))
            else:
                c.execute('''
                    UPDATE PendingMarketOrders SET status = 'cancelled'
                    WHERE signal_id = ? AND user_id = ? AND status = 'pending'
                ''', (str(signal_id), user_id))
            conn.commit()
        return jsonify({"success": True, "message": "Pending order cancelled successfully"}), 200
    except Exception as e:
        print(f"Error cancelling pending trade: {e}")
        return jsonify({"success": False, "error": "Internal server error"}), 500


def _render_quick_exec_confirmation_html(token, symbol, side, entry_price, tp_price, sl_price):
    from html import escape
    safe_sym = escape(str(symbol))
    safe_side = escape(str(side).upper())
    safe_entry = f"{entry_price:,.2f}" if isinstance(entry_price, (int, float)) and entry_price > 0 else "Market"
    safe_tp = f"{tp_price:,.2f}" if isinstance(tp_price, (int, float)) and tp_price > 0 else "N/A"
    safe_sl = f"{sl_price:,.2f}" if isinstance(sl_price, (int, float)) and sl_price > 0 else "N/A"
    
    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Confirm Trade Execution - Metaverse Sherpa</title>
    <style>
        body {{
            background-color: #0b0e14;
            color: #e2e8f0;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            margin: 0;
            padding: 20px;
            box-sizing: border-box;
        }}
        .card {{
            background-color: #141a24;
            border: 1px solid rgba(60, 215, 255, 0.25);
            border-radius: 20px;
            padding: 32px;
            max-width: 440px;
            width: 100%;
            box-shadow: 0 20px 40px rgba(0, 0, 0, 0.6);
            text-align: center;
        }}
        .badge {{
            display: inline-block;
            background: rgba(60, 215, 255, 0.1);
            color: #3cd7ff;
            border: 1px solid rgba(60, 215, 255, 0.3);
            font-size: 11px;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 1px;
            padding: 4px 12px;
            border-radius: 8px;
            margin-bottom: 16px;
        }}
        h2 {{
            margin: 0 0 12px 0;
            font-size: 22px;
            font-weight: 900;
            color: #ffffff;
        }}
        p {{
            color: #94a3b8;
            font-size: 14px;
            line-height: 1.5;
            margin: 0 0 24px 0;
        }}
        .grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
            background: rgba(0, 0, 0, 0.3);
            border: 1px solid rgba(255, 255, 255, 0.05);
            border-radius: 14px;
            padding: 16px;
            margin-bottom: 24px;
            text-align: left;
        }}
        .grid-item span {{
            display: block;
            font-size: 10px;
            color: #64748b;
            font-weight: 700;
            text-transform: uppercase;
        }}
        .grid-item strong {{
            display: block;
            font-size: 14px;
            color: #ffffff;
            margin-top: 2px;
        }}
        .btn-submit {{
            width: 100%;
            background: linear-gradient(135deg, #10b981 0%, #059669 100%);
            color: #ffffff;
            border: none;
            border-radius: 12px;
            padding: 14px 20px;
            font-size: 15px;
            font-weight: 800;
            cursor: pointer;
            transition: all 0.2s;
            box-shadow: 0 4px 15px rgba(16, 185, 129, 0.3);
        }}
        .btn-submit:hover {{
            transform: translateY(-1px);
            box-shadow: 0 6px 20px rgba(16, 185, 129, 0.4);
        }}
        .cancel-link {{
            display: inline-block;
            margin-top: 16px;
            color: #64748b;
            text-decoration: none;
            font-size: 13px;
            font-weight: 600;
        }}
        .cancel-link:hover {{
            color: #94a3b8;
        }}
    </style>
</head>
<body>
    <div class="card">
        <div class="badge">Market Open Execution</div>
        <h2>Confirm Live Trade</h2>
        <p>Are you sure you want to execute a live order on your exchange account for <strong>{safe_sym}</strong>?</p>
        
        <div class="grid">
            <div class="grid-item">
                <span>Symbol</span>
                <strong>{safe_sym}</strong>
            </div>
            <div class="grid-item">
                <span>Side</span>
                <strong style="color: #10b981;">{safe_side}</strong>
            </div>
            <div class="grid-item">
                <span>Target Price</span>
                <strong style="color: #10b981;">${safe_tp}</strong>
            </div>
            <div class="grid-item">
                <span>Stop Loss</span>
                <strong style="color: #f43f5e;">${safe_sl}</strong>
            </div>
        </div>

        <form method="POST" action="https://bot.metaversesherpa.io/api/user/quick-exec-token">
            <input type="hidden" name="token" value="{escape(str(token))}">
            <input type="hidden" name="confirm" value="1">
            <button type="submit" class="btn-submit">⚡ Yes, Execute Live Trade Now</button>
        </form>

        <a href="https://bot.metaversesherpa.io/trades" class="cancel-link">Cancel & Return to App</a>
    </div>
</body>
</html>"""


def _render_already_executed_html(symbol, status_title, status_desc):
    from html import escape
    safe_sym = escape(str(symbol))
    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Order Status - Metaverse Sherpa</title>
    <style>
        body {{ background-color: #0b0e14; color: #e2e8f0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; display: flex; align-items: center; justify-content: center; min-height: 100vh; margin: 0; padding: 20px; box-sizing: border-box; }}
        .card {{ background-color: #141a24; border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 20px; padding: 32px; max-width: 440px; width: 100%; box-shadow: 0 20px 40px rgba(0, 0, 0, 0.6); text-align: center; }}
        .icon {{ font-size: 48px; margin-bottom: 16px; }}
        h2 {{ margin: 0 0 12px 0; font-size: 22px; font-weight: 800; color: #ffffff; }}
        p {{ color: #94a3b8; font-size: 14px; line-height: 1.5; margin: 0 0 24px 0; }}
        .btn {{ display: inline-block; width: 100%; background: #3cd7ff; color: #0b0e14; border: none; border-radius: 12px; padding: 14px 20px; font-size: 14px; font-weight: 800; text-decoration: none; box-sizing: border-box; }}
    </style>
</head>
<body>
    <div class="card">
        <div class="icon">⚠️</div>
        <h2>Order {status_title}</h2>
        <p>The trade request for <strong>{safe_sym}</strong> has {status_desc}.</p>
        <a href="https://bot.metaversesherpa.io/trades" class="btn">Go to Trading Console</a>
    </div>
</body>
</html>"""


@trades_bp.route('/api/user/quick-exec-token', methods=['GET', 'POST'])
def quick_exec_token():
    token = request.form.get("token") if request.method == 'POST' else request.args.get("token")
    # Only allow state-changing trade execution on explicit POST submission (never via GET ?confirm=1)
    is_confirmed = request.method == 'POST' and request.form.get("confirm") == "1"
    from urllib.parse import quote
    if not token:
        return redirect("https://bot.metaversesherpa.io/trades?error=" + quote("Invalid execution token"))
        
    import asyncio
    
    try:
        with database.db_session() as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM PendingMarketOrders WHERE token = ?", (token,))
            row = c.fetchone()
            if not row:
                return redirect("https://bot.metaversesherpa.io/trades?error=" + quote("Invalid or expired token"))
            
            order = dict(row)
            user_id = order['user_id']
            signal_id = order['signal_id']
            symbol = order['symbol']
            chat_id = user_id if user_id > 1000000 else user_id + 1000000000

            # 0. Enforce 24-hour token expiration so stale email links cannot trigger trades
            created_at = int(order.get('created_at') or 0)
            if created_at and (int(time.time()) - created_at) > 86400:
                return make_response(_render_already_executed_html(symbol, "Expired", "expired (tokens are valid for 24 hours)"), 200)

            # 1. Check if token status is already executed or cancelled
            if order.get('status') == 'executed':
                return make_response(_render_already_executed_html(symbol, "Already Executed", "already been placed on your exchange account"), 200)
            elif order.get('status') == 'cancelled':
                return make_response(_render_already_executed_html(symbol, "Was Cancelled", "been cancelled"), 200)

            # 2. Check if an active open position already exists for this symbol/user
            c.execute("SELECT id FROM AlpacaActiveTrades WHERE (telegram_chat_id = ? OR web_user_id = ?) AND symbol = ? AND status = 'open'", (chat_id, user_id, symbol))
            existing_active_trade = c.fetchone()
            if existing_active_trade:
                return make_response(_render_already_executed_html(symbol, "Already Active", "already got created and is active on your exchange"), 200)

            # 3. If GET request without confirm parameter, render confirmation HTML page
            if not is_confirmed:
                t = database.get_theoretical_trade(signal_id) or {}
                side = t.get('side', 'LONG')
                entry_price = t.get('entry_price', 0.0)
                tp_price = t.get('tp_price', 0.0)
                sl_price = t.get('sl_price', 0.0)
                return make_response(_render_quick_exec_confirmation_html(token, symbol, side, entry_price, tp_price, sl_price), 200)

            # 4. If confirmed, execute manual stock trade via lightweight synchronous helper
            from web_api.db_web import get_web_user_by_id
            web_u = get_web_user_by_id(user_id) if user_id <= 1000000 else None
            tg_u = database.get_user(chat_id) if chat_id else None
            if not web_u and tg_u and tg_u.get("web_user_id"):
                web_u = get_web_user_by_id(tg_u["web_user_id"])
            success, msg = _execute_manual_stock_trade_sync(web_u or {"id": user_id}, tg_u, chat_id, signal_id)
                
            if success:
                c.execute("UPDATE PendingMarketOrders SET status = 'executed', executed_at = ? WHERE token = ?", (int(time.time()), token))
                conn.commit()
                return redirect(f"https://bot.metaversesherpa.io/trades?trade_opened={quote(symbol)}")
            else:
                return redirect(f"https://bot.metaversesherpa.io/trades?error={quote(msg)}")
    except Exception as e:
        return redirect(f"https://bot.metaversesherpa.io/trades?error={quote(str(e))}")

