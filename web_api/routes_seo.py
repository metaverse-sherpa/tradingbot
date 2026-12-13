"""Dynamic Technical SEO, AI Discovery (llms.txt, ard.json, ai-catalog.json), Manifest & Guides API."""

from datetime import datetime, timezone
import json
from flask import Blueprint, make_response, jsonify
from web_api.seo_content import (
    APP_ORIGIN,
    MARKETING_ORIGIN,
    BRAND_NAME,
    FOUNDER_NAME,
    OG_IMAGE_URL,
    INDEXNOW_KEY,
    PUBLIC_ROUTES,
    get_all_guides,
    get_guide_by_slug,
    get_live_forward_stats,
    get_public_faqs,
)

seo_bp = Blueprint("seo_bp", __name__)


def _today_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


@seo_bp.route("/sitemap.xml", methods=["GET", "HEAD"])
def sitemap_xml():
    today = _today_iso()
    urls = []
    for r in PUBLIC_ROUTES:
        urls.append(
            f"  <url>\n"
            f"    <loc>{APP_ORIGIN}{r['path']}</loc>\n"
            f"    <lastmod>{today}</lastmod>\n"
            f"    <changefreq>{r['changefreq']}</changefreq>\n"
            f"    <priority>{r['priority']}</priority>\n"
            f"  </url>"
        )
    for g in get_all_guides():
        urls.append(
            f"  <url>\n"
            f"    <loc>{APP_ORIGIN}/guides/{g['slug']}</loc>\n"
            f"    <lastmod>{g.get('updated', today)}</lastmod>\n"
            f"    <changefreq>monthly</changefreq>\n"
            f"    <priority>0.8</priority>\n"
            f"  </url>"
        )

    xml_body = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )
    resp = make_response(xml_body, 200)
    resp.headers["Content-Type"] = "application/xml; charset=utf-8"
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


@seo_bp.route("/robots.txt", methods=["GET", "HEAD"])
def robots_txt():
    body = f"""# Metaverse Sherpa Automated Stock Trading Bot - robots.txt
User-agent: *
Allow: /
Allow: /strategies
Allow: /strategies/sherpa-velocity
Allow: /pricing
Allow: /faq
Allow: /guides
Allow: /guides/
Allow: /llms.txt
Allow: /llms-full.txt
Allow: /.well-known/ard.json
Allow: /.well-known/ai-catalog.json
Disallow: /api/
Disallow: /admin
Disallow: /logs
Disallow: /dashboard
Disallow: /settings
Disallow: /portfolio
Disallow: /trades
Disallow: /signals
Disallow: /backtests
Disallow: /my-payments
Disallow: /referrals
Disallow: /recommendations
Disallow: /strategies/builder
Disallow: /unsubscribe
Disallow: /ssr/

# Explicitly welcome AI Search & Answer Engine Crawlers
User-agent: ClaudeBot
Allow: /

User-agent: Claude-SearchBot
Allow: /

User-agent: GPTBot
Allow: /

User-agent: OAI-SearchBot
Allow: /

User-agent: ChatGPT-User
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: Applebot
Allow: /

Sitemap: {APP_ORIGIN}/sitemap.xml
"""
    resp = make_response(body, 200)
    resp.headers["Content-Type"] = "text/plain; charset=utf-8"
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


