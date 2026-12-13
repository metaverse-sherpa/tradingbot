"""Shared SEO, AI-discovery, and SSR content definitions for Metaverse Sherpa (US Equities)."""

from datetime import datetime, timezone
import html
import database

APP_ORIGIN = "https://bot.metaversesherpa.io"
MARKETING_ORIGIN = "https://metaversesherpa.io"
BRAND_NAME = "Metaverse Sherpa"
FOUNDER_NAME = "John Giles"
OG_IMAGE_URL = f"{APP_ORIGIN}/architecture_infographic.webp"

PUBLIC_ROUTES = [
    {"path": "/", "priority": "1.0", "changefreq": "daily"},
    {"path": "/strategies", "priority": "0.9", "changefreq": "weekly"},
    {"path": "/strategies/sherpa-velocity", "priority": "0.9", "changefreq": "daily"},
    {"path": "/pricing", "priority": "0.8", "changefreq": "weekly"},
    {"path": "/faq", "priority": "0.8", "changefreq": "weekly"},
    {"path": "/guides", "priority": "0.9", "changefreq": "weekly"},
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
    }
]


def get_guide_by_slug(slug: str):
    for g in GUIDES:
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
