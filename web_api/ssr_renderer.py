"""Server-side HTML renderer for search engines and AI crawlers (Googlebot, Bingbot, ClaudeBot, GPTBot, PerplexityBot)."""

import json
from web_api.seo_content import (
    APP_ORIGIN,
    MARKETING_ORIGIN,
    BRAND_NAME,
    FOUNDER_NAME,
    OG_IMAGE_URL,
    get_all_guides,
    get_guide_by_slug,
    get_live_forward_stats,
    get_recent_closed_signals,
    get_public_faqs,
    esc,
)


def _base_org_schema():
    return {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": BRAND_NAME,
        "url": MARKETING_ORIGIN,
        "logo": f"{APP_ORIGIN}/favicon.svg",
        "sameAs": [
            "https://x.com/metaversesherpa",
            "https://github.com/metaversesherpa",
        ],
        "founder": {
            "@type": "Person",
            "name": FOUNDER_NAME,
            "jobTitle": "Founder & Chief Architect",
            "sameAs": ["https://www.linkedin.com/in/johngiles"],
        },
    }


def _software_app_schema():
    return {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": f"{BRAND_NAME} Automated Stock Trading Bot",
        "applicationCategory": "FinanceApplication",
        "operatingSystem": "Web",
        "url": APP_ORIGIN,
        "description": "Automated stock trading bot for US equities via Alpaca Securities, featuring systematic pullback strategies and AI portfolio auditing.",
        "offers": {
            "@type": "AggregateOffer",
            "priceCurrency": "USD",
            "lowPrice": "0.00",
            "highPrice": "20.00",
            "offerCount": "2",
            "offers": [
                {
                    "@type": "Offer",
                    "name": "Free Access",
                    "price": "0.00",
                    "priceCurrency": "USD",
                    "url": f"{APP_ORIGIN}/pricing",
                },
                {
                    "@type": "Offer",
                    "name": "Premium Terminal",
                    "price": "20.00",
                    "priceCurrency": "USD",
                    "url": f"{APP_ORIGIN}/pricing",
                },
            ],
        },
    }


def _render_stats_section():
    stats = get_live_forward_stats()
    if not stats:
        return (
            "<section><h2>Live Forward-Tested Performance</h2>"
            "<p>Live forward-tested Sherpa Velocity Pullback metrics are updated continuously from our US equities execution engine.</p></section>"
        )
    return (
        "<section>"
        "<h2>Live Forward-Tested Performance (Sherpa Velocity Pullback)</h2>"
        "<ul>"
        f"<li><strong>Win Rate:</strong> {esc(stats['win_rate'])}% ({esc(stats['wins'])} wins / {esc(stats['losses'])} losses)</li>"
        f"<li><strong>Realized Return (2% risk/trade):</strong> {stats['realized_pct']:+.2f}%</li>"
        f"<li><strong>Active Open Positions:</strong> {esc(stats['active_count'])}</li>"
        "</ul>"
        "</section>"
    )


def _render_closed_signals_section():
    signals = get_recent_closed_signals(limit=8)
    if not signals:
        return ""
    rows = []
    for s in signals:
        pnl = f"{float(s['pnl_pct']):+.2f}%" if s.get("pnl_pct") is not None else "—"
        rows.append(
            f"<tr><td>{esc(s['symbol'])}</td><td>{esc(s['side'])}</td>"
            f"<td>{esc(s['entry_price'])}</td><td>{esc(s['exit_price'])}</td>"
            f"<td>{esc(pnl)}</td><td>{esc(s['close_date'])}</td></tr>"
        )
    return (
        "<section>"
        "<h2>Recent Verified Closed Signals (US Equities)</h2>"
        "<table><thead><tr><th>Ticker</th><th>Side</th><th>Entry</th><th>Exit</th><th>Return</th><th>Closed</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
        "</section>"
    )


