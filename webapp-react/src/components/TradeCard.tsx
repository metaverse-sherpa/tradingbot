import React from 'react';
import { Share2, TrendingUp, TrendingDown, ChevronDown, Sparkles, Zap, Lightbulb } from 'lucide-react';
import { formatPrice } from '../utils/formatters';
import TradeSetupChart from './TradeSetupChart';

export const formatTimeAgo = (timestamp: number) => {
  if (!timestamp) return 'Recent';
  const timeInSeconds = timestamp > 10000000000 ? Math.floor(timestamp / 1000) : timestamp;
  const seconds = Math.floor(Date.now() / 1000 - timeInSeconds);
  if (seconds < 60) return `${Math.max(0, seconds)}s ago`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
};

interface TradeCardProps {
  trade: any;
  type: 'crypto' | 'stock';
  activeTab: 'active' | 'closed';
  hideDollars?: boolean;
  isExpanded: boolean;
  onToggleExpand: () => void;
  onShare: () => void;
  onTogglePrivacy?: () => void;
  onClosePosition?: (trade: any) => void;
}

const TradeCard: React.FC<TradeCardProps> = ({ trade, type, activeTab, hideDollars, isExpanded, onToggleExpand, onShare, onTogglePrivacy, onClosePosition }) => {
  const isLong = trade.side?.toUpperCase() === 'LONG' || trade.side?.toUpperCase() === 'BUY';
  const roe = Number(activeTab === 'active' ? (trade.roe ?? 0) : (trade.pnl_pct ?? 0));
  const pnlRaw = Number(activeTab === 'active' ? (trade.unrealized_pnl ?? 0) : (trade.pnl_raw ?? 0));
  const isProfit = pnlRaw !== 0 ? pnlRaw >= 0 : roe >= 0;
  const pnlColor = isProfit ? 'text-emerald-400' : 'text-rose-400';

  const formatSignedDollar = (val: number) => {
    const sign = val >= 0 ? '+' : '-';
    return `${sign}$${Math.abs(val).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  };

  // Calculate % for target/stop
  const tp_pct = trade.entry_price > 0 && trade.tp_price > 0 ? Math.abs((trade.tp_price - trade.entry_price) / trade.entry_price * 100) : 0;
  const sl_pct = trade.entry_price > 0 && trade.sl_price > 0 ? Math.abs((trade.sl_price - trade.entry_price) / trade.entry_price * 100) : 0;
  const targetDollar = trade.qty && trade.tp_price ? Math.abs(trade.tp_price - trade.entry_price) * trade.qty : 0;

  const markPrice = Number(trade.current_price || trade.mark_price || trade.exit_price || 0);
  const marketValue = Number(trade.market_value) || (Number(trade.qty || 0) * (markPrice || Number(trade.entry_price || 0)));

  const stratLower = String(trade.strategy || '').toLowerCase();
  const isAiPick = trade.source === 'ai_pick' || stratLower.includes('ai') || stratLower.includes('recommendation');
  const sourceLabel = isAiPick ? 'AI Pick' : (trade.strategy || 'Strategy');
  const aiMetricPills = String(trade.ai_metrics_summary || '')
    .split('|')
    .map((s) => s.trim())
    .filter((s) => s && !s.toLowerCase().startsWith('price:'));

  const isClickable = activeTab === 'active';

  return (
    <div className={`bg-[#1b1f2c]/70 backdrop-blur-xl border border-white/10 rounded-2xl p-5 shadow-lg relative overflow-hidden transition-all ${isExpanded ? 'ring-1 ring-white/20' : (isClickable ? 'hover:border-white/20 cursor-pointer' : '')}`} onClick={() => isClickable && onToggleExpand()}>
      <div className="flex justify-between items-start">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-full bg-white/5 flex items-center justify-center text-sm">
            {type === 'stock' ? '🦙' : '🪙'}
          </div>
          <div>
            <div className="flex items-center flex-wrap gap-2">
              <h4 className="font-bold text-white text-lg leading-tight">
                {(trade.symbol || '').split('/')[0]}
              </h4>
              <span
                className={`px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded-md border inline-flex items-center gap-1 ${
                  isAiPick
                    ? 'bg-purple-500/15 text-purple-300 border-purple-500/30'
                    : 'bg-cyan-500/10 text-cyan-300 border-cyan-500/25'
                }`}
              >
                {isAiPick ? <Sparkles size={10} /> : <Zap size={10} />}
                {sourceLabel}
              </span>
              {activeTab === 'active' && onClosePosition && (
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onClosePosition(trade);
                  }}
                  className="px-2.5 py-0.5 bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 text-rose-400 text-[10px] font-bold rounded-md transition-colors flex items-center gap-1"
                >
                  🚨 Market Close
                </button>
              )}
            </div>
            <div className="flex items-center gap-1 text-xs text-gray-400 mt-1">
              {isLong ? <TrendingUp size={12} className="text-emerald-400"/> : <TrendingDown size={12} className="text-rose-400"/>}
              {formatTimeAgo(activeTab === 'closed' ? (trade.close_time || trade.close_timestamp || trade.timestamp || trade.open_time) : (trade.open_time || trade.close_time))}
            </div>
          </div>
        </div>
        
        <div className="flex items-center gap-4 text-right">
          <button 
            className="text-gray-400 hover:text-white transition-colors"
            onClick={(e) => {
              e.stopPropagation();
              onShare();
            }}
          >
            <Share2 size={18} />
          </button>
          <div>
            <p className={`font-bold text-lg leading-tight flex items-center justify-end gap-1 ${pnlColor}`}>
              {roe >= 0 ? '+' : ''}{roe.toFixed(2)}% <span className="text-xs text-gray-500 font-normal">{trade.tp_price > 0 ? `of ${tp_pct.toFixed(0)}%` : 'No Target'}</span>
            </p>
            {hideDollars ? (
              <p 
                onClick={(e) => { if (onTogglePrivacy) { e.stopPropagation(); onTogglePrivacy(); } }} 
                className={`text-xs text-gray-500 mt-1 blur-sm opacity-70 select-none ${onTogglePrivacy ? 'cursor-pointer' : 'pointer-events-none'}`}
              >
                +$**.** <span className="text-gray-500">/ +$**.**</span>
              </p>
            ) : (
              <p 
                onClick={(e) => { if (onTogglePrivacy) { e.stopPropagation(); onTogglePrivacy(); } }} 
                className={`text-xs font-semibold ${pnlColor} mt-1 ${onTogglePrivacy ? 'cursor-pointer hover:opacity-80 transition-opacity' : ''}`}
              >
                {formatSignedDollar(pnlRaw)} <span className="text-gray-500 font-normal">/ {trade.tp_price > 0 ? `+$${targetDollar.toFixed(2)}` : 'No Target'}</span>
              </p>
            )}
          </div>
          {isClickable && <ChevronDown size={20} className={`text-gray-500 ml-2 transition-transform ${isExpanded ? 'rotate-180' : ''}`} />}
        </div>
      </div>

      {activeTab === 'active' && (
        <div className="mt-4 pt-3 border-t border-white/5 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-4">
            <div>
              <span className="text-gray-500 uppercase tracking-wider text-[10px] font-bold mr-1.5">Market Value</span>
              <span
                onClick={(e) => { if (onTogglePrivacy) { e.stopPropagation(); onTogglePrivacy(); } }}
                className={`font-mono font-bold text-white ${hideDollars ? 'blur-sm opacity-70 select-none' : ''} ${onTogglePrivacy ? 'cursor-pointer hover:opacity-80' : ''}`}
              >
                {hideDollars ? '$***.**' : `$${marketValue.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
              </span>
            </div>
            <div>
              <span className="text-gray-500 uppercase tracking-wider text-[10px] font-bold mr-1.5">Unrealized P/L</span>
              <span
                onClick={(e) => { if (onTogglePrivacy) { e.stopPropagation(); onTogglePrivacy(); } }}
                className={`font-mono font-bold ${pnlColor} ${hideDollars ? 'blur-sm opacity-70 select-none' : ''} ${onTogglePrivacy ? 'cursor-pointer hover:opacity-80' : ''}`}
              >
                {hideDollars ? '+$**.**' : formatSignedDollar(pnlRaw)}
              </span>
              <span className={`font-mono font-semibold ml-1.5 ${pnlColor}`}>
                ({roe >= 0 ? '+' : ''}{roe.toFixed(2)}%)
              </span>
            </div>
          </div>
          {Number(trade.qty || 0) > 0 && (
            <div className="text-[11px] text-gray-400 font-mono">
              Qty: {Number(trade.qty).toFixed(4).replace(/\.?0+$/, '')}{markPrice > 0 ? ` @ $${formatPrice(markPrice)}` : ''}
            </div>
          )}
        </div>
      )}

      <div className={`flex justify-between items-center ${activeTab === 'active' ? 'mt-3' : 'mt-6'} text-xs text-gray-400 font-mono`}>
        <div>SL: {trade.sl_price > 0 ? `$${formatPrice(trade.sl_price)} (-${sl_pct.toFixed(0)}%)` : 'Not Set'}</div>
        <div>TP: {trade.tp_price > 0 ? `$${formatPrice(trade.tp_price)} (+${tp_pct.toFixed(0)}%)` : 'Not Set'}</div>
      </div>

      {activeTab === 'active' && isAiPick && trade.ai_rationale && (
        <div className="mt-4 bg-purple-500/[0.06] border border-purple-500/20 rounded-xl p-3.5 space-y-2.5">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 text-[11px] font-black uppercase tracking-wider text-purple-300">
              <Lightbulb size={13} className="text-amber-300" />
              AI Thesis
            </div>
            {trade.ai_timeframe && (
              <span className="text-[10px] font-bold uppercase tracking-wider text-gray-400 bg-white/5 px-2 py-0.5 rounded-md border border-white/10">
                {trade.ai_timeframe}
              </span>
            )}
          </div>
          <p className="text-xs text-gray-200 leading-relaxed">
            {trade.ai_rationale}
          </p>
          {aiMetricPills.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-0.5">
              {aiMetricPills.map((pill, i) => (
                <span
                  key={i}
                  className="text-[10px] font-semibold text-gray-300 bg-white/5 border border-white/10 rounded-md px-2 py-0.5"
                >
                  {pill}
                </span>
              ))}
            </div>
          )}
        </div>
      )}
      
      {isExpanded && (
        <div className="mt-6 pt-6 border-t border-white/5 space-y-4 cursor-default" onClick={e => e.stopPropagation()}>
          <div className="flex items-center justify-between">
            <h4 className="text-xs font-bold text-gray-400 uppercase tracking-wider">Market Analysis & Setup</h4>
          </div>
          {(() => {
            const isAiRec = (trade.strategy || '').toLowerCase().includes('ai') || (trade.strategy || '').toLowerCase().includes('recommendation');
            const timeframeLabel = isAiRec || type === 'stock' ? '1D' : '15M';
            return (
              <div className="font-bold text-white mb-2">
                {(trade.symbol || '').split('/')[0]} ({trade.side?.toUpperCase()}) - {timeframeLabel} Setup | {trade.strategy}
              </div>
            );
          })()}
          <TradeSetupChart
            symbol={trade.symbol || ''}
            entry={Number(trade.entry_price || 0)}
            tp={Number(trade.tp_price || 0)}
            sl={Number(trade.sl_price || 0)}
            currentPrice={Number(markPrice || 0)}
            side={trade.side || 'LONG'}
            openTs={Number(trade.open_time || trade.close_time || 0)}
          />
        </div>
      )}
    </div>
  );
};

export default TradeCard;
