import React, { useState, useRef, useEffect } from 'react';
import ParticlesBackground from './ParticlesBackground';
import { Outlet, Link, useLocation, useNavigate } from 'react-router-dom';
const SettingsIcon = ({ size = 20, className = '' }) => (
  <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <circle cx="12" cy="12" r="3" />
    <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
  </svg>
);

const LayoutDashboardIcon = ({ size = 20, className = '' }) => (
  <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <rect x="3" y="3" width="7" height="9" rx="1" />
    <rect x="14" y="3" width="7" height="5" rx="1" />
    <rect x="14" y="12" width="7" height="9" rx="1" />
    <rect x="3" y="16" width="7" height="5" rx="1" />
  </svg>
);

const ActivityIcon = ({ size = 20, className = '' }) => (
  <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
  </svg>
);

const CrownIcon = ({ size = 20, className = '' }) => (
  <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <path d="m2 4 3 12h14l3-12-6 7-4-7-4 7-6-7z" />
    <path d="M5 20h14" />
  </svg>
);

const UsersIcon = ({ size = 20, className = '' }) => (
  <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
    <circle cx="9" cy="7" r="4" />
    <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
    <path d="M16 3.13a4 4 0 0 1 0 7.75" />
  </svg>
);

const PowerIcon = ({ size = 20, className = '' }) => (
  <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <path d="M18.36 6.64a9 9 0 1 1-12.73 0" />
    <line x1="12" y1="2" x2="12" y2="12" />
  </svg>
);

const HelpCircleIcon = ({ size = 20, className = '' }) => (
  <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <circle cx="12" cy="12" r="10" />
    <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3" />
    <line x1="12" y1="17" x2="12.01" y2="17" />
  </svg>
);

const TrendingUpIcon = ({ size = 20, className = '' }) => (
  <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <polyline points="23 6 13.5 15.5 8.5 10.5 1 18" />
    <polyline points="17 6 23 6 23 12" />
  </svg>
);

const ShieldAlertIcon = ({ size = 20, className = '' }) => (
  <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
    <line x1="12" y1="8" x2="12" y2="12" />
    <line x1="12" y1="16" x2="12.01" y2="16" />
  </svg>
);

const BookOpenIcon = ({ size = 20, className = '' }) => (
  <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z" />
    <path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z" />
  </svg>
);

const BriefcaseIcon = ({ size = 20, className = '' }) => (
  <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <rect x="2" y="7" width="20" height="14" rx="2" ry="2" />
    <path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16" />
  </svg>
);

const CreditCardIcon = ({ size = 20, className = '' }) => (
  <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <rect x="1" y="4" width="22" height="16" rx="2" ry="2" />
    <line x1="1" y1="10" x2="23" y2="10" />
  </svg>
);

const SparklesIcon = ({ size = 20, className = '' }) => (
  <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z" />
  </svg>
);

import api from '../lib/api';
import { useAuthStore } from '../store/useStore';
import { openConsentBanner } from './ConsentBanner';

