"""Shared SEO, AI-discovery, and SSR content definitions for Metaverse Sherpa (US Equities)."""

from datetime import datetime, timezone
import html
import database

APP_ORIGIN = "https://bot.metaversesherpa.io"
MARKETING_ORIGIN = "https://metaversesherpa.io"
BRAND_NAME = "Metaverse Sherpa"
FOUNDER_NAME = "John Giles"
OG_IMAGE_URL = f"{APP_ORIGIN}/architecture_infographic.webp"
INDEXNOW_KEY = "metaversesherpa2026indexnowkey01"

PUBLIC_ROUTES = [
    {"path": "/", "priority": "1.0", "changefreq": "daily"},
    {"path": "/strategies", "priority": "0.9", "changefreq": "weekly"},
    {"path": "/strategies/sherpa-velocity", "priority": "0.9", "changefreq": "daily"},
    {"path": "/pricing", "priority": "0.8", "changefreq": "weekly"},
    {"path": "/faq", "priority": "0.8", "changefreq": "weekly"},
    {"path": "/guides", "priority": "0.9", "changefreq": "weekly"},
    {"path": "/tools/position-size-calculator", "priority": "0.8", "changefreq": "monthly"},
]

GUIDES = [
    {
        "slug": "automated-stock-trading-bots",
        "title": "Automated Stock Trading Bots: Complete Guide to Systematic US Equities Execution",
        "meta_description": "Learn how automated stock trading bots execute disciplined US equities strategies via Alpaca API with pre-set stop-losses, take-profits, and zero emotional bias.",
        "published": "2026-12-13",
        "updated": "2026-12-13",
        "read_time": "7 min read",
        "category": "Automated Trading",
        "summary": "A practical engineering guide to how automated stock trading bots scan megacap US equities, enforce fixed-percentage risk management, and execute bracket orders automatically via brokerage APIs.",
        "sections": [
            {
                "heading": "What Is an Automated Stock Trading Bot?",
                "body": "An automated stock trading bot is software that monitors market data, evaluates quantitative entry and exit rules, and submits orders directly to your brokerage account via API. Unlike discretionary trading, a systematic US equities bot executes every qualified setup with identical position sizing, stop-loss placement, and take-profit targets—eliminating hesitation, revenge trading, and overnight monitoring fatigue."
            },
            {
                "heading": "Core Architecture of a Reliable US Equities Bot",
                "body": "Production-grade automated trading bots separate four responsibilities: (1) nightly and market-open market data ingestion across liquid US megacap equities, (2) deterministic signal generation using trend and mean-reversion filters, (3) portfolio-level risk sizing that caps per-trade downside before entry, and (4) encrypted brokerage API execution (such as Alpaca Securities) with real-time Telegram and email notifications."
            },
            {
                "heading": "Why Risk Management Matters More Than Signal Frequency",
                "body": "High-frequency noise rarely outperforms disciplined swing execution in US equities. Metaverse Sherpa's flagship Sherpa Velocity Pullback engine evaluates daily setups at market open (9:31 AM EST), requiring an established uptrend before entering oversold pullbacks. Every order carries pre-defined risk parameters so a single losing trade cannot derail long-term compounding."
            },
            {
                "heading": "How to Evaluate an Automated Trading Bot Before Connecting Capital",
                "body": "Always verify four criteria before trusting any trading bot: transparent forward-tested performance, clear strategy rules (not an opaque black box), non-custodial brokerage API connectivity where funds stay in your own SIPC-insured brokerage account, and explicit financial risk disclosures."
            }
        ],
        "faqs": [
            {
                "q": "Do automated stock trading bots hold my money?",
                "a": "No. Metaverse Sherpa is non-custodial. Your capital remains in your own Alpaca Securities brokerage account, and the bot executes trades exclusively through encrypted API keys that you control and can revoke at any time."
            },
            {
                "q": "Can I test signals before enabling full automation?",
                "a": "Yes. The Free Access tier delivers live entry signals via Telegram and Email so you can evaluate the strategy manually or in an Alpaca paper-trading account before upgrading to Premium ($20/month)."
            }
        ]
    },
    {
        "slug": "alpaca-trading-bot-setup",
        "title": "How to Connect an Automated Trading Bot to Alpaca Securities",
        "meta_description": "Step-by-step guide to connecting Metaverse Sherpa to Alpaca Securities for commission-free automated US stock trading with paper or live accounts.",
        "published": "2026-12-13",
        "updated": "2026-12-13",
        "read_time": "5 min read",
        "category": "Broker Integration",
        "summary": "Walk through creating Alpaca API keys, choosing paper vs. live trading mode, configuring per-trade risk limits, and verifying automated order execution.",
        "sections": [
            {
                "heading": "Why Alpaca Securities for Automated US Stock Trading?",
                "body": "Alpaca Securities is a developer-first, FINRA/SIPC-member US equities broker built specifically for algorithmic trading. It provides fast REST and streaming APIs, fractional shares, bracket orders, and dedicated paper-trading environments that mirror live US market execution."
            },
            {
                "heading": "Step 1: Generate Encrypted API Keys in Alpaca",
                "body": "Log into your Alpaca dashboard and select either Paper Trading (recommended for initial validation) or Live Trading. Generate an API Key ID and Secret Key. Metaverse Sherpa encrypts your keys at rest using symmetric Fernet encryption and never exposes them in client-side logs."
            },
            {
                "heading": "Step 2: Configure Risk Per Trade & Strategy Allocation",
                "body": "Inside Metaverse Sherpa Settings, paste your Alpaca API credentials, choose your per-trade risk percentage (default 2.0%), and enable the Sherpa Velocity Pullback engine. The bot automatically calculates share quantities based on your live account equity and stop-loss distance."
            },
            {
                "heading": "Step 3: Monitor Executions via Dashboard, Email & Telegram",
                "body": "Once active, the bot scans US megacap equities at market open and routes qualified bracket orders automatically. You receive instant Telegram and email alerts for every entry, target hit, and stop-loss exit, plus daily and weekly performance summaries."
            }
        ],
        "faqs": [
            {
                "q": "Does Metaverse Sherpa support Alpaca Paper Trading?",
                "a": "Yes. You can connect an Alpaca Paper Trading key first to observe live automated fills and risk sizing with zero financial risk before switching to a live Alpaca account."
            },
            {
                "q": "How are my Alpaca API keys secured?",
                "a": "All brokerage API keys are encrypted at rest with symmetric Fernet encryption on our backend and are never transmitted back to the browser."
            }
        ]
    },
    {
        "slug": "pullback-trading-strategy",
        "title": "Systematic Pullback Trading Strategy for Megacap US Equities",
        "meta_description": "Explore the quantitative rules behind Sherpa Velocity Pullback: EMA(200) trend filter, SuperTrend(10,3), and 4-period RSI oversold entries on US stocks.",
        "published": "2026-12-13",
        "updated": "2026-12-13",
        "read_time": "6 min read",
        "category": "Quantitative Strategy",
        "summary": "How combining long-term trend confirmation with short-term mean reversion captures high-probability swing pullbacks on liquid US megacap stocks.",
        "sections": [
            {
                "heading": "The Core Edge: Buying Strength on Temporary Weakness",
                "body": "Chasing breakouts often leads to poor risk-reward ratios and whip-saw stop-outs. A systematic pullback strategy waits for liquid US megacap equities in verified institutional uptrends to experience a brief, 2-to-4-day oversold dip before entering on the rebound."
            },
            {
                "heading": "Three-Layer Quantitative Filter",
                "body": "Sherpa Velocity Pullback requires three simultaneous conditions on daily bars: (1) Daily Close above the 200-day Exponential Moving Average (EMA 200) to confirm secular uptrend structure, (2) SuperTrend(10, 3) in an active bullish state to filter out distribution phases, and (3) a 4-period RSI below 26 to pinpoint short-term statistical exhaustion."
            },
            {
                "heading": "Disciplined Execution at Market Open",
                "body": "Every trading day at 9:31 AM EST, the engine scans the US megacap universe and executes qualifying signals with pre-defined take-profit and stop-loss brackets. Live forward-tested statistics and closed signal history are published transparently on our strategy page."
            }
        ],
        "faqs": [
            {
                "q": "How often does Sherpa Velocity Pullback trade?",
                "a": "It is a daily swing strategy scanning at US market open (9:31 AM EST). Trade frequency adapts to market volatility and pullback availability rather than forcing low-quality entries."
            },
            {
                "q": "Where can I verify recent strategy performance?",
                "a": "Live forward-tested win rate, realized return, and recent closed signals are published directly on the Sherpa Velocity strategy page and pulled from our live database."
            }
        ]
    },
    {
        "slug": "ai-portfolio-audit",
        "title": "AI Portfolio Audits: Automated Health Scoring & Rebalancing for US Equities",
        "meta_description": "Discover how Metaverse Sherpa's AI Portfolio Analyst audits your US stock holdings, scores diversification and risk, and builds a step-by-step rebalancing plan.",
        "published": "2026-12-13",
        "updated": "2026-12-13",
        "read_time": "5 min read",
        "category": "AI Portfolio Analytics",
        "summary": "How AI-driven portfolio diagnostics combine holdings concentration analysis, risk-profile alignment, and real-time market news sentiment into actionable rebalancing steps.",
        "sections": [
            {
                "heading": "Why Static Portfolios Drift Out of Alignment",
                "body": "Even well-constructed US equities portfolios drift over time as winners expand and laggards shrink. Without periodic auditing, investors unknowingly accumulate sector concentration, overlapping ETFs, or volatility levels that no longer match their risk tolerance."
            },
            {
                "heading": "What the AI Portfolio Analyst Evaluates",
                "body": "Import your US equities holdings directly from Alpaca or via screenshot/CSV. Metaverse Sherpa's Gemini-powered diagnostic engine computes a 0-100 Portfolio Health Score, evaluates sector and single-stock concentration, cross-references current market news sentiment, and compares your allocation against your chosen risk profile and investment horizon."
            },
            {
                "heading": "From Diagnostics to a Concrete Action Plan",
                "body": "Instead of generic commentary, every audit outputs a prioritized, step-by-step rebalancing action plan—identifying which defensive or overweight positions to trim and where to redeploy capital for stronger risk-adjusted returns."
            }
        ],
        "faqs": [
            {
                "q": "Is the AI Portfolio Audit personalized financial advice?",
                "a": "No. Metaverse Sherpa provides algorithmic trading tools and AI portfolio analytics for informational and educational purposes only. We are not registered financial advisors."
            },
            {
                "q": "Which tier includes the AI Portfolio Analyst?",
                "a": "The AI Portfolio Analyst and automated Alpaca execution are included in the Premium Terminal tier ($20.00/month)."
            }
        ]
    },
    {
        "slug": "best-automated-stock-trading-bots",
        "title": "Best Automated Stock Trading Bots for US Equities (2026 Comparison)",
        "meta_description": "Compare the best automated stock trading bots for US equities in 2026: Metaverse Sherpa vs. Composer, QuantConnect, TradeStation, and DIY Python bots.",
        "published": "2026-12-13",
        "updated": "2026-12-13",
        "read_time": "8 min read",
        "category": "Comparisons",
        "summary": "An objective engineering comparison of automated US stock trading platforms—evaluating brokerage custody, coding requirements, live forward-tested transparency, and monthly cost.",
        "sections": [
            {
                "heading": "How to Compare Automated Stock Trading Bots",
                "body": "When evaluating automated stock trading bots for US equities, focus on five practical criteria: (1) non-custodial brokerage execution (funds remain in a SIPC-insured broker like Alpaca Securities), (2) transparent strategy rules and live forward-tested track records, (3) built-in stop-loss and position-sizing risk controls, (4) setup time without writing boilerplate execution code, and (5) flat, predictable subscription pricing."
            },
            {
                "heading": "Metaverse Sherpa vs. Composer, QuantConnect & DIY Python",
                "body": "DIY Python scripts offer maximum flexibility but require maintaining servers, handling Alpaca API edge cases, and building your own monitoring. QuantConnect excels for institutional quant researchers comfortable coding in C# or Python. Composer focuses on visual no-code ETF/stock rebalancing. Metaverse Sherpa is purpose-built for US equities traders who want a turnkey, forward-tested systematic pullback bot (Sherpa Velocity) plus Gemini AI portfolio audits connected directly to Alpaca for a flat $20/month—or $0/month for live signals."
            },
            {
                "heading": "Why Transparent Live Forward-Testing Matters",
                "body": "Many trading platforms advertise curve-fitted backtests that degrade in live markets. Metaverse Sherpa publishes live forward-tested win rates, realized returns, and recent closed US equities signals directly from our execution database so you can verify performance before risking capital."
            }
        ],
        "faqs": [
            {
                "q": "What is the most affordable automated stock trading bot for Alpaca?",
                "a": "Metaverse Sherpa offers Free Access ($0/month) for live US equities entry signals and a $20.00/month Premium Terminal for full automated Alpaca execution and AI portfolio audits."
            },
            {
                "q": "Do I need to know how to code to run Metaverse Sherpa?",
                "a": "No. You connect your Alpaca Paper or Live API keys once, choose your per-trade risk percentage, and the bot handles scanning, bracket order placement, and daily reporting automatically."
            }
        ]
    },
    {
        "slug": "alpaca-paper-trading-bot",
        "title": "Alpaca Paper Trading Bot: Forward-Test US Equities Automation Risk-Free",
        "meta_description": "Learn how to run an automated Alpaca paper trading bot on US megacap stocks to validate fills, stop-losses, and strategy performance before going live.",
        "published": "2026-12-13",
        "updated": "2026-12-13",
        "read_time": "5 min read",
        "category": "Broker Integration",
        "summary": "A step-by-step workflow for validating automated US stock execution in an Alpaca Paper Trading account before switching to live capital.",
        "sections": [
            {
                "heading": "Why Start With an Alpaca Paper Trading Bot?",
                "body": "Paper trading mirrors live US market order routing, market-open fills, and bracket order triggers using simulated buying power. Running Metaverse Sherpa on an Alpaca Paper account lets you observe exact entry prices, position sizing, and Telegram/email notifications with zero financial risk."
            },
            {
                "heading": "Transitioning From Paper to Live US Equities Execution",
                "body": "After observing 2 to 4 weeks of paper fills and verifying that your per-trade risk percentage (default 2.0%) matches your comfort level, simply swap your Paper API credentials for Live Alpaca API keys in Settings. All keys are encrypted at rest with symmetric Fernet encryption."
            }
        ],
        "faqs": [
            {
                "q": "Is Alpaca Paper Trading free?",
                "a": "Yes. Alpaca Securities provides free paper trading accounts with simulated US equities buying power and full API access."
            }
        ]
    },
    {
        "slug": "automated-trading-risk-management",
        "title": "Automated Trading Bot Risk Management: Position Sizing, Stop-Losses & Drawdown Control",
        "meta_description": "How systematic US stock trading bots protect capital using fixed-percentage risk sizing, bracket orders, and trend filters to cap drawdowns.",
        "published": "2026-12-13",
        "updated": "2026-12-13",
        "read_time": "6 min read",
        "category": "Risk Management",
        "summary": "Why mathematical position sizing and pre-set bracket orders are the foundation of sustainable automated US equities trading.",
        "sections": [
            {
                "heading": "Fixed-Percentage Risk Sizing Explained",
                "body": "Instead of buying an arbitrary dollar amount of every stock, a disciplined trading bot sizes each position so that hitting the stop-loss risks a fixed percentage of account equity (such as 1% to 2%). Volatile stocks automatically receive smaller share counts while steadier megacap stocks receive larger allocations."
            },
            {
                "heading": "Automated Bracket Orders (Entry + Stop-Loss + Take-Profit)",
                "body": "Every Sherpa Velocity Pullback trade is submitted with pre-defined exit parameters. Because stop-losses and take-profits are enforced systematically at the brokerage level, emotional hesitation never turns a small pullback stop-out into a catastrophic portfolio drawdown."
            }
        ],
        "faqs": [
            {
                "q": "Can I customize my risk per trade in Metaverse Sherpa?",
                "a": "Yes. You can configure your stock risk percentage directly in your Settings page before enabling automated Alpaca execution."
            }
        ]
    },
    {
        "slug": "automated-trading-bot-pricing-comparison",
        "title": "How Much Does an Automated Stock Trading Bot Cost? Pricing & Value Breakdown",
        "meta_description": "Compare automated stock trading bot pricing in 2026: subscription tiers, hidden AUM fees, brokerage commissions, and why flat $20/mo pricing wins.",
        "published": "2026-12-13",
        "updated": "2026-12-13",
        "read_time": "5 min read",
        "category": "Pricing",
        "summary": "Understand the true cost of automated US stock trading—from flat-fee SaaS bots like Metaverse Sherpa ($20/mo) to high-fee advisory and quant platforms.",
        "sections": [
            {
                "heading": "Flat Subscription vs. Percentage-of-AUM Fees",
                "body": "Many robo-advisors and managed quant funds charge 0.50% to 2.00% of assets under management (AUM) plus performance fees, which compound against you as your account grows. A flat-fee automated trading bot like Metaverse Sherpa ($20.00/month) keeps your software cost fixed regardless of portfolio size, while Alpaca Securities provides commission-free US equities execution."
            },
            {
                "heading": "Start Free Before Upgrading",
                "body": "Metaverse Sherpa's Free Access tier ($0/month) delivers live US equities entry signals via Telegram and Email so you can evaluate signal quality before committing to the $20.00/month Premium Terminal."
            }
        ],
        "faqs": [
            {
                "q": "Are there any performance fees or AUM cuts on Metaverse Sherpa?",
                "a": "No. Premium Terminal is a flat $20.00/month subscription with zero AUM fees or profit-sharing cuts."
            }
        ]
    }
]


