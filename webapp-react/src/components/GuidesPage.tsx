import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import api from '../lib/api';
import { useRouteMeta } from '../hooks/useRouteMeta';
import { trackEvent, setEntryGuideSlug } from '../lib/analytics';

interface GuideSection {
  heading: string;
  body: string;
}

interface GuideFaq {
  q: string;
  a: string;
}

interface GuideSummary {
  slug: string;
  title: string;
  meta_description: string;
  published: string;
  updated: string;
  read_time: string;
  category: string;
  summary: string;
}

interface GuideDetail extends GuideSummary {
  sections: GuideSection[];
  faqs?: GuideFaq[];
}

export const GuidesIndexPage: React.FC = () => {
  const [guides, setGuides] = useState<GuideSummary[]>([]);

  useRouteMeta({
    title: 'Automated Stock Trading Bot Guides & Research | Metaverse Sherpa',
    description:
      'In-depth engineering and strategy guides on automated US stock trading bots, Alpaca API setup, systematic pullback strategies, and AI portfolio audits.',
    path: '/guides',
  });

  useEffect(() => {
    api
      .get('/guides')
      .then((res) => {
        if (Array.isArray(res.data?.guides)) setGuides(res.data.guides);
      })
      .catch(() => {});
  }, []);

  return (
    <div className="flex-1 w-full max-w-5xl mx-auto px-4 md:px-8 py-10 space-y-8">
      <div className="space-y-3 max-w-3xl">
        <span className="text-xs font-bold uppercase tracking-widest text-cyan-400">Quantitative Research &amp; Guides</span>
        <h1 className="text-3xl md:text-4xl font-bold text-white">Automated Stock Trading Bot Guides</h1>
        <p className="text-gray-300 text-base">
          Practical architecture, Alpaca Securities brokerage setup, systematic pullback strategy rules, and AI portfolio auditing for US equities traders.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {guides.map((g) => (
          <Link
            key={g.slug}
            to={`/guides/${g.slug}`}
            className="bg-[#1b1f2c]/70 border border-white/10 hover:border-cyan-400/50 rounded-2xl p-6 flex flex-col justify-between transition-colors"
          >
            <div className="space-y-3">
              <div className="flex items-center justify-between text-xs text-cyan-400 font-semibold uppercase tracking-wider">
                <span>{g.category}</span>
                <span className="text-gray-400">{g.read_time}</span>
              </div>
              <h2 className="text-xl font-bold text-white leading-snug">{g.title}</h2>
              <p className="text-sm text-gray-300 leading-relaxed">{g.summary}</p>
            </div>
            <span className="mt-6 text-sm font-bold text-cyan-400">Read full guide &rarr;</span>
          </Link>
        ))}
      </div>
    </div>
  );
};

export const GuideDetailPage: React.FC = () => {
  const { slug } = useParams<{ slug: string }>();
  const [guide, setGuide] = useState<GuideDetail | null>(null);
  const [notFound, setNotFound] = useState(false);

  useRouteMeta({
    title: guide ? `${guide.title} | Metaverse Sherpa` : 'Automated Trading Guide | Metaverse Sherpa',
    description:
      guide?.meta_description ||
      'In-depth guide on automated US stock trading bots, Alpaca Securities integration, and AI portfolio audits.',
    path: slug ? `/guides/${slug}` : '/guides',
  });

  useEffect(() => {
    if (!slug) return;
    setEntryGuideSlug(slug);
    api
      .get(`/guides/${slug}`)
      .then((res) => {
        if (res.data?.guide) {
          setGuide(res.data.guide);
          trackEvent('view_guide', { guide_slug: slug, guide_category: res.data.guide.category });
        } else {
          setNotFound(true);
        }
      })
      .catch(() => setNotFound(true));
  }, [slug]);

  if (notFound) {
    return (
      <div className="flex-1 max-w-3xl mx-auto px-4 py-16 text-center space-y-4">
        <h1 className="text-2xl font-bold text-white">Guide Not Found</h1>
        <Link to="/guides" className="text-cyan-400 hover:underline">
          &larr; Back to All Guides
        </Link>
      </div>
    );
  }

  if (!guide) {
    return (
      <div className="flex-1 flex items-center justify-center min-h-[40vh]">
        <div className="w-8 h-8 border-2 border-cyan-400 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  const canonical = `https://bot.metaversesherpa.io/guides/${guide.slug}`;
  const articleSchema = {
    '@context': 'https://schema.org',
    '@type': 'Article',
    headline: guide.title,
    description: guide.meta_description,
    datePublished: guide.published,
    dateModified: guide.updated,
    author: { '@type': 'Person', name: 'John Giles' },
    publisher: { '@type': 'Organization', name: 'Metaverse Sherpa', url: 'https://metaversesherpa.io' },
    mainEntityOfPage: canonical,
  };

  return (
    <article className="flex-1 w-full max-w-3xl mx-auto px-4 md:px-8 py-10 space-y-8">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(articleSchema) }} />

      <div className="space-y-3">
        <Link to="/guides" className="text-sm text-cyan-400 hover:underline inline-block">
          &larr; All Automated Trading Guides
        </Link>
        <div className="flex items-center gap-3 text-xs text-gray-300 uppercase tracking-wider">
          <span className="text-cyan-400 font-bold">{guide.category}</span>
          <span>•</span>
          <span>{guide.read_time}</span>
          <span>•</span>
          <span>Updated {guide.updated}</span>
        </div>
        <h1 className="text-3xl md:text-4xl font-bold text-white leading-tight">{guide.title}</h1>
        <p className="text-base md:text-lg text-gray-300 leading-relaxed">{guide.summary}</p>
      </div>

      <div className="space-y-6">
        {guide.sections.map((sec, idx) => (
          <section key={idx} className="bg-[#1b1f2c]/60 border border-white/10 rounded-2xl p-6 space-y-3">
            <h2 className="text-xl font-bold text-white">{sec.heading}</h2>
            <p className="text-gray-300 text-sm md:text-base leading-relaxed">{sec.body}</p>
          </section>
        ))}
      </div>

      {guide.faqs && guide.faqs.length > 0 && (
        <section className="space-y-4">
          <h2 className="text-2xl font-bold text-white">Frequently Asked Questions</h2>
          <div className="space-y-3">
            {guide.faqs.map((f, idx) => (
              <div key={idx} className="bg-[#1b1f2c]/60 border border-white/10 rounded-xl p-5 space-y-2">
                <h3 className="font-bold text-white text-base">{f.q}</h3>
                <p className="text-gray-300 text-sm leading-relaxed">{f.a}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      <div className="bg-gradient-to-r from-cyan-500/10 to-blue-500/10 border border-cyan-400/30 rounded-2xl p-6 flex flex-col sm:flex-row items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white">Put Sherpa Velocity to Work on Alpaca</h2>
          <p className="text-sm text-gray-300">Inspect live forward-tested stats or start receiving Free US equities signals today.</p>
        </div>
        <div className="flex gap-3 shrink-0">
          <Link
            to="/strategies/sherpa-velocity"
            className="px-4 py-2.5 rounded-xl border border-white/25 text-white text-sm font-semibold hover:bg-white/10"
          >
            View Strategy
          </Link>
          <Link
            to="/login"
            onClick={() => trackEvent('cta_click', { cta_name: 'guide_start_free', guide_slug: guide.slug })}
            className="px-5 py-2.5 rounded-xl bg-[#3cd7ff] hover:bg-white text-[#0f131f] text-sm font-bold"
          >
            Start Free
          </Link>
        </div>
      </div>
    </article>
  );
};
