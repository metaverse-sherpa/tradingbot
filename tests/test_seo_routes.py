"""Automated tests for Technical SEO, AI Discovery (4/4), Manifest, Guides API, and SSR routes."""

import json
import xml.etree.ElementTree as ET
import pytest
from server import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_sitemap_xml(client, method):
    resp = client.open("/sitemap.xml", method=method)
    assert resp.status_code == 200
    assert "application/xml" in resp.headers["Content-Type"]
    if method == "GET":
        body = resp.data.decode("utf-8")
        assert "tradingbot.metaversesherpa.io" not in body
        assert "https://bot.metaversesherpa.io/" in body
        assert "https://bot.metaversesherpa.io/strategies/sherpa-velocity" in body
        assert "https://bot.metaversesherpa.io/pricing" in body
        assert "https://bot.metaversesherpa.io/faq" in body
        assert "https://bot.metaversesherpa.io/guides/automated-stock-trading-bots" in body
        ET.fromstring(body)


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_robots_txt(client, method):
    resp = client.open("/robots.txt", method=method)
    assert resp.status_code == 200
    assert "text/plain" in resp.headers["Content-Type"]
    if method == "GET":
        body = resp.data.decode("utf-8")
        assert "Sitemap: https://bot.metaversesherpa.io/sitemap.xml" in body
        assert "Disallow: /api/" in body
        assert "Disallow: /admin" in body
        for bot in ["ClaudeBot", "Claude-SearchBot", "GPTBot", "OAI-SearchBot", "PerplexityBot"]:
            assert bot in body


@pytest.mark.parametrize("path", ["/llms.txt", "/llms-full.txt"])
@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_llms_files(client, path, method):
    resp = client.open(path, method=method)
    assert resp.status_code == 200
    assert "text/plain" in resp.headers["Content-Type"]
    if method == "GET":
        body = resp.data.decode("utf-8")
        assert "US Equities" in body
        assert "$20.00/month" in body
        assert "Valkyrie Elite" not in body
        assert "tradingbot.metaversesherpa.io" not in body


@pytest.mark.parametrize("path", ["/.well-known/ard.json", "/.well-known/ai-catalog.json"])
@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_well_known_ai_discovery(client, path, method):
    resp = client.open(path, method=method)
    assert resp.status_code == 200
    assert "application/json" in resp.headers["Content-Type"]
    if method == "GET":
        data = json.loads(resp.data.decode("utf-8"))
        assert data["schema_version"] == "1.0"


def test_manifest_webmanifest(client):
    resp = client.get("/manifest.webmanifest")
    assert resp.status_code == 200
    assert "application/manifest+json" in resp.headers["Content-Type"]
    data = json.loads(resp.data.decode("utf-8"))
    assert data["short_name"] == "Metaverse Sherpa"


@pytest.mark.parametrize(
    "route",
    [
        "/ssr/",
        "/ssr/strategies",
        "/ssr/strategies/sherpa-velocity",
        "/ssr/pricing",
        "/ssr/faq",
        "/ssr/guides",
        "/ssr/guides/automated-stock-trading-bots",
    ],
)
def test_ssr_routes_render_semantic_html_and_schema(client, route):
    # Direct /ssr/ hit should have X-Robots-Tag: noindex, nofollow
    direct = client.get(route)
    assert direct.status_code == 200
    assert "noindex" in direct.headers.get("X-Robots-Tag", "")

    # Proxied bot hit (X-SSR-Proxy: 1) should be indexable
    proxied = client.get(route, headers={"X-SSR-Proxy": "1"})
    assert proxied.status_code == 200
    assert "X-Robots-Tag" not in proxied.headers
    body = proxied.data.decode("utf-8")
    assert 'rel="canonical"' in body
    assert 'rel="ard"' in body
    assert 'rel="ai-catalog"' in body
    assert 'application/ld+json' in body
    assert "tradingbot.metaversesherpa.io" not in body


def test_guides_api(client):
    resp = client.get("/api/guides")
    assert resp.status_code == 200
    guides = resp.get_json()["guides"]
    assert len(guides) >= 4
    detail = client.get("/api/guides/automated-stock-trading-bots")
    assert detail.status_code == 200
    assert detail.get_json()["guide"]["slug"] == "automated-stock-trading-bots"
