import os
import sqlite3
import pandas as pd
import numpy as np
import requests
import asyncio
import logging
import time
from datetime import datetime
from dotenv import load_dotenv

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("AlpacaLiveBot")

import utils_gcp

ALPACA_API_KEY = utils_gcp.get_secret("ALPACA_API_KEY")
ALPACA_API_SECRET = utils_gcp.get_secret("ALPACA_API_SECRET")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STOCK_DB_PATH = os.path.join(BASE_DIR, "data", "stock_daily_cache.db")
USER_DB_PATH = os.path.join(BASE_DIR, "data", "bot_users.db")
TELEGRAM_TOKEN = utils_gcp.get_secret("TELEGRAM_BOT_TOKEN")

async def send_telegram_message(chat_id, text, entities=None):
    if not TELEGRAM_TOKEN:
        logger.error("TELEGRAM_TOKEN not found in environment.")
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
    }
    if entities:
        # entities is a list of MessageEntity objects — serialise to dicts for the raw HTTP call
        payload["entities"] = [e.to_dict() for e in entities]
    else:
        payload["parse_mode"] = "Markdown"
        
    def _do_send():
        resp = requests.post(url, json=payload, timeout=10)
        if resp.status_code != 200:
            logger.error(f"Telegram API Error {resp.status_code}: {resp.text}")
        resp.raise_for_status()

    try:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _do_send)
    except Exception as e:
        logger.error(f"Failed to send Telegram message to {chat_id}: {e}")

def update_stock_daily_cache():
    if not ALPACA_API_KEY or not ALPACA_API_SECRET:
        logger.error("ALPACA_API_KEY or ALPACA_API_SECRET is not set.")
        return
    
    import stock_data_cache_daily
    stock_data_cache_daily.init_db()
    
    today_str = datetime.today().strftime('%Y-%m-%d')
    
    # Gather all stock symbols to update
    tickers = set(stock_data_cache_daily.SYMBOLS)
    try:
        import database
        with database.db_session() as conn_user:
            c_user = conn_user.cursor()
            c_user.execute("SELECT DISTINCT symbol FROM AlpacaActiveTrades WHERE status = 'open'")
            for r in c_user.fetchall():
                if r[0] and "/" not in r[0] and ":" not in r[0]:
                    tickers.add(r[0])
            c_user.execute("SELECT DISTINCT symbol FROM TheoreticalTrades WHERE status = 'open'")
            for r in c_user.fetchall():
                if r[0] and "/" not in r[0] and ":" not in r[0]:
                    tickers.add(r[0])
    except Exception as e:
        logger.error(f"Error gathering active trade symbols for cache update: {e}")
        
    logger.info(f"Updating stock daily cache for {len(tickers)} symbols up to {today_str}...")
    
    for ticker in sorted(list(tickers)):
        # Dynamic lookback: check the latest date in DB
        db_latest_date = None
        try:
            conn_stock = sqlite3.connect(STOCK_DB_PATH)
            c_stock = conn_stock.cursor()
            c_stock.execute("SELECT MAX(date) FROM StockDailyData WHERE symbol = ?", (ticker,))
            row = c_stock.fetchone()
            conn_stock.close()
            if row and row[0]:
                db_latest_date = row[0]
        except Exception as e:
            logger.error(f"Error querying latest date for {ticker}: {e}")
            
        # Helper to check if the date is already up to date
        def is_date_up_to_date(latest_date_str):
            if not latest_date_str:
                return False
            try:
                latest_dt = datetime.strptime(latest_date_str, "%Y-%m-%d").date()
                today = datetime.today().date()
                diff_days = (today - latest_dt).days
                if diff_days <= 1:
                    return True
                today_weekday = datetime.today().weekday()
                if today_weekday == 6 and diff_days <= 2: # Sunday, latest is Friday/Saturday
                    return True
                if today_weekday == 0 and diff_days <= 3: # Monday, latest is Friday/Saturday/Sunday
                    return True
                return False
            except Exception:
                return False

        if is_date_up_to_date(db_latest_date):
            logger.debug(f"Cache for {ticker} is already up to date ({db_latest_date}). Skipping.")
            continue
            
        if not db_latest_date:
            from datetime import timedelta
            fetch_start = (datetime.today() - timedelta(days=120)).strftime('%Y-%m-%d')
        else:
            from datetime import timedelta
            fetch_start = (datetime.strptime(db_latest_date, "%Y-%m-%d") + timedelta(days=1)).strftime('%Y-%m-%d')
            
        logger.debug(f"Fetching {ticker} daily bars from {fetch_start} to {today_str}...")
        data = stock_data_cache_daily.fetch_daily_data(ticker, ALPACA_API_KEY, ALPACA_API_SECRET, start_date=fetch_start, end_date=today_str)
        if data:
            stock_data_cache_daily.save_to_db(ticker, data)
        # Small rate limit sleep
        time.sleep(0.5)

