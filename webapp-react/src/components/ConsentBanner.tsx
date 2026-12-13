import React, { useEffect, useState } from 'react';
import { getConsentState, setConsentState } from '../lib/analytics';

export const OPEN_CONSENT_EVENT = 'ms:open-consent-banner';

export function openConsentBanner() {
  window.dispatchEvent(new CustomEvent(OPEN_CONSENT_EVENT));
}

const ConsentBanner: React.FC = () => {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    if (getConsentState() === 'unset') {
      setVisible(true);
    }
    const handler = () => setVisible(true);
    window.addEventListener(OPEN_CONSENT_EVENT, handler);
    return () => window.removeEventListener(OPEN_CONSENT_EVENT, handler);
  }, []);

  if (!visible) return null;

  const handleChoice = (choice: 'granted' | 'denied') => {
    setConsentState(choice);
    setVisible(false);
  };

  return (
    <div
      role="dialog"
      aria-label="Analytics and Cookie Preferences"
      className="fixed bottom-4 left-4 right-4 md:left-auto md:right-6 md:max-w-md z-[60] bg-[#131620]/95 backdrop-blur-xl border border-white/15 rounded-2xl p-5 shadow-2xl text-left"
    >
      <p className="text-sm font-bold text-white mb-1">Privacy &amp; Analytics Preferences</p>
      <p className="text-xs text-gray-300 leading-relaxed mb-4">
        We use privacy-respecting Google Analytics (Consent Mode v2) to measure page speed and improve our automated trading tools. Analytics is off by default until you opt in.{' '}
        <a
          href="https://metaversesherpa.io/privacy-policy.html"
          target="_blank"
          rel="noopener noreferrer"
          className="text-cyan-400 underline hover:text-white"
        >
          Privacy Policy
        </a>
      </p>
      <div className="flex flex-wrap gap-2 justify-end">
        <button
          type="button"
          onClick={() => handleChoice('denied')}
          className="px-4 py-2 rounded-lg border border-white/20 text-xs font-semibold text-gray-200 hover:bg-white/10 transition-colors"
        >
          Essential Only
        </button>
        <button
          type="button"
          onClick={() => handleChoice('granted')}
          className="px-4 py-2 rounded-lg bg-[#3cd7ff] hover:bg-white text-[#0f131f] text-xs font-bold transition-colors"
        >
          Accept Analytics
        </button>
      </div>
    </div>
  );
};

export default ConsentBanner;