def get_monthly_recap_guides(max_months: int = 12):
    """Auto-generate monthly forward-tested performance recap guides from closed Sherpa Velocity signals."""
    recaps = []
    try:
        with database.db_session() as conn:
            c = conn.cursor()
            c.execute(
                """
                SELECT symbol, side, entry_price, exit_price, pnl_pct, close_time
                FROM TheoreticalTrades
                WHERE status != 'open' AND strategy = 'Sherpa Velocity Pullback' AND close_time IS NOT NULL
                ORDER BY close_time DESC
                LIMIT 500
                """
            )
            rows = [dict(r) for r in c.fetchall()]
    except Exception:
        rows = []

    if not rows:
        return []

    buckets = {}
    for r in rows:
        ts = r.get("close_time") or 0
        if not ts:
            continue
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        key = dt.strftime("%Y-%m")
        buckets.setdefault(key, {"dt": dt, "trades": []})["trades"].append(r)

    for key in sorted(buckets.keys(), reverse=True)[:max_months]:
        dt = buckets[key]["dt"]
        trades = buckets[key]["trades"]
        month_label = dt.strftime("%B %Y")
        slug = f"sherpa-velocity-recap-{dt.strftime('%B-%Y').lower()}"
        updated_iso = max(
            datetime.fromtimestamp(t["close_time"], tz=timezone.utc).strftime("%Y-%m-%d")
            for t in trades
            if t.get("close_time")
        )

        pnls = [float(t["pnl_pct"]) for t in trades if t.get("pnl_pct") is not None]
        wins = sum(1 for p in pnls if p > 0)
        losses = sum(1 for p in pnls if p <= 0)
        total = len(trades)
        win_rate = (wins / len(pnls) * 100.0) if pnls else 0.0
        avg_pnl = (sum(pnls) / len(pnls)) if pnls else 0.0
        best_trade = max(trades, key=lambda t: float(t.get("pnl_pct") or -9999))
        best_sym = best_trade.get("symbol", "N/A")
        best_pnl = float(best_trade.get("pnl_pct") or 0.0)

        trade_lines = []
        for t in trades[:15]:
            p = float(t["pnl_pct"]) if t.get("pnl_pct") is not None else 0.0
            c_date = datetime.fromtimestamp(t["close_time"], tz=timezone.utc).strftime("%Y-%m-%d")
            trade_lines.append(
                f"{t.get('symbol')} ({str(t.get('side', 'LONG')).upper()}): "
                f"Entry ${float(t.get('entry_price') or 0):.2f} -> Exit ${float(t.get('exit_price') or 0):.2f} "
                f"({p:+.2f}%, closed {c_date})"
            )

        recaps.append(
            {
                "slug": slug,
                "title": f"Sherpa Velocity Performance Recap — {month_label} (US Equities)",
                "meta_description": (
                    f"Verified {month_label} forward-tested performance for Metaverse Sherpa's automated US equities trading bot: "
                    f"{total} closed trades, {win_rate:.1f}% win rate, {avg_pnl:+.2f}% avg trade return."
                ),
                "published": updated_iso,
                "updated": updated_iso,
                "read_time": "3 min read",
                "category": "Monthly Recap",
                "summary": (
                    f"Live forward-tested US equities performance recap for {month_label}: "
                    f"{total} closed Sherpa Velocity Pullback trades ({wins}W / {losses}L, {win_rate:.1f}% win rate, "
                    f"{avg_pnl:+.2f}% average return per closed signal)."
                ),
                "sections": [
                    {
                        "heading": f"{month_label} Forward-Tested Highlights",
                        "body": (
                            f"During {month_label}, the Sherpa Velocity Pullback US equities engine closed {total} verified signals "
                            f"with {wins} winning trades and {losses} losing trades ({win_rate:.1f}% win rate) and an average return of "
                            f"{avg_pnl:+.2f}% per closed trade. The top-performing closed setup was {best_sym} at {best_pnl:+.2f}%."
                        ),
                    },
                    {
                        "heading": "Verified Closed Signals Ledger",
                        "body": " | ".join(trade_lines),
                    },
                    {
                        "heading": "Execution Methodology & Risk Disclosure",
                        "body": (
                            "All signals are generated systematically at US market open (9:31 AM EST) using Daily Close > EMA(200), "
                            "SuperTrend(10, 3) UP, and 4-period RSI < 26, and executed via Alpaca Securities bracket orders. "
                            "Past or forward-tested performance is not indicative of future results. Metaverse Sherpa is not a registered financial advisor."
                        ),
                    },
                ],
                "faqs": [
                    {
                        "q": f"How did Sherpa Velocity perform in {month_label}?",
                        "a": f"In {month_label}, Sherpa Velocity Pullback closed {total} US equities signals with a {win_rate:.1f}% win rate ({wins} wins, {losses} losses) and {avg_pnl:+.2f}% average return per trade.",
                    },
                    {
                        "q": "Where does this monthly performance data come from?",
                        "a": "Every monthly recap is auto-generated directly from our live TheoreticalTrades database backing /api/signals/closed with zero manual cherry-picking.",
                    },
                ],
            }
        )
    return recaps