def calculate_symbol_indicators_and_signal(symbol):
    conn = sqlite3.connect(STOCK_DB_PATH)
    query = "SELECT * FROM StockDailyData WHERE symbol = ? ORDER BY date ASC"
    df = pd.read_sql_query(query, conn, params=(symbol,))
    conn.close()
    
    if df.empty or len(df) < 60:
        return None, None
        
    df['date'] = pd.to_datetime(df['date'])
    df.set_index('date', inplace=True)
    df.sort_index(inplace=True)
    
    # Calculate indicators matching backtest engine
    df['ema_200'] = df['close'].ewm(span=200, adjust=False).mean()
    df['ema_50'] = df['close'].ewm(span=50, adjust=False).mean()
    df['sma_5'] = df['close'].rolling(window=5).mean()
    
    # ATR(14)
    high_low = df['high'] - df['low']
    high_close = (df['high'] - df['close'].shift()).abs()
    low_close = (df['low'] - df['close'].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    df['atr'] = tr.rolling(window=14).mean()
    
    # RSI(4)
    rsi_period = 4
    delta = df['close'].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(window=rsi_period).mean()
    avg_loss = loss.rolling(window=rsi_period).mean()
    rs = avg_gain / (avg_loss + 1e-10)
    df['rsi'] = 100 - (100 / (1 + rs))
    
    # Get yesterday's values (last fully closed bar, index -1)
    yesterday = df.iloc[-1]
    
    # Trend Filter: EMA 50 > EMA 200 and Close > EMA 50
    is_uptrend = yesterday['close'] > yesterday['ema_50'] and yesterday['ema_50'] > yesterday['ema_200']
    # RSI Pullback: RSI(4) < 15
    is_pullback = yesterday['rsi'] < 15
    
    signal = None
    if is_uptrend and is_pullback:
        signal = "LONG"
        
    res = yesterday.to_dict()
    res['date'] = str(yesterday.name.date()) if hasattr(yesterday.name, 'date') else str(yesterday.name)
    return res, signal

def fetch_today_open_prices():
    """
    Fetches real-time prices for all 40 symbols to get today's open price.
    """
    import stock_data_cache_daily
    tickers_str = ",".join(stock_data_cache_daily.SYMBOLS)
    url = "https://data.alpaca.markets/v2/stocks/bars/latest"
    params = {
        "symbols": tickers_str,
        "feed": "iex",
    }
    headers = {
        "APCA-API-KEY-ID": ALPACA_API_KEY,
        "APCA-API-SECRET-KEY": ALPACA_API_SECRET
    }
    
    opens = {}
    try:
        response = requests.get(url, params=params, headers=headers, timeout=15)
        if response.status_code == 200:
            data = response.json()
            bars = data.get("bars", {})
            for ticker, item in bars.items():
                open_price = item.get("o") or item.get("c")
                if open_price:
                    opens[ticker] = float(open_price)
        else:
            logger.error(f"Error fetching real-time prices: {response.status_code} - {response.text}")
    except Exception as e:
        logger.error(f"Failed to fetch today's open prices: {e}")
        
    # For any missing, fallback to last close from DB
    for sym in stock_data_cache_daily.SYMBOLS:
        if sym not in opens:
            try:
                conn = sqlite3.connect(STOCK_DB_PATH)
                c = conn.cursor()
                c.execute("SELECT close FROM StockDailyData WHERE symbol = ? ORDER BY date DESC LIMIT 1", (sym,))
                row = c.fetchone()
                conn.close()
                if row:
                    opens[sym] = float(row[0])
            except Exception as e:
                logger.error(f"Failed to fetch fallback close for {sym}: {e}")
                
    return opens

def check_is_market_open():
    import database
    # Get all active Alpaca users
    import database
    with database.db_session() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM Users WHERE is_active = 1 AND alpaca_api_key IS NOT NULL AND alpaca_api_key != '' AND active_stock_strategy != 'None' LIMIT 1")
        row = c.fetchone()
        
    if not row:
        # If no active users, check if today is a weekday (Monday-Friday)
        today = datetime.today()
        # 0 = Monday, 4 = Friday
        is_weekday = today.weekday() >= 0 and today.weekday() <= 4
        logger.info(f"No active Alpaca users found. Checking weekday status: {is_weekday}")
        return is_weekday
        
    # We have an active user! Let's get their keys and call /v2/clock
    user = database.get_user(row['telegram_chat_id'])
    try:
        clock = database.make_alpaca_request(user, "GET", "/v2/clock")
        is_open = clock.get("is_open", False)
        logger.info(f"Alpaca clock check: is_open = {is_open}")
        return is_open
    except Exception as e:
        logger.error(f"Failed to check market clock via Alpaca: {e}")
        today = datetime.today()
        return today.weekday() >= 0 and today.weekday() <= 4

async def run_theoretical_tally_engine(today_opens):
    logger.info("Running Theoretical Tally Engine...")
    
    # 1. Update/check open trades using yesterday's high/low
    import database
    with database.db_session() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM TheoreticalTrades WHERE strategy = 'Sherpa Velocity Pullback' AND status = 'open'")
        open_trades = c.fetchall()
    
        colnames = [desc[0] for desc in c.description]
        open_trades_dicts = [dict(zip(colnames, row)) for row in open_trades]
    
    for trade in open_trades_dicts:
        trade_id = trade['id']
        sym = trade['symbol']
        entry_price = trade['entry_price']
        tp_price = trade['tp_price']
        sl_price = trade['sl_price']
        position_size = trade.get('position_size')
        if position_size is None:
            position_size = 1000.0
        
        try:
            db_conn = sqlite3.connect(STOCK_DB_PATH)
            db_c = db_conn.cursor()
            db_c.execute("SELECT open, high, low, close, date FROM StockDailyData WHERE symbol = ? ORDER BY date DESC LIMIT 2", (sym,))
            rows = db_c.fetchall()
            db_conn.close()
            
            if len(rows) < 2:
                continue
                
            y_open, y_high, y_low, y_close, y_date = rows[0]
            
            # 1. Check yesterday's SL/TP hits FIRST (including gap opens, matching stock_backtester_daily.py)
            # If yesterday's bar hit SL or TP, the trade already closed yesterday before today's open.
            hit_gap_sl = y_open <= sl_price
            hit_gap_tp = y_open >= tp_price
            hit_sl = y_low <= sl_price
            hit_tp = y_high >= tp_price
            
            if hit_gap_sl or hit_gap_tp or hit_sl or hit_tp:
                close_time_ts = int(datetime.strptime(y_date, "%Y-%m-%d").timestamp())
                if hit_gap_sl:
                    close_price = y_open
                    status = 'sl'
                elif hit_gap_tp:
                    close_price = y_open
                    status = 'tp'
                elif hit_sl and hit_tp:
                    close_price = sl_price
                    status = 'sl'
                elif hit_sl:
                    close_price = sl_price
                    status = 'sl'
                else:
                    close_price = tp_price
                    status = 'tp'
                    
                pnl_raw = close_price - entry_price
                pnl_pct = (pnl_raw / entry_price) * 100
                pnl_usdt = position_size * (pnl_pct / 100)
                
                import database
                with database.db_session() as update_conn:
                    uc = update_conn.cursor()
                    uc.execute("""
                        UPDATE TheoreticalTrades 
                        SET close_time = ?, status = ?, pnl_raw = ?, pnl_pct = ?, pnl_usdt = ?
                        WHERE id = ?
                    """, (close_time_ts, status, pnl_raw, pnl_pct, pnl_usdt, trade_id))
                    
                    uc.execute("SELECT value FROM Config WHERE key = 'theoretical_balance'")
                    bal_row = uc.fetchone()
                    bal = float(bal_row[0]) if bal_row else 1000.0
                    new_bal = bal + pnl_usdt
                    uc.execute("UPDATE Config SET value = ? WHERE key = 'theoretical_balance'", (str(new_bal),))
                
                logger.info(f"Theoretical Trade CLOSED ({status.upper()}) for {sym}: PnL = {pnl_usdt:+.2f} USDT. New Balance: {new_bal:.2f}")
                
                # Broadcast SL/TP exit to all targets
                try:
                    from telegram import MessageEntity
                    from datetime import timezone
                    import database
                    all_targets = database.get_all_broadcast_targets()
                    close_dt = datetime.fromtimestamp(close_time_ts, tz=timezone.utc)
                    
                    exit_text_before = (
                        "📊 *FREE SIGNAL CLOSED* 📊\n"
                        "───────────────────────────────\n"
                        f"Symbol:        `{sym}`\n"
                        "Strategy:      Sherpa Velocity Pullback\n"
                        "Direction:     LONG 📈\n"
                        f"Exit Trigger:  {status.upper()}\n\n"
                        f"Entry Price:   ${entry_price:.2f}\n"
                        f"Exit Price:    ${close_price:.2f}\n"
                        f"Trade PnL:     {pnl_pct:+.2f}%\n"
                        "───────────────────────────────\n\n"
                        "Closed at: "
                    )
                    placeholder = close_dt.strftime("%Y-%m-%d %H:%M UTC")
                    exit_msg = exit_text_before + placeholder
                    for target_id in all_targets:
                        await send_telegram_message(target_id, exit_msg)
                except Exception as b_err:
                    logger.warning(f"Failed to send free exit broadcast to targets: {b_err}")
                continue
            
            # 2. Only if yesterday did NOT hit SL/TP, check dynamic exit (yesterday's close > SMA(5) or RSI(4) > 70) -> exit at today's open
            indicator_dict, _ = calculate_symbol_indicators_and_signal(sym)
            if indicator_dict:
                is_dynamic_exit = indicator_dict['close'] > indicator_dict['sma_5'] or indicator_dict['rsi'] > 70
                
                if is_dynamic_exit:
                    # Close trade at today's open!
                    today_open = today_opens.get(sym, y_close)
                    pnl_raw = today_open - entry_price
                    pnl_pct = (pnl_raw / entry_price) * 100
                    pnl_usdt = position_size * (pnl_pct / 100)
                    
                    with database.db_session() as update_conn:
                        uc = update_conn.cursor()
                        uc.execute("""
                            UPDATE TheoreticalTrades 
                            SET close_time = ?, status = 'dynamic_exit', pnl_raw = ?, pnl_pct = ?, pnl_usdt = ?
                            WHERE id = ?
                        """, (int(datetime.now().timestamp()), pnl_raw, pnl_pct, pnl_usdt, trade_id))
                        
                        uc.execute("SELECT value FROM Config WHERE key = 'theoretical_balance'")
                        bal_row = uc.fetchone()
                        bal = float(bal_row[0]) if bal_row else 1000.0
                        new_bal = bal + pnl_usdt
                        uc.execute("UPDATE Config SET value = ? WHERE key = 'theoretical_balance'", (str(new_bal),))
                        
                    logger.info(f"Theoretical Trade CLOSED (Dynamic Exit) for {sym}: PnL = {pnl_usdt:+.2f} USDT. New Balance: {new_bal:.2f}")
                    
                    # Broadcast dynamic exit to all targets
                    try:
                        from telegram import MessageEntity
                        from datetime import timezone
                        import database
                        all_targets = database.get_all_broadcast_targets()
                        now_ts = int(time.time())
                        close_dt = datetime.fromtimestamp(now_ts, tz=timezone.utc)
                        
                        exit_text_before = (
                            "📊 *FREE TRADE CLOSED* 📊\n"
                            "───────────────────────────────\n"
                            f"Symbol:        `{sym}`\n"
                            "Strategy:      Sherpa Velocity Pullback\n"
                            "Direction:     LONG 📈\n"
                            "Exit Trigger:  DYNAMIC EXIT (SMA5 or RSI > 70)\n\n"
                            f"Entry Price:   ${entry_price:.2f}\n"
                            f"Exit Price:    ${today_open:.2f}\n"
                            f"Trade PnL:     {pnl_pct:+.2f}%\n"
                            "───────────────────────────────\n\n"
                            "Closed at: "
                        )
                        placeholder = close_dt.strftime("%Y-%m-%d %H:%M UTC")
                        exit_msg = exit_text_before + placeholder
                        for target_id in all_targets:
                            await send_telegram_message(target_id, exit_msg)
                    except Exception as b_err:
                        logger.warning(f"Failed to send free exit broadcast to targets: {b_err}")
                    continue
                
        except Exception as e:
            logger.error(f"Error checking exit for theoretical trade {sym}: {e}")
            
    # 2. Check for new buy entries
    import stock_data_cache_daily
    candidate_theoretical = []
    for sym in stock_data_cache_daily.SYMBOLS:
        c.execute("SELECT 1 FROM TheoreticalTrades WHERE symbol = ? AND strategy = 'Sherpa Velocity Pullback' AND status = 'open'", (sym,))
        if c.fetchone():
            continue
            
        indicator_dict, signal = calculate_symbol_indicators_and_signal(sym)
        if signal == "LONG":
            o_price = today_opens.get(sym)
            if not o_price:
                continue
            atr = indicator_dict['atr']
            tp_price = o_price + 4.8 * atr
            sl_price = o_price - 3.0 * atr
            candidate_theoretical.append({
                'symbol': sym,
                'o_price': o_price,
                'tp_price': tp_price,
                'sl_price': sl_price,
                'atr': atr
            })

    if candidate_theoretical:
        c.execute("SELECT value FROM Config WHERE key = 'theoretical_balance'")
        bal_row = c.fetchone()
        bal = float(bal_row[0]) if bal_row else 1000.0
        
        n_cand = len(candidate_theoretical)
        max_notional_per_trade = min((bal * 0.98) / n_cand, bal * 0.25)
        
        for cand in candidate_theoretical:
            try:
                sym = cand['symbol']
                o_price = cand['o_price']
                tp_price = cand['tp_price']
                sl_price = cand['sl_price']
                atr = cand['atr']
                
                risk_amt = bal * 0.02
                sl_dist = 3.0 * atr
                if sl_dist <= 0:
                    continue
                qty_risk = risk_amt / sl_dist
                qty_margin = max_notional_per_trade / o_price
                shares = round(min(qty_risk, qty_margin), 4)
                if shares <= 0:
                    continue
                position_size_usd = shares * o_price
                
                c.execute("""
                    INSERT INTO TheoreticalTrades (symbol, strategy, side, entry_price, tp_price, sl_price, open_time, status, position_size)
                    VALUES (?, 'Sherpa Velocity Pullback', 'LONG', ?, ?, ?, ?, 'open', ?)
                """, (sym, o_price, tp_price, sl_price, int(datetime.now().timestamp()), position_size_usd))
                conn.commit()
                logger.info(f"🆕 Theoretical Trade OPENED: {sym} LONG at ${o_price:.2f} (SL: ${sl_price:.2f}, TP: ${tp_price:.2f}, Size: ${position_size_usd:.2f})")
                
                # Broadcast entry alert to all Telegram targets
                try:
                    from telegram import MessageEntity
                    from datetime import timezone
                    import database
                    all_targets = database.get_all_broadcast_targets()
                    
                    now_ts = int(time.time())
                    now_dt = datetime.fromtimestamp(now_ts, tz=timezone.utc)
                    
                    from web_api.disclaimer import NFA_SHORT_MARKDOWN
                    entry_text_before = (
                        "🏔️ *NEW FREE SIGNAL* 🏔️\n"
                        "───────────────────────────────\n"
                        f"Symbol:        `{sym}`\n"
                        "Strategy:      Sherpa Velocity Pullback\n"
                        "Direction:     LONG 📈\n"
                        "Risk Setting:  2.0%\n\n"
                        f"Free Entry: ${o_price:.2f}\n"
                        f"Take Profit (TP): ${tp_price:.2f}\n"
                        f"Stop Loss (SL):   ${sl_price:.2f}\n\n"
                        f"Free Position Size: {shares:.4f} shares (~${position_size_usd:.2f} USD)\n"
                        "───────────────────────────────\n"
                        f"Current Free Balance: ${bal:,.2f} USD\n\n"
                        "Signal time: "
                    )
                    placeholder = now_dt.strftime("%Y-%m-%d %H:%M UTC")
                    entry_msg = entry_text_before + placeholder + NFA_SHORT_MARKDOWN
                    
                    for target_id in all_targets:
                        await send_telegram_message(target_id, entry_msg)
                        

                except Exception as b_err:
                    logger.warning(f"Failed to send free signal entry broadcast to targets: {b_err}")
                    
            except Exception as e:
                logger.error(f"Failed to open theoretical trade for {cand.get('symbol')}: {e}")
                
    conn.close()


async def run_hourly_portfolio_sync(today_opens=None):
    logger.info("Running Hourly Portfolio Sync & Dynamic Exits...")
    if today_opens is None:
        today_opens = fetch_today_open_prices()
    
    import database
    import time
    from telegram import MessageEntity
    from datetime import datetime, timezone
    
    active_users = database.get_all_active_stock_users()
    if not active_users:
        return
        
    for user in active_users:
        chat_id = user.get('telegram_chat_id')
        web_user_id = user.get('web_user_id')
        strategy_name = user.get("active_stock_strategy", "None")
        if not user or strategy_name == "None":
            continue
            
        try:
            positions = await database.make_alpaca_request_async(user, "GET", "/v2/positions")
            active_positions = {p['symbol']: p for p in positions if float(p.get("qty", 0)) != 0}
            
            # Reconcile external closures
            import database
            with database.db_session() as conn_active:
                c_active = conn_active.cursor()
                if chat_id:
                    c_active.execute("SELECT id, symbol, entry_price, tp_price, sl_price, qty, strategy, open_time FROM AlpacaActiveTrades WHERE telegram_chat_id = ? AND status = 'open'", (chat_id,))
                else:
                    c_active.execute("SELECT id, symbol, entry_price, tp_price, sl_price, qty, strategy, open_time FROM AlpacaActiveTrades WHERE web_user_id = ? AND status = 'open'", (web_user_id,))
                open_db_trades = c_active.fetchall()
            
            for row in open_db_trades:
                trade_db_id = row[0]
                sym = row[1]
                entry_price_db = float(row[2]) if row[2] else 0.0
                tp_price = float(row[3]) if row[3] else None
                sl_price = float(row[4]) if row[4] else None
                qty_db = float(row[5]) if row[5] else 0.0
                trade_strategy = (row[6] or "").strip() if len(row) > 6 else ""
                open_time_raw = row[7] if len(row) > 7 and row[7] else 0
                
                if sym not in active_positions:
                    # Missing from Alpaca - manually closed!
                    orders = await database.make_alpaca_request_async(user, "GET", f"/v2/orders?status=closed&symbols={sym}&limit=1")
                    close_price = entry_price_db
                    if orders and len(orders) > 0:
                        cp = float(orders[0].get('filled_avg_price') or orders[0].get('limit_price') or entry_price_db)
                        if cp > 0: close_price = cp
                    else:
                        close_price = today_opens.get(sym, entry_price_db)
                        
                    pnl_raw = (close_price - entry_price_db) * qty_db
                    pnl_pct = ((close_price - entry_price_db) / entry_price_db) * 100 if entry_price_db > 0 else 0
                    now_ts = int(time.time())
                    
                    database.close_alpaca_trade(trade_id=trade_db_id, close_time=now_ts * 1000, close_price=close_price, pnl_raw=pnl_raw, pnl_pct=pnl_pct)
                    
                    msg = (
                        f"🔄 *Alpaca Portfolio Sync*\n\n"
                        f"Detected external closure of **{sym}** LONG position.\n"
                        f"• Est. Exit Price: `${close_price:.2f}`\n"
                        f"• Estimated Trade PnL: *{pnl_pct:+.2f}%* (${pnl_raw:+.2f})\n"
                        "Database updated to reflect closed status."
                    )
                    if chat_id:
                        await send_telegram_message(chat_id, msg)
                    logger.info(f"Marked {sym} as externally closed for {chat_id or web_user_id}.")
                    continue
                
                # Exists in active positions, run Phase 1 Dynamic Exits
                pos = active_positions[sym]
                
                db_conn = sqlite3.connect(STOCK_DB_PATH)
                db_c = db_conn.cursor()
                db_c.execute("SELECT high, low FROM StockDailyData WHERE symbol = ? ORDER BY date DESC LIMIT 1", (sym,))
                y_row = db_c.fetchone()
                db_conn.close()
                y_high = y_row[0] if y_row else 0.0
                y_low = y_row[1] if y_row else 999999.0

                effective_strategy = trade_strategy or strategy_name
                is_ai_rec_or_manual = (
                    effective_strategy.lower().startswith("ai rec")
                    or effective_strategy.lower() == "manual"
                )
                open_ts_sec = (open_time_raw / 1000.0) if open_time_raw > 1e12 else float(open_time_raw)
                opened_today = False
                if open_ts_sec > 0:
                    from zoneinfo import ZoneInfo
                    tz_et = ZoneInfo('US/Eastern')
                    opened_today = datetime.fromtimestamp(open_ts_sec, tz=tz_et).date() >= datetime.now(tz_et).date()

                is_custom = effective_strategy not in ["Mean Reversion Scalper", "Valkyrie Elite Scalper", "Sherpa Velocity Pullback", "None"] and not is_ai_rec_or_manual
                exit_reason = None
                
                if not is_ai_rec_or_manual and not opened_today:
                    if is_custom:
                        strategy_config = database.get_custom_strategy_config(user_id=web_user_id, name=effective_strategy)
                        if strategy_config:
                            from custom_strategy_interpreter import CustomStrategyInterpreter
                            import pandas as pd
                            interpreter = CustomStrategyInterpreter(strategy_config)
                            
                            db_conn_2 = sqlite3.connect(STOCK_DB_PATH)
                            df = pd.read_sql_query("SELECT * FROM StockDailyData WHERE symbol = ? ORDER BY date ASC", db_conn_2, params=(sym,))
                            db_conn_2.close()
                            if len(df) >= 60:
                                df['date'] = pd.to_datetime(df['date'])
                                df.set_index('date', inplace=True)
                                df.sort_index(inplace=True)
                                processed_df = interpreter.build_indicators(df)
                                if interpreter.evaluate_conditions(processed_df, len(processed_df)-1, interpreter.exit_conditions):
                                    exit_reason = f"Dynamic Exit ({effective_strategy})"
                    elif effective_strategy == "Sherpa Velocity Pullback":
                        indicator_dict, _ = calculate_symbol_indicators_and_signal(sym)
                        if indicator_dict and (indicator_dict['close'] > indicator_dict['sma_5'] or indicator_dict['rsi'] > 70):
                            exit_reason = "Dynamic Exit (SMA5 or RSI > 70)"
                
                if not exit_reason:
                    if sl_price and y_low <= sl_price:
                        exit_reason = "STOP LOSS"
                    elif tp_price and y_high >= tp_price:
                        exit_reason = "TAKE PROFIT"
                
                if exit_reason:
                    logger.info(f"{exit_reason} triggered for real user {chat_id or f'web_{web_user_id}'} symbol {sym}. Liquidating...")
                    try:
                        await database.make_alpaca_request_async(user, "DELETE", f"/v2/positions/{sym}")
                        
                        entry_price = float(pos['avg_entry_price']) if pos.get('avg_entry_price') else entry_price_db
                        close_price = float(pos.get('current_price', today_opens.get(sym, entry_price)))
                        qty_val = float(pos['qty'])
                        
                        pnl_raw = float(pos.get('unrealized_pl', (close_price - entry_price) * qty_val))
                        pnl_pct = float(pos.get('unrealized_plpc', ((close_price - entry_price) / entry_price if entry_price > 0 else 0))) * 100
                        
                        now_ts = int(time.time())
                        database.close_alpaca_trade(
                            trade_id=trade_db_id,
                            close_time=now_ts * 1000,
                            close_price=close_price,
                            pnl_raw=pnl_raw,
                            pnl_pct=pnl_pct
                        )
                        logger.info(f"Closed trade in local DB for {sym} (ID: {trade_db_id}). PnL: {pnl_pct:+.2f}%")
                        
                        now_dt = datetime.fromtimestamp(now_ts, tz=timezone.utc)
                        close_text_before = (
                            "🦙 *Alpaca Stock Strategy: Exit Triggered* 🦙\n\n"
                            f"Exited **{sym}** LONG position.\n"
                            f"• Trigger: `{exit_reason}`\n"
                            f"• Symbol: `{sym}`\n"
                            f"• Qty: `{pos['qty']}` shares\n"
                            f"• Entry Price: `${entry_price:.2f}`\n"
                            f"• Approximate Exit Price: `${close_price:.2f}`\n"
                            "🚀 _Associated Stop-Loss and Take-Profit orders have been automatically cancelled._\n\n"
                            "Closed at: "
                         )
                        placeholder = now_dt.strftime("%Y-%m-%d %H:%M UTC")
                        msg_close = close_text_before + placeholder
                        if chat_id:
                            await send_telegram_message(chat_id, msg_close)
                        
                    except Exception as e:
                        logger.error(f"Failed to liquidate real user {chat_id or f'web_{web_user_id}'} position {sym}: {e}")
                        if chat_id:
                            await send_telegram_message(chat_id, f"⚠️ *Alpaca Alert*: Failed to close position for {sym} ({exit_reason}): {e}")

        except Exception as u_err:
            logger.error(f"Error processing hourly sync for user {chat_id}: {u_err}")

async def run_real_trader_execution(today_opens):
    logger.info("Running Real Trader Execution Engine...")
    
    # Run Phase 1 Sync first to clear out closures
    await run_hourly_portfolio_sync(today_opens)
    
    import database
    active_users = database.get_all_active_stock_users()
        
    if not active_users:
        logger.info("No active Alpaca users to execute trades for.")
        return
        
    for user in active_users:
        chat_id = user.get('telegram_chat_id')
        web_user_id = user.get('web_user_id')
        strategy_name = user.get("active_stock_strategy", "None")
        if not user or strategy_name == "None":
            continue
            
        logger.info(f"Processing real trade execution for user chat_id={chat_id} web_user_id={web_user_id}...")
        
        try:
            # 1. Fetch current positions on Alpaca
            positions = await database.make_alpaca_request_async(user, "GET", "/v2/positions")
            active_positions = {p['symbol']: p for p in positions if float(p.get("qty", 0)) != 0}
            
            # Graceful strategy retirement check
            is_disabled = database.is_strategy_disabled(strategy_name)
            if is_disabled and len(active_positions) == 0:
                database.migrate_user_if_no_open_positions(chat_id, web_user_id=web_user_id)
                logger.info(f"User {chat_id or f'web_{web_user_id}'} stock strategy retired gracefully (0 active positions).")
                continue
            
            # --- PHASE 1: PROCESS EXITS & SYNC ---
            # Now handled by hourly portfolio sync. We call it here to ensure it runs during morning sweeps.
            # (Note: we don't need to re-fetch positions since it fetches them inside run_hourly_portfolio_sync, 
            # but we run it anyway for safety)
            
            # --- PHASE 2: PROCESS NEW BUY ENTRIES ---
            if is_disabled:
                logger.info(f"Stock strategy is disabled. Skipping new entries for user {chat_id or f'web_{web_user_id}'}.")
                continue
            
            is_custom = strategy_name not in ["Mean Reversion Scalper", "Valkyrie Elite Scalper", "Sherpa Velocity Pullback"]
            strategy_config = None
            interpreter = None
            if is_custom:
                strategy_config = database.get_custom_strategy_config(user_id=web_user_id, name=strategy_name)
                if not strategy_config:
                    logger.error(f"Strategy config not found for {strategy_name}")
                    continue
                from custom_strategy_interpreter import CustomStrategyInterpreter
                import pandas as pd
                interpreter = CustomStrategyInterpreter(strategy_config)
            
            import stock_data_cache_daily
            candidate_real_trades = []
            for sym in stock_data_cache_daily.SYMBOLS:
                if sym in active_positions:
                    continue
                    
                signal = None
                atr = 0.0
                if is_custom:
                    db_conn = sqlite3.connect(STOCK_DB_PATH)
                    df = pd.read_sql_query("SELECT * FROM StockDailyData WHERE symbol = ? ORDER BY date ASC", db_conn, params=(sym,))
                    db_conn.close()
                    if df.empty or len(df) < 60:
                        continue
                    df['date'] = pd.to_datetime(df['date'])
                    df.set_index('date', inplace=True)
                    df.sort_index(inplace=True)
                    processed_df = interpreter.build_indicators(df)
                    signal = interpreter.check_signal(processed_df, len(processed_df)-1)
                    if signal == "LONG":
                        atr = float(processed_df.get('atr', processed_df['close']).iloc[-1])
                        o_price = today_opens.get(sym)
                        if not o_price: continue
                        D = strategy_config.get("risk", {}).get("sl_atr_mult", 3.0) * atr
                        tp_price = o_price + (strategy_config.get("risk", {}).get("rr_ratio", 1.5) * D)
                        sl_price = o_price - D
                        candidate_real_trades.append({
                            'symbol': sym,
                            'o_price': o_price,
                            'tp_price': tp_price,
                            'sl_price': sl_price,
                            'sl_dist': D,
                            'atr': atr
                        })
                else:
                    indicator_dict, signal = calculate_symbol_indicators_and_signal(sym)
                    if signal == "LONG":
                        o_price = today_opens.get(sym)
                        if not o_price: continue
                        atr = indicator_dict['atr']
                        tp_price = o_price + 4.8 * atr
                        sl_price = o_price - 3.0 * atr
                        candidate_real_trades.append({
                            'symbol': sym,
                            'o_price': o_price,
                            'tp_price': tp_price,
                            'sl_price': sl_price,
                            'sl_dist': 3.0 * atr,
                            'atr': atr
                        })

            if candidate_real_trades:
                try:
                    account = await database.make_alpaca_request_async(user, "GET", "/v2/account")
                    is_healthy, health_reason = database.check_alpaca_account_health(account)
                    if not is_healthy:
                        logger.warning(f"Skipping buys for {chat_id or f'web_{web_user_id}'}: {health_reason}")
                        if chat_id:
                            await send_telegram_message(chat_id, f"⚠️ *Alpaca Trade Skipped*\n{health_reason}")
                        continue

                    equity = float(account.get("equity", 0) or account.get("portfolio_value", 0))
                    buying_power = float(account.get("buying_power") or account.get("cash") or equity)

                    # Skip any symbols that already have an open/pending order on Alpaca
                    pending_order_symbols = set()
                    try:
                        open_orders = await database.make_alpaca_request_async(user, "GET", "/v2/orders?status=open")
                        if isinstance(open_orders, list):
                            pending_order_symbols = {o.get("symbol") for o in open_orders if o.get("symbol")}
                    except Exception as ord_err:
                        logger.warning(f"Failed to check open orders for {chat_id or f'web_{web_user_id}'}: {ord_err}")

                    candidate_real_trades = [c for c in candidate_real_trades if c['symbol'] not in pending_order_symbols]
                    if not candidate_real_trades:
                        continue
                    
                    n_trades = len(candidate_real_trades)
                    MAX_SINGLE_POSITION_PCT = 0.25  # Cap single-stock exposure at 25% of account equity
                    max_notional_per_trade = min(
                        (buying_power * 0.98) / n_trades,
                        equity * MAX_SINGLE_POSITION_PCT
                    ) if n_trades > 0 else 0
                    user_risk = float(user.get('stock_risk_pct', 2.0)) / 100.0
                    risk_amt = equity * user_risk
                    
                    for cand in candidate_real_trades:
                        sym = cand['symbol']
                        o_price = cand['o_price']
                        tp_price = cand['tp_price']
                        sl_price = cand['sl_price']
                        sl_dist = cand['sl_dist']
                        
                        if sl_dist <= 0 or o_price <= 0:
                            continue
                            
                        qty_risk = risk_amt / sl_dist
                        qty_margin = max_notional_per_trade / o_price if max_notional_per_trade > 0 else 0
                        qty = round(min(qty_risk, qty_margin), 4)
                        
                        # Enforce Alpaca's minimum cost basis requirement ($1.00)
                        if qty * o_price < 1.0 and buying_power * 0.98 >= 1.05:
                            qty = round(1.05 / o_price, 4)
                        
                        if qty <= 0 or qty * o_price < 1.0:
                            logger.warning(f"Sizing quantity is insufficient for {sym} (User: {chat_id or f'web_{web_user_id}'}). Cost basis ${qty * o_price:.2f} < $1.00 min.")
                            continue
                            
                        from datetime import timezone
                        today_tag = datetime.now(timezone.utc).strftime("%Y%m%d")
                        uid_tag = str(chat_id or f"w{web_user_id}")
                        client_oid = f"svp_{sym}_{today_tag}_{uid_tag}"[:48]
                        order_payload = {
                            "symbol": sym,
                            "qty": str(qty),
                            "side": "buy",
                            "type": "market",
                            "time_in_force": "day",
                            "client_order_id": client_oid
                        }
                        
                        logger.info(f"Submitting fractional market order for user {chat_id or f'web_{web_user_id}'} symbol {sym}: {order_payload}")
                        res = await database.make_alpaca_request_async(user, "POST", "/v2/orders", json_data=order_payload)

                        # Resolve actual fill price & qty from Alpaca order response
                        actual_entry = o_price
                        actual_qty = qty
                        if isinstance(res, dict):
                            fill_p = float(res.get("filled_avg_price") or 0)
                            fill_q = float(res.get("filled_qty") or 0)
                            if fill_p <= 0 and res.get("id"):
                                try:
                                    await asyncio.sleep(0.6)
                                    polled = await database.make_alpaca_request_async(user, "GET", f"/v2/orders/{res['id']}")
                                    if isinstance(polled, dict):
                                        fill_p = float(polled.get("filled_avg_price") or 0)
                                        fill_q = float(polled.get("filled_qty") or fill_q or 0)
                                except Exception:
                                    pass
                            if fill_p > 0:
                                actual_entry = fill_p
                            if fill_q > 0:
                                actual_qty = fill_q
                        
                        # Store in local tracking DB
                        open_ts = int(time.time() * 1000)
                        database.add_alpaca_active_trade(
                            chat_id=chat_id,
                            symbol=sym,
                            qty=actual_qty,
                            entry_price=actual_entry,
                            tp_price=tp_price,
                            sl_price=sl_price,
                            open_time=open_ts,
                            web_user_id=web_user_id,
                            strategy=strategy_name
                        )
                        
                        from telegram import MessageEntity
                        now_ts = int(time.time())
                        now_dt = datetime.fromtimestamp(now_ts, tz=timezone.utc)
                        buy_text_before = (
                            "🦙 *Alpaca Stock Strategy: Buy Signal Triggered* 🦙\n\n"
                            f"Entered **{sym}** LONG at today's open.\n"
                            f"• Symbol: `{sym}`\n"
                            f"• Qty: `{actual_qty}` shares\n"
                            f"• Entry Price: `${actual_entry:.2f}`\n"
                            f"• Take Profit: `${tp_price:.2f}`\n"
                            f"• Stop Loss: `${sl_price:.2f}`\n"
                            f"• Risk Allocated: `${risk_amt:.2f}` ({user.get('stock_risk_pct', 2.0)}% of equity)\n\n"
                            "Signal time: "
                        )
                        placeholder = now_dt.strftime("%Y-%m-%d %H:%M UTC")
                        buy_msg = buy_text_before + placeholder
                        if chat_id:
                            await send_telegram_message(chat_id, buy_msg)
                        else:
                            logger.info(f"Buy trade logged for web user {web_user_id}. Symbol: {sym}")
                        
                except Exception as e:
                    logger.error(f"Failed to execute real trade batch for user {chat_id or f'web_{web_user_id}'}: {e}")
                    if chat_id:
                        await send_telegram_message(chat_id, f"⚠️ *Alpaca Alert*: Buy signals failed to execute: {e}")
                        
        except Exception as e:
            logger.error(f"Error executing trades for user {chat_id or f'web_{web_user_id}'}: {e}")

async def process_pending_market_orders():
    """
    Processes queued stock orders when the market opens.
    Enforces the 1.0% Late Entry safety rule:
    - If price opened > 1.0% above entry (for LONG), abort auto-execute & send Late Entry email.
    - Else if action_type == 'auto_execute', execute trade & send notification email.
    - Else (action_type == 'email_reminder'), send reminder email.
    """
    import database
    import time
    from web_api.email_service import get_market_open_reminder_html, send_alert_email
    
    try:
        with database.db_session() as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM PendingMarketOrders WHERE status = 'pending'")
            rows = c.fetchall()
            if not rows:
                return
                
            orders = [dict(r) for r in rows]
            logger.info(f"Found {len(orders)} pending market orders to process at market open.")
            
            for o in orders:
                order_id = o['id']
                user_id = o['user_id']
                signal_id = o['signal_id']
                symbol = o['symbol']
                action_type = o['action_type']
                token = o['token']
                
                # Fetch theoretical trade signal
                t = database.get_theoretical_trade(signal_id)
                if not t or t.get('status') != 'open':
                    c.execute("UPDATE PendingMarketOrders SET status = 'expired' WHERE id = ?", (order_id,))
                    conn.commit()
                    continue
                    
                entry_price = float(t.get('entry_price', 0))
                tp_price = float(t.get('tp_price', 0))
                sl_price = float(t.get('sl_price', 0))
                side = t.get('side', 'LONG')
                strategy = t.get('strategy', 'Sherpa Velocity Pullback')
                
                # Fetch user details to get email & chat_id
                user_email = None
                if user_id > 1000000:
                    chat_id = user_id
                    u_db = database.get_user(chat_id)
                    if u_db:
                        user_email = u_db.get('email')
                else:
                    chat_id = user_id + 1000000000
                    try:
                        import web_api.db_web as db_web
                        web_u = db_web.get_web_user_by_id(user_id)
                        if web_u:
                            user_email = web_u.get('email')
                    except Exception as web_err:
                        logger.error(f"Error fetching web user for pending order: {web_err}")

                # Fetch current market price via Alpaca
                current_price = entry_price
                try:
                    import aiohttp
                    import utils_gcp
                    url = f"https://data.alpaca.markets/v2/stocks/bars/latest?symbols={symbol}"
                    sys_key = utils_gcp.get_secret("ALPACA_API_KEY") or os.getenv("ALPACA_API_KEY", "")
                    sys_sec = utils_gcp.get_secret("ALPACA_API_SECRET") or os.getenv("ALPACA_API_SECRET", "")
                    headers = {"APCA-API-KEY-ID": sys_key, "APCA-API-SECRET-KEY": sys_sec}
                    async with aiohttp.ClientSession() as session:
                        async with session.get(url, headers=headers) as resp:
                            if resp.status == 200:
                                b_data = await resp.json()
                                bars = b_data.get("bars", {})
                                if symbol in bars:
                                    current_price = float(bars[symbol].get('c', entry_price))
                except Exception as price_err:
                    logger.error(f"Error fetching current price for pending order {symbol}: {price_err}")
                    
                is_long = side.upper() in ['BUY', 'LONG', 'L']
                if is_long:
                    diff_pct = ((current_price - entry_price) / entry_price) * 100 if entry_price > 0 else 0
                else:
                    diff_pct = ((entry_price - current_price) / entry_price) * 100 if entry_price > 0 else 0
                    
                is_late_entry = diff_pct > 1.0 or (is_long and (current_price <= sl_price or current_price >= tp_price))
                
                # Check if we should override auto_execute to late entry email
                if action_type == 'auto_execute' and not is_late_entry:
                    from bot.handlers.trading import execute_manual_trade
                    success, msg = await execute_manual_trade(chat_id, signal_id)
                    now_ts = int(time.time())
                    if success:
                        c.execute("UPDATE PendingMarketOrders SET status = 'executed', executed_at = ? WHERE id = ?", (now_ts, order_id))
                        conn.commit()
                        if user_email:
                            subject = f"🚀 Live Trade Executed on Market Open: {symbol}"
                            html = get_market_open_reminder_html(symbol, side, strategy, entry_price, tp_price, sl_price, current_price, token, is_late_entry=False, diff_pct=diff_pct)
                            send_alert_email(user_email, subject, html)
                    else:
                        c.execute("UPDATE PendingMarketOrders SET status = 'failed', error_log = ? WHERE id = ?", (str(msg), order_id))
                        conn.commit()
                else:
                    # Send reminder / late entry warning email
                    c.execute("UPDATE PendingMarketOrders SET status = ? WHERE id = ?", ('overridden_late_entry' if is_late_entry else 'reminded', order_id))
                    conn.commit()
                    if user_email:
                        subject = f"⚠️ Late Entry Alert: {symbol}" if is_late_entry else f"⏰ Market Open Signal Reminder: {symbol}"
                        html = get_market_open_reminder_html(symbol, side, strategy, entry_price, tp_price, sl_price, current_price, token, is_late_entry=is_late_entry, diff_pct=diff_pct)
                        send_alert_email(user_email, subject, html)
    except Exception as e:
        logger.error(f"Error in process_pending_market_orders: {e}")

async def main():
    logger.info("Starting Daily stock swing execution...")
    
    # 1. Market clock check
    if not check_is_market_open():
        logger.info("US Equities Market is closed today. Skipping swing execution.")
        return
        
    # Process queued pending market orders at market open
    try:
        await process_pending_market_orders()
    except Exception as e:
        logger.error(f"Error processing pending market orders: {e}")
        
    # 2. Update stock daily cache from Alpaca
    try:
        update_stock_daily_cache()
    except Exception as e:
        logger.error(f"Error updating stock cache: {e}")
        try:
            from utils_error import send_telegram_alert
            send_telegram_alert("Stock Trading Engine (Cache Update)", e)
        except: pass
        
    # 3. Fetch today's real-time open prices (or fallbacks)
    today_opens = fetch_today_open_prices()
    
    # 4. Run theoretical tally engine
    try:
        await run_theoretical_tally_engine(today_opens)
    except Exception as e:
        logger.error(f"Error running theoretical engine: {e}")
        try:
            from utils_error import send_telegram_alert
            send_telegram_alert("Stock Trading Engine (Theoretical Tally)", e)
        except: pass
        
    # 5. Run real user execution
    try:
        await run_real_trader_execution(today_opens)
    except Exception as e:
        logger.error(f"Error running real trader execution: {e}")
        try:
            from utils_error import send_telegram_alert
            send_telegram_alert("Stock Trading Engine (Real Execution)", e)
        except: pass
        
    logger.info("Daily stock swing execution completed successfully!")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        logger.error("Fatal exception in stock trading engine: %s", e, exc_info=True)
        try:
            from utils_error import send_telegram_alert
            send_telegram_alert("Stock Trading Engine (live_bot_multi_alpaca.py)", e)
        except Exception as alert_err:
            logger.error("Failed to send Telegram alert for stock engine crash: %s", alert_err)