@seo_bp.route("/llms.txt", methods=["GET", "HEAD"])
def llms_txt():
    stats = get_live_forward_stats()
    if stats:
        stats_line = (
            f"- **Live Forward-Tested Performance**: {stats['win_rate']}% Win Rate "
            f"({stats['wins']} wins / {stats['losses']} losses), "
            f"{stats['realized_pct']:+.2f}% Realized Return (2% risk/trade).\n"
        )
    else:
        stats_line = "- **Live Forward-Tested Performance**: Updated daily via `/api/stats/free` and published on the strategy page.\n"

    guide_links = "\n".join(
        [f"- [{g['title']}]({APP_ORIGIN}/guides/{g['slug']}): {g['summary']}" for g in get_all_guides()]
    )

    body = f"""# {BRAND_NAME} — Automated Stock Trading Bot for US Equities

> {BRAND_NAME} is an institutional-grade automated stock trading bot and AI portfolio auditing platform for US equities, founded by Silicon Valley veteran {FOUNDER_NAME}.

## Core Capabilities
1. **Automated US Equities Execution**: Hands-free trading bot executing systematic pullback strategies on megacap US stocks via Alpaca Securities API with pre-set stop-losses and take-profits.
2. **AI Portfolio Auditing**: Gemini AI-powered diagnostic engine that audits US stock portfolios, generates a 0-100 Portfolio Health Score, and delivers a prioritized rebalancing action plan.
3. **Nightly Market Scans**: Automated nightly scans identifying high-probability US equity setups.

## Flagship Strategy: Sherpa Velocity Pullback
- **Asset Class**: Megacap US Equities
- **Logic**: Daily Close > EMA(200), SuperTrend(10, 3) bullish, and 4-period RSI < 26.
- **Execution Pace**: Daily swing scan at US market open (9:31 AM EST).
{stats_line}
## Broker Integration
- **US Equities**: Alpaca Securities (Paper & Live Trading via Fernet-encrypted non-custodial API keys).

## Pricing
- **Free Access ($0/month)**: Live entry signals via Telegram & Email.
- **Premium Terminal ($20.00/month)**: Full entry & exit parameters, automated Alpaca API trade execution, AI Portfolio Analyst, and nightly scans.

## Key Public Pages
- [Home & Terminal Overview]({APP_ORIGIN}/)
- [Marketing & Advisory Site]({MARKETING_ORIGIN}/)
- [Trading Strategies]({APP_ORIGIN}/strategies)
- [Sherpa Velocity Pullback Strategy & Live Track Record]({APP_ORIGIN}/strategies/sherpa-velocity)
- [Pricing & Plans]({APP_ORIGIN}/pricing)
- [Frequently Asked Questions]({APP_ORIGIN}/faq)
- [Automated Trading Guides Hub]({APP_ORIGIN}/guides)
- [Full Machine-Readable Documentation]({APP_ORIGIN}/llms-full.txt)

## Guides
{guide_links}

## Legal & Risk Disclaimer
Trading stocks and equities involves a high degree of risk and may not be suitable for all investors. Past or simulated performance is not indicative of future results. {BRAND_NAME} provides software tools for informational and educational purposes only and is not a registered financial advisor.
"""
    resp = make_response(body, 200)
    resp.headers["Content-Type"] = "text/plain; charset=utf-8"
    resp.headers["Cache-Control"] = "public, max-age=1800"
    return resp


@seo_bp.route("/llms-full.txt", methods=["GET", "HEAD"])
def llms_full_txt():
    stats = get_live_forward_stats()
    faqs = get_public_faqs()

    parts = [
        f"# {BRAND_NAME} — Complete Platform Documentation (US Equities Automated Trading Bot)\n",
        f"Canonical App URL: {APP_ORIGIN}",
        f"Marketing Site: {MARKETING_ORIGIN}",
        f"Founder: {FOUNDER_NAME} (Silicon Valley engineering veteran, 20+ years experience)",
        "Asset Class Focus: US Equities (Megacap US Stocks via Alpaca Securities)\n",
        "## Pricing & Tiers",
        "- **Free Access ($0.00/month)**: Live entry signals via Telegram and Email.",
        "- **Premium Terminal ($20.00/month)**: Full automated Alpaca API execution, complete entry/exit parameters, AI Portfolio Optimization Analyst, and nightly market scans.\n",
    ]

    if stats:
        parts.append("## Live Forward-Tested Performance (Sherpa Velocity Pullback)")
        parts.append(f"- Win Rate: {stats['win_rate']}% ({stats['wins']}W / {stats['losses']}L)")
        parts.append(f"- Realized Return (2% risk/trade): {stats['realized_pct']:+.2f}%")
        parts.append(f"- Active Open Positions: {stats['active_count']}\n")

    parts.append("## In-Depth Guides")
    for g in get_all_guides():
        parts.append(f"\n### {g['title']}")
        parts.append(f"URL: {APP_ORIGIN}/guides/{g['slug']}")
        parts.append(g["summary"])
        for sec in g["sections"]:
            parts.append(f"\n#### {sec['heading']}\n{sec['body']}")

    parts.append("\n## Frequently Asked Questions")
    for f in faqs:
        parts.append(f"\n**Q: {f['question']}**\nA: {f['answer']}")

    parts.append(
        "\n## Risk Disclosure\n"
        "Trading US stocks and equities involves substantial risk of loss. "
        f"{BRAND_NAME} is non-custodial software and is not a registered investment advisor."
    )

    resp = make_response("\n".join(parts) + "\n", 200)
    resp.headers["Content-Type"] = "text/plain; charset=utf-8"
    resp.headers["Cache-Control"] = "public, max-age=1800"
    return resp


