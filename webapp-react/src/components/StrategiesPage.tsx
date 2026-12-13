import React, { useEffect, useState } from 'react';
import { BookOpen, TrendingUp, Sparkles } from 'lucide-react';
import { Link } from 'react-router-dom';
import api from '../lib/api';
import { useRouteMeta } from '../hooks/useRouteMeta';
import { trackEvent } from '../lib/analytics';

interface LiveStrategyStat {
  name: string;
  win_rate: number;
  wins: number;
  losses: number;
  realized_pct: number;
  active_count: number;
}

const StrategiesPage: React.FC = () => {
  const [stat, setStat] = useState<LiveStrategyStat | null>(null);

  useRouteMeta({
    title: 'Automated US Equities Trading Strategies | Metaverse Sherpa',
    description:
      'Explore our systematic US equities trading engine: Sherpa Velocity Pullback with live forward-tested performance and Alpaca Securities API automation.',
    path: '/strategies',
  });

  useEffect(() => {
    api
      .get('/stats/free')
      .then((res) => {
        const s = (res.data?.strategies || []).find((x: any) => x.name === 'Sherpa Velocity Pullback');
        if (s) setStat(s);
      })
      .catch(() => {});
  }, []);

  return (
    <div className="flex-1 w-full max-w-5xl mx-auto space-y-8 p-4 md:p-8">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold text-[#f3f4f6]">Automated US Equities Strategies</h1>
          <p className="text-gray-300 mt-2">
            Systematic megacap US equities execution via Alpaca Securities with live forward-tested transparency.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        <div className="bg-[#1b1f2c]/70 backdrop-blur-xl border border-white/10 rounded-2xl p-6 md:p-8 shadow-lg flex flex-col h-full">
          <div className="flex items-center gap-4 mb-6">
            <div className="p-4 bg-[#131620] rounded-xl shadow-inner border border-white/5">
              <TrendingUp className="text-purple-400" size={24} />
            </div>
            <h2 className="text-2xl font-bold text-white">Sherpa Velocity Pullback</h2>
          </div>

          <div className="flex-1 space-y-6">
            <div>
              <h3 className="text-xs text-gray-300 uppercase tracking-widest font-bold mb-2 flex items-center gap-2">
                <BookOpen size={14} /> Overview
              </h3>
              <p className="text-gray-300 leading-relaxed text-sm">
                Targets short-term oversold pullback cycles on megacap US equities during verified institutional uptrends using Daily Close &gt; EMA(200), SuperTrend(10, 3) UP, and 4-period RSI (&lt; 26).
              </p>
            </div>

            <div className="grid grid-cols-2 gap-4 pt-4 border-t border-white/5">
              <div className="bg-[#1b1f2c]/50 rounded-lg p-3 text-center border border-white/5">
                <div className="text-[11px] text-gray-300 uppercase font-bold">Live Win Rate</div>
                <div className="text-[#00e676] font-bold text-lg">
                  {stat ? `${stat.win_rate.toFixed(1)}%` : 'Live'}
                </div>
              </div>
              <div className="bg-[#1b1f2c]/50 rounded-lg p-3 text-center border border-white/5">
                <div className="text-[11px] text-gray-300 uppercase font-bold">Live Realized Return</div>
                <div className="text-[#00e676] font-bold text-lg">
                  {stat ? `${stat.realized_pct >= 0 ? '+' : ''}${stat.realized_pct.toFixed(2)}%` : 'Live'}
                </div>
              </div>
            </div>
          </div>

          <div className="mt-8 pt-6 border-t border-white/5">
            <Link
              to="/strategies/sherpa-velocity"
              onClick={() => trackEvent('view_strategy', { strategy_name: 'Sherpa Velocity Pullback' })}
              className="w-full py-3 rounded-xl flex items-center justify-center font-bold transition-all bg-purple-500/15 text-purple-300 hover:bg-purple-500/25"
            >
              Explore Strategy &amp; Live Track Record
            </Link>
          </div>
        </div>

        <div className="bg-[#1b1f2c]/70 backdrop-blur-xl border border-white/10 rounded-2xl p-6 md:p-8 shadow-lg flex flex-col h-full">
          <div className="flex items-center gap-4 mb-6">
            <div className="p-4 bg-[#131620] rounded-xl shadow-inner border border-white/5">
              <Sparkles className="text-cyan-400" size={24} />
            </div>
            <h2 className="text-2xl font-bold text-white">AI Portfolio Optimization Analyst</h2>
          </div>

          <div className="flex-1 space-y-6">
            <div>
              <h3 className="text-xs text-gray-300 uppercase tracking-widest font-bold mb-2 flex items-center gap-2">
                <BookOpen size={14} /> Overview
              </h3>
              <p className="text-gray-300 leading-relaxed text-sm">
                Gemini AI-powered diagnostic engine that audits your US equities holdings, computes a 0-100 Portfolio Health Score, and generates a prioritized rebalancing action plan aligned to your risk profile.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-4 pt-4 border-t border-white/5">
              <div className="bg-[#1b1f2c]/50 rounded-lg p-3 text-center border border-white/5">
                <div className="text-[11px] text-gray-300 uppercase font-bold">Asset Class</div>
                <div className="text-cyan-300 font-bold text-lg">US Equities</div>
              </div>
              <div className="bg-[#1b1f2c]/50 rounded-lg p-3 text-center border border-white/5">
                <div className="text-[11px] text-gray-300 uppercase font-bold">Brokerage</div>
                <div className="text-cyan-300 font-bold text-lg">Alpaca API</div>
              </div>
            </div>
          </div>

          <div className="mt-8 pt-6 border-t border-white/5">
            <Link
              to="/guides/ai-portfolio-audit"
              className="w-full py-3 rounded-xl flex items-center justify-center font-bold transition-all bg-cyan-500/15 text-cyan-300 hover:bg-cyan-500/25"
            >
              Read AI Portfolio Audit Guide
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
};

export default StrategiesPage;
