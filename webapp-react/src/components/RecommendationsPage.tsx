import React, { useEffect, useState, useRef, useCallback } from 'react';
import { createPortal } from 'react-dom';
import { Lightbulb, Clock, RefreshCw, ChevronDown, Lock, Trash2, AlertTriangle } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import api from '../lib/api';
import { useAuthStore } from '../store/useStore';
import LoadingDisplay from './LoadingDisplay';
import TradeSetupChart from './TradeSetupChart';
import { isStockMarketOpen } from '../utils/market';
import { formatPrice } from '../utils/formatters';

const SmallCustomSelect = ({ value, onChange, options }: { value: string, onChange: (v: string) => void, options: {value: string, label: string}[] }) => {
  const [open, setOpen] = useState(false);
  const [menuPos, setMenuPos] = useState<{ top: number; left: number; width: number }>({ top: 0, left: 0, width: 0 });
  const ref = useRef<HTMLDivElement>(null);
  const btnRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  const updatePosition = useCallback(() => {
    if (!btnRef.current) return;
    const rect = btnRef.current.getBoundingClientRect();
    setMenuPos({
      top: rect.bottom + 4,
      left: rect.left,
      width: rect.width,
    });
  }, []);

  useEffect(() => {
    if (!open) return;
    updatePosition();
    const handleClickOutside = (event: MouseEvent) => {
      const target = event.target as Node;
      if (
        ref.current && !ref.current.contains(target) &&
        (!menuRef.current || !menuRef.current.contains(target))
      ) {
        setOpen(false);
      }
    };
    window.addEventListener("scroll", updatePosition, true);
    window.addEventListener("resize", updatePosition);
    document.addEventListener("mousedown", handleClickOutside);
    return () => {
      window.removeEventListener("scroll", updatePosition, true);
      window.removeEventListener("resize", updatePosition);
      document.removeEventListener("mousedown", handleClickOutside);
    };
  }, [open, updatePosition]);

  const currentLabel = options.find(o => o.value === value)?.label || value;

  return (
    <div className="relative inline-block" ref={ref}>
      <button 
        ref={btnRef}
        type="button"
        onClick={() => {
          if (!open) updatePosition();
          setOpen(!open);
        }}
        className="w-full sm:w-56 lg:w-64 bg-[#1f2028] border border-white/10 text-white text-xs md:text-sm font-bold uppercase tracking-wider rounded-xl px-4 py-2.5 flex justify-between items-center outline-none hover:border-white/20 transition-colors"
      >
        <span className="truncate pr-2">{currentLabel}</span>
        <ChevronDown size={14} className={`text-gray-400 flex-shrink-0 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>
      {open && createPortal(
        <div
          ref={menuRef}
          style={{ position: 'fixed', top: menuPos.top, left: menuPos.left, width: menuPos.width, zIndex: 9999 }}
          className="bg-[#1f2028] border border-white/10 rounded-xl shadow-2xl overflow-y-auto max-h-48"
        >
          {options.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => { onChange(opt.value); setOpen(false); }}
              className={`w-full text-left px-4 py-2.5 text-xs hover:bg-white/5 transition-colors ${value === opt.value ? 'text-cyan-400 font-bold bg-white/5' : 'text-gray-300'}`}
            >
              {opt.label}
            </button>
          ))}
        </div>,
        document.body
      )}
    </div>
  );
};


const RecommendationsPage: React.FC = () => {
  const navigate = useNavigate();
  const { user, setUser } = useAuthStore();
  // US Equities only (crypto recommendations retired)
  const activeTab: 'stocks' | 'crypto' = 'stocks';

  const isPremium = Boolean(user?.is_premium) || ((user?.premium_expiry || 0) > Date.now() / 1000);

  const normalizeBaseSymbol = (sym: string): string => {
    if (!sym) return '';
    let s = String(sym).toUpperCase().trim();
    s = s.split(':')[0];
    if (s.includes('/') || s.includes('-')) {
      s = s.split('/')[0].split('-')[0];
    } else {
      if (s.endsWith('USDT') && s.length > 4) {
        s = s.slice(0, -4);
      } else if (s.endsWith('USD') && s.length > 3) {
        s = s.slice(0, -3);
      }
    }
    const strippedDigits = s.replace(/^\d+/, '');
    const clean = (strippedDigits || s).replace(/[^A-Z0-9]/g, '');
    return clean === 'TONCOIN' ? 'TON' : clean;
  };

  const [recommendations, setRecommendations] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [statusTab, setStatusTab] = useState<'active' | 'closed'>('active');
  const [expandedCharts, setExpandedCharts] = useState<Record<string | number, boolean>>({});

  const toggleChart = (id: string | number) => {
    setExpandedCharts(prev => ({
      ...prev,
      [id]: !prev[id]
    }));
  };

  // Filters initialized from user preference
  const [riskProfile, setRiskProfile] = useState<string>(user?.risk_profile || 'Moderate');
  const [investmentGoal, setInvestmentGoal] = useState<string>(user?.investment_goal || 'Growth');
  const [sortBy, setSortBy] = useState<string>(user?.recommendations_sort_by || 'actual_pnl');

  useEffect(() => {
    if (user) {
      if (user.risk_profile) setRiskProfile(user.risk_profile);
      if (user.investment_goal) setInvestmentGoal(user.investment_goal);
      if (user.recommendations_sort_by) setSortBy(user.recommendations_sort_by);
    }
  }, [user]);

  const handleSortByChange = (newSort: string) => {
    setSortBy(newSort);
    if (user) {
      setUser({ ...user, recommendations_sort_by: newSort });
    }
    api.post('/settings/preferences', { recommendations_sort_by: newSort }).catch((err) => {
      console.error('Failed to persist sort preference:', err);
    });
  };

  const handleDeleteRecommendation = async (id: number) => {
    if (!window.confirm("Are you sure you want to delete this recommendation record?")) return;
    try {
      await api.delete(`/portfolio/recommendations/${id}`);
      setRecommendations(prev => prev.filter(r => r.id !== id));
    } catch (err) {
      console.error("Failed to delete recommendation:", err);
      alert("Failed to delete recommendation.");
    }
  };

  const [executingSignalId, setExecutingSignalId] = useState<string | number | null>(null);
  const [pendingTrades, setPendingTrades] = useState<Record<string, any>>({});
  const [cancellingSignalId, setCancellingSignalId] = useState<string | number | null>(null);
  const [openTrades, setOpenTrades] = useState<any[]>([]);
  const [closingTradeId, setClosingTradeId] = useState<string | null>(null);

  const [queueModalSignal, setQueueModalSignal] = useState<any | null>(null);
  const [selectedQueueOption, setSelectedQueueOption] = useState<'auto_execute' | 'email_reminder'>('auto_execute');
  const [submittingQueue, setSubmittingQueue] = useState(false);

  // Portfolio Fit state (held symbols + 1-click track in portfolio)
  const [heldSymbols, setHeldSymbols] = useState<Set<string>>(new Set());
  const [trackingRecId, setTrackingRecId] = useState<number | null>(null);

  const fetchHeldSymbols = useCallback(async () => {
    try {
      const res = await api.get('/portfolio');
      const syms = new Set<string>(
        (res.data?.positions || []).map((p: any) => String(p.symbol || '').trim().toUpperCase())
      );
      setHeldSymbols(syms);
    } catch {
      // Non-blocking: ignore if portfolio fails or user has no holdings
    }
  }, []);

  const handleTrackInPortfolio = async (rec: any) => {
    const qtyStr = window.prompt(`Add ${rec.symbol} to your Portfolio tracker.\nEnter number of shares:`, '1');
    if (qtyStr === null) return;
    const qty = parseFloat(qtyStr);
    if (isNaN(qty) || qty <= 0) {
      alert('Please enter a valid positive share quantity.');
      return;
    }
    const price = Number(rec.current_price || rec.entry_price || 0);
    if (price <= 0) {
      alert('Unable to determine current price for this position.');
      return;
    }
    setTrackingRecId(rec.id);
    try {
      const today = new Date().toISOString().slice(0, 10);
      await api.post('/portfolio/position', {
        symbol: String(rec.symbol).toUpperCase(),
        name: rec.name || rec.symbol,
        category: rec.category || 'stock',
        quantity: qty,
        avg_entry_price: price,
        purchase_date: today,
        dividend_yield: 0,
        deduct_from_cash: false,
      });
      setHeldSymbols((prev) => new Set(prev).add(String(rec.symbol).toUpperCase()));
      alert(`✅ Added ${qty} ${rec.symbol} to your Portfolio!`);
    } catch (err: any) {
      alert(err?.response?.data?.error || 'Failed to add position to portfolio.');
    } finally {
      setTrackingRecId(null);
    }
  };

  const fetchOpenTrades = useCallback(async (bypassCache = false) => {
    try {
      const url = bypassCache ? '/trades/open?bypass_cache=true' : '/trades/open';
      const res = await api.get(url);
      setOpenTrades(Array.isArray(res.data) ? res.data : []);
    } catch (err) {
      console.error('Error fetching open trades:', err);
    }
  }, []);

  const fetchPendingTrades = useCallback(async () => {
    try {
      const res = await api.get('/user/pending-trades');
      if (res.data?.success && Array.isArray(res.data?.pending_trades)) {
        const map: Record<string, any> = {};
        res.data.pending_trades.forEach((p: any) => {
          map[String(p.signal_id)] = p;
        });
        setPendingTrades(map);
      }
    } catch (err) {
      console.error('Error fetching pending trades:', err);
    }
  }, []);

  const fetchRecommendations = useCallback(async (showRefresh = false) => {
    if (showRefresh) setRefreshing(true);
    try {
      const url = showRefresh
        ? `/portfolio/recommendations?force=true&_t=${Date.now()}`
        : '/portfolio/recommendations';
      const res = await api.get(url);
      setRecommendations(res.data?.recommendations || []);
      fetchPendingTrades();
      fetchOpenTrades();
      fetchHeldSymbols();
    } catch (err) {
      console.error("Error fetching recommendations:", err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [fetchPendingTrades, fetchOpenTrades, fetchHeldSymbols]);

  const handleCloseLiveTrade = async (rec: any, activePos: any, e: React.MouseEvent) => {
    e.stopPropagation();
    const confirmed = window.confirm(`⚠️ Are you sure you want to market close your open position for ${rec.symbol}?`);
    if (!confirmed) return;

    const posId = activePos.id || activePos.trade_id || rec.id;
    setClosingTradeId(String(posId));
    try {
      const res = await api.post('/trades/close', {
        id: posId,
        type: activePos.type || rec.category || 'crypto',
        symbol: activePos.symbol || rec.symbol
      });
      if (res.data?.message) {
        setOpenTrades(prev => prev.filter((p: any) => p.symbol !== rec.symbol && p.symbol !== activePos.symbol));
        alert(`✅ Position for ${rec.symbol} closed successfully!`);
      } else {
        alert(res.data?.error || 'Failed to close position.');
      }
    } catch (err: any) {
      console.error('Error closing trade:', err);
      const errMsg = err.response?.data?.error || err.response?.data?.message || err.message || 'Failed to close position.';
      alert(`❌ ${errMsg}`);
    } finally {
      setClosingTradeId(null);
      fetchRecommendations(true);
      fetchOpenTrades(true);
    }
  };

  const [riskModalData, setRiskModalData] = useState<{ signalId: string; message: string } | null>(null);
  const [acknowledgedRisk, setAcknowledgedRisk] = useState(false);
  const [submittingRiskOverride, setSubmittingRiskOverride] = useState(false);

  const handleOpenLiveTrade = async (rec: any, e: React.MouseEvent, allowRisk = false) => {
    e.stopPropagation();
    
    const isStock = rec.category?.toLowerCase() === 'stock';
    const hasKeys = isStock ? Boolean(user?.has_alpaca_keys) : Boolean(user?.has_exchange_keys);
    
    if (!hasKeys) {
      if (window.confirm(`To execute live ${isStock ? 'stock' : 'crypto'} trades, you need to link your exchange account first. Would you like to go to Settings to set this up?`)) {
        navigate('/settings');
      }
      return;
    }

    const signalId = rec.id && String(rec.id).startsWith('rec_') ? rec.id : `rec_${rec.id}`;
    if (executingSignalId && !allowRisk) return;

    if (rec.category?.toLowerCase() === 'stock' && !isStockMarketOpen()) {
      setQueueModalSignal({ id: signalId, symbol: rec.symbol });
      setSelectedQueueOption('auto_execute');
      return;
    }

    setExecutingSignalId(signalId);
    try {
      const res = await api.post('/user/manual-trade', { 
        signal_id: signalId,
        allow_liquidation_risk: allowRisk
      });
      if (res.data?.success) {
        setOpenTrades(prev => [...prev, { symbol: rec.symbol }]);
        alert(res.data?.message || '✅ Live trade executed successfully!');
        if (riskModalData) setRiskModalData(null);
      } else {
        const errMsg = res.data?.error || res.data?.message || 'Failed to execute trade.';
        if (!allowRisk && (errMsg.includes('Liquidation Risk') || errMsg.includes('Unable to automatically set leverage'))) {
          setRiskModalData({ signalId, message: errMsg });
          setAcknowledgedRisk(false);
        } else {
          alert(`❌ ${errMsg}`);
        }
      }
    } catch (err: any) {
      console.error('Manual trade execution error:', err);
      const errMsg = err.response?.data?.error || err.response?.data?.message || err.message || 'Failed to execute live trade.';
      if (!allowRisk && (errMsg.includes('Liquidation Risk') || errMsg.includes('Unable to automatically set leverage'))) {
        setRiskModalData({ signalId, message: errMsg });
        setAcknowledgedRisk(false);
      } else {
        alert(`❌ ${errMsg}`);
      }
    } finally {
      setExecutingSignalId(null);
      fetchRecommendations(true);
      fetchOpenTrades(true);
    }
  };

  const handleConfirmQueueOrder = async () => {
    if (!queueModalSignal || submittingQueue) return;
    setSubmittingQueue(true);
    try {
      const res = await api.post('/user/queue-trade', {
        signal_id: queueModalSignal.id,
        action_type: selectedQueueOption
      });
      if (res.data?.success) {
        alert(res.data?.message || '✅ Trade queued successfully!');
      } else {
        alert(res.data?.error || 'Failed to queue trade.');
      }
    } catch (err: any) {
      console.error('Queue trade error:', err);
      const errMsg = err.response?.data?.error || err.response?.data?.message || err.message || 'Failed to queue trade.';
      alert(`❌ ${errMsg}`);
    } finally {
      setSubmittingQueue(false);
      setQueueModalSignal(null);
      fetchPendingTrades();
    }
  };

  const handleCancelPendingTrade = async (signalId: string | number, e: React.MouseEvent) => {
    e.stopPropagation();
    if (cancellingSignalId) return;
    setCancellingSignalId(signalId);
    try {
      const res = await api.post('/user/cancel-pending-trade', { signal_id: String(signalId) });
      if (res.data?.success) {
        alert('✅ Pending trade request cancelled.');
      } else {
        alert(res.data?.error || 'Failed to cancel pending trade.');
      }
    } catch (err: any) {
      console.error('Cancel pending trade error:', err);
      alert('❌ Failed to cancel pending trade.');
    } finally {
      setCancellingSignalId(null);
      fetchPendingTrades();
    }
  };

  useEffect(() => {
    if (isPremium) {
      fetchRecommendations();
    } else {
      setLoading(false);
    }
  }, [fetchRecommendations, isPremium]);

  const [generating, setGenerating] = useState(false);
  const [genStep, setGenStep] = useState(1);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [genNotification, setGenNotification] = useState<{ type: 'success' | 'error', text: string } | null>(null);

  const stepMessages = [
    "📡 Step 1/4: Fetching market snapshots & technical metrics...",
    "🧠 Step 2/4: Evaluating macro regime & candidate universe with Gemini AI...",
    "📐 Step 3/4: Calculating support stop-losses & >= 2:1 R:R targets...",
    "💾 Step 4/4: Finalizing recommendations & updating database records..."
  ];

  const handleGenerateBuys = async (resetActive = false) => {
    if (resetActive) {
      const ok = window.confirm(
        `Close all currently active AI recommendations at their live prices and run a fresh scan for the 10 best new picks?`
      );
      if (!ok) return;
    }

    setGenerating(true);
    setGenStep(1);
    setElapsedSeconds(0);
    setGenNotification(null);

    // Timer interval for elapsed time
    const timerInterval = setInterval(() => {
      setElapsedSeconds(prev => prev + 1);
    }, 1000);

    // Step transitions based on typical timing
    const step2Timeout = setTimeout(() => setGenStep(2), 4000);
    const step3Timeout = setTimeout(() => setGenStep(3), 11000);
    const step4Timeout = setTimeout(() => setGenStep(4), 17000);

    try {
      const res = await api.post('/portfolio/good-buys', {
        risk_profile: currentRiskProfile,
        investment_goal: currentInvestmentGoal,
        force_regenerate: true,
        ...(resetActive ? { reset_active: true, target_count: 10 } : {})
      });
      await fetchRecommendations(true);

      const insertedCount = res.data?.inserted_count ?? (res.data?.recommendations?.stocks?.length || 0);
      const closedCountRes = res.data?.closed_count ?? (res.data?.closed_recommendations?.length || 0);

      setGenNotification({
        type: 'success',
        text: resetActive
          ? `✅ Closed ${closedCountRes} active pick${closedCountRes === 1 ? '' : 's'} at live prices and added ${insertedCount} fresh AI picks!`
          : `✅ AI Recommendations updated successfully! Added ${insertedCount} fresh buy idea${insertedCount === 1 ? '' : 's'} for ${currentRiskProfile} / ${currentInvestmentGoal}.`
      });
    } catch (err: any) {
      console.error("Failed to generate good buys", err);
      setGenNotification({
        type: 'error',
        text: "❌ Failed to generate AI recommendations. Please check server logs or try again."
      });
    } finally {
      clearInterval(timerInterval);
      clearTimeout(step2Timeout);
      clearTimeout(step3Timeout);
      clearTimeout(step4Timeout);
      setGenerating(false);
    }
  };

  const getYahooFinanceLink = (symbol: string, category: string) => {
    const isCrypto = category.toLowerCase() === 'crypto';
    const cleanSym = symbol.toUpperCase().replace('/USDT', '').replace('/USD', '');
    const suffix = isCrypto ? '-USD' : '';
    return `https://uk.finance.yahoo.com/quote/${cleanSym}${suffix}`;
  };

  const formatPercent = (val: number) => {
    return `${val > 0 ? '+' : ''}${val.toFixed(2)}%`;
  };

  const getDurationString = (created_at: number, closed_at?: number) => {
    const end = closed_at || Math.floor(Date.now() / 1000);
    const diffSeconds = Math.max(0, end - created_at);
    const diffDays = Math.floor(diffSeconds / 86400);
    const suffix = closed_at ? 'held' : 'open';
    const openedDate = created_at
      ? new Date(created_at * 1000).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
      : '';
    if (diffDays <= 0) {
      const hours = Math.floor(diffSeconds / 3600);
      return closed_at ? `${hours}h ${suffix}` : `${openedDate} • ${hours}h ${suffix}`;
    }
    return closed_at ? `${diffDays}d ${suffix}` : `${openedDate} • ${diffDays}d ${suffix}`;
  };

  if (!isPremium) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] text-center p-6">
        <div className="bg-[#1f2028]/80 border border-yellow-500/30 rounded-3xl p-8 max-w-md shadow-2xl backdrop-blur-xl">
          <div className="bg-yellow-500/10 w-16 h-16 rounded-full flex items-center justify-center mx-auto mb-6 text-yellow-500 border border-yellow-500/20">
            <Lock size={32} />
          </div>
          <h2 className="text-2xl font-black text-[#f3f4f6] tracking-wide uppercase mb-3">Premium Feature</h2>
          <p className="text-gray-400 text-sm mb-6 leading-relaxed">
            AI recommendations and portfolio performance tracking are exclusive to premium members. Upgrade your account to view high-conviction signals and start tracking holds.
          </p>
          <Link
            to="/premium"
            className="inline-block w-full bg-gradient-to-r from-yellow-500 to-amber-600 hover:from-yellow-400 hover:to-amber-500 text-black font-extrabold uppercase py-3.5 rounded-xl text-sm transition-all tracking-wider shadow-lg shadow-yellow-500/10"
          >
            Upgrade to Premium
          </Link>
        </div>
      </div>
    );
  }

  if (loading) {
    return <LoadingDisplay />;
  }

  // US Equities target strategy (Stocks only)
  const currentRiskProfile = 'Moderate';
  const currentInvestmentGoal = 'Speculation';

  // Filter recommendations to US Equities (stocks) only
  const filteredRecs = recommendations.filter(
    (r) =>
      r.risk_profile.toLowerCase() === currentRiskProfile.toLowerCase() &&
      r.investment_goal.toLowerCase() === currentInvestmentGoal.toLowerCase() &&
      r.category.toLowerCase() === 'stock'
  );

  const sortedRecs = [...filteredRecs].sort((a, b) => {
    if (sortBy === 'target_pnl') {
      const targetA = a.entry_price ? Math.abs((a.target_price - a.entry_price) / a.entry_price) : 0;
      const targetB = b.entry_price ? Math.abs((b.target_price - b.entry_price) / b.entry_price) : 0;
      return targetB - targetA;
    } else {
      const pnlA = a.entry_price ? ((a.current_price - a.entry_price) / a.entry_price) * 100 : 0;
      const pnlB = b.entry_price ? ((b.current_price - b.entry_price) / b.entry_price) * 100 : 0;
      return pnlB - pnlA;
    }
  });

  const activeRecs = sortedRecs.filter((r) => r.status === 'active');
  const pastRecs = sortedRecs.filter((r) => r.status !== 'active');

  // Compute stats locally (matching backend win/loss classification & Signals page theoretical portfolio replay)
  const totalRecs = filteredRecs.length;
  const closedCount = pastRecs.length;
  const isProfitableClose = (r: any) =>
    Number(r.entry_price || 0) > 0 && Number(r.current_price || 0) >= Number(r.entry_price || 0);
  const isWinRec = (r: any) =>
    r.status === 'hit_target' ||
    r.status === 'hit_trailing_stop' ||
    r.status === 'ai_closed_profit' ||
    ((r.status === 'expired' || r.status === 'hit_stop_loss') && isProfitableClose(r));
  const isLossRec = (r: any) =>
    r.status === 'ai_closed_loss' ||
    ((r.status === 'expired' || r.status === 'hit_stop_loss') && !isProfitableClose(r));

  const hits = pastRecs.filter(isWinRec).length;
  const stops = pastRecs.filter(isLossRec).length;
  const winRate = closedCount > 0 ? (hits / closedCount) * 100 : 0;
  const avgDays = closedCount > 0
    ? pastRecs.reduce((sum, r) => sum + Math.max(0, (r.closed_at || r.created_at) - r.created_at), 0) / closedCount / 86400
    : 0;

  // Chronological 10-slot cash-constrained replay ($1,000 starting capital, user risk % per trade, 1x cash cap)
  const startingCapital = 1000.0;
  const maxSlots = 10;
  const userRiskPct = Number(user?.stock_risk_pct) > 0 ? Number(user?.stock_risk_pct) : 2.0;

  type ReplayEvent = { type: 'open' | 'close'; time: number; id: number; rec: any };
  const replayEvents: ReplayEvent[] = [];
  for (const r of filteredRecs) {
    const entry = Number(r.entry_price || 0);
    if (entry <= 0) continue;
    const openTime = Number(r.created_at || 0);
    const id = Number(r.id || 0);
    replayEvents.push({ type: 'open', time: openTime, id, rec: r });
    if (r.status !== 'active') {
      const closeTime = Math.max(openTime, Number(r.closed_at || openTime));
      replayEvents.push({ type: 'close', time: closeTime, id, rec: r });
    }
  }
  replayEvents.sort((a, b) => {
    if (a.time !== b.time) return a.time - b.time;
    if (a.type !== b.type) return a.type === 'close' ? -1 : 1; // Free cash before opening new slots
    return a.id - b.id;
  });

  let theoCash = startingCapital;
  let theoreticalRealizedUsd = 0;
  const openSlotPositions = new Map<number, { notional: number; entry: number; slDist: number; rec: any }>();

  for (const ev of replayEvents) {
    const r = ev.rec;
    const entry = Number(r.entry_price || 0);
    const sl = Number(r.stop_loss || 0);
    // If stop_loss was ratcheted >= entry by a trailing stop, fall back to 8% default initial risk distance
    const rawSlDist = sl > 0 && entry > 0 && sl < entry ? (entry - sl) / entry : 0.08;
    const slDist = Math.max(0.01, Math.min(0.50, rawSlDist));

    if (ev.type === 'open') {
      let deployed = 0;
      openSlotPositions.forEach((p) => { deployed += p.notional; });
      const currentEq = theoCash + deployed;
      if (currentEq <= 0 || theoCash <= 0.01) continue;

      const riskDollars = currentEq * (userRiskPct / 100.0);
      const notional = Math.min(riskDollars / slDist, currentEq / maxSlots, theoCash);
      if (notional > 0.01) {
        theoCash -= notional;
        openSlotPositions.set(ev.id, { notional, entry, slDist, rec: r });
      }
    } else {
      const pos = openSlotPositions.get(ev.id);
      if (!pos) continue;
      openSlotPositions.delete(ev.id);

      const target = Number(r.target_price || 0);
      const curr = Number(r.current_price || 0);
      let retPct = 0;
      if (r.status === 'hit_target' && target > 0) {
        retPct = (target - pos.entry) / pos.entry;
      } else if (r.status === 'hit_trailing_stop') {
        const exitPrice = curr > 0 ? curr : sl;
        retPct = exitPrice > 0 ? (exitPrice - pos.entry) / pos.entry : 0;
      } else if (r.status === 'hit_stop_loss') {
        if (curr > 0 && curr >= pos.entry) {
          // Legacy profitable trailing-stop exit stored as hit_stop_loss
          retPct = (curr - pos.entry) / pos.entry;
        } else if (sl > 0 && sl < pos.entry) {
          retPct = (sl - pos.entry) / pos.entry;
        } else if (curr > 0) {
          retPct = (curr - pos.entry) / pos.entry;
        } else {
          retPct = -pos.slDist;
        }
      } else if (curr > 0) {
        retPct = (curr - pos.entry) / pos.entry;
      }

      const pnlUsd = pos.notional * retPct;
      theoreticalRealizedUsd += pnlUsd;
      theoCash += Math.max(0, pos.notional + pnlUsd);
    }
  }

  const theoreticalRealizedPct = (theoreticalRealizedUsd / startingCapital) * 100.0;
  const realizedEquity = startingCapital + theoreticalRealizedUsd;

  let theoreticalUnrealizedUsd = 0;
  openSlotPositions.forEach((pos) => {
    const curr = Number(pos.rec.current_price || 0);
    if (curr > 0 && pos.entry > 0) {
      theoreticalUnrealizedUsd += pos.notional * ((curr - pos.entry) / pos.entry);
    }
  });
  const theoreticalUnrealizedPct = realizedEquity > 0 ? (theoreticalUnrealizedUsd / realizedEquity) * 100.0 : 0;


  return (
    <div className="space-y-6 relative">
      {/* Status Notification Banner */}
      {genNotification && (
        <div className={`p-4 rounded-2xl border flex items-center justify-between shadow-lg animate-in fade-in slide-in-from-top-2 duration-300 ${
          genNotification.type === 'success'
            ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400'
            : 'bg-rose-500/10 border-rose-500/30 text-rose-400'
        }`}>
          <div className="flex items-center gap-2 text-xs md:text-sm font-bold">
            {genNotification.text}
          </div>
          <button
            onClick={() => setGenNotification(null)}
            className="text-gray-400 hover:text-white text-xs font-black uppercase px-2 py-1"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* AI Generation Progress Modal Overlay */}
      {generating && (
        <div className="fixed inset-0 z-[200] bg-black/80 backdrop-blur-md flex items-center justify-center p-4">
          <div className="bg-[#141620] border border-cyan-500/30 rounded-3xl p-6 md:p-8 max-w-lg w-full shadow-2xl shadow-cyan-500/10 relative overflow-hidden animate-in zoom-in-95 duration-200">
            {/* Header */}
            <div className="flex items-center justify-between mb-6 border-b border-white/10 pb-4">
              <div className="flex items-center gap-3">
                <div className="bg-cyan-500/20 p-2.5 rounded-xl border border-cyan-500/30 text-cyan-400">
                  <RefreshCw size={20} className="animate-spin" />
                </div>
                <div>
                  <h3 className="text-base md:text-lg font-black text-white uppercase tracking-wider">AI Analyst Re-analyzing Market...</h3>
                  <p className="text-xs text-gray-400">Targeting {riskProfile} risk / {investmentGoal} strategy</p>
                </div>
              </div>
              <div className="text-right">
                <span className="text-xs font-mono font-bold text-cyan-400 bg-cyan-500/10 px-2.5 py-1 rounded-lg border border-cyan-500/20">
                  {elapsedSeconds}s elapsed
                </span>
                <p className="text-[10px] text-gray-500 mt-1 font-semibold">⏱️ ~15-25s avg</p>
              </div>
            </div>

            {/* Progress Bar */}
            <div className="w-full bg-black/40 h-2 rounded-full overflow-hidden mb-6 border border-white/5">
              <div
                className="bg-gradient-to-r from-cyan-500 to-blue-500 h-full transition-all duration-700 ease-out shadow-sm shadow-cyan-500/50"
                style={{
                  width: genStep === 1 ? '25%' : genStep === 2 ? '60%' : genStep === 3 ? '85%' : '98%'
                }}
              />
            </div>

            {/* Current Step Display */}
            <div className="bg-[#0c0d12] p-4 rounded-2xl border border-white/5 mb-6">
              <p className="text-xs font-bold text-cyan-400 flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-cyan-400 animate-ping"></span>
                {stepMessages[genStep - 1]}
              </p>
            </div>

            {/* Step List Breakdown */}
            <div className="space-y-2.5 text-xs">
              <div className={`flex items-center gap-2.5 transition-colors ${genStep >= 1 ? 'text-gray-200' : 'text-gray-600'}`}>
                <span className={`w-4 h-4 rounded-full flex items-center justify-center text-[10px] font-black ${genStep > 1 ? 'bg-emerald-500 text-black' : genStep === 1 ? 'bg-cyan-500 text-black animate-pulse' : 'bg-white/10 text-gray-500'}`}>
                  {genStep > 1 ? '✓' : '1'}
                </span>
                <span>Fetch real-time stock & crypto market snapshots</span>
              </div>
              <div className={`flex items-center gap-2.5 transition-colors ${genStep >= 2 ? 'text-gray-200' : 'text-gray-600'}`}>
                <span className={`w-4 h-4 rounded-full flex items-center justify-center text-[10px] font-black ${genStep > 2 ? 'bg-emerald-500 text-black' : genStep === 2 ? 'bg-cyan-500 text-black animate-pulse' : 'bg-white/10 text-gray-500'}`}>
                  {genStep > 2 ? '✓' : '2'}
                </span>
                <span>Evaluate macro market regime & candidate pools with Gemini AI</span>
              </div>
              <div className={`flex items-center gap-2.5 transition-colors ${genStep >= 3 ? 'text-gray-200' : 'text-gray-600'}`}>
                <span className={`w-4 h-4 rounded-full flex items-center justify-center text-[10px] font-black ${genStep > 3 ? 'bg-emerald-500 text-black' : genStep === 3 ? 'bg-cyan-500 text-black animate-pulse' : 'bg-white/10 text-gray-500'}`}>
                  {genStep > 3 ? '✓' : '3'}
                </span>
                <span>Calculate technical support stop-losses & &ge; 2:1 R:R targets</span>
              </div>
              <div className={`flex items-center gap-2.5 transition-colors ${genStep >= 4 ? 'text-gray-200' : 'text-gray-600'}`}>
                <span className={`w-4 h-4 rounded-full flex items-center justify-center text-[10px] font-black ${genStep === 4 ? 'bg-cyan-500 text-black animate-pulse' : 'bg-white/10 text-gray-500'}`}>
                  4
                </span>
                <span>Cache recommendations & update database</span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Header and Filter Bar */}
      <div className="relative z-30 flex flex-col lg:flex-row lg:items-center justify-between gap-4 bg-[#141620]/40 p-4 sm:p-6 rounded-3xl border border-white/5 backdrop-blur-sm">
        <div>
          <h1 className="text-xl md:text-3xl font-black text-[#f3f4f6] flex items-center gap-3 tracking-wide uppercase">
            <span className="bg-cyan-500/10 p-2.5 rounded-xl border border-cyan-500/20 text-cyan-400">
              <Lightbulb size={22} className="fill-[#131620]" />
            </span>
            RECOMMENDATION TRACKER
          </h1>
          <p className="text-gray-400 text-xs md:text-sm mt-1">
            Track performance, targets, and stop losses of AI-recommended buys.
          </p>
        </div>

        <div className="flex flex-col sm:flex-row sm:flex-wrap items-stretch sm:items-center gap-3 sm:gap-4 relative z-20 w-full lg:w-auto mt-2 lg:mt-0">
          {/* Sort By Dropdown */}
          <div className="flex flex-row items-center justify-between sm:justify-start gap-3 sm:gap-4 bg-white/5 sm:bg-transparent px-3 sm:px-4 py-2 sm:p-0 rounded-xl">
            <span className="text-[10px] text-gray-400 font-bold uppercase tracking-wider whitespace-nowrap">Sort By</span>
            <div className="flex items-center gap-2">
              <SmallCustomSelect
                value={sortBy}
                onChange={handleSortByChange}
                options={[
                  { value: "actual_pnl", label: "Actual PnL %" },
                  { value: "target_pnl", label: "Target PnL %" }
                ]}
              />
              {user?.is_admin && (
                <>
                  <button
                    onClick={() => handleGenerateBuys(false)}
                    disabled={generating || refreshing}
                    className="flex items-center justify-center p-2 text-gray-400 hover:text-cyan-400 hover:bg-white/5 rounded-lg transition-colors shrink-0 disabled:opacity-50"
                    title="Re-run AI Recommendation Algorithm (Admin Only)"
                  >
                    <RefreshCw size={18} className={generating || refreshing ? 'animate-spin text-cyan-400' : ''} />
                  </button>
                  <button
                    onClick={() => handleGenerateBuys(true)}
                    disabled={generating || refreshing}
                    className="px-3 py-2 text-[11px] font-bold uppercase tracking-wider text-amber-300 bg-amber-500/10 hover:bg-amber-500/20 border border-amber-500/30 rounded-xl transition-colors whitespace-nowrap shrink-0 disabled:opacity-50"
                    title="Close all active picks at live prices and scan for 10 fresh picks (Admin Only)"
                  >
                    Reset & Rescan (10)
                  </button>
                </>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Stats Panel (Always visible above Active/Closed tabs) */}
      {totalRecs > 0 && activeTab === 'stocks' && (
        <div className="w-full">
          <div className="bg-gradient-to-br from-[#141724] to-[#0f111a] border border-white/5 rounded-2xl sm:rounded-3xl p-4 sm:p-5 relative overflow-hidden">
            <div className="absolute top-0 right-0 w-24 h-24 bg-cyan-500/5 rounded-full blur-2xl pointer-events-none"></div>
            <div className="flex items-center justify-between gap-2 mb-3.5">
              <div className="flex items-center gap-2 min-w-0">
                <span className="text-base sm:text-lg">📈</span>
                <h3 className="text-xs sm:text-sm font-black text-gray-300 uppercase tracking-wider truncate">AI Pick Stats</h3>
              </div>
              <span className="text-[10px] sm:text-[11px] font-semibold text-gray-400 bg-white/5 border border-white/10 px-2.5 py-0.5 sm:py-1 rounded-full whitespace-nowrap shrink-0">
                <span className="sm:hidden">$1k • {userRiskPct.toFixed(1)}% Risk</span>
                <span className="hidden sm:inline">$1,000 Start • {userRiskPct.toFixed(1)}% Risk / Trade</span>
              </span>
            </div>

            {/* Mobile: 2 Hero tiles + 3-col secondary strip | Desktop: clean 5-col row */}
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-2.5 sm:gap-3">
              {/* Hero 1: Theoretical PnL */}
              <div className="bg-white/[0.03] border border-white/5 rounded-xl p-3">
                <p className="text-gray-500 text-[10px] uppercase font-bold tracking-wider">Theoretical PnL</p>
                <p className={`text-lg sm:text-xl font-black mt-0.5 ${theoreticalRealizedPct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                  {theoreticalRealizedPct >= 0 ? '+' : ''}{theoreticalRealizedPct.toFixed(2)}%
                </p>
                <p className="text-[11px] text-gray-500 mt-0.5">
                  {theoreticalRealizedUsd >= 0 ? '+' : '-'}${Math.abs(theoreticalRealizedUsd).toFixed(2)} realized
                </p>
              </div>

              {/* Hero 2: Win Rate (with Wins / Losses inline) */}
              <div className="bg-white/[0.03] border border-white/5 rounded-xl p-3">
                <p className="text-gray-500 text-[10px] uppercase font-bold tracking-wider">Win Rate</p>
                <p className={`text-lg sm:text-xl font-black mt-0.5 ${winRate >= 50 ? 'text-emerald-400' : winRate > 0 ? 'text-rose-400' : 'text-gray-400'}`}>
                  {closedCount > 0 ? `${winRate.toFixed(1)}%` : '—'}
                </p>
                <p className="text-[11px] mt-0.5 font-semibold">
                  <span className="text-emerald-400">{hits}W</span>
                  <span className="text-gray-600 mx-1">/</span>
                  <span className="text-rose-400">{stops}L</span>
                </p>
              </div>

              {/* Secondary 3 stats: 3 columns on mobile (col-span-2 -> inner 3-col), seamlessly 3 cols on lg */}
              <div className="col-span-2 lg:col-span-3 grid grid-cols-3 gap-2.5 sm:gap-3">
                <div className="bg-white/[0.02] border border-white/5 rounded-xl p-2.5 sm:p-3">
                  <p className="text-gray-500 text-[9px] sm:text-[10px] uppercase font-bold tracking-wider">Unrealized</p>
                  <p className={`text-base sm:text-xl font-black mt-0.5 ${theoreticalUnrealizedPct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {theoreticalUnrealizedPct >= 0 ? '+' : ''}{theoreticalUnrealizedPct.toFixed(2)}%
                  </p>
                  <p className="text-[10px] sm:text-[11px] text-gray-500 mt-0.5">{activeRecs.length} active</p>
                </div>

                <div className="bg-white/[0.02] border border-white/5 rounded-xl p-2.5 sm:p-3">
                  <p className="text-gray-500 text-[9px] sm:text-[10px] uppercase font-bold tracking-wider">Total Recs</p>
                  <p className="text-base sm:text-xl font-black text-white mt-0.5">{totalRecs}</p>
                  <p className="text-[10px] sm:text-[11px] text-gray-500 mt-0.5">{closedCount} closed</p>
                </div>

                <div className="bg-white/[0.02] border border-white/5 rounded-xl p-2.5 sm:p-3">
                  <p className="text-gray-500 text-[9px] sm:text-[10px] uppercase font-bold tracking-wider">Avg Hold</p>
                  <p className="text-base sm:text-xl font-black text-cyan-400 mt-0.5">
                    {closedCount > 0 ? `${avgDays.toFixed(1)}d` : '—'}
                  </p>
                  <p className="text-[10px] sm:text-[11px] text-gray-500 mt-0.5">duration</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Status Tabs (US Equities only) */}
      <div className="flex bg-[#141620]/40 p-1.5 rounded-2xl border border-white/5 backdrop-blur-sm w-full max-w-sm mb-6">
        <button
          onClick={() => setStatusTab('active')}
          className={`flex-1 py-2.5 text-xs font-black uppercase tracking-wider rounded-xl transition-all ${
            statusTab === 'active'
              ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/20'
              : 'text-gray-500 hover:text-gray-300'
          }`}
        >
          Active ({activeRecs.length})
        </button>
        <button
          onClick={() => setStatusTab('closed')}
          className={`flex-1 py-2.5 text-xs font-black uppercase tracking-wider rounded-xl transition-all ${
            statusTab === 'closed'
              ? 'bg-rose-500/20 text-rose-400 border border-rose-500/20'
              : 'text-gray-500 hover:text-gray-300'
          }`}
        >
          Closed ({closedCount})
        </button>
      </div>

      {/* Active Recommendations Section */}
      {statusTab === 'active' && (
      <div>
        <h2 className="text-lg font-black text-[#f3f4f6] uppercase tracking-wider mb-4 flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
          Active recommendations ({activeRecs.length})
        </h2>

        {activeRecs.length === 0 ? (
          <div className="bg-[#141620]/40 p-8 rounded-3xl border border-white/5 text-center flex flex-col items-center gap-5">
            <p className="text-gray-400">
              There aren't currently any active recommendations tracked for {riskProfile} & {investmentGoal}.
            </p>
            <button
              onClick={() => handleGenerateBuys(false)}
              disabled={generating}
              className="flex items-center justify-center gap-2 bg-gradient-to-r from-cyan-600 to-blue-600 hover:from-cyan-500 hover:to-blue-500 text-white px-6 py-3 rounded-xl text-sm font-black transition-all uppercase tracking-wider shadow-lg shadow-cyan-500/20 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {generating ? (
                <>
                  <RefreshCw size={16} className="animate-spin" />
                  Generating AI Buys...
                </>
              ) : (
                <>
                  <Lightbulb size={16} className="fill-[#131620]" />
                  Generate AI Buys
                </>
              )}
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {activeRecs.map((rec) => {
              const pnl = rec.entry_price ? ((rec.current_price - rec.entry_price) / rec.entry_price) * 100 : 0;
              const isProfit = pnl >= 0;
              const targetPct = rec.entry_price ? ((rec.target_price - rec.entry_price) / rec.entry_price) * 100 : 0;
              const stopPct = rec.entry_price ? ((rec.stop_loss - rec.entry_price) / rec.entry_price) * 100 : 0;
              const rrRatio = stopPct < 0 && targetPct > 0 ? targetPct / Math.abs(stopPct) : null;

              const isNearTarget = targetPct > 0 && pnl >= targetPct - 3;
              const isNearStop = stopPct < 0 && pnl <= stopPct + 3;

              let cardClass = "bg-[#181a24]/90 border border-white/10 hover:border-white/20 transition-all rounded-3xl p-5 shadow-xl relative overflow-hidden flex flex-col justify-between";
              if (isNearTarget) {
                cardClass = "bg-[#181a24]/90 border border-emerald-500/50 hover:border-emerald-400 shadow-[0_0_20px_rgba(16,185,129,0.25)] transition-all rounded-3xl p-5 relative overflow-hidden flex flex-col justify-between";
              } else if (isNearStop) {
                cardClass = "bg-[#181a24]/90 border border-rose-500/50 hover:border-rose-400 shadow-[0_0_20px_rgba(244,63,94,0.25)] transition-all rounded-3xl p-5 relative overflow-hidden flex flex-col justify-between";
              }

              const metricChips = String(rec.metrics_summary || '')
                .split('|')
                .map((s) => s.trim())
                .filter((s) => s.length > 0 && !s.toLowerCase().startsWith('price:'));

              return (
                <div key={rec.id} className={cardClass}>
                  <div>
                    {/* Top Header: Row 1 = Ticker + Hero PnL | Row 2 = Badges + Meta + R:R */}
                    <div className="space-y-2 mb-4">
                      <div className="flex items-center justify-between gap-2">
                        <a
                          href={getYahooFinanceLink(rec.symbol, rec.category)}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-xl font-black text-cyan-400 hover:underline uppercase tracking-wide shrink-0"
                        >
                          {rec.symbol}
                        </a>

                        <div className="flex items-center gap-1.5 shrink-0">
                          <div className="flex items-baseline justify-end gap-1 leading-none">
                            <span className={`text-lg sm:text-2xl font-black tracking-tight ${isProfit ? 'text-emerald-400' : 'text-rose-400'}`}>
                              {pnl > 0 ? '+' : ''}{pnl.toFixed(2)}%
                            </span>
                            <span className="text-[10px] sm:text-[11px] font-bold text-gray-500 uppercase">of</span>
                            <span className={`text-sm sm:text-lg font-black tracking-tight ${sortBy === 'target_pnl' ? 'text-cyan-300' : 'text-cyan-400/90'}`}>
                              {targetPct > 0 ? '+' : ''}{targetPct.toFixed(1)}%
                            </span>
                          </div>
                          {user?.is_admin && (
                            <button
                              onClick={() => handleDeleteRecommendation(rec.id)}
                              className="p-1 text-gray-500 hover:text-rose-400 hover:bg-rose-500/10 rounded-md transition-colors"
                              title="Delete recommendation (Admin)"
                            >
                              <Trash2 size={13} />
                            </button>
                          )}
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5">
                        {heldSymbols.has(String(rec.symbol || '').toUpperCase()) ? (
                          <span className="text-[10px] font-bold bg-cyan-500/15 border border-cyan-500/30 text-cyan-300 uppercase tracking-wider px-2 py-0.5 rounded-md whitespace-nowrap">
                            Already Held
                          </span>
                        ) : (
                          <>
                            {heldSymbols.size > 0 && (
                              <span className="text-[10px] font-bold bg-emerald-500/10 border border-emerald-500/25 text-emerald-300 uppercase tracking-wider px-2 py-0.5 rounded-md whitespace-nowrap">
                                New Exposure
                              </span>
                            )}
                            <button
                              type="button"
                              onClick={() => handleTrackInPortfolio(rec)}
                              disabled={trackingRecId === rec.id}
                              className="text-[10px] font-black bg-white/5 hover:bg-emerald-500/20 border border-white/10 hover:border-emerald-500/40 text-gray-200 hover:text-emerald-300 uppercase tracking-wider px-2 py-0.5 rounded-md transition-colors disabled:opacity-50 whitespace-nowrap"
                              title={`Track ${rec.symbol} in your Portfolio`}
                            >
                              {trackingRecId === rec.id ? 'Adding...' : '+ Track'}
                            </button>
                          </>
                        )}
                        {rrRatio !== null && (
                          <span className="text-[10px] font-black text-purple-300 bg-purple-500/15 border border-purple-500/25 px-1.5 py-0.5 rounded whitespace-nowrap">
                            {rrRatio.toFixed(1)}:1 R:R
                          </span>
                        )}
                        {rec.estimated_timeframe && (
                          <span className="text-[10px] font-bold uppercase tracking-wider text-gray-400 bg-white/5 border border-white/10 px-1.5 py-0.5 rounded whitespace-nowrap">
                            {rec.estimated_timeframe}
                          </span>
                        )}
                        <span className="flex items-center gap-1 text-[11px] font-medium text-gray-400 whitespace-nowrap ml-auto">
                          <Clock size={11} />
                          {getDurationString(rec.created_at)}
                        </span>
                      </div>
                    </div>

                    {/* Unified Trade Levels + Progress Track (collision-free on mobile & desktop) */}
                    {(() => {
                      const sl = Number(rec.stop_loss || 0);
                      const tp = Number(rec.target_price || 0);
                      const entry = Number(rec.entry_price || 0);
                      const curr = Number(rec.current_price || entry);
                      const hasBar = tp > sl && sl > 0;
                      const span = hasBar ? tp - sl : 1;
                      const entryPos = hasBar ? Math.max(0, Math.min(100, ((entry - sl) / span) * 100)) : 50;
                      const currPos = hasBar ? Math.max(0, Math.min(100, ((curr - sl) / span) * 100)) : 50;
                      const inProfit = curr >= entry;

                      return (
                        <div className="bg-[#0c0d12]/60 border border-white/5 rounded-2xl p-3.5 mb-3.5">
                          {/* Entry -> Now row */}
                          <div className="flex items-center justify-between text-xs pb-2.5 mb-2.5 border-b border-white/5">
                            <span className="text-[10px] text-gray-500 font-bold uppercase tracking-wider">Entry → Now</span>
                            <span className="font-black">
                              <span className="text-gray-400 font-semibold">${formatPrice(entry)}</span>
                              <span className="text-gray-600 mx-1.5">→</span>
                              <span className={inProfit ? 'text-emerald-400' : 'text-rose-400'}>${formatPrice(curr)}</span>
                            </span>
                          </div>

                          {/* SL (left) & TP (right) directly framing the progress track */}
                          <div className="flex items-end justify-between gap-2 mb-2">
                            <div>
                              <p className="text-[10px] text-gray-500 font-bold uppercase tracking-wider">Stop Loss</p>
                              <p className="text-xs sm:text-sm font-black text-rose-400 mt-0.5 whitespace-nowrap">
                                ${formatPrice(sl)}
                                <span className="text-[10px] font-semibold text-rose-400/75 ml-1">({stopPct.toFixed(1)}%)</span>
                              </p>
                            </div>
                            <div className="text-right">
                              <p className="text-[10px] text-gray-500 font-bold uppercase tracking-wider">Take Profit</p>
                              <p className="text-xs sm:text-sm font-black text-emerald-400 mt-0.5 whitespace-nowrap">
                                ${formatPrice(tp)}
                                <span className="text-[10px] font-semibold text-emerald-400/75 ml-1">(+{targetPct.toFixed(1)}%)</span>
                              </p>
                            </div>
                          </div>

                          {hasBar && (
                            <div className="relative h-2 w-full bg-white/10 rounded-full overflow-visible">
                              <div
                                className={`absolute top-0 h-full rounded-full transition-all duration-500 ${inProfit ? 'bg-emerald-400/80' : 'bg-rose-500/80'}`}
                                style={{
                                  left: `${Math.min(entryPos, currPos)}%`,
                                  width: `${Math.max(1.5, Math.abs(currPos - entryPos))}%`,
                                }}
                              />
                              <div
                                className="absolute top-1/2 -translate-y-1/2 w-0.5 h-3.5 bg-white/75 rounded-full"
                                style={{ left: `${entryPos}%` }}
                                title={`Entry: $${formatPrice(entry)}`}
                              />
                              <div
                                className={`absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-3 h-3 rounded-full border-2 border-[#0c0d12] shadow ${inProfit ? 'bg-emerald-400' : 'bg-rose-400'}`}
                                style={{ left: `${currPos}%` }}
                                title={`Current: $${formatPrice(curr)}`}
                              />
                            </div>
                          )}
                        </div>
                      );
                    })()}

                    {/* Compact AI Thesis & Metric Chips */}
                    {(rec.rationale || metricChips.length > 0) && (
                      <div className="bg-purple-500/5 border border-purple-500/15 rounded-2xl p-3.5 mb-3.5 space-y-2">
                        <div className="flex items-center gap-1.5 text-[10px] font-black uppercase tracking-wider text-purple-300">
                          <Lightbulb size={12} className="text-amber-400" /> AI Thesis
                        </div>
                        {rec.rationale && (
                          <p className="text-xs text-gray-300 leading-relaxed">
                            {rec.rationale}
                          </p>
                        )}
                        {metricChips.length > 0 && (
                          <div className="flex flex-wrap gap-1.5 pt-1">
                            {metricChips.map((chip, idx) => (
                              <span
                                key={idx}
                                className="text-[10px] font-semibold text-gray-300 bg-white/5 border border-white/10 px-2 py-0.5 rounded-md"
                              >
                                {chip}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>

                  {/* Embedded interactive candlestick chart showing Entry / TP / SL status */}
                  {expandedCharts[rec.id] && (
                    <div className="mb-3.5 animate-in fade-in slide-in-from-top-2 duration-200">
                      <TradeSetupChart
                        symbol={rec.symbol}
                        entry={Number(rec.entry_price || 0)}
                        tp={Number(rec.target_price || 0)}
                        sl={Number(rec.stop_loss || 0)}
                        currentPrice={Number(rec.current_price || rec.entry_price || 0)}
                        side="LONG"
                        openTs={Number(rec.created_at || 0)}
                      />
                    </div>
                  )}

                  {/* Footer Row: Primary Trade Action + Inline Chart Toggle */}
                  <div className="flex items-center gap-2 pt-1">
                    <div className="flex-1 min-w-0">
                      {(() => {
                        const recSignalId = `rec_${rec.id}`;
                        const pendingOrder = pendingTrades[recSignalId];
                        const sigBase = normalizeBaseSymbol(rec.symbol);
                        const activePos = openTrades.find((t: any) => {
                          const posBase = normalizeBaseSymbol(t.symbol);
                          return sigBase && posBase && sigBase === posBase;
                        });

                        if (activePos) {
                          const posId = String(activePos.id || activePos.trade_id || rec.id);
                          return (
                            <button
                              onClick={(e) => handleCloseLiveTrade(rec, activePos, e)}
                              disabled={closingTradeId === posId}
                              className="w-full py-2.5 px-3 bg-rose-500/20 hover:bg-rose-500/30 border border-rose-500/40 text-rose-400 font-bold rounded-xl flex items-center justify-center gap-1.5 transition-all shadow-[0_0_15px_rgba(244,63,94,0.2)] disabled:opacity-50 text-xs uppercase tracking-wider whitespace-nowrap"
                            >
                              {closingTradeId === posId ? (
                                <>
                                  <RefreshCw size={15} className="animate-spin" /> Closing...
                                </>
                              ) : (
                                <>
                                  <span>🚨</span>
                                  <span className="sm:hidden">Close Position</span>
                                  <span className="hidden sm:inline">Close at Market Price</span>
                                </>
                              )}
                            </button>
                          );
                        } else if (pendingOrder) {
                          return (
                            <div className="flex items-center gap-2">
                              <button
                                disabled
                                className="flex-1 py-2.5 px-3 bg-amber-500/10 border border-amber-500/30 text-amber-400 font-bold rounded-xl text-xs flex items-center justify-center gap-1.5 min-w-0"
                              >
                                <Clock size={14} className="animate-spin text-amber-400 shrink-0" />
                                <span className="truncate">
                                  {pendingOrder.action_type === 'auto_execute'
                                    ? '⚡ Pending Auto-Exec'
                                    : '📧 Pending Reminder'}
                                </span>
                              </button>
                              <button
                                onClick={(e) => handleCancelPendingTrade(recSignalId, e)}
                                disabled={cancellingSignalId === recSignalId}
                                className="py-2.5 px-3 bg-rose-500/15 hover:bg-rose-500/25 border border-rose-500/40 text-rose-400 font-bold rounded-xl transition-all text-xs flex items-center justify-center shrink-0 disabled:opacity-50"
                                title="Cancel pending order"
                              >
                                {cancellingSignalId === recSignalId ? <RefreshCw size={14} className="animate-spin" /> : 'Cancel'}
                              </button>
                            </div>
                          );
                        } else {
                          const isStock = rec.category?.toLowerCase() === 'stock';
                          const hasKeys = isStock ? Boolean(user?.has_alpaca_keys) : Boolean(user?.has_exchange_keys);

                          if (!hasKeys) {
                            return (
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  navigate('/settings');
                                }}
                                className="w-full py-2.5 px-4 bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/40 text-amber-400 font-bold rounded-xl flex items-center justify-center gap-2 transition-all shadow-[0_0_15px_rgba(245,158,11,0.2)] text-xs uppercase tracking-wider"
                              >
                                ⚠️ Setup Exchange
                              </button>
                            );
                          }

                          return (
                            <button
                              onClick={(e) => handleOpenLiveTrade(rec, e)}
                              disabled={executingSignalId === recSignalId}
                              className="w-full py-2.5 px-4 bg-cyan-500/20 hover:bg-cyan-500/30 border border-cyan-500/40 text-cyan-400 font-bold rounded-xl flex items-center justify-center gap-2 transition-all shadow-[0_0_15px_rgba(34,211,238,0.2)] disabled:opacity-50 text-xs uppercase tracking-wider"
                            >
                              {executingSignalId === recSignalId ? (
                                <>
                                  <RefreshCw size={16} className="animate-spin" /> Opening...
                                </>
                              ) : (
                                <>▶️ Open Live Trade</>
                              )}
                            </button>
                          );
                        }
                      })()}
                    </div>

                    <button
                      type="button"
                      onClick={() => toggleChart(rec.id)}
                      className={`py-2.5 px-3.5 rounded-xl border text-xs font-bold uppercase tracking-wider transition-colors flex items-center gap-1 shrink-0 ${
                        expandedCharts[rec.id]
                          ? 'bg-cyan-500/15 border-cyan-500/40 text-cyan-300'
                          : 'bg-white/5 hover:bg-white/10 border-white/10 text-gray-300 hover:text-white'
                      }`}
                    >
                      Chart
                      <ChevronDown size={14} className={`transform transition-transform duration-200 ${expandedCharts[rec.id] ? 'rotate-180' : ''}`} />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
      )}

      {/* Historical Recommendations Section */}
      {statusTab === 'closed' && (
      <div>
        <h2 className="text-lg font-black text-[#f3f4f6] uppercase tracking-wider mb-4 flex items-center gap-2">
          <Clock size={18} className="text-gray-400" />
          Past recommendations ({pastRecs.length})
        </h2>

        {pastRecs.length === 0 ? (
          <div className="bg-[#141620]/40 p-8 rounded-3xl border border-white/5 text-center text-gray-400">
            No closed holds tracked for this configuration yet.
          </div>
        ) : (
          <div className="bg-[#181a24]/90 rounded-3xl border border-white/10 overflow-hidden shadow-xl">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs md:text-sm text-gray-300">
                <thead className="bg-[#141620] text-gray-400 uppercase text-[10px] tracking-wider font-bold border-b border-white/10">
                  <tr>
                    <th className="px-6 py-4">Asset</th>
                    <th className="px-6 py-4">Category</th>
                    <th className="px-6 py-4">Entry</th>
                    <th className="px-6 py-4">Final Price</th>
                    <th className="px-6 py-4">Target</th>
                    <th className="px-6 py-4">Stop Loss</th>
                    <th className="px-6 py-4">Realized PnL</th>
                    <th className="px-6 py-4">Duration</th>
                    <th className="px-6 py-4">Outcome</th>
                    {user?.is_admin && <th className="px-6 py-4 text-right">Actions</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5 font-medium">
                  {pastRecs.map((rec) => {
                    const pnl = ((rec.current_price - rec.entry_price) / rec.entry_price) * 100;
                    const isProfit = pnl >= 0;

                    return (
                      <tr key={rec.id} className="hover:bg-white/[0.02] transition-colors">
                        <td className="px-6 py-4 font-black text-cyan-400 uppercase">
                          <a
                            href={getYahooFinanceLink(rec.symbol, rec.category)}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="hover:underline"
                          >
                            {rec.symbol}
                          </a>
                        </td>
                        <td className="px-6 py-4 uppercase text-[10px] text-gray-400 font-bold">{rec.category}</td>
                        <td className="px-6 py-4 font-semibold">${formatPrice(rec.entry_price)}</td>
                        <td className="px-6 py-4 font-semibold">${formatPrice(rec.current_price)}</td>
                        <td className="px-6 py-4 text-emerald-500/80 font-semibold">${formatPrice(rec.target_price)}</td>
                        <td className="px-6 py-4 text-rose-500/80 font-semibold">${formatPrice(rec.stop_loss)}</td>
                        <td className={`px-6 py-4 font-black ${isProfit ? 'text-emerald-400' : 'text-rose-400'}`}>
                          {formatPercent(pnl)}
                        </td>
                        <td className="px-6 py-4 text-gray-400">{getDurationString(rec.created_at, rec.closed_at)}</td>
                        <td className="px-6 py-4">
                          {(() => {
                            const st = String(rec.status || '').toLowerCase();
                            const profitableExit =
                              Number(rec.entry_price || 0) > 0 &&
                              Number(rec.current_price || 0) >= Number(rec.entry_price || 0);
                            const isTrailingWin =
                              st === 'hit_trailing_stop' || (st === 'hit_stop_loss' && profitableExit);
                            const isWin =
                              st === 'hit_target' ||
                              isTrailingWin ||
                              st === 'ai_closed_profit' ||
                              (st === 'expired' && profitableExit);
                            const label =
                              st === 'hit_target'
                                ? 'Target Hit'
                                : isTrailingWin
                                ? 'Trailing Stop (+)'
                                : st === 'ai_closed_profit'
                                ? 'AI Closed (+)'
                                : st === 'ai_closed_loss'
                                ? 'AI Closed (-)'
                                : st === 'expired'
                                ? 'Expired'
                                : 'Stopped Out';
                            return (
                              <span className={`inline-block px-2.5 py-0.5 rounded-full font-bold text-[10px] uppercase border ${isWin ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20' : 'bg-rose-500/10 text-rose-400 border-rose-500/20'}`}>
                                {label}
                              </span>
                            );
                          })()}
                        </td>
                        {user?.is_admin && (
                          <td className="px-6 py-4 text-right">
                            <button
                              onClick={() => handleDeleteRecommendation(rec.id)}
                              className="p-1.5 text-gray-400 hover:text-rose-400 hover:bg-rose-500/10 rounded-lg transition-colors inline-flex items-center gap-1"
                              title="Delete recommendation (Admin Only)"
                            >
                              <Trash2 size={14} />
                            </button>
                          </td>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
      )}

      {queueModalSignal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-md">
          <div className="bg-[#1b1f2c] border border-cyan-500/30 rounded-2xl p-6 max-w-md w-full shadow-2xl space-y-4 relative">
            <div className="flex items-center gap-3 text-cyan-400 font-bold text-lg border-b border-white/10 pb-3">
              <Clock className="size-6 text-cyan-400 shrink-0" />
              <span>STOCK MARKET CLOSED</span>
            </div>
            
            <p className="text-gray-300 text-sm leading-relaxed">
              The US Equities Market is currently closed. How would you like to handle your live trade for <strong className="text-white">{queueModalSignal.symbol}</strong>?
            </p>

            <div className="space-y-3 pt-1">
              <label
                onClick={() => setSelectedQueueOption('auto_execute')}
                className={`flex items-start gap-3 p-3.5 rounded-xl border cursor-pointer transition-all ${
                  selectedQueueOption === 'auto_execute'
                    ? 'bg-cyan-500/10 border-cyan-500/50 text-white'
                    : 'bg-white/5 border-white/10 text-gray-400 hover:bg-white/10'
                }`}
              >
                <input
                  type="radio"
                  name="queueOption"
                  checked={selectedQueueOption === 'auto_execute'}
                  onChange={() => setSelectedQueueOption('auto_execute')}
                  className="mt-1 accent-cyan-400"
                />
                <div>
                  <div className="font-bold text-sm text-cyan-300 flex items-center gap-1.5">
                    ⚡ Auto-Execute at Market Open
                  </div>
                  <div className="text-xs text-gray-400 mt-0.5">
                    Order will automatically be placed on Alpaca at 9:30 AM EST (provided price hasn't opened &gt;1% higher).
                  </div>
                </div>
              </label>

              <label
                onClick={() => setSelectedQueueOption('email_reminder')}
                className={`flex items-start gap-3 p-3.5 rounded-xl border cursor-pointer transition-all ${
                  selectedQueueOption === 'email_reminder'
                    ? 'bg-cyan-500/10 border-cyan-500/50 text-white'
                    : 'bg-white/5 border-white/10 text-gray-400 hover:bg-white/10'
                }`}
              >
                <input
                  type="radio"
                  name="queueOption"
                  checked={selectedQueueOption === 'email_reminder'}
                  onChange={() => setSelectedQueueOption('email_reminder')}
                  className="mt-1 accent-cyan-400"
                />
                <div>
                  <div className="font-bold text-sm text-cyan-300 flex items-center gap-1.5">
                    📧 Email Reminder at Market Open
                  </div>
                  <div className="text-xs text-gray-400 mt-0.5">
                    Receive a Resend email at 9:30 AM EST with signal progress and a 1-click execution button.
                  </div>
                </div>
              </label>
            </div>

            <div className="flex items-center gap-3 pt-3">
              <button
                onClick={() => setQueueModalSignal(null)}
                disabled={submittingQueue}
                className="flex-1 py-2.5 px-4 bg-white/5 hover:bg-white/10 border border-white/10 text-gray-300 font-bold rounded-xl text-sm transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={handleConfirmQueueOrder}
                disabled={submittingQueue}
                className="flex-1 py-2.5 px-4 bg-gradient-to-r from-cyan-500 to-emerald-500 hover:from-cyan-400 hover:to-emerald-400 text-black font-bold rounded-xl text-sm transition-all shadow-[0_0_15px_rgba(60,215,255,0.3)] flex items-center justify-center gap-2"
              >
                {submittingQueue ? 'Saving...' : 'Confirm Choice'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Liquidation Risk Warning Modal */}
      {riskModalData && (
        <div className="fixed inset-0 z-[200] bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-[#181920] border border-amber-500/40 rounded-2xl p-6 max-w-md w-full shadow-2xl space-y-4">
            <div className="flex items-center gap-3 text-amber-400 font-bold text-lg">
              <AlertTriangle size={24} /> Liquidation Risk Warning
            </div>
            <p className="text-gray-300 text-sm leading-relaxed">
              {riskModalData.message}
            </p>
            <div className="bg-amber-500/10 border border-amber-500/20 rounded-xl p-3.5 flex items-start gap-3">
              <input
                type="checkbox"
                id="ack_risk"
                checked={acknowledgedRisk}
                onChange={(e) => setAcknowledgedRisk(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-amber-500/40 text-amber-500 focus:ring-amber-500 bg-black/40"
              />
              <label htmlFor="ack_risk" className="text-xs text-amber-200/90 leading-tight cursor-pointer font-medium">
                I acknowledge that this trade carries liquidation risk before hitting Stop Loss, and I want to proceed at existing leverage.
              </label>
            </div>
            <div className="flex gap-3 pt-2">
              <button
                type="button"
                onClick={() => setRiskModalData(null)}
                className="flex-1 py-2.5 bg-white/5 hover:bg-white/10 text-gray-300 font-semibold rounded-xl text-xs transition-colors"
              >
                Cancel Trade
              </button>
              <button
                type="button"
                disabled={!acknowledgedRisk || submittingRiskOverride}
                onClick={async (e) => {
                  setSubmittingRiskOverride(true);
                  const recObj = recommendations.find(r => `rec_${r.id}` === riskModalData.signalId);
                  await handleOpenLiveTrade(recObj || { id: riskModalData.signalId.replace('rec_', '') }, e, true);
                  setSubmittingRiskOverride(false);
                }}
                className="flex-1 py-2.5 bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/40 text-amber-400 font-bold rounded-xl text-xs transition-all disabled:opacity-40"
              >
                {submittingRiskOverride ? 'Processing...' : 'Proceed Anyway'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default RecommendationsPage;
