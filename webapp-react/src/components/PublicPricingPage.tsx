import React from 'react';
import { Link } from 'react-router-dom';
import { useRouteMeta } from '../hooks/useRouteMeta';
import { useAuthStore } from '../store/useStore';
import { trackEvent } from '../lib/analytics';

const PublicPricingPage: React.FC = () => {
  const { isAuthenticated } = useAuthStore();

  useRouteMeta({
    title: 'Pricing — Free Signals & $20/mo Automated Stock Trading Bot | Metaverse Sherpa',
    description:
      'Compare Metaverse Sherpa Free Access ($0/month) and Premium Terminal ($20.00/month) for automated Alpaca US equities trading and AI portfolio audits.',
    path: '/pricing',
  });

  const pricingSchema = {
    '@context': 'https://schema.org',
    '@type': 'SoftwareApplication',
    name: 'Metaverse Sherpa Automated Stock Trading Bot',
    applicationCategory: 'FinanceApplication',
    operatingSystem: 'Web',
    url: 'https://bot.metaversesherpa.io/pricing',
    offers: {
      '@type': 'AggregateOffer',
      priceCurrency: 'USD',
      lowPrice: '0.00',
      highPrice: '20.00',
      offerCount: '2',
      offers: [
        {
          '@type': 'Offer',
          name: 'Free Access',
          price: '0.00',
          priceCurrency: 'USD',
          description: 'Live US equities entry signals via Telegram and Email.',
        },
        {
          '@type': 'Offer',
          name: 'Premium Terminal',
          price: '20.00',
          priceCurrency: 'USD',
          description: 'Automated Alpaca Securities execution, full exit parameters, AI Portfolio Analyst, and nightly scans.',
        },
      ],
    },
  };

  return (
    <div className="flex-1 w-full max-w-5xl mx-auto px-4 md:px-8 py-10 space-y-10">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(pricingSchema) }} />

      <div className="text-center max-w-2xl mx-auto space-y-3">
        <span className="text-xs font-bold uppercase tracking-widest text-cyan-400">Simple, Transparent Pricing</span>
        <h1 className="text-3xl md:text-5xl font-bold text-white">Choose Your Trading Tier</h1>
        <p className="text-gray-300 text-base md:text-lg">
          Start with Free US equities signals via Telegram &amp; Email, or upgrade to Premium for full Alpaca API automation and AI portfolio audits.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8 max-w-4xl mx-auto">
        <div className="bg-[#1b1f2c]/70 border border-white/10 rounded-2xl p-8 flex flex-col justify-between">
          <div>
            <h2 className="text-2xl font-bold text-white">Free Access</h2>
            <p className="text-sm text-gray-300 mt-1">Essential US equities signal reconnaissance.</p>
            <div className="flex items-baseline gap-2 mt-6 mb-8 pb-6 border-b border-white/10">
              <span className="text-4xl font-bold text-white">$0</span>
              <span className="text-xs font-bold uppercase tracking-wider text-gray-300">/ month</span>
            </div>
            <ul className="space-y-3 text-sm text-gray-200 mb-8">
              <li>✓ Live US equities entry signals via Telegram &amp; Email</li>
              <li>✓ Transparent forward-tested strategy performance</li>
              <li>✓ Access to Sherpa Velocity methodology &amp; guides</li>
              <li className="text-gray-400">✕ Automated Alpaca API trade execution</li>
              <li className="text-gray-400">✕ AI Portfolio Optimization Analyst</li>
            </ul>
          </div>
          <Link
            to={isAuthenticated ? '/dashboard' : '/login'}
            onClick={() => trackEvent('cta_click', { cta_name: 'pricing_start_free' })}
            className="w-full py-3.5 rounded-xl border border-white/25 text-white hover:bg-white/10 text-center font-bold text-sm uppercase tracking-wider transition-colors"
          >
            {isAuthenticated ? 'Go to Dashboard' : 'Start Free'}
          </Link>
        </div>

        <div className="bg-[#1b1f2c]/90 border-2 border-[#3cd7ff]/50 rounded-2xl p-8 flex flex-col justify-between shadow-[0_0_30px_rgba(60,215,255,0.12)]">
          <div>
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-2xl font-bold text-[#3cd7ff]">Premium Terminal</h2>
              <span className="px-2.5 py-1 rounded-md bg-[#3cd7ff]/15 text-[#3cd7ff] text-xs font-bold uppercase">Most Popular</span>
            </div>
            <p className="text-sm text-gray-300 mt-1">Complete automated US equities execution &amp; AI diagnostics.</p>
            <div className="flex items-baseline gap-2 mt-6 mb-8 pb-6 border-b border-white/10">
              <span className="text-4xl font-bold text-white">$20</span>
              <span className="text-xs font-bold uppercase tracking-wider text-gray-300">/ month</span>
            </div>
            <ul className="space-y-3 text-sm text-gray-100 mb-8">
              <li>✓ Everything in Free Access</li>
              <li>✓ Full automated Alpaca Securities API execution (Paper &amp; Live)</li>
              <li>✓ Complete entry, stop-loss, and take-profit bracket parameters</li>
              <li>✓ Gemini AI Portfolio Optimization Analyst &amp; Health Score</li>
              <li>✓ Nightly AI-powered US equities market scans</li>
            </ul>
          </div>
          <Link
            to={isAuthenticated ? '/premium' : '/login'}
            onClick={() => trackEvent('begin_checkout', { currency: 'USD', value: 20.0, item_name: 'Premium Terminal' })}
            className="w-full py-3.5 rounded-xl bg-[#3cd7ff] hover:bg-white text-[#0f131f] text-center font-bold text-sm uppercase tracking-wider transition-colors"
          >
            {isAuthenticated ? 'Upgrade to Premium' : 'Get Started with Premium'}
          </Link>
        </div>
      </div>
    </div>
  );
};

export default PublicPricingPage;