def generate_ssr_html(path: str):
    """Returns (html_str, status_code) for search engine & AI crawlers."""
    clean_path = "/" + path.strip("/") if path and path.strip("/") else "/"
    canonical = f"{APP_ORIGIN}{clean_path}" if clean_path != "/" else f"{APP_ORIGIN}/"
    status_code = 200

    title = "Automated Stock Trading Bot for US Equities | Metaverse Sherpa"
    description = (
        "Institutional-grade automated stock trading bot for US equities via Alpaca Securities. "
        "Systematic pullback strategies, built-in risk management, and AI portfolio audits."
    )
    schemas = [_base_org_schema(), _software_app_schema()]
    body_html = ""

    if clean_path == "/":
        schemas.append(
            {
                "@context": "https://schema.org",
                "@type": "WebSite",
                "name": BRAND_NAME,
                "url": f"{APP_ORIGIN}/",
            }
        )
        guide_items = "".join(
            f'<li><a href="{APP_ORIGIN}/guides/{esc(g["slug"])}">{esc(g["title"])}</a> — {esc(g["summary"])}</li>'
            for g in get_all_guides()
        )
        body_html = f"""
        <h1>Automated Stock Trading Bot for US Equities — 24/7 Systematic Execution</h1>
        <p>{esc(description)}</p>
        <section>
          <h2>Core Capabilities</h2>
          <ul>
            <li><strong>Set It &amp; Forget It:</strong> Connect Alpaca Securities once via Fernet-encrypted API keys and automate US megacap equities execution.</li>
            <li><strong>Built-In Risk Management:</strong> Pre-set stop-loss and take-profit brackets on every trade.</li>
            <li><strong>AI-Powered Portfolio Audits:</strong> Gemini-powered health score, sentiment analysis, and step-by-step rebalancing plans.</li>
            <li><strong>Free Signals, Zero Commitment:</strong> Receive live entry signals via Telegram and Email on the Free tier ($0/mo), or unlock full automation for $20.00/mo.</li>
          </ul>
        </section>
        {_render_stats_section()}
        {_render_closed_signals_section()}
        <section><h2>Automated Trading Guides</h2><ul>{guide_items}</ul></section>
        """

    elif clean_path == "/strategies":
        title = "US Equities Automated Trading Strategies | Metaverse Sherpa"
        description = "Explore our systematic US equities trading engine: Sherpa Velocity Pullback with live forward-tested performance and Alpaca API automation."
        body_html = f"""
        <h1>Automated US Equities Trading Strategies</h1>
        <p>{esc(description)}</p>
        <section>
          <h2><a href="{APP_ORIGIN}/strategies/sherpa-velocity">Sherpa Velocity Pullback (US Equities)</a></h2>
          <p>Targets short-term oversold pullback cycles on megacap US equities during verified institutional uptrends using Daily Close &gt; EMA(200), SuperTrend(10, 3) UP, and 4-period RSI &lt; 26.</p>
        </section>
        {_render_stats_section()}
        {_render_closed_signals_section()}
        """

    elif clean_path in ("/strategies/sherpa-velocity", "/strategies/valkyrie-elite"):
        canonical = f"{APP_ORIGIN}/strategies/sherpa-velocity"
        title = "Sherpa Velocity Pullback — Automated US Equities Strategy | Metaverse Sherpa"
        description = "Systematic US equities pullback trading bot scanning megacap stocks at market open via Alpaca Securities with live forward-tested track record."
        body_html = f"""
        <h1>Sherpa Velocity Pullback — Automated US Equities Strategy</h1>
        <p>{esc(description)}</p>
        <section>
          <h2>Quantitative Rules &amp; Risk Management</h2>
          <ul>
            <li><strong>Trend Filter:</strong> Daily Close &gt; EMA(200)</li>
            <li><strong>Regime Filter:</strong> SuperTrend(10, 3) UP</li>
            <li><strong>Entry Trigger:</strong> 4-period RSI &lt; 26</li>
            <li><strong>Execution:</strong> Daily scan at 9:31 AM EST via Alpaca Securities API with fixed-percentage risk sizing.</li>
          </ul>
        </section>
        {_render_stats_section()}
        {_render_closed_signals_section()}
        """

    elif clean_path in ("/pricing", "/premium"):
        canonical = f"{APP_ORIGIN}/pricing"
        title = "Pricing — Free Signals & $20/mo Automated Stock Trading Bot | Metaverse Sherpa"
        description = "Compare Metaverse Sherpa Free Access ($0/month) and Premium Terminal ($20.00/month) for automated Alpaca US equities trading and AI portfolio audits."
        body_html = """
        <h1>Pricing &amp; Plans — Automated Stock Trading Bot</h1>
        <section>
          <h2>Free Access — $0 / month</h2>
          <ul>
            <li>Live US equities entry signals via Telegram &amp; Email</li>
            <li>Transparent forward-tested performance tracking</li>
          </ul>
        </section>
        <section>
          <h2>Premium Terminal — $20.00 / month</h2>
          <ul>
            <li>Full automated US equities execution via Alpaca Securities API</li>
            <li>Complete entry, stop-loss, and take-profit parameters</li>
            <li>AI Portfolio Optimization Analyst &amp; Nightly Market Scans</li>
          </ul>
        </section>
        """

    elif clean_path in ("/faq", "/help"):
        canonical = f"{APP_ORIGIN}/faq"
        title = "Frequently Asked Questions — Automated Stock Trading Bot | Metaverse Sherpa"
        description = "Answers to common questions about Metaverse Sherpa automated US stock trading bots, Alpaca API security, Sherpa Velocity Pullback, and $20/mo Premium pricing."
        faqs = get_public_faqs()
        schemas.append(
            {
                "@context": "https://schema.org",
                "@type": "FAQPage",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": f["question"],
                        "acceptedAnswer": {"@type": "Answer", "text": f["answer"]},
                    }
                    for f in faqs
                ],
            }
        )
        faq_items = "".join(
            f"<article><h2>{esc(f['question'])}</h2><p>{esc(f['answer'])}</p></article>"
            for f in faqs
        )
        body_html = f"<h1>Frequently Asked Questions</h1>{faq_items}"

    elif clean_path == "/guides":
        title = "Automated Stock Trading Bot Guides & Quantitative Research | Metaverse Sherpa"
        description = "In-depth engineering and strategy guides on automated US stock trading bots, Alpaca API setup, systematic pullback strategies, and AI portfolio audits."
        cards = "".join(
            f'<article><h2><a href="{APP_ORIGIN}/guides/{esc(g["slug"])}">{esc(g["title"])}</a></h2>'
            f'<p>{esc(g["summary"])}</p></article>'
            for g in get_all_guides()
        )
        body_html = f"<h1>Automated Stock Trading Bot Guides</h1><p>{esc(description)}</p>{cards}"

    elif clean_path == "/tools/position-size-calculator":
        title = "Stock Position Size & Risk Calculator (2% Rule) | Metaverse Sherpa"
        description = "Free stock position size and risk management calculator for US equities traders. Calculate exact share count, dollar risk, and reward-to-risk ratio."
        schemas.append(
            {
                "@context": "https://schema.org",
                "@type": "WebApplication",
                "name": "Metaverse Sherpa Stock Position Size & Risk Calculator",
                "applicationCategory": "FinanceApplication",
                "operatingSystem": "Web",
                "url": canonical,
                "offers": {"@type": "Offer", "price": "0.00", "priceCurrency": "USD"},
            }
        )
        body_html = f"""
        <h1>Stock Position Size &amp; Risk Calculator (2% Rule)</h1>
        <p>{esc(description)}</p>
        <section>
          <h2>Position Sizing Formula</h2>
          <p><strong>Shares = floor((Account Equity × Risk %) ÷ |Entry Price − Stop-Loss Price|)</strong>, capped by available buying power.</p>
          <p>Metaverse Sherpa automates this exact fixed-percentage position sizing and bracket order routing on <a href="{APP_ORIGIN}/strategies/sherpa-velocity">Sherpa Velocity Pullback</a> via Alpaca Securities.</p>
        </section>
        """

    elif clean_path.startswith("/guides/"):
        slug = clean_path.split("/guides/", 1)[1].strip("/")
        guide = get_guide_by_slug(slug)
        if guide:
            title = f"{guide['title']} | {BRAND_NAME}"
            description = guide["meta_description"]
            schemas.append(
                {
                    "@context": "https://schema.org",
                    "@type": "Article",
                    "headline": guide["title"],
                    "description": guide["meta_description"],
                    "datePublished": guide["published"],
                    "dateModified": guide["updated"],
                    "author": {"@type": "Person", "name": FOUNDER_NAME},
                    "publisher": {"@type": "Organization", "name": BRAND_NAME, "url": MARKETING_ORIGIN},
                    "mainEntityOfPage": canonical,
                }
            )
            schemas.append(
                {
                    "@context": "https://schema.org",
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{APP_ORIGIN}/"},
                        {"@type": "ListItem", "position": 2, "name": "Guides", "item": f"{APP_ORIGIN}/guides"},
                        {"@type": "ListItem", "position": 3, "name": guide["title"], "item": canonical},
                    ],
                }
            )
            if guide.get("faqs"):
                schemas.append(
                    {
                        "@context": "https://schema.org",
                        "@type": "FAQPage",
                        "mainEntity": [
                            {
                                "@type": "Question",
                                "name": f["q"],
                                "acceptedAnswer": {"@type": "Answer", "text": f["a"]},
                            }
                            for f in guide["faqs"]
                        ],
                    }
                )
            sec_html = "".join(
                f"<section><h2>{esc(s['heading'])}</h2><p>{esc(s['body'])}</p></section>"
                for s in guide["sections"]
            )
            faq_html = "".join(
                f"<div><h3>{esc(f['q'])}</h3><p>{esc(f['a'])}</p></div>"
                for f in guide.get("faqs", [])
            )
            body_html = (
                f"<article><h1>{esc(guide['title'])}</h1>"
                f"<p>{esc(guide['summary'])}</p>{sec_html}"
                f"<section><h2>Frequently Asked Questions</h2>{faq_html}</section></article>"
            )
        else:
            status_code = 404
            title = f"Page Not Found | {BRAND_NAME}"
            description = "The requested guide or page was not found on Metaverse Sherpa."
            body_html = f"<h1>404 — Page Not Found</h1><p>This page no longer exists. Explore our <a href=\"{APP_ORIGIN}/guides\">Automated Trading Guides</a> or <a href=\"{APP_ORIGIN}/strategies/sherpa-velocity\">Sherpa Velocity Strategy</a>.</p>"
    else:
        status_code = 404
        title = f"Page Not Found | {BRAND_NAME}"
        description = "The requested page was not found on Metaverse Sherpa."
        body_html = f"<h1>404 — Page Not Found</h1><p>This page no longer exists. Explore <a href=\"{APP_ORIGIN}/\">Metaverse Sherpa</a>, our <a href=\"{APP_ORIGIN}/strategies/sherpa-velocity\">Sherpa Velocity Strategy</a>, or our <a href=\"{APP_ORIGIN}/guides\">Automated Trading Guides</a>.</p>"

    schema_scripts = "\n    ".join(
        f'<script type="application/ld+json">{json.dumps(s)}</script>' for s in schemas
    )

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{esc(title)}</title>
    <meta name="description" content="{esc(description)}">
    {f'<meta name="robots" content="noindex, nofollow">' if status_code == 404 else f'<link rel="canonical" href="{esc(canonical)}">'}
    <link rel="icon" type="image/svg+xml" href="/favicon.svg">
    <link rel="manifest" href="/manifest.webmanifest">
    <link rel="ard" href="/.well-known/ard.json" type="application/json">
    <link rel="ai-catalog" href="/.well-known/ai-catalog.json" type="application/json">
    <meta property="og:type" content="website">
    <meta property="og:url" content="{esc(canonical)}">
    <meta property="og:title" content="{esc(title)}">
    <meta property="og:description" content="{esc(description)}">
    <meta property="og:image" content="{esc(OG_IMAGE_URL)}">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:url" content="{esc(canonical)}">
    <meta name="twitter:title" content="{esc(title)}">
    <meta name="twitter:description" content="{esc(description)}">
    <meta name="twitter:image" content="{esc(OG_IMAGE_URL)}">
    {schema_scripts}
</head>
<body>
    <header>
      <nav aria-label="Primary navigation">
        <a href="{APP_ORIGIN}/">Home</a> |
        <a href="{APP_ORIGIN}/strategies">Strategies</a> |
        <a href="{APP_ORIGIN}/strategies/sherpa-velocity">Sherpa Velocity</a> |
        <a href="{APP_ORIGIN}/pricing">Pricing</a> |
        <a href="{APP_ORIGIN}/faq">FAQ</a> |
        <a href="{APP_ORIGIN}/guides">Guides</a> |
        <a href="{MARKETING_ORIGIN}/">About &amp; Advisory</a>
      </nav>
    </header>
    <main>{body_html}</main>
    <footer>
      <p><strong>Risk Disclosure:</strong> Trading US stocks and equities involves a high degree of risk and may not be suitable for all investors. Past or simulated performance is not indicative of future results. {BRAND_NAME} is non-custodial software and is not a registered financial advisor.</p>
    </footer>
</body>
</html>
"""
    return html_doc, status_code
