/**
 * Full-funnel GA4 / GTM Site Analytics with Google Consent Mode v2,
 * cross-domain UTM & AI-referral attribution, PII scrubbing, and RUM Web Vitals.
 */

const CONSENT_COOKIE = 'ms_analytics_consent';
const ENTRY_GUIDE_KEY = 'ms_entry_guide_slug';
const ATTRIBUTION_KEY = 'ms_first_touch_attr';
const PII_KEYS = new Set(['email', 'phone', 'name', 'full_name', 'api_key', 'api_secret', 'password', 'token', 'wallet', 'address']);
const AI_REFERRERS = ['chatgpt.com', 'chat.openai.com', 'perplexity.ai', 'claude.ai', 'gemini.google.com', 'copilot.microsoft.com'];

declare global {
  interface Window {
    dataLayer: any[];
    gtag?: (...args: any[]) => void;
  }
}

export type ConsentChoice = 'granted' | 'denied' | 'unset';

export function isAnalyticsExcluded(pathname?: string): boolean {
  if (typeof window === 'undefined') return true;
  const host = window.location.hostname;
  if (host === 'localhost' || host === '127.0.0.1' || host.endsWith('.local')) {
    return true;
  }
  const p = pathname ?? window.location.pathname;
  if (p.startsWith('/admin') || p.startsWith('/logs')) {
    return true;
  }
  return false;
}

export function getConsentState(): ConsentChoice {
  if (typeof document === 'undefined') return 'unset';
  const match = document.cookie.match(new RegExp(`(?:^|; )${CONSENT_COOKIE}=([^;]*)`));
  if (!match) return 'unset';
  const val = decodeURIComponent(match[1]);
  return val === 'granted' || val === 'denied' ? val : 'unset';
}

