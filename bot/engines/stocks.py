import os
import json
import time
import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import aiohttp

import database
import utils_gcp
from bot.config import logger

# Cached Alpaca /v2/clock state (respects US market holidays & early-close half-days)
_ALPACA_CLOCK_CACHE = {"is_open": None, "fetched_at": 0.0}
_ALPACA_CLOCK_TTL_SEC = 300.0

async def is_us_market_open_alpaca():
    """
    Returns True if US equities market is currently open using Alpaca's /v2/clock
    (cached for 5 minutes; respects holidays and early-close days).
    Falls back to US/Eastern weekday 9:30 AM - 4:00 PM if Alpaca clock is unreachable.
    """
    now_mono = time.monotonic()
    if _ALPACA_CLOCK_CACHE["is_open"] is not None and (now_mono - _ALPACA_CLOCK_CACHE["fetched_at"]) < _ALPACA_CLOCK_TTL_SEC:
        return bool(_ALPACA_CLOCK_CACHE["is_open"])

    try:
        api_key = utils_gcp.get_secret("ALPACA_API_KEY") or os.getenv("ALPACA_API_KEY")
        api_secret = utils_gcp.get_secret("ALPACA_API_SECRET") or os.getenv("ALPACA_API_SECRET")
        if api_key and api_secret:
            base_url = "https://paper-api.alpaca.markets" if str(api_key).startswith("PK") else "https://api.alpaca.markets"
            headers = {
                "APCA-API-KEY-ID": api_key,
                "APCA-API-SECRET-KEY": api_secret,
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{base_url}/v2/clock", headers=headers, timeout=aiohttp.ClientTimeout(total=8)) as resp:
                    if resp.status == 200:
                        clock = await resp.json()
                        is_open = bool(clock.get("is_open", False))
                        _ALPACA_CLOCK_CACHE["is_open"] = is_open
                        _ALPACA_CLOCK_CACHE["fetched_at"] = now_mono
                        return is_open
    except Exception as clock_err:
        logger.warning(f"Alpaca /v2/clock check failed ({clock_err}); falling back to ET weekday schedule.")

    tz_et = ZoneInfo('US/Eastern')
    now_et = datetime.now(tz_et)
    return now_et.weekday() < 5 and ((now_et.hour == 9 and now_et.minute >= 30) or (10 <= now_et.hour < 16))

async def alpaca_equities_engine(application):
    """
    Alpaca Stocks Daily Scheduler
    
    Unlike crypto which trades 24/7, this engine targets traditional market hours.
    It calculates the time until the next US market open (9:31 AM EST) and sleeps 
    asynchronously until that exact moment.
    
    Upon waking, it offloads the heavy lifting to `live_bot_multi_alpaca.main()`, 
    which handles the daily swing trading logic (selling previous positions and buying new ones).
    """
    import live_bot_multi_alpaca

    logger.debug("🦙 Starting Alpaca Stocks Daily Scheduler (9:31 AM EST)...")
    
    # Run cache catch-up update on scheduler startup in a non-blocking background task
    async def run_startup_cache_update():
        try:
            logger.debug("🏔️ Startup: Checking and updating stock daily cache...")
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, live_bot_multi_alpaca.update_stock_daily_cache)
            logger.debug("🏔️ Startup: Stock daily cache check/update completed.")
        except Exception as startup_err:
            logger.error(f"Error checking daily stock cache on startup: {startup_err}")

    asyncio.create_task(run_startup_cache_update())

    while True:
        try:
            tz = ZoneInfo('US/Eastern')
            now = datetime.now(tz)
            
            # Target is 9:31:00 AM EST today
            target = now.replace(hour=9, minute=31, second=0, microsecond=0)
            if now >= target:
                target += timedelta(days=1)
                
            wait_time = (target - now).total_seconds()
            logger.debug(f"Alpaca Stocks Scheduler sleeping for {wait_time:.1f}s until next run at {target.strftime('%Y-%m-%d %H:%M:%S %Z')}")
            
            await asyncio.sleep(wait_time)
            
            logger.debug("🦙 Waking up! Running daily stock swing execution...")
            await live_bot_multi_alpaca.main()
            
            # Prevent double-fire by sleeping 60 seconds
            await asyncio.sleep(60)
            
        except asyncio.CancelledError:
            logger.debug("🦙 Alpaca Stocks Daily Scheduler task cancelled.")
            break
        except Exception as e:
            logger.error(f"🦙 Alpaca Stocks Daily Scheduler error: {e}")
            await asyncio.sleep(60)

