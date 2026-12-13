/**
 * Metaverse Sherpa Marketing Site Analytics, Consent Mode v2 Banner,
 * UTM Forwarding, Scroll Depth, and Live Forward-Tested Stats Loader.
 */
(function () {
  var CONSENT_COOKIE = 'ms_analytics_consent';

  function getConsent() {
    var m = document.cookie.match(/(?:^|; )ms_analytics_consent=([^;]*)/);
    return m ? decodeURIComponent(m[1]) : 'unset';
  }

  function setConsent(choice) {
    var maxAge = 60 * 60 * 24 * 365;
    var host = window.location.hostname;
    var domainPart = host.indexOf('metaversesherpa.io') !== -1 ? '; domain=.metaversesherpa.io' : '';
    var securePart = window.location.protocol === 'https:' ? '; Secure' : '';
    document.cookie = CONSENT_COOKIE + '=' + choice + '; path=/; max-age=' + maxAge + '; SameSite=Lax' + domainPart + securePart;
    window.dataLayer = window.dataLayer || [];
    var update = {
      analytics_storage: choice,
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied',
    };
    if (typeof window.gtag === 'function') {
      window.gtag('consent', 'update', update);
    } else {
      window.dataLayer.push(['consent', 'update', update]);
    }
    window.dataLayer.push({ event: 'consent_preference_updated', analytics_consent: choice });
  }

  function renderConsentBanner(force) {
    if (!force && getConsent() !== 'unset') return;
    var existing = document.getElementById('ms-consent-banner');
    if (existing) existing.remove();

    var box = document.createElement('div');
    box.id = 'ms-consent-banner';
    box.setAttribute('role', 'dialog');
    box.setAttribute('aria-label', 'Analytics and Cookie Preferences');
    box.style.cssText =
      'position:fixed;bottom:16px;right:16px;left:16px;max-width:420px;margin-left:auto;z-index:9999;' +
      'background:#131620;border:1px solid rgba(255,255,255,0.16);border-radius:16px;padding:20px;' +
      'box-shadow:0 20px 50px rgba(0,0,0,0.6);color:#e4e1e5;font-family:Inter,system-ui,sans-serif;';
    box.innerHTML =
      '<p style="font-size:14px;font-weight:700;color:#fff;margin:0 0 6px;">Privacy &amp; Analytics Preferences</p>' +
      '<p style="font-size:12px;line-height:1.5;color:#c6c6ca;margin:0 0 14px;">We use Google Analytics (Consent Mode v2) to measure site speed and improve our US equities trading tools. Analytics is off by default until you opt in. ' +
      '<a href="/privacy-policy.html" style="color:#3cd7ff;text-decoration:underline;">Privacy Policy</a></p>' +
      '<div style="display:flex;gap:8px;justify-content:flex-end;">' +
      '<button type="button" id="ms-consent-deny" style="padding:8px 14px;border-radius:8px;border:1px solid rgba(255,255,255,0.22);background:transparent;color:#e4e1e5;font-size:12px;font-weight:600;cursor:pointer;">Essential Only</button>' +
      '<button type="button" id="ms-consent-accept" style="padding:8px 14px;border-radius:8px;border:none;background:#3cd7ff;color:#0f131f;font-size:12px;font-weight:700;cursor:pointer;">Accept Analytics</button>' +
      '</div>';
    document.body.appendChild(box);

    document.getElementById('ms-consent-deny').addEventListener('click', function () {
      setConsent('denied');
      box.remove();
    });
    document.getElementById('ms-consent-accept').addEventListener('click', function () {
      setConsent('granted');
      box.remove();
    });
  }

  window.openMsConsentBanner = function () {
    renderConsentBanner(true);
  };

  function bindAnalyticsEvents() {
    // Outbound clicks to bot.metaversesherpa.io + UTM forwarding
    var currentSearch = window.location.search;
    document.querySelectorAll('a[href*="bot.metaversesherpa.io"]').forEach(function (link) {
      if (currentSearch && link.href.indexOf('?') === -1) {
        link.href = link.href + currentSearch;
      }
      link.addEventListener('click', function () {
        window.dataLayer = window.dataLayer || [];
        window.dataLayer.push({
          event: 'outbound_terminal_click',
          link_url: link.href,
          link_text: (link.textContent || '').trim().slice(0, 60),
        });
      });
    });

    // Consulting lead form submission
    var form = document.querySelector('#consulting form');
    if (form) {
      form.addEventListener('submit', function () {
        window.dataLayer = window.dataLayer || [];
        window.dataLayer.push({ event: 'consulting_lead_submit' });
      });
    }

    // Scroll depth milestones (25, 50, 75, 90)
    var fired = {};
    window.addEventListener(
      'scroll',
      function () {
        var docH = document.documentElement.scrollHeight - window.innerHeight;
        if (docH <= 0) return;
        var pct = Math.round((window.scrollY / docH) * 100);
        [25, 50, 75, 90].forEach(function (m) {
          if (pct >= m && !fired[m]) {
            fired[m] = true;
            window.dataLayer = window.dataLayer || [];
            window.dataLayer.push({ event: 'scroll_depth', percent_scrolled: m, content_group: 'marketing' });
          }
        });
      },
      { passive: true }
    );
  }

  function loadLiveForwardStats() {
    var elWinRate = document.getElementById('live-stat-winrate');
    if (!elWinRate) return;
    fetch('https://bot.metaversesherpa.io/api/stats/free')
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (!data || !Array.isArray(data.strategies)) return;
        var s = data.strategies.find(function (x) { return x.name === 'Sherpa Velocity Pullback'; });
        if (!s) return;
        var pnl = Number(s.realized_pct || 0);
        var wr = Number(s.win_rate || 0);
        var wins = Number(s.wins || 0);
        var losses = Number(s.losses || 0);
        var openCount = Number(s.active_count || 0);
        var elPnl = document.getElementById('live-stat-pnl');
        var elTrades = document.getElementById('live-stat-trades');
        var elOpen = document.getElementById('live-stat-open');
        if (elPnl) elPnl.textContent = (pnl >= 0 ? '+' : '') + pnl.toFixed(2) + '%';
        if (elWinRate) elWinRate.textContent = wr.toFixed(1) + '%';
        if (elTrades) elTrades.textContent = wins + 'W / ' + losses + 'L';
        if (elOpen) elOpen.textContent = String(openCount);
      })
      .catch(function () {});
  }

  document.addEventListener('DOMContentLoaded', function () {
    renderConsentBanner(false);
    bindAnalyticsEvents();
    loadLiveForwardStats();
  });
})();
