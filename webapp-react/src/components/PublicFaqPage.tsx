import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../lib/api';
import { useRouteMeta } from '../hooks/useRouteMeta';
import { trackEvent } from '../lib/analytics';

interface FaqItem {
  id: number;
  question: string;
  answer: string;
  url?: string | null;
}

const FALLBACK_FAQS: FaqItem[] = [
  {
    id: 1,
    question: 'How does the Metaverse Sherpa automated stock trading bot work?',
    answer:
      'Metaverse Sherpa scans megacap US equities daily using the Sherpa Velocity Pullback strategy (EMA 200, SuperTrend, and 4-period RSI) and automatically executes bracket orders with pre-set stop-losses and take-profits via your Alpaca Securities API.',
  },
  {
    id: 2,
    question: 'How much does Metaverse Sherpa cost?',
    answer:
      'Free Access is $0/month and includes live US equities entry signals via Telegram and Email. Premium Terminal is $20.00/month and unlocks automated Alpaca API trade execution, full exit parameters, AI Portfolio Audits, and nightly market scans.',
  },
  {
    id: 3,
    question: 'Are my funds held by Metaverse Sherpa?',
    answer:
      'No. Metaverse Sherpa is non-custodial. Your funds stay in your own Alpaca Securities brokerage account, and your API keys are encrypted at rest with symmetric Fernet encryption.',
  },
];

const PublicFaqPage: React.FC = () => {
  const [faqs, setFaqs] = useState<FaqItem[]>(FALLBACK_FAQS);
  const [openId, setOpenId] = useState<number | null>(1);

  useRouteMeta({
    title: 'Frequently Asked Questions — Automated Stock Trading Bot | Metaverse Sherpa',
    description:
      'Answers to common questions about Metaverse Sherpa automated US stock trading bots, Alpaca API security, Sherpa Velocity Pullback, and $20/mo Premium pricing.',
    path: '/faq',
  });

  useEffect(() => {
    api
      .get('/faq')
      .then((res) => {
        if (Array.isArray(res.data?.faqs) && res.data.faqs.length > 0) {
          setFaqs(res.data.faqs);
          setOpenId(res.data.faqs[0].id);
        }
      })
      .catch(() => {});
  }, []);

  const faqSchema = {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: faqs.map((f) => ({
      '@type': 'Question',
      name: f.question,
      acceptedAnswer: {
        '@type': 'Answer',
        text: f.answer,
      },
    })),
  };

  return (
    <div className="flex-1 w-full max-w-4xl mx-auto px-4 md:px-8 py-10 space-y-8">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(faqSchema) }} />

      <div className="space-y-3">
        <span className="text-xs font-bold uppercase tracking-widest text-cyan-400">Knowledge Base</span>
        <h1 className="text-3xl md:text-4xl font-bold text-white">Frequently Asked Questions</h1>
        <p className="text-gray-300 text-base">
          Everything you need to know about automated US equities trading with Alpaca Securities, risk management, and pricing.
        </p>
      </div>

      <div className="space-y-3">
        {faqs.map((faq) => {
          const isOpen = openId === faq.id;
          return (
            <div key={faq.id} className="bg-[#1b1f2c]/70 border border-white/10 rounded-xl overflow-hidden">
              <button
                type="button"
                aria-expanded={isOpen}
                onClick={() => {
                  const next = isOpen ? null : faq.id;
                  setOpenId(next);
                  if (next !== null) {
                    trackEvent('faq_expand', { faq_id: faq.id, faq_question: faq.question.slice(0, 80) });
                  }
                }}
                className="w-full text-left px-6 py-4 flex items-center justify-between gap-4 hover:bg-white/5 transition-colors"
              >
                <span className="font-semibold text-white text-base">{faq.question}</span>
                <span className="text-cyan-400 font-mono text-lg shrink-0" aria-hidden="true">
                  {isOpen ? '−' : '+'}
                </span>
              </button>
              {isOpen && (
                <div className="px-6 pb-5 pt-1 text-gray-300 text-sm leading-relaxed border-t border-white/5 space-y-2">
                  <p className="whitespace-pre-line">{faq.answer}</p>
                  {faq.url && (
                    <a
                      href={faq.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-block text-cyan-400 hover:underline text-xs font-semibold"
                    >
                      Learn more &rarr;
                    </a>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      <div className="bg-[#1b1f2c]/60 border border-cyan-500/20 rounded-2xl p-6 flex flex-col sm:flex-row items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white">Ready to automate your US equities strategy?</h2>
          <p className="text-sm text-gray-300">Start with Free Signals or explore our in-depth trading bot guides.</p>
        </div>
        <div className="flex gap-3 shrink-0">
          <Link
            to="/guides"
            className="px-4 py-2.5 rounded-xl border border-white/20 text-white text-sm font-semibold hover:bg-white/10 transition-colors"
          >
            Read Guides
          </Link>
          <Link
            to="/login"
            onClick={() => trackEvent('cta_click', { cta_name: 'faq_get_started' })}
            className="px-5 py-2.5 rounded-xl bg-[#3cd7ff] hover:bg-white text-[#0f131f] text-sm font-bold transition-colors"
          >
            Start Free
          </Link>
        </div>
      </div>
    </div>
  );
};

export default PublicFaqPage;