export function setConsentState(choice: 'granted' | 'denied'): void {
  if (typeof document === 'undefined') return;
  const maxAge = 60 * 60 * 24 * 365; // 1 year
  const host = window.location.hostname;
  const domainPart = host.endsWith('metaversesherpa.io') ? '; domain=.metaversesherpa.io' : '';
  const securePart = window.location.protocol === 'https:' ? '; Secure' : '';
  document.cookie = `${CONSENT_COOKIE}=${choice}; path=/; max-age=${maxAge}; SameSite=Lax${domainPart}${securePart}`;

  window.dataLayer = window.dataLayer || [];
  const update = {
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

export function getContentGroup(pathname: string): string {
  if (pathname === '/' || pathname === '') return 'landing';
  if (pathname.startsWith('/guides')) return 'guides';
  if (pathname.startsWith('/strategies')) return 'strategies';
  if (pathname.startsWith('/pricing') || pathname.startsWith('/premium')) return 'pricing';
  if (pathname.startsWith('/faq') || pathname.startsWith('/help')) return 'faq';
  if (pathname.startsWith('/login')) return 'auth';
  return 'app';
}

export function setEntryGuideSlug(slug: string): void {
  try {
    if (!sessionStorage.getItem(ENTRY_GUIDE_KEY)) {
      sessionStorage.setItem(ENTRY_GUIDE_KEY, slug);
    }
  } catch {
    // ignore storage errors
  }
}

export function getEntryGuideSlug(): string | undefined {
  try {
    return sessionStorage.getItem(ENTRY_GUIDE_KEY) || undefined;
  } catch {
    return undefined;
  }
}

export function captureAttribution(): void {
  if (typeof window === 'undefined') return;
  try {
    if (sessionStorage.getItem(ATTRIBUTION_KEY)) return;
    const params = new URLSearchParams(window.location.search);
    const attr: Record<string, string> = {};
    for (const k of ['utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content', 'gclid', 'ref']) {
      const v = params.get(k);
      if (v) attr[k] = v;
    }
    if (document.referrer) {
      try {
        const refHost = new URL(document.referrer).hostname.replace(/^www\./, '');
        if (AI_REFERRERS.some((d) => refHost.includes(d))) {
          attr.ai_referrer = refHost;
        }
      } catch {
        // ignore invalid referrer
      }
    }
    if (Object.keys(attr).length > 0) {
      sessionStorage.setItem(ATTRIBUTION_KEY, JSON.stringify(attr));
    }
  } catch {
    // ignore
  }
}

function sanitizeParams(params: Record<string, any> = {}): Record<string, any> {
  const clean: Record<string, any> = {};
  for (const [k, v] of Object.entries(params)) {
    if (PII_KEYS.has(k.toLowerCase())) continue;
    if (v !== undefined && v !== null) {
      clean[k] = v;
    }
  }
  if (typeof window !== 'undefined' && window.location.search.includes('debug_analytics=1')) {
    clean.debug_mode = true;
  }
  return clean;
}

export function trackEvent(eventName: string, params: Record<string, any> = {}): void {
  if (isAnalyticsExcluded()) return;
  window.dataLayer = window.dataLayer || [];
  const entryGuide = getEntryGuideSlug();
  const payload = sanitizeParams({
    ...params,
    ...(entryGuide ? { entry_guide_slug: entryGuide } : {}),
  });
  window.dataLayer.push({ event: eventName, ...payload });
}

export function trackPageView(pathname: string, search: string = ''): void {
  if (isAnalyticsExcluded(pathname)) return;
  window.dataLayer = window.dataLayer || [];
  const pagePath = `${pathname}${search}`;
  window.dataLayer.push({
    event: 'page_view',
    page_path: pagePath,
    page_title: document.title,
    page_location: window.location.href,
    content_group: getContentGroup(pathname),
    ...(window.location.search.includes('debug_analytics=1') ? { debug_mode: true } : {}),
  });
}

export function setUserProperties(props: {
  plan_tier: 'free' | 'premium';
  has_broker_linked: boolean;
  auth_state: 'anonymous' | 'authenticated';
}): void {
  if (isAnalyticsExcluded()) return;
  window.dataLayer = window.dataLayer || [];
  window.dataLayer.push({
    event: 'user_properties_set',
    user_properties: {
      plan_tier: props.plan_tier,
      has_broker_linked: props.has_broker_linked ? 'true' : 'false',
      auth_state: props.auth_state,
    },
  });
}

let rumInitialized = false;

export function initWebVitalsTelemetry(): void {
  if (rumInitialized || typeof window === 'undefined' || !('PerformanceObserver' in window)) return;
  if (isAnalyticsExcluded()) return;
  rumInitialized = true;

  const sendVital = (name: string, value: number) => {
    if (getConsentState() !== 'granted') return;
    trackEvent('web_vitals', {
      web_vital_name: name,
      web_vital_value: Math.round(name === 'CLS' ? value * 1000 : value),
      content_group: getContentGroup(window.location.pathname),
    });
  };

  try {
    const lcpObserver = new PerformanceObserver((list) => {
      const entries = list.getEntries();
      const last = entries[entries.length - 1];
      if (last) sendVital('LCP', last.startTime);
    });
    lcpObserver.observe({ type: 'largest-contentful-paint', buffered: true });

    let clsValue = 0;
    const clsObserver = new PerformanceObserver((list) => {
      for (const entry of list.getEntries() as any[]) {
        if (!entry.hadRecentInput) clsValue += entry.value;
      }
    });
    clsObserver.observe({ type: 'layout-shift', buffered: true });
    window.addEventListener('pagehide', () => sendVital('CLS', clsValue), { once: true });

    const fcpObserver = new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) {
        if (entry.name === 'first-contentful-paint') {
          sendVital('FCP', entry.startTime);
        }
      }
    });
    fcpObserver.observe({ type: 'paint', buffered: true });
  } catch {
    // PerformanceObserver entry types may vary by browser
  }
}