def get_all_guides():
    return GUIDES + get_monthly_recap_guides()


def get_guide_by_slug(slug: str):
    for g in get_all_guides():
        if g["slug"] == slug:
            return g
    return None


def get_live_forward_stats():
    """Safely fetch live forward-tested stats for Sherpa Velocity Pullback."""
    try:
        from web_api.routes_trades import get_free_stats_internal
        data = get_free_stats_internal(bypass_cache=False, user_risk=2.0)
        strategies = data.get("strategies", []) if isinstance(data, dict) else []
        for s in strategies:
            if s.get("name") == "Sherpa Velocity Pullback":
                return {
                    "name": s.get("name"),
                    "win_rate": round(float(s.get("win_rate", 0.0)), 1),
                    "wins": int(s.get("wins", 0)),
                    "losses": int(s.get("losses", 0)),
                    "total_trades": int(s.get("wins", 0)) + int(s.get("losses", 0)),
                    "realized_pct": round(float(s.get("realized_pct", 0.0)), 2),
                    "unrealized_pct": round(float(s.get("unrealized_pct", 0.0)), 2),
                    "active_count": int(s.get("active_count", 0)),
                }
    except Exception:
        pass
    return None


def get_recent_closed_signals(limit: int = 10):
    """Safely fetch recent closed Sherpa Velocity Pullback signals for public E-E-A-T track record."""
    try:
        with database.db_session() as conn:
            c = conn.cursor()
            c.execute(
                """
                SELECT symbol, side, entry_price, exit_price, pnl_pct, status, close_time
                FROM TheoreticalTrades
                WHERE status != 'open' AND strategy = 'Sherpa Velocity Pullback'
                ORDER BY close_time DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = c.fetchall()
            results = []
            for r in rows:
                d = dict(r)
                close_ts = d.get("close_time") or 0
                close_date = (
                    datetime.fromtimestamp(close_ts, tz=timezone.utc).strftime("%Y-%m-%d")
                    if close_ts
                    else "—"
                )
                results.append(
                    {
                        "symbol": d.get("symbol", ""),
                        "side": str(d.get("side", "LONG")).upper(),
                        "entry_price": d.get("entry_price"),
                        "exit_price": d.get("exit_price"),
                        "pnl_pct": d.get("pnl_pct"),
                        "status": d.get("status", ""),
                        "close_date": close_date,
                    }
                )
            return results
    except Exception:
        return []


def get_public_faqs(limit: int = 30):
    """Safely fetch FAQs from the database with sensible defaults if empty."""
    faqs = []
    try:
        with database.db_session() as conn:
            c = conn.cursor()
            c.execute(
                "SELECT id, question, answer, url FROM FAQs ORDER BY order_index ASC, id ASC LIMIT ?",
                (limit,),
            )
            for r in c.fetchall():
                faqs.append(
                    {
                        "id": r["id"],
                        "question": r["question"],
                        "answer": r["answer"],
                        "url": r["url"] if "url" in r.keys() else None,
                    }
                )
    except Exception:
        pass

    if not faqs:
        faqs = [
            {
                "id": 1,
                "question": "How does the Metaverse Sherpa automated stock trading bot work?",
                "answer": "Metaverse Sherpa scans megacap US equities daily using the Sherpa Velocity Pullback strategy (EMA 200, SuperTrend, and 4-period RSI) and automatically executes bracket orders with pre-set stop-losses and take-profits via your Alpaca Securities API.",
                "url": f"{APP_ORIGIN}/strategies/sherpa-velocity",
            },
            {
                "id": 2,
                "question": "How much does Metaverse Sherpa cost?",
                "answer": "Free Access is $0/month and includes live entry signals via Telegram and Email. The Premium Terminal is $20.00/month and unlocks automated Alpaca trade execution, full exit parameters, AI Portfolio Audits, and nightly market scans.",
                "url": f"{APP_ORIGIN}/pricing",
            },
            {
                "id": 3,
                "question": "Are my funds held by Metaverse Sherpa?",
                "answer": "No. Metaverse Sherpa is non-custodial. Your funds stay in your own Alpaca Securities brokerage account, and your API keys are encrypted at rest with Fernet encryption.",
                "url": f"{APP_ORIGIN}/guides/alpaca-trading-bot-setup",
            },
        ]
    return faqs


def esc(val) -> str:
    return html.escape(str(val or ""), quote=True)
