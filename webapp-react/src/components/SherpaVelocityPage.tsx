import React, { useState, useEffect } from 'react';
import { TrendingUp, BookOpen } from 'lucide-react';
import { Link } from 'react-router-dom';
import api from '../lib/api';
import { useRouteMeta } from '../hooks/useRouteMeta';
import { trackEvent } from '../lib/analytics';

interface ClosedSignal {
  id?: number;
  symbol: string;
  side: string;
  entry_price: number;
  exit_price?: number;
  pnl_pct?: number;
  close_time?: number;
}

const SherpaVelocityPage: React.FC = () => {
  const [stat, setStat] = useState<any>(null);
  const [closedSignals, setClosedSignals] = useState<ClosedSignal[]>([]);

  useRouteMeta({
    title: 'Sherpa Velocity Pullback — Automated US Equities Strategy | Metaverse Sherpa',
    description:
      'Systematic US equities pullback trading bot scanning megacap stocks at market open via Alpaca Securities with live forward-tested win rate and verified closed signals.',
    path: '/strategies/sherpa-velocity',
  });

  useEffect(() => {
    trackEvent('view_strategy', { strategy_name: 'Sherpa Velocity Pullback' });

    api
      .get('/stats/free')
      .then((res) => {
        const s = (res.data?.strategies || []).find((x: any) => x.name === 'Sherpa Velocity Pullback');
        if (s) setStat(s);
      })
      .catch(() => {});

    api
      .get('/signals/closed')
      .then((res) => {
        if (Array.isArray(res.data)) {
          setClosedSignals(res.data.slice(0, 12));
        }
      })
      .catch(() => {});
  }, []);

  const schemaData = {
    '@context': 'https://schema.org',
    '@type': 'SoftwareApplication',
    name: 'Sherpa Velocity Pullback — Automated Stock Trading Bot',
    applicationCategory: 'FinanceApplication',
    operatingSystem: 'Web',
    url: 'https://bot.metaversesherpa.io/strategies/sherpa-velocity',
    offers: {
      '@type': 'Offer',
      price: '20.00',
      priceCurrency: 'USD',
      url: 'https://bot.metaversesherpa.io/pricing',
    },
  };

  const faqSchemaData = {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: [
      {
        '@type': 'Question',
        name: 'How does the Sherpa Velocity Pullback strategy manage risk?',
        acceptedAnswer: {
          '@type': 'Answer',
          text: 'It targets short-term oversold pullback cycles on megacap US equities during verified uptrends using Daily Close > EMA(200), SuperTrend(10, 3) UP, and 4-period RSI < 26, with pre-set stop-loss and take-profit brackets on every Alpaca order.',
        },
      },
      {
        '@type': 'Question',
        name: 'How is Sherpa Velocity performance tracked?',
        acceptedAnswer: {
          '@type': 'Answer',
          text: 'Live forward-tested win rate, realized return (2% risk per trade), and recent closed signals are pulled dynamically from our live execution database and displayed publicly on this page.',
        },
      },
    ],
  };

  return (
    <div className="flex-1 w-full max-w-5xl mx-auto space-y-8 p-4 md:p-8">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(schemaData) }} />
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(faqSchemaData) }} />

      <div className="mb-6">
        <Link to="/strategies" className="text-[#3cd7ff] hover:underline mb-4 inline-block text-sm font-semibold">
          &larr; Back to Strategies
        </Link>
        <h1 className="text-3xl md:text-4xl font-bold text-[#f3f4f6] flex items-center gap-3">
          <TrendingUp className="text-purple-400" size={32} />
          Sherpa Velocity Pullback
        </h1>
        <p className="text-gray-300 mt-2">
          Automated US equities pullback engine executing daily on megacap stocks via Alpaca Securities.
        </p>
      </div>

      {/* Live Forward-Tested Metrics */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-[#1b1f2c]/80 border border-white/10 rounded-xl p-5">
          <div className="text-xs text-gray-300 uppercase tracking-wider font-bold">Live Win Rate</div>
          <div className="text-2xl md:text-3xl font-bold text-[#00e676] mt-1">
            {stat ? `${Number(stat.win_rate).toFixed(1)}%` : '—'}
          </div>
          <div className="text-xs text-gray-400 mt-1">
            {stat ? `${stat.wins}W / ${stat.losses}L closed` : 'Forward-tested'}
          </div>
        </div>
        <div className="bg-[#1b1f2c]/80 border border-white/10 rounded-xl p-5">
          <div className="text-xs text-gray-300 uppercase tracking-wider font-bold">Realized Return</div>
          <div className="text-2xl md:text-3xl font-bold text-[#3cd7ff] mt-1">
            {stat ? `${Number(stat.realized_pct) >= 0 ? '+' : ''}${Number(stat.realized_pct).toFixed(2)}%` : '—'}
          </div>
          <div className="text-xs text-gray-400 mt-1">2% risk per trade</div>
        </div>
        <div className="bg-[#1b1f2c]/80 border border-white/10 rounded-xl p-5">
          <div className="text-xs text-gray-300 uppercase tracking-wider font-bold">Open Positions</div>
          <div className="text-2xl md:text-3xl font-bold text-white mt-1">
            {stat ? stat.active_count : '—'}
          </div>
          <div className="text-xs text-gray-400 mt-1">Active right now</div>
        </div>
        <div className="bg-[#1b1f2c]/80 border border-white/10 rounded-xl p-5">
          <div className="text-xs text-gray-300 uppercase tracking-wider font-bold">Brokerage</div>
          <div className="text-2xl md:text-3xl font-bold text-white mt-1">Alpaca</div>
          <div className="text-xs text-gray-400 mt-1">Paper &amp; Live API</div>
        </div>
      </div>

      {/* Methodology */}
      <div className="bg-[#1b1f2c]/70 backdrop-blur-xl border border-white/10 rounded-2xl p-6 md:p-8 shadow-lg">
        <h2 className="text-2xl font-bold text-white mb-6">Quantitative Methodology &amp; Risk Controls</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
          <div>
            <h3 className="text-xs text-gray-300 uppercase tracking-widest font-bold mb-2 flex items-center gap-2">
              <BookOpen size={14} /> Philosophy
            </h3>
            <p className="text-gray-300 text-sm leading-relaxed">
              Targets short-term oversold pullback cycles on liquid megacap US equities during verified institutional uptrends.
            </p>
          </div>
          <div>
            <h3 className="text-xs text-gray-300 uppercase tracking-widest font-bold mb-2">Indicators Used</h3>
            <p className="text-gray-300 text-sm leading-relaxed">
              Daily Close &gt; EMA(200), SuperTrend(10, 3) is UP, and 4-period RSI (&lt; 26).
            </p>
          </div>
          <div>
            <h3 className="text-xs text-cyan-400 uppercase tracking-widest font-bold mb-2">Execution Pace</h3>
            <p className="text-gray-300 text-sm leading-relaxed">
              Daily swing scan at US market open (9:31 AM EST) with automated bracket order routing via Alpaca Securities.
            </p>
          </div>
          <div>
            <h3 className="text-xs text-emerald-400 uppercase tracking-widest font-bold mb-2">Capital Protection</h3>
            <p className="text-gray-300 text-sm leading-relaxed">
              Non-custodial execution with pre-set stop-loss and take-profit targets sized to your configured per-trade risk percentage.
            </p>
          </div>
        </div>
      </div>

      {/* Public Verifiable Closed Signals Track Record */}
      <div className="bg-[#1b1f2c]/70 border border-white/10 rounded-2xl p-6 md:p-8 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-xl font-bold text-white">Recent Verified Closed Signals</h2>
            <p className="text-xs text-gray-300 mt-1">
              Live forward-tested US equities signal ledger pulled directly from our execution database.
            </p>
          </div>
          <Link to="/guides/pullback-trading-strategy" className="text-xs font-bold text-cyan-400 hover:underline">
            Read Strategy Deep Dive &rarr;
          </Link>
        </div>

        {closedSignals.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-white/10 text-xs uppercase text-gray-300">
                  <th className="py-2.5 pr-4">Ticker</th>
                  <th className="py-2.5 pr-4">Side</th>
                  <th className="py-2.5 pr-4">Entry</th>
                  <th className="py-2.5 pr-4">Exit</th>
                  <th className="py-2.5 pr-4">Return</th>
                  <th className="py-2.5">Closed</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5 text-gray-200">
                {closedSignals.map((sig, i) => {
                  const pnl = typeof sig.pnl_pct === 'number' ? sig.pnl_pct : null;
                  const closeDate = sig.close_time
                    ? new Date(sig.close_time * 1000).toISOString().slice(0, 10)
                    : '—';
                  return (
                    <tr key={sig.id ?? i}>
                      <td className="py-2.5 pr-4 font-bold text-white">{sig.symbol}</td>
                      <td className="py-2.5 pr-4 uppercase text-xs">{sig.side || 'LONG'}</td>
                      <td className="py-2.5 pr-4 font-mono">${Number(sig.entry_price || 0).toFixed(2)}</td>
                      <td className="py-2.5 pr-4 font-mono">
                        {sig.exit_price ? `$${Number(sig.exit_price).toFixed(2)}` : '—'}
                      </td>
                      <td
                        className={`py-2.5 pr-4 font-mono font-bold ${
                          pnl !== null && pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'
                        }`}
                      >
                        {pnl !== null ? `${pnl >= 0 ? '+' : ''}${pnl.toFixed(2)}%` : '—'}
                      </td>
                      <td className="py-2.5 text-gray-300 font-mono text-xs">{closeDate}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-gray-300">Loading recent verified closed signals...</p>
        )}
      </div>

      <div className="bg-gradient-to-r from-cyan-500/10 to-purple-500/10 border border-cyan-400/25 rounded-2xl p-6 flex flex-col sm:flex-row items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white">Automate Sherpa Velocity on Alpaca</h2>
          <p className="text-sm text-gray-300">Free signals ($0/mo) or full automated execution ($20/mo).</p>
        </div>
        <div className="flex gap-3">
          <Link to="/pricing" className="px-4 py-2.5 rounded-xl border border-white/25 text-white text-sm font-semibold hover:bg-white/10">
            View Pricing
          </Link>
          <Link
            to="/login"
            onClick={() => trackEvent('cta_click', { cta_name: 'strategy_start_free' })}
            className="px-5 py-2.5 rounded-xl bg-[#3cd7ff] hover:bg-white text-[#0f131f] text-sm font-bold"
          >
            Start Free
          </Link>
        </div>
      </div>
    </div>
  );
};

export default SherpaVelocityPage;