async def alpaca_fractional_monitor_engine(application):
    """
    Monitors active fractional stock trades via Alpaca Data API.
    Checks if the recent High or Low crossed TP/SL, and executes an exit.
    """
    logger.debug("🦙 Starting Alpaca Fractional Shares Monitor Task (5m Loop)...")
    
    while True:
        try:
            # Sleep 5 minutes between checks
            await asyncio.sleep(300)

            # Only attempt live stock TP/SL exits when US market is actually open (via Alpaca /v2/clock)
            tz_et = ZoneInfo('US/Eastern')
            now_et = datetime.now(tz_et)
            if not await is_us_market_open_alpaca():
                continue

            open_trades = database.get_open_alpaca_trades()
            if not open_trades:
                continue
                
            # Group by user to use their respective API keys
            trades_by_user = {}
            for t in open_trades:
                cid = t['telegram_chat_id']
                if cid not in trades_by_user:
                    trades_by_user[cid] = []
                trades_by_user[cid].append(t)
                
            async with aiohttp.ClientSession() as session:
                for chat_id, user_trades in trades_by_user.items():
                    user = database.get_user(chat_id) if chat_id is not None else None
                    is_web_fallback = False
                    if not user or not user.get('alpaca_api_key'):
                        # Fallback to WebUsers if opened via web-only account
                        web_uid = user_trades[0].get('web_user_id') or (int(chat_id) - 1000000000 if chat_id is not None and int(chat_id) >= 1000000000 else None)
                        if web_uid:
                            try:
                                from web_api.db_web import get_web_user_by_id
                                user = get_web_user_by_id(web_uid)
                                is_web_fallback = True
                            except Exception:
                                pass
                    if not user or not user.get('alpaca_api_key'):
                        continue

                    # Verify actual live Alpaca positions first so we never sell/short a stale DB row
                    try:
                        live_pos_list = await database.make_alpaca_request_async(user, "GET", "/v2/positions")
                        if not isinstance(live_pos_list, list):
                            logger.warning(f"Unexpected /v2/positions response for user {chat_id}; skipping cycle.")
                            continue
                        live_positions = {
                            p['symbol']: p for p in live_pos_list
                            if p.get('symbol') and float(p.get('qty', 0) or 0) > 0
                        }
                    except Exception as pos_err:
                        logger.warning(f"Failed to fetch /v2/positions for user {chat_id}: {pos_err}; skipping cycle.")
                        continue

                    # Reconcile any stale open DB trades that are no longer held on Alpaca (without placing orders)
                    held_user_trades = []
                    for t in user_trades:
                        sym = t['symbol']
                        if sym not in live_positions:
                            try:
                                entry_p = float(t.get('entry_price') or 0)
                                qty_db = float(t.get('qty') or 0)
                                close_p = entry_p
                                orders = await database.make_alpaca_request_async(
                                    user, "GET", f"/v2/orders?status=closed&symbols={sym}&limit=5"
                                )
                                if isinstance(orders, list):
                                    sell_orders = [
                                        o for o in orders
                                        if o.get('side') == 'sell' and float(o.get('filled_avg_price') or 0) > 0
                                    ]
                                    if sell_orders:
                                        close_p = float(sell_orders[0]['filled_avg_price'])
                                pnl_raw = (close_p - entry_p) * qty_db if entry_p > 0 else 0.0
                                pnl_pct = ((close_p - entry_p) / entry_p) * 100 if entry_p > 0 else 0.0
                                database.close_alpaca_trade(t['id'], int(time.time() * 1000), close_p, pnl_raw, pnl_pct)
                                logger.info(f"Reconciled stale AlpacaActiveTrades row {t['id']} ({sym}) for {chat_id} — not held in Alpaca (no sell order sent).")
                            except Exception as rec_err:
                                logger.error(f"Failed to reconcile stale trade {t.get('id')} ({sym}) for {chat_id}: {rec_err}")
                        else:
                            held_user_trades.append(t)

                    if not held_user_trades:
                        continue

                    symbols = list(dict.fromkeys(t['symbol'] for t in held_user_trades))
                    sym_str = ",".join(symbols)
                    
                    # Always specify feed=iex so standard Alpaca accounts don't get HTTP 403 SIP errors
                    url = f"https://data.alpaca.markets/v2/stocks/snapshots?symbols={sym_str}&feed=iex"
                    headers = {
                        "APCA-API-KEY-ID": user.get('alpaca_api_key'),
                        "APCA-API-SECRET-KEY": user.get('alpaca_api_secret')
                    }
                    
                    async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                        if resp.status != 200:
                            logger.error(f"Alpaca data fetch failed for user {chat_id}: {resp.status}")
                            continue
                        data = await resp.json()
                        
                        for trade in held_user_trades:
                            sym = trade['symbol']
                            if sym not in data:
                                continue
                            
                            snapshot = data[sym]
                            daily_bar = snapshot.get("dailyBar") or {}
                            latest_trade = snapshot.get("latestTrade") or {}
                            latest_price = float(latest_trade.get("p") or 0)
                            close_price = float(daily_bar.get("c") or latest_price or 0)
                            if close_price <= 0:
                                continue

                            high_price = max(float(daily_bar.get('h') or 0), latest_price, close_price)
                            low_candidates = [p for p in [float(daily_bar.get('l') or 0), latest_price, close_price] if p > 0]
                            low_price = min(low_candidates) if low_candidates else close_price
                            
                            tp = float(trade.get('tp_price') or 0)
                            sl = float(trade.get('sl_price') or 0)
                            qty = float(trade.get('qty') or 0)
                            
                            exit_reason = None
                            exit_price = None
                            
                            if tp > 0 and high_price >= tp:
                                exit_reason = "TAKE PROFIT"
                                exit_price = close_price if latest_price >= tp else tp
                            elif sl > 0 and low_price <= sl:
                                exit_reason = "STOP LOSS"
                                exit_price = close_price if latest_price <= sl else sl
                            else:
                                # Only evaluate strategy dynamic exits for trades opened on a prior trading day
                                # and never for AI Recommendations / manual holds (which use TP/SL only).
                                trade_strategy = (trade.get("strategy") or "").strip()
                                is_ai_rec_or_manual = (
                                    trade_strategy.lower().startswith("ai rec")
                                    or trade_strategy.lower() == "manual"
                                )
                                open_time_raw = trade.get("open_time") or 0
                                open_ts_sec = (open_time_raw / 1000.0) if open_time_raw > 1e12 else float(open_time_raw)
                                opened_today = False
                                if open_ts_sec > 0:
                                    opened_today = datetime.fromtimestamp(open_ts_sec, tz=tz_et).date() >= now_et.date()

                                if not is_ai_rec_or_manual and not opened_today:
                                    strategy_name = trade_strategy or user.get("active_stock_strategy", "None")
                                    is_custom = strategy_name not in ["Mean Reversion Scalper", "Valkyrie Elite Scalper", "Sherpa Velocity Pullback", "None"]
                                    if is_custom:
                                        strategy_config = database.get_custom_strategy_config(user_id=user.get('web_user_id'), name=strategy_name)
                                        if strategy_config:
                                            import sqlite3
                                            import pandas as pd
                                            from custom_strategy_interpreter import CustomStrategyInterpreter
                                            interpreter = CustomStrategyInterpreter(strategy_config)
                                            db_conn_2 = sqlite3.connect("data/stock_daily_cache.db")
                                            df = pd.read_sql_query("SELECT * FROM StockDailyData WHERE symbol = ? ORDER BY date ASC", db_conn_2, params=(sym,))
                                            db_conn_2.close()
                                            if len(df) >= 60:
                                                df['date'] = pd.to_datetime(df['date'])
                                                df.set_index('date', inplace=True)
                                                df.sort_index(inplace=True)
                                                today_str = datetime.now().strftime('%Y-%m-%d')
                                                if pd.to_datetime(today_str) in df.index:
                                                    df.loc[pd.to_datetime(today_str), 'close'] = close_price
                                                else:
                                                    new_row = pd.DataFrame({'close': [close_price], 'high': [high_price], 'low': [low_price], 'open': [daily_bar.get('o', close_price)], 'volume': [daily_bar.get('v', 0)]}, index=[pd.to_datetime(today_str)])
                                                    df = pd.concat([df, new_row])
                                                processed_df = interpreter.build_indicators(df)
                                                if interpreter.evaluate_conditions(processed_df, len(processed_df)-1, interpreter.exit_conditions):
                                                    exit_reason = f"Dynamic Exit ({strategy_name})"
                                                    exit_price = close_price
                                    elif strategy_name == "Sherpa Velocity Pullback":
                                        # Built-in Sherpa Velocity Pullback Dynamic Exit
                                        import sqlite3
                                        import pandas as pd
                                        db_conn_2 = sqlite3.connect("data/stock_daily_cache.db")
                                        df = pd.read_sql_query("SELECT * FROM StockDailyData WHERE symbol = ? ORDER BY date ASC", db_conn_2, params=(sym,))
                                        db_conn_2.close()
                                        if len(df) >= 60:
                                            df['date'] = pd.to_datetime(df['date'])
                                            df.set_index('date', inplace=True)
                                            df.sort_index(inplace=True)
                                            df['sma_5'] = df['close'].rolling(window=5).mean()
                                            delta = df['close'].diff()
                                            gain = delta.clip(lower=0)
                                            loss = -delta.clip(upper=0)
                                            avg_gain = gain.rolling(window=4).mean()
                                            avg_loss = loss.rolling(window=4).mean()
                                            rs = avg_gain / (avg_loss + 1e-10)
                                            df['rsi'] = 100 - (100 / (1 + rs))
                                            last_bar = df.iloc[-1]
                                            if last_bar['close'] > last_bar['sma_5'] or last_bar['rsi'] > 70:
                                                exit_reason = "Dynamic Exit (SMA5 or RSI > 70)"
                                                exit_price = close_price
                                
                            if exit_reason:
                                logger.info(f"Closing fractional {sym} for {chat_id}. Reason: {exit_reason} at {exit_price}")
                                try:
                                    # Close full position cleanly via DELETE /v2/positions/{sym} (avoids fractional qty rounding errors)
                                    close_order_res = None
                                    try:
                                        close_order_res = await database.make_alpaca_request_async(user, "DELETE", f"/v2/positions/{sym}")
                                    except Exception as del_err:
                                        err_str = str(del_err).lower()
                                        if "404" in err_str or "position does not exist" in err_str:
                                            logger.warning(f"Position {sym} already closed on Alpaca ({del_err}); skipping fallback sell order.")
                                        else:
                                            live_qty = float(live_positions.get(sym, {}).get('qty', 0) or 0)
                                            sell_qty = min(qty, live_qty) if qty > 0 else live_qty
                                            if sell_qty <= 0:
                                                logger.warning(f"No held qty remaining for {sym}; skipping fallback sell order.")
                                            else:
                                                logger.warning(f"DELETE /v2/positions/{sym} failed ({del_err}), falling back to market sell order for {sell_qty} shares...")
                                                order_payload = {
                                                    "symbol": sym,
                                                    "qty": str(sell_qty),
                                                    "side": "sell",
                                                    "type": "market",
                                                    "time_in_force": "day"
                                                }
                                                close_order_res = await database.make_alpaca_request_async(user, "POST", "/v2/orders", json_data=order_payload)

                                    # Resolve actual fill price & qty from Alpaca order response (fallback to live position / snapshot)
                                    actual_exit_price = exit_price
                                    live_pos = live_positions.get(sym, {})
                                    actual_entry_price = float(live_pos.get('avg_entry_price') or trade['entry_price'] or 0)
                                    actual_qty = float(live_pos.get('qty') or qty or 0)
                                    if isinstance(close_order_res, dict):
                                        fill_p = float(close_order_res.get('filled_avg_price') or 0)
                                        fill_q = float(close_order_res.get('filled_qty') or 0)
                                        if fill_p <= 0 and close_order_res.get('id'):
                                            try:
                                                await asyncio.sleep(0.6)
                                                polled = await database.make_alpaca_request_async(user, "GET", f"/v2/orders/{close_order_res['id']}")
                                                if isinstance(polled, dict):
                                                    fill_p = float(polled.get('filled_avg_price') or 0)
                                                    fill_q = float(polled.get('filled_qty') or fill_q or 0)
                                            except Exception:
                                                pass
                                        if fill_p > 0:
                                            actual_exit_price = fill_p
                                        if fill_q > 0:
                                            actual_qty = fill_q

                                    pnl_raw = (actual_exit_price - actual_entry_price) * actual_qty if actual_entry_price > 0 else 0.0
                                    pnl_pct = ((actual_exit_price - actual_entry_price) / actual_entry_price) * 100 if actual_entry_price > 0 else 0.0
                                    
                                    database.close_alpaca_trade(trade['id'], int(time.time() * 1000), actual_exit_price, pnl_raw, pnl_pct)

                                    msg = (
                                        f"🦙 *Alpaca Stock Strategy: Exit Triggered* 🦙\n\n"
                                        f"Exited **{sym}** LONG position.\n"
                                        f"• Trigger: `{exit_reason}`\n"
                                        f"• Qty: `{actual_qty}` shares\n"
                                        f"• Entry Price: `${actual_entry_price:.2f}`\n"
                                        f"• Exit Price: `${actual_exit_price:.2f}`\n"
                                        f"• Trade PnL: *{pnl_pct:+.2f}%* (${pnl_raw:+.2f})\n"
                                    )
                                    tg_chat_id = user.get('telegram_chat_id') if is_web_fallback else chat_id
                                    if tg_chat_id:
                                        try:
                                            await application.bot.send_message(chat_id=tg_chat_id, text=msg, parse_mode="Markdown")
                                        except Exception as tg_err:
                                            logger.warning(f"Trade {sym} closed cleanly, but Telegram notification failed for chat_id {tg_chat_id}: {tg_err}")
                                    else:
                                        logger.info(f"Trade {sym} closed cleanly for web-only user (no linked Telegram chat_id).")
                                except Exception as e:
                                    logger.error(f"Failed to close fractional trade {sym} for {chat_id}: {e}")
                                    from utils_error import send_telegram_alert
                                    user_info = f"User: {chat_id}, Symbol: {sym}"
                                    send_telegram_alert(f"Engine Error (Stock Exit Failed) [{user_info}]", e)
                                    
        except asyncio.CancelledError:
            logger.debug("🦙 Alpaca Monitor task cancelled.")
            break
        except Exception as e:
            logger.error(f"Alpaca monitor error: {e}")
            try:
                from utils_error import send_telegram_alert
                send_telegram_alert("Engine Error (Fractional Stock Exit Loop)", e)
            except: pass
            await asyncio.sleep(60)