const Layout: React.FC = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, cachedUser, isAuthenticated, isLoading, isLoggingOut, setUser, setLoggingOut } = useAuthStore();
  const displayUser = user || (isLoading ? cachedUser : null);
  const showAuthenticatedUI = isAuthenticated || (isLoading && !!cachedUser);
  const isPremium = Boolean(displayUser?.is_premium) || ((displayUser?.premium_expiry || 0) > Date.now() / 1000);
  const hasLinkedStock = Boolean(displayUser?.has_alpaca_keys);
  const showAdvancedTabs = isPremium && hasLinkedStock;
  const [profileOpen, setProfileOpen] = useState(false);
  const profileRef = useRef<HTMLDivElement>(null);
  
  const [isBannerDismissed, setIsBannerDismissed] = useState(
    () => sessionStorage.getItem('premiumBannerDismissed') === 'true'
  );

  const handleDismissBanner = () => {
    setIsBannerDismissed(true);
    sessionStorage.setItem('premiumBannerDismissed', 'true');
  };

  const premiumExpiry = user?.premium_expiry || 0;
  const now = Date.now() / 1000;
  const daysUntilExpiry = Math.ceil((premiumExpiry - now) / 86400);
  const showExpirationBanner = isAuthenticated && isPremium && !isBannerDismissed && daysUntilExpiry >= 0 && daysUntilExpiry <= 7;

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (profileRef.current && !profileRef.current.contains(event.target as Node)) {
        setProfileOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleLogout = async () => {
    if (isLoggingOut) return;
    setProfileOpen(false);
    setLoggingOut(true);
    try {
      await Promise.allSettled([
        api.post('/auth/logout'),
        import('../lib/firebase').then(({ logoutUser }) => logoutUser()),
      ]);
      setUser(null);
      navigate('/login');
    } catch (e) {
      console.error('Logout failed', e);
    } finally {
      setLoggingOut(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#0f131f] text-gray-300 dark:text-gray-300 font-sans overflow-x-hidden selection:bg-cyan-500/30 selection:text-cyan-200">
      <ParticlesBackground />

      {isLoggingOut && (
        <div
          role="status"
          aria-live="polite"
          aria-busy="true"
          className="fixed inset-0 z-[100] bg-[#070b14]/75 backdrop-blur-md flex items-center justify-center p-4 transition-opacity duration-200"
        >
          <div className="w-full max-w-sm rounded-2xl bg-[#111622]/90 border border-[#3cd7ff]/30 shadow-[0_0_50px_rgba(60,215,255,0.2)] p-8 flex flex-col items-center text-center gap-5">
            <div className="relative flex items-center justify-center w-16 h-16">
              <div className="absolute inset-0 rounded-full border-2 border-[#3cd7ff]/20"></div>
              <div className="absolute inset-0 rounded-full border-2 border-t-[#3cd7ff] border-r-[#00e676] border-b-transparent border-l-transparent animate-spin"></div>
              <div className="w-3 h-3 rounded-full bg-[#3cd7ff] animate-pulse shadow-[0_0_12px_rgba(60,215,255,0.8)]"></div>
            </div>
            <div className="space-y-1.5">
              <h2 className="text-lg font-bold text-white tracking-tight">
                Logging you out...
              </h2>
              <p className="text-xs text-gray-400 leading-relaxed">
                Closing your session securely.
              </p>
            </div>
          </div>
        </div>
      )}
      
      <div className="relative z-10 flex flex-col min-h-screen">
        
        {/* Navbar */}
        <nav className="border-b border-white/5 bg-[#131620]/80 backdrop-blur-md sticky top-0 z-50">
          <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
            <div className="flex items-center gap-8">
              <Link to={showAuthenticatedUI ? "/dashboard" : "/"} className="text-white font-bold tracking-widest text-lg flex items-center gap-2 hover:opacity-80 transition-opacity">
                <img src="/favicon.svg" alt="Metaverse Sherpa" width={32} height={32} className="w-8 h-8" />
                Metaverse Sherpa
              </Link>
              
              {/* Navigation links moved to bottom navbar */}
            </div>
            
            <div className="flex items-center gap-4">
              {showAuthenticatedUI ? (
                <div className="relative" ref={profileRef}>
                  <div className="flex items-center gap-4 cursor-pointer">
                    <Link to="/help" aria-label="Help and Documentation" className="text-gray-400 hover:text-white transition-colors">
                      <HelpCircleIcon size={20} />
                    </Link>
                    <button
                      type="button"
                      aria-label="Open account menu"
                      aria-haspopup="menu"
                      aria-expanded={profileOpen}
                      onClick={() => setProfileOpen(!profileOpen)}
                      className="flex items-center justify-center relative"
                    >
                      {displayUser?.avatar_url ? (
                        <img src={displayUser.avatar_url} alt="Profile" width={32} height={32} className="w-8 h-8 rounded-full border border-white/20 object-cover" />
                      ) : (
                        <div className="w-8 h-8 rounded-full bg-green-500/20 text-green-400 flex items-center justify-center text-xs font-bold uppercase overflow-hidden border border-white/20">
                          {displayUser?.full_name ? displayUser.full_name.charAt(0) : displayUser?.email?.charAt(0) || 'U'}
                        </div>
                      )}
                      {isPremium && (
                        <div className="absolute -bottom-1 -right-1 bg-yellow-500 rounded-full w-3.5 h-3.5 flex items-center justify-center text-[8px] border-[1.5px] border-[#1f2028] shadow-sm" aria-hidden="true">
                          💎
                        </div>
                      )}
                    </button>
                  </div>
                  
                  {/* Dropdown Menu */}
                  {profileOpen && (
                    <div className="absolute right-0 mt-2 w-48 bg-[#1f2028] border border-white/10 rounded-xl shadow-2xl py-1 z-50 animate-in fade-in zoom-in-95 duration-200">
                      <Link to={isPremium ? "/portfolio" : "/premium"} onClick={() => setProfileOpen(false)} className="flex items-center gap-3 px-4 py-3 text-sm text-gray-300 hover:text-white hover:bg-white/5 transition-colors">
                        <BriefcaseIcon size={16} className="text-cyan-400" /> My Portfolio
                      </Link>
                      <Link to={isPremium ? "/recommendations" : "/premium"} onClick={() => setProfileOpen(false)} className="flex items-center gap-3 px-4 py-3 text-sm text-gray-300 hover:text-white hover:bg-white/5 transition-colors">
                        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="text-amber-400">
                          <path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z" />
                        </svg>
                        AI Picks
                      </Link>
                      {isPremium && displayUser?.ai_strategy_builder_enabled !== false && (
                        <Link to="/strategies/builder" onClick={() => setProfileOpen(false)} className="flex items-center gap-3 px-4 py-3 text-sm text-gray-300 hover:text-white hover:bg-white/5 transition-colors">
                        <TrendingUpIcon size={16} className="text-purple-400" /> Strategy Builder
                        </Link>
                      )}
                      <Link to="/referrals" onClick={() => setProfileOpen(false)} className="flex items-center gap-3 px-4 py-3 text-sm text-gray-300 hover:text-white hover:bg-white/5 transition-colors">
                        <UsersIcon size={16} className="text-emerald-400" /> Refer & Earn
                      </Link>
                      {(displayUser?.payments_count || 0) > 0 && (
                        <Link to="/my-payments" onClick={() => setProfileOpen(false)} className="flex items-center gap-3 px-4 py-3 text-sm text-gray-300 hover:text-white hover:bg-white/5 transition-colors">
                          <CreditCardIcon size={16} className="text-blue-400" /> My Payments
                        </Link>
                      )}
                      {displayUser?.is_admin && (
                        <Link to="/admin" onClick={() => setProfileOpen(false)} className="flex items-center gap-3 px-4 py-3 text-sm text-gray-300 hover:text-white hover:bg-white/5 transition-colors">
                          <ShieldAlertIcon size={16} className="text-purple-400" /> Admin
                        </Link>
                      )}
                      <div className="h-px bg-white/10 my-1"></div>
                      <button onClick={handleLogout} className="w-full flex items-center gap-3 px-4 py-3 text-sm text-gray-300 hover:text-white hover:bg-white/5 transition-colors text-left">
                        <PowerIcon size={16} className="text-rose-400" /> Logout
                      </button>
                    </div>
                  )}
                </div>
              ) : (
                location.pathname !== '/login' && (
                  <Link to="/login" className="bg-[#3cd7ff] hover:bg-white text-black px-4 py-1.5 rounded-lg font-bold text-xs shadow-[0_0_15px_rgba(60,215,255,0.3)] transition-all uppercase tracking-wider">
                    Login
                  </Link>
                  
                )
              )}
            </div>
          </div>
        </nav>

        {/* Main Content */}
        <main className={`flex-1 w-full max-w-7xl mx-auto flex flex-col ${showAuthenticatedUI ? 'p-4 pb-32 md:p-8 md:pb-32' : 'pb-12'}`}>
          <Outlet />
          
          {/* Financial Disclaimer Footer */}
          <footer className="mt-auto pt-24 pb-8 px-4 text-center">
            <div className="max-w-4xl mx-auto text-xs text-gray-300 leading-relaxed space-y-4">
              <nav aria-label="Footer navigation" className="flex flex-wrap items-center justify-center gap-x-6 gap-y-2 pb-4 border-b border-white/10 text-xs font-medium">
                <Link to="/strategies" className="hover:text-cyan-400 transition-colors">Strategies</Link>
                <Link to="/strategies/sherpa-velocity" className="hover:text-cyan-400 transition-colors">Sherpa Velocity</Link>
                <Link to="/pricing" className="hover:text-cyan-400 transition-colors">Pricing</Link>
                <Link to="/faq" className="hover:text-cyan-400 transition-colors">FAQ</Link>
                <Link to="/guides" className="hover:text-cyan-400 transition-colors">Guides</Link>
                <Link to="/tools/position-size-calculator" className="hover:text-cyan-400 transition-colors">Position Size Calculator</Link>
                <a href="https://metaversesherpa.io/privacy-policy.html" target="_blank" rel="noopener noreferrer" className="hover:text-cyan-400 transition-colors">Privacy Policy</a>
                <a href="https://metaversesherpa.io/risk-disclosure.html" target="_blank" rel="noopener noreferrer" className="hover:text-cyan-400 transition-colors">Risk Disclosure</a>
                <button type="button" onClick={openConsentBanner} className="hover:text-cyan-400 transition-colors underline">Analytics Preferences</button>
              </nav>
              <p className="text-gray-400">
                <strong>Disclaimer:</strong> Trading US stocks and equities involves a high degree of risk and may not be suitable for all investors. Past or simulated performance of any trading system or methodology is not necessarily indicative of future results.
              </p>
              <p className="text-gray-400">
                Metaverse Sherpa provides automated trading tools and AI portfolio analytics for informational and educational purposes only. We are not registered financial advisors. By using this platform, you acknowledge that you are solely responsible for your own investment decisions and any resulting financial losses.
              </p>
              <p className="text-gray-400">
                © {new Date().getFullYear()} Metaverse Sherpa. All rights reserved.
              </p>
            </div>
          </footer>
        </main>

        {showExpirationBanner && (
          <div className="fixed bottom-0 left-0 right-0 md:bottom-24 md:left-1/2 md:-translate-x-1/2 md:right-auto z-40 px-4 pb-[80px] md:pb-0 pointer-events-none w-full max-w-lg">
            <div className="bg-gradient-to-r from-yellow-500 to-yellow-400 rounded-xl p-3 shadow-[0_0_20px_rgba(234,179,8,0.4)] flex items-center justify-between gap-4 pointer-events-auto text-black">
              <div className="flex items-center gap-3">
                <CrownIcon size={20} className="text-black shrink-0" />
                <div className="text-xs sm:text-sm font-medium">
                  Your Premium subscription expires in {daysUntilExpiry} day{daysUntilExpiry !== 1 ? 's' : ''}. 
                  <Link to="/premium" className="ml-1 underline font-bold hover:text-white transition-colors">
                    Renew now
                  </Link>
                </div>
              </div>
              <button type="button" aria-label="Dismiss expiration banner" onClick={handleDismissBanner} className="text-black hover:text-white transition-colors shrink-0 p-1">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
              </button>
            </div>
          </div>
        )}

        {/* Unified Bottom Navbar */}
        {showAuthenticatedUI && (
          <div className="fixed bottom-0 left-0 right-0 md:bottom-6 md:left-1/2 md:-translate-x-1/2 md:right-auto bg-[#131620]/95 md:bg-[#1f2028]/95 backdrop-blur-xl border-t md:border border-white/10 z-50 px-1 sm:px-2 py-1.5 md:py-2 flex items-center justify-around md:justify-center gap-0.5 md:gap-2 pb-safe md:rounded-2xl shadow-2xl max-w-full">
            <Link to="/dashboard" className={`flex-1 md:flex-none min-w-0 flex flex-col md:flex-row items-center justify-center gap-1 md:gap-2 px-1 md:px-4 py-1.5 md:py-2 rounded-lg transition-colors ${location.pathname === '/dashboard' ? 'text-cyan-400 md:bg-white/10 md:text-white' : 'text-gray-500 hover:text-gray-300 md:text-gray-400 md:hover:text-white md:hover:bg-white/5'}`}>
              <LayoutDashboardIcon size={18} className="md:w-4 md:h-4 shrink-0" />
              <span className="text-[9.5px] sm:text-[10px] md:text-sm font-medium whitespace-nowrap truncate max-w-full">Dashboard</span>
            </Link>
            {isPremium && (
              <Link to="/portfolio" className={`hidden md:flex md:flex-none flex-col md:flex-row items-center justify-center gap-1 md:gap-2 px-1 md:px-4 py-1.5 md:py-2 rounded-lg transition-colors ${location.pathname === '/portfolio' ? 'text-cyan-400 md:bg-white/10 md:text-white' : 'text-gray-500 hover:text-gray-300 md:text-gray-400 md:hover:text-white md:hover:bg-white/5'}`}>
                <BriefcaseIcon size={18} className="md:w-4 md:h-4 shrink-0" />
                <span className="text-[9.5px] sm:text-[10px] md:text-sm font-medium whitespace-nowrap">Portfolio</span>
              </Link>
            )}
            {showAdvancedTabs && (
              <Link to="/trades" className={`flex-1 md:flex-none min-w-0 flex flex-col md:flex-row items-center justify-center gap-1 md:gap-2 px-1 md:px-4 py-1.5 md:py-2 rounded-lg transition-colors ${location.pathname === '/trades' ? 'text-cyan-400 md:bg-white/10 md:text-white' : 'text-gray-500 hover:text-gray-300 md:text-gray-400 md:hover:text-white md:hover:bg-white/5'}`}>
                <TrendingUpIcon size={18} className="md:w-4 md:h-4 shrink-0" />
                <span className="text-[9.5px] sm:text-[10px] md:text-sm font-medium whitespace-nowrap truncate max-w-full">Trades</span>
              </Link>
            )}
            {isPremium && (
              <Link to="/recommendations" className={`flex-1 md:flex-none min-w-0 flex flex-col md:flex-row items-center justify-center gap-1 md:gap-2 px-1 md:px-4 py-1.5 md:py-2 rounded-lg transition-colors ${location.pathname === '/recommendations' ? 'text-cyan-400 md:bg-white/10 md:text-white' : 'text-gray-500 hover:text-gray-300 md:text-gray-400 md:hover:text-white md:hover:bg-white/5'}`}>
                <SparklesIcon size={18} className="md:w-4 md:h-4 shrink-0" />
                <span className="text-[9.5px] sm:text-[10px] md:text-sm font-medium whitespace-nowrap truncate max-w-full">AI Picks</span>
              </Link>
            )}
            {showAdvancedTabs && (
              <Link to="/signals" className={`flex-1 md:flex-none min-w-0 flex flex-col md:flex-row items-center justify-center gap-1 md:gap-2 px-1 md:px-4 py-1.5 md:py-2 rounded-lg transition-colors ${location.pathname === '/signals' ? 'text-cyan-400 md:bg-white/10 md:text-white' : 'text-gray-500 hover:text-gray-300 md:text-gray-400 md:hover:text-white md:hover:bg-white/5'}`}>
                <ActivityIcon size={18} className="md:w-4 md:h-4 shrink-0" />
                <span className="text-[9.5px] sm:text-[10px] md:text-sm font-medium whitespace-nowrap truncate max-w-full">Signals</span>
              </Link>
            )}

            {!isPremium && (
              <Link to="/premium" className={`flex-1 md:flex-none min-w-0 flex flex-col md:flex-row items-center justify-center gap-1 md:gap-2 px-1 md:px-4 py-1.5 md:py-2 rounded-lg transition-colors ${location.pathname === '/premium' ? 'text-yellow-500 md:bg-yellow-500/20' : 'text-gray-500 hover:text-yellow-500 md:text-gray-400 md:hover:bg-white/5'}`}>
                <CrownIcon size={18} className="md:w-4 md:h-4 shrink-0" />
                <span className="text-[9.5px] sm:text-[10px] md:text-sm font-medium whitespace-nowrap truncate max-w-full">Premium</span>
              </Link>
            )}
            {!showAdvancedTabs && (
              <Link to="/strategies" className={`flex-1 md:flex-none min-w-0 flex flex-col md:flex-row items-center justify-center gap-1 md:gap-2 px-1 md:px-4 py-1.5 md:py-2 rounded-lg transition-colors ${location.pathname === '/strategies' ? 'text-cyan-400 md:bg-white/10 md:text-white' : 'text-gray-500 hover:text-gray-300 md:text-gray-400 md:hover:text-white md:hover:bg-white/5'}`}>
                <BookOpenIcon size={18} className="md:w-4 md:h-4 shrink-0" />
                <span className="text-[9.5px] sm:text-[10px] md:text-sm font-medium whitespace-nowrap truncate max-w-full">Strategies</span>
              </Link>
            )}
            {displayUser?.is_admin && (
              <Link to="/admin" className={`flex-1 md:flex-none min-w-0 flex flex-col md:flex-row items-center justify-center gap-1 md:gap-2 px-1 md:px-4 py-1.5 md:py-2 rounded-lg transition-colors ${location.pathname === '/admin' ? 'text-purple-400 md:bg-purple-400/20' : 'text-gray-500 hover:text-purple-400 md:text-gray-400 md:hover:bg-white/5'}`}>
                <ShieldAlertIcon size={18} className="md:w-4 md:h-4 shrink-0" />
                <span className="text-[9.5px] sm:text-[10px] md:text-sm font-medium whitespace-nowrap truncate max-w-full">Admin</span>
              </Link>
            )}
            <Link to="/settings" className={`flex-1 md:flex-none min-w-0 flex flex-col md:flex-row items-center justify-center gap-1 md:gap-2 px-1 md:px-4 py-1.5 md:py-2 rounded-lg transition-colors ${location.pathname === '/settings' ? 'text-cyan-400 md:bg-white/10 md:text-white' : 'text-gray-500 hover:text-gray-300 md:text-gray-400 md:hover:text-white md:hover:bg-white/5'}`}>
              <SettingsIcon size={18} className="md:w-4 md:h-4 shrink-0" />
              <span className="text-[9.5px] sm:text-[10px] md:text-sm font-medium whitespace-nowrap truncate max-w-full">Settings</span>
            </Link>
          </div>
        )}

      </div>
    </div>
  );
};

export default Layout;