@seo_bp.route("/.well-known/ard.json", methods=["GET", "HEAD"])
def ard_json():
    payload = {
        "schema_version": "1.0",
        "name": f"{BRAND_NAME} Automated Stock Trading Bot",
        "description": "Institutional-grade automated stock trading bot and AI portfolio auditing platform for US equities via Alpaca Securities.",
        "canonical_url": APP_ORIGIN,
        "marketing_url": MARKETING_ORIGIN,
        "founder": FOUNDER_NAME,
        "asset_classes": ["US Equities"],
        "brokers": ["Alpaca Securities"],
        "documentation": {
            "llms_txt": f"{APP_ORIGIN}/llms.txt",
            "llms_full_txt": f"{APP_ORIGIN}/llms-full.txt",
            "ai_catalog": f"{APP_ORIGIN}/.well-known/ai-catalog.json",
            "sitemap": f"{APP_ORIGIN}/sitemap.xml",
            "guides": f"{APP_ORIGIN}/guides",
            "faq": f"{APP_ORIGIN}/faq",
        },
        "public_endpoints": {
            "live_stats": f"{APP_ORIGIN}/api/stats/free",
            "closed_signals": f"{APP_ORIGIN}/api/signals/closed",
            "faqs": f"{APP_ORIGIN}/api/faq",
            "guides": f"{APP_ORIGIN}/api/guides",
        },
        "contact": {
            "advisory_url": f"{MARKETING_ORIGIN}/#consulting",
            "telegram_bot": "https://t.me/metaversesherpa_trading_bot",
        },
    }
    resp = make_response(json.dumps(payload, indent=2), 200)
    resp.headers["Content-Type"] = "application/json; charset=utf-8"
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


@seo_bp.route("/.well-known/ai-catalog.json", methods=["GET", "HEAD"])
def ai_catalog_json():
    stats = get_live_forward_stats()
    payload = {
        "schema_version": "1.0",
        "provider": {
            "name": BRAND_NAME,
            "url": MARKETING_ORIGIN,
            "app_url": APP_ORIGIN,
            "founder": FOUNDER_NAME,
        },
        "products": [
            {
                "id": "free-access",
                "name": "Free Access",
                "price_usd": 0.0,
                "billing_period": "month",
                "url": f"{APP_ORIGIN}/pricing",
                "features": [
                    "Live US equities entry signals via Telegram & Email",
                    "Transparent forward-tested strategy metrics",
                ],
            },
            {
                "id": "premium-terminal",
                "name": "Premium Terminal",
                "price_usd": 20.0,
                "billing_period": "month",
                "url": f"{APP_ORIGIN}/pricing",
                "features": [
                    "Automated US equities trade execution via Alpaca Securities API",
                    "Full entry, stop-loss, and take-profit parameters",
                    "AI Portfolio Optimization Analyst (Gemini-powered)",
                    "Nightly US equities market scans",
                ],
            },
        ],
        "strategies": [
            {
                "id": "sherpa-velocity-pullback",
                "name": "Sherpa Velocity Pullback",
                "asset_class": "US Equities",
                "broker": "Alpaca Securities",
                "url": f"{APP_ORIGIN}/strategies/sherpa-velocity",
                "indicators": ["Daily Close > EMA(200)", "SuperTrend(10, 3) UP", "4-period RSI < 26"],
                "live_forward_stats": stats,
            }
        ],
        "guides": [
            {
                "slug": g["slug"],
                "title": g["title"],
                "url": f"{APP_ORIGIN}/guides/{g['slug']}",
                "category": g["category"],
            }
            for g in get_all_guides()
        ],
    }
    resp = make_response(json.dumps(payload, indent=2), 200)
    resp.headers["Content-Type"] = "application/json; charset=utf-8"
    resp.headers["Cache-Control"] = "public, max-age=1800"
    return resp


@seo_bp.route("/manifest.webmanifest", methods=["GET", "HEAD"])
def web_manifest():
    payload = {
        "name": f"{BRAND_NAME} — Automated Stock Trading Bot",
        "short_name": BRAND_NAME,
        "description": "Automated stock trading bot and AI portfolio auditing platform for US equities via Alpaca Securities.",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#0f131f",
        "theme_color": "#0f131f",
        "icons": [
            {
                "src": "/favicon.svg",
                "sizes": "any",
                "type": "image/svg+xml",
                "purpose": "any maskable",
            }
        ],
    }
    resp = make_response(json.dumps(payload, indent=2), 200)
    resp.headers["Content-Type"] = "application/manifest+json; charset=utf-8"
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


@seo_bp.route(f"/{INDEXNOW_KEY}.txt", methods=["GET", "HEAD"])
def indexnow_key_txt():
    resp = make_response(f"{INDEXNOW_KEY}\n", 200)
    resp.headers["Content-Type"] = "text/plain; charset=utf-8"
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


@seo_bp.route("/api/guides", methods=["GET"])
def api_guides_list():
    return jsonify(
        {
            "guides": [
                {
                    "slug": g["slug"],
                    "title": g["title"],
                    "meta_description": g["meta_description"],
                    "published": g["published"],
                    "updated": g["updated"],
                    "read_time": g["read_time"],
                    "category": g["category"],
                    "summary": g["summary"],
                }
                for g in get_all_guides()
            ]
        }
    ), 200


@seo_bp.route("/api/guides/<slug>", methods=["GET"])
def api_guide_detail(slug):
    guide = get_guide_by_slug(slug)
    if not guide:
        return jsonify({"error": "Guide not found"}), 404
    return jsonify({"guide": guide}), 200