async def alpaca_hourly_sync_engine(application):
    import live_bot_multi_alpaca
    logger.debug("🦙 Starting Alpaca Hourly Sync Engine...")
    
    while True:
        try:
            tz = ZoneInfo('US/Eastern')
            now = datetime.now(tz)
            
            # Target next top of the hour
            target = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
            wait_time = (target - now).total_seconds()
            
            logger.debug(f"Hourly Sync sleeping for {wait_time:.1f}s until {target.strftime('%Y-%m-%d %H:%M:%S %Z')}")
            await asyncio.sleep(wait_time)
            
            # Check Alpaca /v2/clock (respects market holidays and early-close half-days)
            if await is_us_market_open_alpaca():
                logger.debug("🦙 Waking up! Running hourly portfolio sync...")
                await live_bot_multi_alpaca.run_hourly_portfolio_sync()
            else:
                logger.debug("Hourly Sync: Market is closed (Alpaca clock). Skipping.")
                
            await asyncio.sleep(60) # Prevent double firing
        except asyncio.CancelledError:
            logger.debug("🦙 Alpaca Hourly Sync Engine task cancelled.")
            break
        except Exception as e:
            logger.error(f"Alpaca Hourly Sync error: {e}")
            await asyncio.sleep(60)


async def _listen_user_alpaca_ws(application, user_info):
    """
    Maintains a lightweight Alpaca WebSocket (`trade_updates`) stream for a single user.
    - On buy fills: updates open AlpacaActiveTrades row with exact filled_avg_price & filled_qty.
    - On sell fills: immediately reconciles any open AlpacaActiveTrades row with exact fill price
      and sends a real-time Telegram notification (if linked).
    """
    chat_id = user_info.get("telegram_chat_id")
    web_user_id = user_info.get("web_user_id")
    api_key = user_info.get("alpaca_api_key")
    api_secret = user_info.get("alpaca_api_secret")
    endpoint = user_info.get("alpaca_endpoint") or (
        "https://paper-api.alpaca.markets" if str(api_key or "").startswith("PK") else "https://api.alpaca.markets"
    )
    ws_url = endpoint.replace("https://", "wss://").replace("http://", "ws://").rstrip("/") + "/stream"
    user_label = str(chat_id or f"web_{web_user_id}")

    backoff = 5
    while True:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(ws_url, heartbeat=30, timeout=15) as ws:
                    await ws.send_json({"action": "auth", "key": api_key, "secret": api_secret})
                    auth_msg = await ws.receive(timeout=10)
                    auth_raw = auth_msg.data.decode("utf-8") if isinstance(auth_msg.data, (bytes, bytearray)) else auth_msg.data
                    auth_data = json.loads(auth_raw) if isinstance(auth_raw, str) else {}
                    if auth_data.get("stream") == "authorization" and auth_data.get("data", {}).get("status") != "authorized":
                        logger.warning(f"Alpaca WS auth rejected for {user_label}: {auth_data}")
                        await asyncio.sleep(300)
                        continue

                    await ws.send_json({"action": "listen", "data": {"streams": ["trade_updates"]}})
                    backoff = 5
                    logger.info(f"🔌 Alpaca trade_updates WebSocket connected for {user_label}")

                    async for msg in ws:
                        if msg.type in (aiohttp.WSMsgType.TEXT, aiohttp.WSMsgType.BINARY):
                            raw = msg.data.decode("utf-8") if isinstance(msg.data, (bytes, bytearray)) else msg.data
                            try:
                                payload = json.loads(raw)
                            except Exception:
                                continue

                            if payload.get("stream") != "trade_updates":
                                continue

                            data = payload.get("data") or {}
                            event = str(data.get("event") or "").lower()
                            if event != "fill":
                                continue

                            order = data.get("order") or {}
                            sym = order.get("symbol")
                            side = str(order.get("side") or "").lower()
                            fill_price = float(order.get("filled_avg_price") or data.get("price") or 0)
                            fill_qty = float(order.get("filled_qty") or data.get("qty") or 0)
                            if not sym or fill_price <= 0:
                                continue

                            open_trades = database.get_open_alpaca_trades_by_user(chat_id, web_user_id=web_user_id)
                            matching = [t for t in open_trades if t.get("symbol") == sym]
                            if not matching:
                                continue

                            if side == "buy":
                                for tr in matching:
                                    database.update_alpaca_trade_fill(tr["id"], fill_price, fill_qty if fill_qty > 0 else None)
                                logger.info(f"⚡ WS buy fill synced for {user_label} {sym}: {fill_qty} @ ${fill_price:.2f}")
                            elif side == "sell":
                                for tr in matching:
                                    entry_p = float(tr.get("entry_price") or 0)
                                    qty_val = fill_qty if fill_qty > 0 else float(tr.get("qty") or 0)
                                    pnl_raw = (fill_price - entry_p) * qty_val if entry_p > 0 else 0.0
                                    pnl_pct = ((fill_price - entry_p) / entry_p) * 100 if entry_p > 0 else 0.0
                                    database.close_alpaca_trade(tr["id"], int(time.time() * 1000), fill_price, pnl_raw, pnl_pct)
                                    logger.info(f"⚡ WS sell fill closed {user_label} {sym} @ ${fill_price:.2f} ({pnl_pct:+.2f}%)")
                                    if chat_id:
                                        try:
                                            note = (
                                                f"⚡ *Alpaca Fill Executed* ⚡\n\n"
                                                f"Closed **{sym}** LONG position.\n"
                                                f"• Qty: `{qty_val}` shares\n"
                                                f"• Entry Price: `${entry_p:.2f}`\n"
                                                f"• Fill Price: `${fill_price:.2f}`\n"
                                                f"• Realized PnL: *{pnl_pct:+.2f}%* (${pnl_raw:+.2f})"
                                            )
                                            await application.bot.send_message(chat_id=chat_id, text=note, parse_mode="Markdown")
                                        except Exception as tg_err:
                                            logger.warning(f"WS fill Telegram notify failed for {chat_id}: {tg_err}")
                        elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                            break
        except asyncio.CancelledError:
            logger.debug(f"🔌 Alpaca WS listener cancelled for {user_label}")
            raise
        except Exception as ws_err:
            logger.warning(f"Alpaca WS error for {user_label}: {ws_err} (reconnecting in {backoff}s)")
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)


