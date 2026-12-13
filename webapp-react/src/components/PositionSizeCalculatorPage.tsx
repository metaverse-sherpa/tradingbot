import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useRouteMeta } from '../hooks/useRouteMeta';
import { trackEvent } from '../lib/analytics';

const PositionSizeCalculatorPage: React.FC = () => {
  const [accountEquity, setAccountEquity] = useState('25000');
  const [riskPct, setRiskPct] = useState('2.0');
  const [entryPrice, setEntryPrice] = useState('185.00');
  const [stopPrice, setStopPrice] = useState('177.50');
  const [targetPrice, setTargetPrice] = useState('200.00');

  useRouteMeta({
    title: 'Stock Position Size & Risk Calculator (2% Rule) | Metaverse Sherpa',
    description:
      'Free stock position size and risk management calculator for US equities traders. Calculate exact share count, dollar risk, and reward-to-risk ratio in seconds.',
    path: '/tools/position-size-calculator',
  });

  const calc = useMemo(() => {
    const equity = Math.max(0, parseFloat(accountEquity) || 0);
    const risk = Math.max(0, Math.min(100, parseFloat(riskPct) || 0));
    const entry = Math.max(0, parseFloat(entryPrice) || 0);
    const stop = Math.max(0, parseFloat(stopPrice) || 0);
    const target = Math.max(0, parseFloat(targetPrice) || 0);

    const riskPerShare = Math.abs(entry - stop);
    const maxDollarRisk = equity * (risk / 100);
    const rawShares = riskPerShare > 0 ? Math.floor(maxDollarRisk / riskPerShare) : 0;
    const maxAffordableShares = entry > 0 ? Math.floor(equity / entry) : 0;
    const shares = Math.min(rawShares, maxAffordableShares);
    const cappedByBuyingPower = rawShares > maxAffordableShares && maxAffordableShares > 0;

    const positionValue = shares * entry;
    const positionPct = equity > 0 ? (positionValue / equity) * 100 : 0;
    const actualDollarRisk = shares * riskPerShare;
    const rewardPerShare = target > 0 ? Math.abs(target - entry) : 0;
    const rrRatio = riskPerShare > 0 && rewardPerShare > 0 ? rewardPerShare / riskPerShare : 0;
    const projectedProfit = shares * rewardPerShare;

    return {
      shares,
      positionValue,
      positionPct,
      riskPerShare,
      actualDollarRisk,
      rrRatio,
      projectedProfit,
      cappedByBuyingPower,
    };
  }, [accountEquity, riskPct, entryPrice, stopPrice, targetPrice]);

  const appSchema = {
    '@context': 'https://schema.org',
    '@type': 'WebApplication',
    name: 'Metaverse Sherpa Stock Position Size & Risk Calculator',
    applicationCategory: 'FinanceApplication',
    operatingSystem: 'Web',
    url: 'https://bot.metaversesherpa.io/tools/position-size-calculator',
    offers: { '@type': 'Offer', price: '0.00', priceCurrency: 'USD' },
    description:
      'Free stock position sizing calculator for US equities using fixed-percentage risk management (1%-2% rule).',
  };

  return (
    <div className="flex-1 w-full max-w-4xl mx-auto px-4 md:px-8 py-10 space-y-10">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(appSchema) }} />

      <div className="space-y-3">
        <span className="text-xs font-bold uppercase tracking-widest text-cyan-400">Free Trading Tool</span>
        <h1 className="text-3xl md:text-4xl font-bold text-white">Stock Position Size &amp; Risk Calculator</h1>
        <p className="text-gray-300 text-base max-w-2xl">
          Calculate exact US equities share size using fixed-percentage risk management (the 2% rule) before entering any trade.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-6 bg-[#1b1f2c]/80 border border-white/10 rounded-2xl p-6 space-y-4">
          <h2 className="text-lg font-bold text-white">Trade Parameters</h2>
          <div className="space-y-4">
            <div>
              <label htmlFor="calc-equity" className="block text-xs font-bold uppercase tracking-wider text-gray-300 mb-1.5">
                Account Equity ($)
              </label>
              <input
                id="calc-equity"
                type="number"
                min="0"
                step="100"
                value={accountEquity}
                onChange={(e) => setAccountEquity(e.target.value)}
                className="w-full rounded-xl bg-[#0f131f] border border-white/15 px-4 py-2.5 text-white font-mono focus:outline-none focus:border-cyan-400"
              />
            </div>

            <div>
              <label htmlFor="calc-risk" className="block text-xs font-bold uppercase tracking-wider text-gray-300 mb-1.5">
                Risk Per Trade (%)
              </label>
              <input
                id="calc-risk"
                type="number"
                min="0.1"
                max="100"
                step="0.25"
                value={riskPct}
                onChange={(e) => setRiskPct(e.target.value)}
                className="w-full rounded-xl bg-[#0f131f] border border-white/15 px-4 py-2.5 text-white font-mono focus:outline-none focus:border-cyan-400"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="calc-entry" className="block text-xs font-bold uppercase tracking-wider text-gray-300 mb-1.5">
                  Entry Price ($)
                </label>
                <input
                  id="calc-entry"
                  type="number"
                  min="0"
                  step="0.01"
                  value={entryPrice}
                  onChange={(e) => setEntryPrice(e.target.value)}
                  className="w-full rounded-xl bg-[#0f131f] border border-white/15 px-4 py-2.5 text-white font-mono focus:outline-none focus:border-cyan-400"
                />
              </div>
              <div>
                <label htmlFor="calc-stop" className="block text-xs font-bold uppercase tracking-wider text-gray-300 mb-1.5">
                  Stop-Loss Price ($)
                </label>
                <input
                  id="calc-stop"
                  type="number"
                  min="0"
                  step="0.01"
                  value={stopPrice}
                  onChange={(e) => setStopPrice(e.target.value)}
                  className="w-full rounded-xl bg-[#0f131f] border border-white/15 px-4 py-2.5 text-white font-mono focus:outline-none focus:border-cyan-400"
                />
              </div>
            </div>

            <div>
              <label htmlFor="calc-target" className="block text-xs font-bold uppercase tracking-wider text-gray-300 mb-1.5">
                Take-Profit Target ($) — Optional
              </label>
              <input
                id="calc-target"
                type="number"
                min="0"
                step="0.01"
                value={targetPrice}
                onChange={(e) => setTargetPrice(e.target.value)}
                className="w-full rounded-xl bg-[#0f131f] border border-white/15 px-4 py-2.5 text-white font-mono focus:outline-none focus:border-cyan-400"
              />
            </div>
          </div>
        </div>

        <div className="lg:col-span-6 bg-[#1b1f2c]/80 border border-cyan-400/30 rounded-2xl p-6 flex flex-col justify-between space-y-6">
          <div className="space-y-4">
            <h2 className="text-lg font-bold text-white">Calculated Position Size</h2>

            <div className="bg-[#0f131f] border border-cyan-400/30 rounded-xl p-5 text-center">
              <div className="text-xs font-bold uppercase tracking-widest text-cyan-400">Recommended Shares</div>
              <div className="text-4xl md:text-5xl font-bold text-white font-mono mt-1">
                {calc.shares.toLocaleString()}
              </div>
              {calc.cappedByBuyingPower && (
                <p className="text-xs text-amber-300 mt-2">Capped at 100% of available cash equity.</p>
              )}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="bg-[#0f131f]/80 border border-white/10 rounded-xl p-4">
                <div className="text-xs text-gray-300 uppercase">Position Value</div>
                <div className="text-lg font-bold text-white font-mono mt-1">
                  ${calc.positionValue.toLocaleString(undefined, { maximumFractionDigits: 2 })}
                </div>
                <div className="text-xs text-gray-400">{calc.positionPct.toFixed(1)}% of account</div>
              </div>
              <div className="bg-[#0f131f]/80 border border-white/10 rounded-xl p-4">
                <div className="text-xs text-gray-300 uppercase">Max Dollar Risk</div>
                <div className="text-lg font-bold text-rose-400 font-mono mt-1">
                  ${calc.actualDollarRisk.toLocaleString(undefined, { maximumFractionDigits: 2 })}
                </div>
                <div className="text-xs text-gray-400">${calc.riskPerShare.toFixed(2)} / share</div>
              </div>
              <div className="bg-[#0f131f]/80 border border-white/10 rounded-xl p-4">
                <div className="text-xs text-gray-300 uppercase">Reward : Risk</div>
                <div className="text-lg font-bold text-emerald-400 font-mono mt-1">
                  {calc.rrRatio > 0 ? `${calc.rrRatio.toFixed(2)} : 1` : '—'}
                </div>
              </div>
              <div className="bg-[#0f131f]/80 border border-white/10 rounded-xl p-4">
                <div className="text-xs text-gray-300 uppercase">Projected Profit</div>
                <div className="text-lg font-bold text-emerald-400 font-mono mt-1">
                  {calc.projectedProfit > 0
                    ? `+$${calc.projectedProfit.toLocaleString(undefined, { maximumFractionDigits: 2 })}`
                    : '—'}
                </div>
              </div>
            </div>
          </div>

          <div className="pt-4 border-t border-white/10 space-y-3">
            <p className="text-xs text-gray-300">
              Want this exact risk sizing and bracket order execution automated on Alpaca Securities?
            </p>
            <div className="flex flex-wrap gap-3">
              <Link
                to="/login"
                onClick={() => trackEvent('cta_click', { cta_name: 'calculator_automate_alpaca' })}
                className="flex-1 text-center px-4 py-2.5 rounded-xl bg-[#3cd7ff] hover:bg-white text-[#0f131f] font-bold text-xs uppercase tracking-wider transition-colors"
              >
                Automate on Alpaca (Free)
              </Link>
              <Link
                to="/guides/automated-trading-risk-management"
                className="px-4 py-2.5 rounded-xl border border-white/20 text-white hover:bg-white/10 font-semibold text-xs uppercase tracking-wider transition-colors"
              >
                Risk Guide
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PositionSizeCalculatorPage;
