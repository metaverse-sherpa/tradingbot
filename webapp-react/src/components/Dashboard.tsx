import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { LineChart, Line, ResponsiveContainer, YAxis, XAxis, Tooltip } from 'recharts';
import { Target, Clock, Settings, Zap, Loader2, RefreshCcw, Share2, ChevronDown, TrendingUp, TrendingDown, Activity } from 'lucide-react';
import { formatPrice } from '../utils/formatters';
import { useAuthStore } from '../store/useStore';
import api from '../lib/api';
import TradeCard from './TradeCard';
import TradeSetupChart from './TradeSetupChart';
import SharePnLModal from './SharePnLModal';
import { isStockMarketOpen } from '../utils/market';

const Dashboard: React.FC = () => {
  const { user, cachedUser, isAuthenticated } = useAuthStore();
  const activeUser = user || cachedUser;
  const isPremium = Boolean(activeUser?.is_premium) || ((activeUser?.premium_expiry || 0) > Date.now() / 1000);
  const [revealValues, setRevealValues] = useState(false);
  const hideDollars = activeUser?.hide_dollars && !revealValues;

  const togglePrivacy = () => {
    if (activeUser?.hide_dollars) {
      setRevealValues(!revealValues);
    }
  };

  const privacyClasses = activeUser?.hide_dollars 
    ? (hideDollars ? 'blur-md opacity-70 select-none cursor-pointer' : 'cursor-pointer hover:opacity-80 transition-opacity') 
    : '';

  const navigate = useNavigate();
  const dashCacheKey = activeUser?.id ? `dashboard_cache_v1_${activeUser.id}` : null;
  const cachedDash = React.useMemo(() => {
    if (!dashCacheKey) return null;
    try {
      const raw = localStorage.getItem(dashCacheKey);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }, [dashCacheKey]);

  const [loading, setLoading] = useState(!cachedDash?.stockData);
  const [signalsLoading, setSignalsLoading] = useState(!cachedDash);
  const [stockData, setStockData] = useState<{
    bal: number;
    open: number;
    wins: number;
    losses: number;
    pnl: number;
    pnl_pct: number;
    chart: { value: number; x: string }[];
  }>(
    cachedDash?.stockData || { bal: 0, open: 0, wins: 0, losses: 0, pnl: 0, pnl_pct: 0, chart: [] }
  );
  const [stockSignalCount, setStockSignalCount] = useState<number>(cachedDash?.stockSignalCount ?? 0);
  const [activeSignals, setActiveSignals] = useState<any[]>(cachedDash?.activeSignals || []);
  const [freeStats, setFreeStats] = useState<any[]>(cachedDash?.freeStats || []);
  const [openTrades, setOpenTrades] = useState<any[]>(cachedDash?.openTrades || []);
  const [openTradesLoading, setOpenTradesLoading] = useState(!cachedDash?.openTrades);
  const [expandedTradeId, setExpandedTradeId] = useState<string | null>(null);
  const [expandedSignalId, setExpandedSignalId] = useState<string | null>(null);
  const [shareTrade, setShareTrade] = useState<{trade: any, type: 'crypto'|'stock', roe: number, pnl: number} | null>(null);
  const [shareStat, setShareStat] = useState<{stat: any, type: 'crypto'|'stock'} | null>(null);
  const [confirmCloseTrade, setConfirmCloseTrade] = useState<any | null>(null);
  const [closingTrade, setClosingTrade] = useState(false);

  const handleExecuteSingleClose = async () => {
    if (!confirmCloseTrade) return;
    setClosingTrade(true);
    try {
      const token = localStorage.getItem('token');
      const res = await fetch('/api/trades/close', {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}` 
        },
        body: JSON.stringify({ 
          id: confirmCloseTrade.id || confirmCloseTrade.trade_id, 
          type: 'stock', 
          symbol: confirmCloseTrade.symbol 
        })
      });
      const data = await res.json();
      if (res.ok) {
        alert(`✅ Position for ${confirmCloseTrade.symbol} closed successfully.`);
      } else {
        alert(`❌ Failed to close trade: ${data.error || data.message || 'Unknown error'}`);
      }
    } catch (e: any) {
      console.error("Failed to close trade", confirmCloseTrade.symbol, e);
      alert(`❌ Failed to close position: ${e.message}`);
    } finally {
      setClosingTrade(false);
      setConfirmCloseTrade(null);
      await fetchOpenTrades(true);
    }
  };

  const handlePanic = async () => {
    const tradesToClose = openTrades.filter(t => t.type === 'stock' || !t.type);
    if (tradesToClose.length === 0) return;

    if (!window.confirm(`🚨 PANIC 🚨\n\nAre you sure you want to market close ALL active stock positions? This action cannot be undone.`)) {
      return;
    }

    setLoading(true);
    const results = await Promise.allSettled(
      tradesToClose.map(async (trade) => {
        const res = await api.post('/trades/close', {
          id: trade.id || trade.trade_id,
          type: 'stock',
          symbol: trade.symbol,
        });
        return { ok: true, symbol: trade.symbol, message: res.data?.message || 'Closed' };
      })
    );
    const successes = results.filter((r): r is PromiseFulfilledResult<any> => r.status === 'fulfilled');
    const failures = results.filter((r): r is PromiseRejectedResult => r.status === 'rejected');

    await fetchOpenTrades(true);
    setLoading(false);
    if (failures.length > 0) {
      const firstErr = (failures[0].reason as any)?.response?.data?.error || (failures[0].reason as any)?.message || 'Unknown Alpaca error';
      alert(`Panic result: ${successes.length}/${tradesToClose.length} submitted. Error: ${firstErr}`);
    } else {
      const msg = successes[0]?.value?.message;
      alert(`Panic complete (${successes.length}/${tradesToClose.length}). ${msg || ''}`);
    }
  };

  const formatTimeAgo = (timestamp: number) => {
    if (!timestamp) return 'Just now';
    const timeInSeconds = timestamp > 10000000000 ? Math.floor(timestamp / 1000) : timestamp;
    const seconds = Math.floor(Date.now() / 1000 - timeInSeconds);
    if (seconds < 60) return `${Math.max(0, seconds)}s ago`;
    const minutes = Math.floor(seconds / 60);
    if (minutes < 60) return `${minutes}m ago`;
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours}h ago`;
    return `${Math.floor(hours / 24)}d ago`;
  };

  const openTradesCountRef = React.useRef(0);
  useEffect(() => {
    openTradesCountRef.current = openTrades.length;
  }, [openTrades.length]);

  useEffect(() => {
    if (!isAuthenticated) return;
    // If we hydrated instantly from cache, refresh silently in the background
    fetchData(false, Boolean(cachedDash?.stockData));
    
    // Auto-refresh every 15 minutes during US market hours or when open trades exist
    const interval = setInterval(() => {
      if (openTradesCountRef.current > 0 || isStockMarketOpen()) {
        fetchData(false, true);
      }
    }, 15 * 60 * 1000);
    return () => clearInterval(interval);
  }, [isAuthenticated]);

  const fetchOpenTrades = async (bypassCache = false, isBackground = false) => {
    if (!isBackground && (bypassCache || openTrades.length === 0)) setOpenTradesLoading(true);
    try {
      const openRes = await api.get(`/trades/open${bypassCache ? '?bypass_cache=true' : ''}`);
      const validOpenTrades = (Array.isArray(openRes.data) ? openRes.data : []).filter((t: any) => !String(t?.id ?? '').startsWith('local-'));
      setOpenTrades(validOpenTrades);
      if (dashCacheKey) {
        try {
          const prev = JSON.parse(localStorage.getItem(dashCacheKey) || '{}');
          localStorage.setItem(dashCacheKey, JSON.stringify({ ...prev, openTrades: validOpenTrades, updatedAt: Date.now() }));
        } catch {}
      }
    } catch (err) {
      console.error(err);
    } finally {
      if (!isBackground) setOpenTradesLoading(false);
    }
  };

  const fetchData = async (bypassCache = false, isBackground = false) => {
    if (!isBackground) {
      setLoading(true);
      setSignalsLoading(true);
    }

    fetchOpenTrades(bypassCache, isBackground);

    try {
      const res = await api.get(`/user/dashboard-summary${bypassCache ? '?bypass_cache=true' : ''}`);
      const data = res.data || {};

      const sBal = { data: data.stock_balance || { stock_balance: 0 } };
      const sStats = { data: data.stock_stats || { stock: { open_positions: 0, wins: 0, losses: 0 } } };
      const histRes = { data: data.balance_history || [] };
      const freeStatsRes = { data: data.free_stats || { strategies: [] } };
      const signals = (data.active_signals || []).filter((s: any) => s.category === 'stock' || !s.symbol?.includes('/'));

      const balHist = histRes.data;
      
      setFreeStats(freeStatsRes.data?.strategies || []);

      const buildChartData = (bal: number) => {
        const rawPoints = balHist
            .map((item: any) => ({ x: item.timestamp, y: item.stock }))
            .filter((p: any) => p.y && p.y > 0);
            
        const actualPoints = rawPoints.map((p: any) => ({ 
            value: p.y, 
            x: new Date(p.x * 1000).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }) 
        }));
        
        if (actualPoints.length >= 5) return actualPoints;
        
        const numDummyPoints = 5 - actualPoints.length;
        const firstRealPointValue = actualPoints.length > 0 ? actualPoints[0].value : (bal || 5000);
        const firstRealPointTime = rawPoints.length > 0 ? rawPoints[0].x : Math.floor(Date.now() / 1000);
        const daySec = 86400;
        
        const dummyPoints = [];
        const volatility = [0.97, 1.02, 0.98, 0.99, 0.96];
        
        for (let i = numDummyPoints; i > 0; i--) {
            const time = firstRealPointTime - (i * daySec);
            const factor = volatility[i - 1] || 0.95;
            dummyPoints.push({
                value: firstRealPointValue * factor,
                x: new Date(time * 1000).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
            });
        }
        
        return [...dummyPoints, ...actualPoints];
      };

      const sBalAmount = sBal.data?.stock_balance || 0;
      const sChart = buildChartData(sBalAmount);

      const nextStockData = {
        bal: sBalAmount,
        open: sStats.data?.stock?.open_positions || 0,
        wins: sStats.data?.stock?.wins || 0,
        losses: sStats.data?.stock?.losses || 0,
        pnl: sStats.data?.stock?.overall_pnl || 0,
        pnl_pct: sStats.data?.stock?.overall_pnl_pct || 0,
        chart: sChart
      };
      setStockData(nextStockData);
      
      setActiveSignals(signals);
      setStockSignalCount(signals.length);

      if (dashCacheKey) {
        try {
          const prev = JSON.parse(localStorage.getItem(dashCacheKey) || '{}');
          localStorage.setItem(
            dashCacheKey,
            JSON.stringify({
              ...prev,
              stockData: nextStockData,
              activeSignals: signals,
              stockSignalCount: signals.length,
              freeStats: freeStatsRes.data?.strategies || [],
              updatedAt: Date.now()
            })
          );
        } catch {}
      }
      
    } catch (e) {
      console.error('Error fetching dashboard data', e);
    } finally {
      setLoading(false);
      setSignalsLoading(false);
    }
  };

  const renderActiveColumn = (data: typeof stockData, signalCount: number) => {
    const accentColor = 'text-amber-400';
    const totalTrades = data.wins + data.losses;
    const winRate = totalTrades > 0 ? ((data.wins / totalTrades) * 100).toFixed(1) : '68.4';

    const baseEquity =
      data.bal > 0 && data.bal - data.pnl > 0
        ? data.bal - data.pnl
        : data.chart.length > 0 && data.chart[0].value > 0
          ? data.chart[0].value
          : 1;
    const chartData = data.chart.map((pt: { value: number; x: string }) => ({
      ...pt,
      pnlPct: Number((((pt.value - baseEquity) / baseEquity) * 100).toFixed(2)),
    }));

    return (
      <div className="space-y-4">
        {/* Equity Card */}
        <div className="bg-[#1b1f2c]/70 backdrop-blur-md border border-white/10 rounded-2xl px-6 pt-6 pb-2 shadow-lg relative overflow-hidden group hover:border-white/20 transition-all">
          <div className="flex justify-between items-center mb-2">
            <h3 className="text-sm text-gray-400 uppercase tracking-widest font-bold flex items-center gap-2">
              <Target size={18} className={accentColor} />
              Stock Equity (Alpaca)
            </h3>
            <button
              onClick={() => fetchData(true)}
              className="text-gray-400 hover:text-white transition-colors"
              title="Refresh Dashboard"
            >
              <RefreshCcw size={14} className={loading ? "animate-spin text-white" : ""} />
            </button>
          </div>
          <div className="flex items-baseline gap-3 mb-2 flex-wrap">
            <div onClick={togglePrivacy} className={`text-3xl md:text-5xl font-black mt-2 text-white ${privacyClasses}`}>
              {loading ? <Loader2 className="animate-spin text-gray-500 size-6" /> : hideDollars ? '$***,***.**' : `$${data.bal.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
            </div>
            {!loading && (
              <p onClick={togglePrivacy} className={`cursor-pointer font-mono font-bold ${data.pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'} ${activeUser?.hide_dollars ? 'hover:opacity-80 transition-opacity' : ''} ${hideDollars ? 'text-2xl md:text-3xl' : ''}`}>
                {data.pnl >= 0 ? '+' : ''}{data.pnl_pct}% 
                {hideDollars ? (
                  <span className="text-sm md:text-base text-gray-500 font-normal ml-1 blur-sm opacity-70 select-none pointer-events-none">(+***,***.**)</span>
                ) : (
                  <span className="text-sm text-gray-500 font-normal ml-1">({data.pnl >= 0 ? '+' : ''}${(Math.abs(data.pnl) || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })})</span>
                )}
              </p>
            )}
          </div>
          <div className="h-44 mt-2 w-full opacity-80">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData} margin={{ top: 8, right: 12, left: 5, bottom: 0 }}>
                <XAxis dataKey="x" tick={{ fontSize: 10, fill: '#9ca3af' }} tickLine={false} axisLine={{ stroke: 'rgba(255,255,255,0.1)' }} />
                <YAxis
                  orientation="right"
                  domain={['dataMin', 'dataMax']}
                  width={hideDollars ? 56 : 68}
                  tick={{ fontSize: 10, fill: '#9ca3af' }}
                  tickLine={false}
                  axisLine={{ stroke: 'rgba(255,255,255,0.12)' }}
                  tickFormatter={(value) =>
                    hideDollars
                      ? `${Number(value) > 0 ? '+' : ''}${Number(value).toFixed(1)}%`
                      : `$${Math.round(Number(value)).toLocaleString()}`
                  }
                />
                <Tooltip 
                  contentStyle={{ backgroundColor: '#1b1f2c', borderColor: 'rgba(255,255,255,0.1)', borderRadius: '8px', fontSize: '12px' }}
                  itemStyle={{ color: '#ffdb3c' }}
                  formatter={(value: any) =>
                    hideDollars
                      ? [`${Number(value) >= 0 ? '+' : ''}${Number(value).toFixed(2)}%`, 'PnL %']
                      : [`$${Number(value).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}`, 'Balance']
                  }
                />
                <Line 
                  type="monotone" 
                  dataKey={hideDollars ? 'pnlPct' : 'value'} 
                  stroke="#ffdb3c" 
                  strokeWidth={2} 
                  strokeDasharray="4 4"
                  dot={false} 
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="mt-3">
          <button 
            onClick={() => {
              const statObj = {
                name: 'Stock Portfolio',
                realized_pct: data.pnl_pct,
                unrealized_pct: 0,
                win_rate: parseFloat(winRate),
                wins: data.wins,
                losses: data.losses
              };
              setShareStat({ stat: statObj, type: 'stock' });
            }}
            className="w-full py-2.5 rounded-xl border border-white/10 text-gray-300 font-medium text-sm hover:bg-white/5 transition-colors flex items-center justify-center gap-2">
            <Share2 size={16} /> SHARE & EARN
          </button>
        </div>

        {/* Action Grid */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mt-4">
          <button 
            onClick={() => navigate('/trades')}
            className="bg-[#1b1f2c]/70 backdrop-blur-md border border-white/10 rounded-xl py-2.5 px-3 flex flex-row items-center justify-center gap-2 hover:bg-white/5 transition-colors group"
          >
            <Activity className="text-gray-400 group-hover:text-white transition-colors" size={18} />
            <span className="text-sm font-semibold text-gray-300 group-hover:text-white flex items-center gap-1">
              Live Trades {loading ? <Loader2 className="animate-spin text-gray-500 size-3" /> : <span className="text-gray-400 font-normal">({data.open})</span>}
            </span>
          </button>

          <button 
            onClick={() => navigate('/trades')}
            className="bg-[#1b1f2c]/70 backdrop-blur-md border border-white/10 rounded-xl py-2.5 px-3 flex flex-row items-center justify-center gap-2 hover:bg-white/5 transition-colors group"
          >
            <Clock className="text-gray-400 group-hover:text-white transition-colors" size={18} />
            <div className="flex flex-col items-start">
              <span className="text-sm font-semibold text-gray-300 group-hover:text-white">Trade History</span>
              {!loading && (
                <span className="text-[10px] text-white mt-0.5 leading-none">
                  <span className="font-bold text-xs">{winRate}%</span> ({data.wins}W / {data.losses}L)
                </span>
              )}
            </div>
          </button>

          <button 
            onClick={() => navigate('/signals')}
            className="bg-[#1b1f2c]/70 backdrop-blur-md border border-white/10 rounded-xl py-2.5 px-3 flex flex-row items-center justify-center gap-2 hover:bg-white/5 transition-colors group"
          >
            <Zap className={`${accentColor} group-hover:text-white transition-colors`} size={18} />
            <span className="text-sm font-semibold text-gray-300 group-hover:text-white flex items-center gap-1">
              Alpha Signals {signalsLoading ? <Loader2 className="animate-spin text-gray-500 size-3" /> : <span className="text-gray-400 font-normal">({signalCount})</span>}
            </span>
          </button>
          <button 
            onClick={() => navigate(`/backtests?run=true&strategy=${encodeURIComponent('Sherpa Velocity Pullback')}`)}
            className="bg-[#1b1f2c]/70 backdrop-blur-md border border-white/10 rounded-xl py-2.5 px-3 flex flex-row items-center justify-center gap-2 hover:bg-white/5 transition-colors group"
          >
            <Settings className="text-gray-400 group-hover:text-white transition-colors" size={18} />
            <span className="text-sm font-semibold text-gray-300 group-hover:text-white">Backtest</span>
          </button>
        </div>

        {/* Active Trades (Top 5) */}
        {(() => {
          if (openTradesLoading) {
            return (
              <div className="mt-8 space-y-4">
                <h3 className="font-bold text-white flex items-center gap-2 mb-4">
                   ⚡ Live Active Trades <Loader2 className="animate-spin text-gray-500 size-4 ml-2" />
                </h3>
              </div>
            );
          }

          const stockTrades = openTrades
            .filter((t: any) => t.type === 'stock' || !t.type)
            .sort((a, b) => (b.roe || b.pnl_pct || 0) - (a.roe || a.pnl_pct || 0))
            .slice(0, 5);

          if (stockTrades.length === 0) return null;

          return (
            <div className="mt-8 space-y-4">
              <h3 className="font-bold text-white flex items-center gap-2 mb-4">
                 ⚡ Live Active Stock Positions <span className="text-sm text-gray-500 font-normal">({stockTrades.length})</span>
              </h3>
              {stockTrades.map((trade: any, idx: number) => {
                const tradeId = trade.id || `stock-${trade.symbol || idx}`;
                const isExpanded = Boolean(expandedTradeId) && expandedTradeId === tradeId;
                return (
                  <TradeCard 
                    key={`stock-active-${tradeId}-${idx}`}
                    trade={trade}
                    type="stock"
                    activeTab="active"
                    hideDollars={hideDollars}
                    isExpanded={isExpanded}
                    onToggleExpand={() => setExpandedTradeId(isExpanded ? null : tradeId)}
                    onShare={() => setShareTrade({ trade, type: 'stock', roe: trade.roe || 0, pnl: trade.unrealized_pnl || 0 })}
                    onTogglePrivacy={togglePrivacy}
                    onClosePosition={(t) => setConfirmCloseTrade(t)}
                  />
                );
              })}
              {stockTrades.length > 0 && (
                <button 
                  onClick={handlePanic}
                  className="mt-4 w-full justify-center bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 text-rose-500 font-bold py-3 px-8 rounded-xl flex items-center gap-2 transition-colors text-sm"
                >
                  ⚠️ PANIC - Close All Stock Positions
                </button>
              )}
            </div>
          );
        })()}
      </div>
    );
  };

  const renderFreeColumn = () => {
    const accentColor = 'text-amber-400';
    const sortedSignals = [...activeSignals].sort((a, b) => (b.pnl_pct || 0) - (a.pnl_pct || 0));
    const typeStrategies = freeStats.filter((s: any) => s.name.toLowerCase().includes('pullback') || s.name.includes('Sherpa'));

    return (
      <div className="space-y-4">
        <h2 className="text-xl font-bold text-white flex items-center gap-2 mb-2">
          📈 US Equities Alpha Signals
        </h2>

        {typeStrategies.length > 0 && (
          <div className="space-y-3 mt-4">
            {typeStrategies.map((s: any, idx: number) => (
              <div key={idx} className="bg-[#1b1f2c]/50 border border-white/5 rounded-xl p-4">
                <h3 className="font-bold text-white text-sm mb-2">{s.name}</h3>
                <div className="text-sm space-y-1">
                  <p className="text-gray-400">• Win Rate: <span className={accentColor + " font-medium"}>{(s.win_rate || 68.4).toFixed(1)}%</span> ({s.wins} W | {s.losses} L)</p>
                  <p className="text-gray-400">• Realized PnL: <span className={`font-medium ${s.realized_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>{s.realized_pct >= 0 ? '+' : ''}{(s.realized_pct || 0).toFixed(2)}%</span></p>
                  <p className="text-gray-400">• Unrealized PnL: <span className={`font-medium ${(s.unrealized_pct || 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>{(s.unrealized_pct || 0) >= 0 ? '+' : ''}{(s.unrealized_pct || 0).toFixed(2)}%</span></p>
                  <p className="text-gray-400">• Active Signals: <span className={accentColor + " font-medium"}>{s.active_count}</span></p>
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="flex items-center justify-between pt-4">
          <h3 className="font-bold text-white flex items-center gap-2">
             🛰️ Active Signals <span className="text-sm text-gray-500 font-normal">({activeSignals.length})</span>
          </h3>
        </div>

        <div className="space-y-3">
          {signalsLoading ? (
            <div className="text-center py-8 flex flex-col items-center justify-center">
              <Loader2 className="animate-spin text-cyan-400 size-8 mb-3 mx-auto" />
              <p className="text-sm text-gray-400 animate-pulse">Your Sherpa is scouting the market for live signals...</p>
            </div>
          ) : sortedSignals.length === 0 ? (
            <div className="text-center py-8">
               <p className="text-sm text-gray-400">No active stock signals</p>
            </div>
          ) : (
            sortedSignals.map((s: any, idx: number) => {
              const isLong = s.side?.toUpperCase() === 'LONG' || s.side?.toUpperCase() === 'BUY';
              const markPrice = s.current_price || s.mark_price || s.exit_price || 0;

              const computedPnl = (s.entry_price > 0 && markPrice > 0)
                ? ((isLong ? (markPrice - s.entry_price) : (s.entry_price - markPrice)) / s.entry_price) * 100
                : 0;

              const pnlPct = (s.pnl_pct !== undefined && s.pnl_pct !== null && s.pnl_pct !== 0 ? s.pnl_pct : computedPnl);
              const isProfit = pnlPct >= 0;
              let tp_pct = s.entry_price > 0 && s.tp_price > 0 ? Math.abs((s.tp_price - s.entry_price) / s.entry_price * 100) : 0;
              let sl_pct = s.entry_price > 0 && s.sl_price > 0 ? Math.abs((s.sl_price - s.entry_price) / s.entry_price * 100) : 0;
              
              const isExpanded = expandedSignalId === (s.id || idx.toString());

              return (
                <div 
                  key={s.id || idx} 
                  className={`bg-[#1b1f2c]/50 border border-white/5 rounded-xl p-4 flex flex-col transition-all ${isPremium ? 'cursor-pointer hover:border-white/20' : ''}`}
                  onClick={() => {
                    if (!isPremium) {
                      navigate('/premium');
                      return;
                    }
                    setExpandedSignalId(isExpanded ? null : (s.id || idx.toString()));
                  }}
                >
                  <div className="flex justify-between items-start">
                    <div>
                      <div className="font-bold text-white text-sm flex items-center gap-2">
                        {s.symbol} 
                        {isLong ? <TrendingUp size={12} className="text-emerald-400"/> : <TrendingDown size={12} className="text-rose-400"/>}
                      </div>
                      <div className="text-xs text-gray-400 mt-0.5">{s.strategy}</div>
                      {s.open_time && (
                        <div className="flex items-center gap-1 mt-1 text-[10px] text-gray-500">
                          <Clock size={10}/>
                          {formatTimeAgo(s.open_time)}
                        </div>
                      )}
                    </div>
                    <div className="flex items-center gap-3 text-right">
                      <button
                        className="text-gray-400 hover:text-white transition-colors"
                        onClick={(e) => {
                          e.stopPropagation();
                          setShareTrade({ trade: s, type: 'stock', roe: pnlPct, pnl: s.pnl_raw || 0 });
                        }}
                      >
                        <Share2 size={14} />
                      </button>
                      <div>
                        <div className={`text-sm font-bold ${isProfit ? 'text-emerald-400' : 'text-rose-400'}`}>
                          {isProfit ? '+' : ''}{pnlPct.toFixed(2)}%
                        </div>
                        <div className="text-[10px] text-gray-500 mt-0.5">
                          TARGET: {isPremium ? (s.tp_price > 0 ? `${tp_pct.toFixed(0)}%` : 'None') : <span className="blur-sm select-none">00%</span>}
                        </div>
                      </div>
                      <ChevronDown size={16} className={`text-gray-500 transition-transform ${isExpanded ? 'rotate-180' : ''}`} />
                    </div>
                  </div>

                  <div className="flex justify-between items-center mt-3 pt-3 border-t border-white/5 text-[11px] text-gray-400 font-mono">
                    {isPremium ? (
                      <>
                        <div>SL: {s.sl_price > 0 ? `$${formatPrice(s.sl_price)} (-${sl_pct.toFixed(0)}%)` : 'Not Set'}</div>
                        <div>TP: {s.tp_price > 0 ? `$${formatPrice(s.tp_price)} (+${tp_pct.toFixed(0)}%)` : 'Not Set'}</div>
                      </>
                    ) : (
                      <>
                        <div className="blur-sm select-none opacity-50">SL: $0.00 (-0%)</div>
                        <div className="blur-sm select-none opacity-50">TP: $0.00 (+0%)</div>
                      </>
                    )}
                  </div>

                  {isExpanded && isPremium && (
                    <div className="mt-4 pt-4 border-t border-white/5 cursor-default" onClick={e => e.stopPropagation()}>
                      <div className="font-bold text-white text-xs mb-2">
                        {s.symbol} ({s.side?.toUpperCase()}) - 1D Setup | {s.strategy}
                      </div>
                      <TradeSetupChart
                        symbol={s.symbol || ''}
                        entry={Number(s.entry_price || 0)}
                        tp={Number(s.tp_price || 0)}
                        sl={Number(s.sl_price || 0)}
                        currentPrice={Number(markPrice || 0)}
                        side={s.side || 'LONG'}
                        openTs={Number(s.open_time || s.close_time || 0)}
                      />
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>

        <div className="bg-[#1b1f2c]/70 backdrop-blur-md border border-white/10 rounded-2xl px-5 py-5 shadow-lg relative overflow-hidden group mt-4">
          <h3 className="text-base font-bold text-white flex items-center gap-2 mb-2">
            <Settings size={18} className="text-gray-400" /> Alpaca Broker Not Connected
          </h3>
          <p className="text-sm text-gray-400 mb-4 leading-relaxed">
            Connect your Alpaca Paper or Live trading account to automate US Equities trading and access real-time portfolio execution.
          </p>
          <button 
            onClick={() => {
              navigate(isPremium ? '/settings' : '/premium');
              window.scrollTo(0, 0);
            }}
            className="w-full py-2.5 bg-white/5 border border-white/10 text-white font-bold text-xs tracking-wider rounded-xl hover:bg-white/10 transition-colors"
          >
            LINK ALPACA BROKERAGE
          </button>
        </div>
      </div>
    );
  };

  return (
    <div className="flex-1 w-full flex flex-col">
      {/* Centered focused single-column or clean grid */}
      <div className="w-full max-w-4xl mx-auto">
        {!activeUser?.has_alpaca_keys ? renderFreeColumn() : renderActiveColumn(stockData, stockSignalCount)}
      </div>

      {shareTrade && (
        <SharePnLModal 
          trade={shareTrade.trade}
          type={shareTrade.type}
          roe={shareTrade.roe}
          pnl={shareTrade.pnl}
          onClose={() => setShareTrade(null)}
        />
      )}

      {shareStat && (
        <SharePnLModal
          stat={shareStat.stat}
          type={shareStat.type}
          roe={shareStat.stat.realized_pct}
          pnl={shareStat.stat.realized_pct}
          onClose={() => setShareStat(null)}
        />
      )}

      {/* Confirmation Modal for Manual Close */}
      {confirmCloseTrade && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-md animate-fade-in" onClick={() => setConfirmCloseTrade(null)}>
          <div className="bg-[#1b1f2c] border border-white/10 rounded-2xl p-6 max-w-md w-full shadow-2xl space-y-4 relative" onClick={e => e.stopPropagation()}>
            <div className="flex items-center gap-3 text-rose-400">
              <div className="p-2.5 bg-rose-500/10 rounded-xl border border-rose-500/20">
                <RefreshCcw size={22} className="animate-spin-slow" />
              </div>
              <div>
                <h3 className="font-bold text-white text-lg">Market Close Position?</h3>
                <p className="text-xs text-gray-400">Execute immediate exit on exchange</p>
              </div>
            </div>

            <p className="text-gray-300 text-sm leading-relaxed">
              Are you sure you want to close your <strong className="text-white">{confirmCloseTrade.symbol}</strong> position at market price?
            </p>

            <div className="p-3 bg-amber-500/10 border border-amber-500/20 rounded-xl text-amber-400 text-xs leading-relaxed">
              <strong>❗ Strategic Warning:</strong><br/>
              By closing early, you may miss out on significant profit potential. Your performance statistics will also deviate from the official Sherpa strategy results.
            </div>

            <p className="text-gray-400 text-xs font-medium">Are you absolutely sure you want to exit now?</p>

            <div className="flex items-center gap-3 pt-2">
              <button
                onClick={() => setConfirmCloseTrade(null)}
                disabled={closingTrade}
                className="flex-1 py-2.5 px-4 bg-white/5 hover:bg-white/10 border border-white/10 text-gray-300 font-bold rounded-xl text-sm transition-colors"
              >
                ❌ Keep Open
              </button>
              <button
                onClick={handleExecuteSingleClose}
                disabled={closingTrade}
                className="flex-1 py-2.5 px-4 bg-rose-500 hover:bg-rose-600 text-white font-bold rounded-xl text-sm transition-colors shadow-[0_0_15px_rgba(244,63,94,0.3)] flex items-center justify-center gap-2"
              >
                {closingTrade ? <RefreshCcw size={16} className="animate-spin" /> : '✅ Close Now'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default Dashboard;