async def alpaca_trade_updates_ws_engine(application):
    """
    Supervises per-user Alpaca `trade_updates` WebSocket listeners for real-time fill sync
    and instant external-closure detection. Refreshes active users every 5 minutes.
    """
    logger.debug("🔌 Starting Alpaca Real-Time Trade Updates WebSocket Engine...")
    active_tasks = {}  # user_key -> (cred_fingerprint, asyncio.Task)

    try:
        while True:
            try:
                stock_users = database.get_all_active_stock_users() or []
                current_keys = set()

                for u in stock_users:
                    api_key = u.get("alpaca_api_key")
                    api_secret = u.get("alpaca_api_secret")
                    if not api_key or not api_secret:
                        continue
                    ukey = f"tg:{u['telegram_chat_id']}" if u.get("telegram_chat_id") else f"web:{u.get('web_user_id')}"
                    fingerprint = (api_key, api_secret, u.get("alpaca_endpoint"))
                    current_keys.add(ukey)

                    existing = active_tasks.get(ukey)
                    if existing:
                        old_fp, old_task = existing
                        if old_fp == fingerprint and not old_task.done():
                            continue
                        old_task.cancel()

                    task = asyncio.create_task(_listen_user_alpaca_ws(application, u))
                    active_tasks[ukey] = (fingerprint, task)

                # Cancel listeners for users who disabled/unlinked Alpaca
                for stale_key in list(active_tasks.keys()):
                    if stale_key not in current_keys:
                        _, old_task = active_tasks.pop(stale_key)
                        old_task.cancel()
            except Exception as sup_err:
                logger.error(f"Alpaca WS supervisor error: {sup_err}")

            await asyncio.sleep(300)
    except asyncio.CancelledError:
        logger.debug("🔌 Shutting down Alpaca WebSocket listeners...")
        for _, task in active_tasks.values():
            task.cancel()
        if active_tasks:
            await asyncio.gather(*(t for _, t in active_tasks.values()), return_exceptions=True)
        raise
