import React, { useState, useEffect } from 'react';
import { Users, ShieldAlert, Activity, Search, Loader2, MessageCircleQuestion, Plus, Edit, Trash2, FileText, CreditCard, Copy, ArrowUp, ArrowDown, ArrowUpDown } from 'lucide-react';
import api from '../lib/api';
import { Link } from 'react-router-dom';
import { useAuthStore } from '../store/useStore';
import { useToast } from './Toast';

const formatLastLogin = (isoStr?: string | null) => {
  if (!isoStr) return null;
  const date = new Date(isoStr);
  if (isNaN(date.getTime())) return null;
  const diffSec = Math.floor((Date.now() - date.getTime()) / 1000);
  if (diffSec < 60) return 'Just now';
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  if (diffSec < 7 * 86400) return `${Math.floor(diffSec / 86400)}d ago`;
  return date.toISOString().slice(0, 10);
};

const formatLoginTooltip = (label: string, isoStr?: string | null) => {
  if (!isoStr) return `${label}: Never`;
  const date = new Date(isoStr);
  if (isNaN(date.getTime())) return `${label}: Never`;
  return `${label}: ${date.toLocaleString()}`;
};

const AdminPage: React.FC = () => {
  const { user, setUser } = useAuthStore();
  const { showToast } = useToast();
  const [users, setUsers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'users' | 'faqs' | 'docs' | 'config'>('users');
  
  const [faqs, setFaqs] = useState<any[]>([]);
  const [loadingFaqs, setLoadingFaqs] = useState(false);
  const [editingFaq, setEditingFaq] = useState<any>(null);

  const [docs, setDocs] = useState<any[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(false);
  const [editingDoc, setEditingDoc] = useState<any>(null);

  const [editingUser, setEditingUser] = useState<any>(null);
  const [paymentsUser, setPaymentsUser] = useState<any>(null);
  const [userPayments, setUserPayments] = useState<any[]>([]);
  const [loadingPayments, setLoadingPayments] = useState(false);
  const [aiBuilderEnabled, setAiBuilderEnabled] = useState(true);
  const [sortConfig, setSortConfig] = useState<{
    key: 'email' | 'referrer' | 'telegram' | 'plan' | 'joined' | 'web_login' | 'tg_login' | null;
    direction: 'asc' | 'desc';
  }>({ key: null, direction: 'desc' });

  const handleSort = (key: 'email' | 'referrer' | 'telegram' | 'plan' | 'joined' | 'web_login' | 'tg_login') => {
    const defaultDir: 'asc' | 'desc' = (key === 'joined' || key === 'web_login' || key === 'tg_login' || key === 'plan') ? 'desc' : 'asc';
    setSortConfig((prev) => {
      if (prev.key !== key) {
        return { key, direction: defaultDir };
      }
      if (prev.direction === defaultDir) {
        return { key, direction: defaultDir === 'desc' ? 'asc' : 'desc' };
      }
      return { key: null, direction: 'desc' };
    });
  };

  const fetchConfig = async () => {
    try {
      const res = await api.get('/admin/config');
      setAiBuilderEnabled(res.data.ai_strategy_builder_enabled !== false);
    } catch (e) {
      console.error('Failed to fetch config', e);
    }
  };

  const handleSaveUserPremium = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingUser) return;
    try {
      const targetId = editingUser.id || ('tg-' + editingUser.telegram_chat_id);
      await api.put(`/admin/users/${targetId}/premium`, {
        premium_expiry: editingUser.new_premium_expiry
      });
      setEditingUser(null);
      fetchUsers();
    } catch (error) {
      console.error('Failed to update premium expiry', error);
      alert('Failed to update premium expiry');
    }
  };

  const hierarchicalUsers = React.useMemo(() => {
    const getId = (u: any) => u.id || ('tg-' + u.telegram_chat_id);
    const userMap = new Map();
    users.forEach(u => userMap.set(getId(u), u));

    const childrenMap = new Map();
    users.forEach(u => {
      // referred_by can be an id or a tg chat id.
      // In the database query, referred_by is the raw DB value which could be either an ID or tg chat id.
      // We will just try both possibilities or match directly.
      const parentId = u.referred_by;
      if (parentId) {
        // we'll try to match parentId directly or 'tg-'+parentId
        let mappedParentId = parentId;
        if (!userMap.has(parentId) && userMap.has('tg-' + parentId)) {
          mappedParentId = 'tg-' + parentId;
        }
        if (!childrenMap.has(mappedParentId)) childrenMap.set(mappedParentId, []);
        childrenMap.get(mappedParentId).push(u);
      }
    });

    const flatList: any[] = [];
    const visited = new Set();

    const addNode = (u: any, depth: number) => {
      const uid = getId(u);
      if (visited.has(uid)) return;
      visited.add(uid);
      flatList.push({ ...u, depth });
      const children = childrenMap.get(uid) || [];
      children.forEach((child: any) => addNode(child, depth + 1));
    };

    const roots = users.filter(u => {
      const parentId = u.referred_by;
      if (!parentId) return true;
      const mappedParentId = (!userMap.has(parentId) && userMap.has('tg-' + parentId)) ? ('tg-' + parentId) : parentId;
      return !userMap.has(mappedParentId);
    });
    
    roots.forEach(u => addNode(u, 0));
    users.forEach(u => addNode(u, 0));

    return flatList;
  }, [users]);

  const displayedUsers = React.useMemo(() => {
    if (!sortConfig.key) return hierarchicalUsers;

    const dir = sortConfig.direction === 'asc' ? 1 : -1;
    const key = sortConfig.key;

    const getVal = (u: any): { empty: boolean; value: string | number } => {
      switch (key) {
        case 'email': {
          const v = (u.email || u.full_name || '').toLowerCase();
          return { empty: !v, value: v };
        }
        case 'referrer': {
          const v = (u.referrer_email || '').toLowerCase();
          return { empty: !v, value: v };
        }
        case 'telegram': {
          const v = (u.telegram_username || (u.telegram_chat_id ? String(u.telegram_chat_id) : '')).toLowerCase();
          return { empty: !v, value: v };
        }
        case 'plan': {
          const score = u.is_premium ? (u.premium_expiry || Number.MAX_SAFE_INTEGER) : 0;
          return { empty: false, value: score };
        }
        case 'joined': {
          const ts = u.joined ? Date.parse(u.joined) : 0;
          return { empty: !ts || isNaN(ts), value: ts || 0 };
        }
        case 'web_login': {
          const ts = u.last_web_login ? Date.parse(u.last_web_login) : 0;
          return { empty: !ts || isNaN(ts), value: ts || 0 };
        }
        case 'tg_login': {
          const ts = u.last_tg_login ? Date.parse(u.last_tg_login) : 0;
          return { empty: !ts || isNaN(ts), value: ts || 0 };
        }
      }
    };

    return [...users]
      .sort((a, b) => {
        const av = getVal(a);
        const bv = getVal(b);
        if (av.empty && bv.empty) return 0;
        if (av.empty) return 1;
        if (bv.empty) return -1;
        if (typeof av.value === 'number' && typeof bv.value === 'number') {
          return (av.value - bv.value) * dir;
        }
        return String(av.value).localeCompare(String(bv.value)) * dir;
      })
      .map((u) => ({ ...u, depth: 0 }));
  }, [hierarchicalUsers, users, sortConfig]);

  const fetchUsers = async () => {
    try {
      const res = await api.get('/admin/users');
      setUsers(res.data?.users || []);
    } catch (e) {
      console.error('Failed to fetch admin users', e);
    } finally {
      setLoading(false);
    }
  };

  const fetchFaqs = async () => {
    setLoadingFaqs(true);
    try {
      const res = await api.get(`/faq?_t=${Date.now()}`);
      setFaqs(res.data?.faqs || []);
    } catch (e) {
      console.error('Failed to fetch FAQs', e);
    } finally {
      setLoadingFaqs(false);
    }
  };

  const fetchDocs = async () => {
    setLoadingDocs(true);
    try {
      const res = await api.get(`/docs?_t=${Date.now()}`);
      setDocs(res.data?.docs || []);
    } catch (e) {
      console.error('Failed to fetch Docs', e);
    } finally {
      setLoadingDocs(false);
    }
  };

  useEffect(() => {
    fetchUsers();
  }, []);

  useEffect(() => {
    if (activeTab === 'faqs' && faqs.length === 0) {
      fetchFaqs();
    }
    if (activeTab === 'docs' && docs.length === 0) {
      fetchDocs();
    }
    if (activeTab === 'config') {
      fetchConfig();
    }
  }, [activeTab]);

  const handleSaveFaq = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editingFaq.id) {
        await api.put(`/admin/faq/${editingFaq.id}`, editingFaq);
      } else {
        await api.post('/admin/faq', editingFaq);
      }
      setEditingFaq(null);
      fetchFaqs();
    } catch (e) {
      console.error('Failed to save FAQ', e);
      alert('Failed to save FAQ');
    }
  };

  const handleDeleteFaq = async (id: number) => {
    if (!confirm('Are you sure you want to delete this FAQ?')) return;
    try {
      await api.delete(`/admin/faq/${id}`);
      setFaqs((prev) => prev.filter((f) => f.id !== id));
      fetchFaqs();
    } catch (e) {
      console.error('Failed to delete FAQ', e);
      alert('Failed to delete FAQ');
    }
  };

  const handleSaveDoc = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editingDoc.id) {
        await api.put(`/admin/docs/${editingDoc.id}`, editingDoc);
      } else {
        await api.post('/admin/docs', editingDoc);
      }
      setEditingDoc(null);
      fetchDocs();
    } catch (e) {
      console.error('Failed to save document', e);
      alert('Failed to save document');
    }
  };

  const handleDeleteDoc = async (id: number) => {
    if (!confirm('Are you sure you want to delete this Document?')) return;
    try {
      await api.delete(`/admin/docs/${id}`);
      setDocs((prev) => prev.filter((d) => d.id !== id));
      fetchDocs();
    } catch (e) {
      console.error('Failed to delete document', e);
      alert('Failed to delete document');
    }
  };

  return (
    <div className="flex-1 w-full max-w-7xl mx-auto space-y-8">
      
      <div className="flex items-center justify-between mb-8">
        <div>
          <h2 className="text-3xl font-bold text-[#f3f4f6]">Admin Dashboard</h2>
          <p className="text-gray-400 mt-2">Manage users and system configuration.</p>
        </div>
        <Link to="/logs" className="px-4 py-2 bg-white/5 hover:bg-white/10 text-white rounded-lg text-sm font-bold transition-colors flex items-center gap-2 border border-white/10">
          View Logs
        </Link>
      </div>

      <div className="flex border-b border-white/10 mb-8 space-x-8">
        <button
          onClick={() => setActiveTab('users')}
          className={`pb-4 text-sm font-bold uppercase tracking-widest transition-colors ${activeTab === 'users' ? 'text-cyan-400 border-b-2 border-cyan-400' : 'text-gray-500 hover:text-gray-300'}`}
        >
          Users
        </button>
        <button
          onClick={() => setActiveTab('faqs')}
          className={`pb-4 text-sm font-bold uppercase tracking-widest transition-colors ${activeTab === 'faqs' ? 'text-cyan-400 border-b-2 border-cyan-400' : 'text-gray-500 hover:text-gray-300'}`}
        >
          FAQs
        </button>
        <button
          onClick={() => setActiveTab('docs')}
          className={`pb-4 text-sm font-bold uppercase tracking-widest transition-colors ${activeTab === 'docs' ? 'text-cyan-400 border-b-2 border-cyan-400' : 'text-gray-500 hover:text-gray-300'}`}
        >
          Documents
        </button>
        <button
          onClick={() => setActiveTab('config')}
          className={`pb-4 text-sm font-bold uppercase tracking-widest transition-colors ${activeTab === 'config' ? 'text-cyan-400 border-b-2 border-cyan-400' : 'text-gray-500 hover:text-gray-300'}`}
        >
          System Config
        </button>
      </div>

      {activeTab === 'users' && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
            <div className="bg-[#1b1f2c]/70 backdrop-blur-xl border border-white/10 rounded-2xl p-6 shadow-lg">
              <div className="flex items-center gap-3 mb-2 text-cyan-400">
                <Users size={20} />
                <h3 className="text-sm font-bold uppercase tracking-widest">Total Users</h3>
              </div>
              <p className="text-3xl font-bold text-white">{loading ? '...' : users.length}</p>
            </div>
            
            <div className="bg-[#1b1f2c]/70 backdrop-blur-xl border border-white/10 rounded-2xl p-6 shadow-lg">
              <div className="flex items-center gap-3 mb-2 text-yellow-400">
                <ShieldAlert size={20} />
                <h3 className="text-sm font-bold uppercase tracking-widest">Premium Active</h3>
              </div>
              <p className="text-3xl font-bold text-white">{loading ? '...' : users.filter(u => u.is_premium).length}</p>
            </div>

            <div className="bg-[#1b1f2c]/70 backdrop-blur-xl border border-white/10 rounded-2xl p-6 shadow-lg">
              <div className="flex items-center gap-3 mb-2 text-emerald-400">
                <Activity size={20} />
                <h3 className="text-sm font-bold uppercase tracking-widest">System Load</h3>
              </div>
              <p className="text-3xl font-bold text-white">42%</p>
            </div>
          </div>

          <div className="bg-[#1b1f2c]/70 backdrop-blur-xl border border-white/10 rounded-2xl p-6 shadow-lg overflow-hidden">
            <div className="flex justify-between items-center mb-6">
              <h3 className="text-lg font-bold text-white">User Management</h3>
              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" size={16} />
                <input 
                  type="text" 
                  placeholder="Search users..." 
                  className="pl-10 pr-4 py-2 bg-[#131620] border border-white/10 rounded-xl text-sm text-white focus:outline-none focus:border-cyan-500 w-64"
                />
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-white/10">
                    {(
                      [
                        { key: 'email', label: 'Email' },
                        { key: 'referrer', label: 'Referred By' },
                        { key: 'telegram', label: 'Telegram' },
                        { key: 'plan', label: 'Plan' },
                      ] as const
                    ).map((col) => {
                      const active = sortConfig.key === col.key;
                      return (
                        <th
                          key={col.key}
                          aria-sort={active ? (sortConfig.direction === 'asc' ? 'ascending' : 'descending') : 'none'}
                          className="py-4 px-3 text-xs font-bold text-gray-400 uppercase tracking-widest whitespace-nowrap"
                        >
                          <button
                            type="button"
                            onClick={() => handleSort(col.key)}
                            className={`inline-flex items-center gap-1.5 uppercase tracking-widest transition-colors cursor-pointer select-none focus:outline-none focus-visible:ring-1 focus-visible:ring-cyan-400 rounded ${active ? 'text-cyan-400' : 'hover:text-white'}`}
                          >
                            {col.label}
                            {active ? (
                              sortConfig.direction === 'asc' ? <ArrowUp size={13} /> : <ArrowDown size={13} />
                            ) : (
                              <ArrowUpDown size={13} className="opacity-40" />
                            )}
                          </button>
                        </th>
                      );
                    })}
                    <th className="py-4 px-3 text-xs font-bold text-gray-400 uppercase tracking-widest whitespace-nowrap">Status</th>
                    {(
                      [
                        { key: 'joined', label: 'Joined' },
                        { key: 'web_login', label: 'Web Login' },
                        { key: 'tg_login', label: 'TG Login' },
                      ] as const
                    ).map((col) => {
                      const active = sortConfig.key === col.key;
                      return (
                        <th
                          key={col.key}
                          aria-sort={active ? (sortConfig.direction === 'asc' ? 'ascending' : 'descending') : 'none'}
                          className="py-4 px-3 text-xs font-bold text-gray-400 uppercase tracking-widest whitespace-nowrap"
                        >
                          <button
                            type="button"
                            onClick={() => handleSort(col.key)}
                            className={`inline-flex items-center gap-1.5 uppercase tracking-widest transition-colors cursor-pointer select-none focus:outline-none focus-visible:ring-1 focus-visible:ring-cyan-400 rounded ${active ? 'text-cyan-400' : 'hover:text-white'}`}
                          >
                            {col.label}
                            {active ? (
                              sortConfig.direction === 'asc' ? <ArrowUp size={13} /> : <ArrowDown size={13} />
                            ) : (
                              <ArrowUpDown size={13} className="opacity-40" />
                            )}
                          </button>
                        </th>
                      );
                    })}
                    <th className="py-4 px-3 text-xs font-bold text-gray-400 uppercase tracking-widest text-right whitespace-nowrap sticky right-0 bg-[#1b1f2c] shadow-[-8px_0_12px_-6px_rgba(0,0,0,0.5)]">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {loading ? (
                    <tr><td colSpan={9} className="py-8 text-center text-gray-500"><Loader2 className="animate-spin size-6 mx-auto" /></td></tr>
                  ) : (
                    displayedUsers.map(u => (
                      <tr key={u.id || ('tg-' + u.telegram_chat_id)} className="hover:bg-white/5 transition-colors">
                        <td className="py-4 px-3 text-sm text-white font-medium">
                          <div style={{ paddingLeft: `${u.depth * 1.5}rem` }} className="flex flex-col">
                            <span className="flex items-center gap-2">
                              {u.depth > 0 && <span className="text-gray-500 text-xs">↳</span>}
                              {u.email ? u.email : <span className="text-gray-500 italic">No Web Account</span>}
                            </span>
                            {u.full_name && <span className="text-xs text-gray-400 pl-[calc(1.5rem * ${u.depth})]">{u.full_name}</span>}
                          </div>
                        </td>
                        <td className="py-4 px-3 text-sm text-gray-400">{u.referrer_email || '-'}</td>
                        <td className="py-4 px-3 text-sm text-cyan-400 font-mono">
                          {u.telegram_username ? (
                            <a href={`https://t.me/${u.telegram_username.replace(/^@/, '')}`} target="_blank" rel="noopener noreferrer" className="hover:underline">
                              {u.telegram_username.startsWith('@') ? u.telegram_username : `@${u.telegram_username}`}
                            </a>
                          ) : (
                            u.telegram_chat_id ? String(u.telegram_chat_id) : <span className="text-gray-500 italic">None</span>
                          )}
                        </td>
                        <td className="py-4 px-3">
                          <div className="flex flex-col">
                            <button
                              type="button"
                              onClick={() => setEditingUser({ ...u, new_premium_expiry: u.premium_expiry || 0 })}
                              title="Click to edit or gift Premium"
                              className={`w-max px-2 py-1 rounded text-xs font-bold cursor-pointer transition-opacity hover:opacity-80 ${u.is_premium ? 'bg-yellow-500/20 text-yellow-500' : 'bg-gray-500/20 text-gray-300 hover:bg-cyan-500/20 hover:text-cyan-300'}`}
                            >
                              {u.is_premium ? 'Premium' : 'Free'}
                            </button>
                            {u.is_premium && u.premium_expiry > 0 && (
                              <span className="text-gray-500 text-xs mt-1">
                                Exp: {new Date(u.premium_expiry * 1000).toISOString().slice(0, 10)}
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="py-4 px-3">
                          <span className="flex items-center gap-2 text-sm text-emerald-400">
                            <div className="w-2 h-2 rounded-full bg-emerald-400"></div>
                            Active
                          </span>
                        </td>
                        <td className="py-4 px-3 text-sm text-gray-400 whitespace-nowrap">{u.joined?.slice(0, 10)}</td>
                        <td className="py-4 px-3 text-sm whitespace-nowrap" title={formatLoginTooltip('Web', u.last_web_login)}>
                          {u.last_web_login ? (
                            <span className="text-cyan-300">{formatLastLogin(u.last_web_login)}</span>
                          ) : (
                            <span className="text-gray-500">-</span>
                          )}
                        </td>
                        <td className="py-4 px-3 text-sm whitespace-nowrap" title={formatLoginTooltip('Telegram', u.last_tg_login)}>
                          {u.last_tg_login ? (
                            <span className="text-sky-300">{formatLastLogin(u.last_tg_login)}</span>
                          ) : (
                            <span className="text-gray-500">-</span>
                          )}
                        </td>
                        <td className="py-4 px-3 text-right sticky right-0 bg-[#1b1f2c] shadow-[-8px_0_12px_-6px_rgba(0,0,0,0.5)]">
                          <div className="flex items-center justify-end gap-3 whitespace-nowrap">
                          {u.payments_count > 0 && (
                            <button 
                              onClick={async () => {
                                setPaymentsUser(u);
                                setLoadingPayments(true);
                                try {
                                  const res = await api.get(`/admin/users/${u.id}/payments`);
                                  setUserPayments(res.data);
                                } catch (err) {
                                  console.error('Error fetching payments', err);
                                  setUserPayments([]);
                                }
                                setLoadingPayments(false);
                              }}
                              className="text-yellow-400 hover:text-yellow-300 text-sm font-bold transition-colors">
                              Payments ({u.payments_count})
                            </button>
                          )}
                          <button 
                            onClick={() => setEditingUser({ ...u, new_premium_expiry: u.premium_expiry || 0 })}
                            className="text-cyan-400 hover:text-cyan-300 text-sm font-bold transition-colors">
                            Edit / Gift
                          </button>
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {activeTab === 'faqs' && (
        <div className="bg-[#1b1f2c]/70 backdrop-blur-xl border border-white/10 rounded-2xl p-6 shadow-lg">
          <div className="flex justify-between items-center mb-6">
            <div className="flex items-center gap-3 text-white">
              <MessageCircleQuestion size={24} className="text-purple-400" />
              <h3 className="text-lg font-bold">FAQ Management</h3>
            </div>
            <button
              onClick={() => setEditingFaq({ question: '', answer: '', order_index: 0, url: '' })}
              className="flex items-center gap-2 bg-purple-500 hover:bg-purple-600 text-white px-4 py-2 rounded-xl text-sm font-bold transition-colors"
            >
              <Plus size={16} /> Add FAQ
            </button>
          </div>

          {editingFaq && (
            <form onSubmit={handleSaveFaq} className="bg-[#131620] p-6 rounded-xl border border-white/10 mb-8 space-y-4">
              <h4 className="text-white font-bold mb-2">{editingFaq.id ? 'Edit FAQ' : 'New FAQ'}</h4>
              <div>
                <label className="block text-xs font-bold text-gray-400 uppercase mb-2">Question</label>
                <input
                  type="text"
                  value={editingFaq.question}
                  onChange={(e) => setEditingFaq({ ...editingFaq, question: e.target.value })}
                  className="w-full bg-[#1b1f2c] border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-purple-500"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-400 uppercase mb-2">Answer</label>
                <textarea
                  value={editingFaq.answer}
                  onChange={(e) => setEditingFaq({ ...editingFaq, answer: e.target.value })}
                  className="w-full bg-[#1b1f2c] border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-purple-500 min-h-[100px]"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-400 uppercase mb-2">Optional URL/Link</label>
                <input
                  type="text"
                  value={editingFaq.url || ''}
                  onChange={(e) => setEditingFaq({ ...editingFaq, url: e.target.value })}
                  className="w-full bg-[#1b1f2c] border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-purple-500"
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-400 uppercase mb-2">Order Index</label>
                <input
                  type="number"
                  value={editingFaq.order_index}
                  onChange={(e) => setEditingFaq({ ...editingFaq, order_index: parseInt(e.target.value) || 0 })}
                  className="w-full bg-[#1b1f2c] border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-purple-500"
                />
              </div>
              <div className="flex gap-4 pt-2">
                <button type="submit" className="bg-emerald-500 hover:bg-emerald-600 text-white font-bold py-2 px-6 rounded-xl transition-colors">
                  Save
                </button>
                <button type="button" onClick={() => setEditingFaq(null)} className="bg-gray-600 hover:bg-gray-500 text-white font-bold py-2 px-6 rounded-xl transition-colors">
                  Cancel
                </button>
              </div>
            </form>
          )}

          {loadingFaqs ? (
            <div className="flex justify-center py-8"><Loader2 className="animate-spin text-cyan-500 size-8" /></div>
          ) : (
            <div className="space-y-4">
              {faqs.map(faq => (
                <div key={faq.id} className="bg-[#131620] border border-white/10 p-5 rounded-xl flex items-start justify-between group">
                  <div className="flex-1 pr-6">
                    <h4 className="text-white font-bold mb-2 flex items-center gap-3">
                      <span className="text-gray-500 text-xs px-2 py-1 bg-white/5 rounded">#{faq.order_index}</span>
                      {faq.question}
                    </h4>
                    <p className="text-gray-400 text-sm whitespace-pre-wrap mb-2">{faq.answer}</p>
                    {faq.url && (
                      <p className="text-purple-400 text-xs truncate">Link: {faq.url}</p>
                    )}
                  </div>
                  <div className="flex items-center gap-2 transition-opacity">
                    <button onClick={() => setEditingFaq(faq)} className="p-2 text-cyan-400 hover:bg-white/5 rounded-lg transition-colors">
                      <Edit size={16} />
                    </button>
                    <button onClick={() => handleDeleteFaq(faq.id)} className="p-2 text-rose-400 hover:bg-white/5 rounded-lg transition-colors">
                      <Trash2 size={16} />
                    </button>
                  </div>
                </div>
              ))}
              {faqs.length === 0 && !editingFaq && (
                <p className="text-center text-gray-500 py-8 italic">No FAQs created yet.</p>
              )}
            </div>
          )}
        </div>
      )}

      {activeTab === 'docs' && (
        <div className="bg-[#1b1f2c]/70 backdrop-blur-xl border border-white/10 rounded-2xl p-6 shadow-lg">
          <div className="flex justify-between items-center mb-6">
            <div className="flex items-center gap-3 text-white">
              <FileText size={24} className="text-blue-400" />
              <h3 className="text-lg font-bold">Documentation Management</h3>
            </div>
            <button
              onClick={() => setEditingDoc({ title: '', description: '', content: '', url: '', order_index: 0 })}
              className="flex items-center gap-2 bg-blue-500 hover:bg-blue-600 text-white px-4 py-2 rounded-xl text-sm font-bold transition-colors"
            >
              <Plus size={16} /> Add Document
            </button>
          </div>

          {editingDoc && (
            <form onSubmit={handleSaveDoc} className="bg-[#131620] p-6 rounded-xl border border-white/10 mb-8 space-y-4">
              <h4 className="text-white font-bold mb-2">{editingDoc.id ? 'Edit Document' : 'New Document'}</h4>
              <div>
                <label className="block text-xs font-bold text-gray-400 uppercase mb-2">Title</label>
                <input
                  type="text"
                  value={editingDoc.title}
                  onChange={(e) => setEditingDoc({ ...editingDoc, title: e.target.value })}
                  className="w-full bg-[#1b1f2c] border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-blue-500"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-400 uppercase mb-2">Description</label>
                <textarea
                  value={editingDoc.description}
                  onChange={(e) => setEditingDoc({ ...editingDoc, description: e.target.value })}
                  className="w-full bg-[#1b1f2c] border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-blue-500"
                  rows={2}
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-400 uppercase mb-2">URL (Optional)</label>
                <input
                  type="text"
                  value={editingDoc.url}
                  onChange={(e) => setEditingDoc({ ...editingDoc, url: e.target.value })}
                  placeholder="https://... or /strategies"
                  className="w-full bg-[#1b1f2c] border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-blue-500"
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-400 uppercase mb-2">Content (If no URL)</label>
                <textarea
                  value={editingDoc.content}
                  onChange={(e) => setEditingDoc({ ...editingDoc, content: e.target.value })}
                  className="w-full bg-[#1b1f2c] border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-blue-500 min-h-[100px]"
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-400 uppercase mb-2">Order Index</label>
                <input
                  type="number"
                  value={editingDoc.order_index}
                  onChange={(e) => setEditingDoc({ ...editingDoc, order_index: parseInt(e.target.value) || 0 })}
                  className="w-full bg-[#1b1f2c] border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-blue-500"
                />
              </div>
              <div className="flex gap-4 pt-2">
                <button type="submit" className="bg-emerald-500 hover:bg-emerald-600 text-white font-bold py-2 px-6 rounded-xl transition-colors">
                  Save
                </button>
                <button type="button" onClick={() => setEditingDoc(null)} className="bg-gray-600 hover:bg-gray-500 text-white font-bold py-2 px-6 rounded-xl transition-colors">
                  Cancel
                </button>
              </div>
            </form>
          )}

          {loadingDocs ? (
            <div className="flex justify-center py-8"><Loader2 className="animate-spin text-cyan-500 size-8" /></div>
          ) : (
            <div className="space-y-4">
              {docs.map(doc => (
                <div key={doc.id} className="bg-[#131620] border border-white/10 p-5 rounded-xl flex items-start justify-between group">
                  <div className="flex-1 pr-6">
                    <h4 className="text-white font-bold mb-2 flex items-center gap-3">
                      <span className="text-gray-500 text-xs px-2 py-1 bg-white/5 rounded">#{doc.order_index}</span>
                      {doc.title}
                    </h4>
                    <p className="text-gray-400 text-sm mb-2">{doc.description}</p>
                    {doc.url ? (
                      <p className="text-cyan-400 text-xs truncate">Link: {doc.url}</p>
                    ) : (
                      <p className="text-gray-500 text-xs italic truncate">Content length: {doc.content?.length || 0} characters</p>
                    )}
                  </div>
                  <div className="flex items-center gap-2 transition-opacity">
                    <button onClick={() => setEditingDoc(doc)} className="p-2 text-cyan-400 hover:bg-white/5 rounded-lg transition-colors">
                      <Edit size={16} />
                    </button>
                    <button onClick={() => handleDeleteDoc(doc.id)} className="p-2 text-rose-400 hover:bg-white/5 rounded-lg transition-colors">
                      <Trash2 size={16} />
                    </button>
                  </div>
                </div>
              ))}
              {docs.length === 0 && !editingDoc && (
                <p className="text-center text-gray-500 py-8 italic">No Documents created yet.</p>
              )}
            </div>
          )}
        </div>
      )}

      {editingUser && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-[#1b1f2c] border border-white/10 rounded-2xl p-6 w-full max-w-md shadow-2xl">
            <h3 className="text-xl font-bold text-white mb-4">Edit Premium Expiry</h3>
            <p className="text-gray-400 mb-6 text-sm">Editing <span className="text-cyan-400">{editingUser.email}</span></p>
            
            <form onSubmit={handleSaveUserPremium} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-gray-400 uppercase mb-2">Expiration Date</label>
                <input
                  type="date"
                  value={editingUser.new_premium_expiry > 0 ? new Date(editingUser.new_premium_expiry * 1000).toISOString().split('T')[0] : ''}
                  onChange={(e) => {
                    const val = e.target.value;
                    if (!val) {
                      setEditingUser({ ...editingUser, new_premium_expiry: 0 });
                    } else {
                      const ts = Math.floor(new Date(val).getTime() / 1000);
                      setEditingUser({ ...editingUser, new_premium_expiry: ts });
                    }
                  }}
                  className="w-full bg-[#131620] border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-cyan-500 font-mono"
                  style={{ colorScheme: 'dark' }}
                />
                <p className="text-xs text-gray-500 mt-2">
                  Clear the date to revert to Free Plan.
                </p>
                <div className="flex flex-wrap gap-2 mt-3">
                  {[
                    { label: '+1 Month', days: 30 },
                    { label: '+6 Months', days: 180 },
                    { label: '+1 Year', days: 365 },
                  ].map((preset) => (
                    <button
                      key={preset.label}
                      type="button"
                      onClick={() => {
                        const base = Math.max(Math.floor(Date.now() / 1000), editingUser.new_premium_expiry || 0);
                        setEditingUser({ ...editingUser, new_premium_expiry: base + preset.days * 86400 });
                      }}
                      className="px-3 py-1.5 rounded-lg bg-cyan-500/15 border border-cyan-400/30 text-cyan-300 hover:bg-cyan-500/25 text-xs font-bold transition-colors"
                    >
                      {preset.label}
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => setEditingUser({ ...editingUser, new_premium_expiry: 0 })}
                    className="px-3 py-1.5 rounded-lg bg-rose-500/15 border border-rose-400/30 text-rose-300 hover:bg-rose-500/25 text-xs font-bold transition-colors"
                  >
                    Revoke
                  </button>
                </div>
              </div>
              
              <div className="flex gap-4 pt-4">
                <button type="submit" className="flex-1 bg-cyan-500 hover:bg-cyan-600 text-white font-bold py-3 rounded-xl transition-colors">
                  Save Changes
                </button>
                <button type="button" onClick={() => setEditingUser(null)} className="flex-1 bg-gray-600 hover:bg-gray-500 text-white font-bold py-3 rounded-xl transition-colors">
                  Cancel
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {paymentsUser && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-[#1b1f2c] border border-white/10 rounded-2xl p-6 w-full max-w-2xl shadow-2xl">
            <div className="flex justify-between items-center mb-6">
              <h3 className="text-xl font-bold text-white flex items-center gap-2">
                <CreditCard className="text-yellow-400" /> Payment History
              </h3>
              <p className="text-gray-400 text-sm"><span className="text-cyan-400">{paymentsUser.email}</span></p>
            </div>
            
            {loadingPayments ? (
              <div className="flex justify-center py-8"><Loader2 className="animate-spin text-yellow-400 size-8" /></div>
            ) : userPayments.length === 0 ? (
              <p className="text-center text-gray-500 py-8 italic">No crypto payments found for this user.</p>
            ) : (
              <div className="space-y-3 max-h-96 overflow-y-auto pr-2">
                {userPayments.map((p, idx) => (
                  <div key={idx} className="bg-[#131620] border border-white/10 p-4 rounded-xl">
                    <div className="flex justify-between items-start mb-2">
                      <div className="flex-1 min-w-0 mr-4">
                        <div className="text-[10px] text-gray-500 uppercase font-bold tracking-widest mb-1">Transaction</div>
                        <div className="flex items-center gap-2">
                          <a 
                            href={`https://tronscan.org/#/transaction/${p.tx_hash}`} 
                            target="_blank" 
                            rel="noopener noreferrer" 
                            className="text-cyan-400 hover:text-cyan-300 font-mono text-sm transition-colors hover:underline"
                            title={p.tx_hash}
                          >
                            {p.tx_hash.substring(0, 8)}...{p.tx_hash.substring(p.tx_hash.length - 8)}
                          </a>
                          <button
                            onClick={() => {
                              navigator.clipboard.writeText(p.tx_hash);
                            }}
                            className="p-1 hover:bg-white/10 rounded text-gray-400 hover:text-white transition-colors"
                            title="Copy transaction hash"
                          >
                            <Copy size={14} />
                          </button>
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="text-xs text-gray-500 uppercase font-bold tracking-widest mb-1">Date</div>
                        <div className="text-white text-sm">{new Date(p.timestamp * 1000).toISOString().slice(0, 10)}</div>
                      </div>
                    </div>
                    
                    <div className="grid grid-cols-2 gap-4 mt-4 pt-4 border-t border-white/5">
                      <div>
                        <div className="text-xs text-gray-500 uppercase tracking-widest mb-1">Subscription Start</div>
                        <div className="text-gray-300 text-sm">{new Date(p.start_date * 1000).toISOString().slice(0, 10)}</div>
                      </div>
                      <div className="text-right">
                        <div className="text-xs text-gray-500 uppercase tracking-widest mb-1">Subscription End</div>
                        <div className="text-gray-300 text-sm">{new Date(p.end_date * 1000).toISOString().slice(0, 10)}</div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
            
            <div className="flex justify-end pt-6 mt-2">
              <button type="button" onClick={() => setPaymentsUser(null)} className="bg-gray-600 hover:bg-gray-500 text-white font-bold py-2 px-8 rounded-xl transition-colors">
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {activeTab === 'config' && (
        <div className="bg-[#1b1f2c]/70 backdrop-blur-xl border border-white/10 rounded-2xl p-6 shadow-lg">
          <h3 className="text-lg font-bold text-white mb-6">System Configuration</h3>
          
          <div className="space-y-6">
            <div className="flex items-center justify-between p-4 bg-black/20 rounded-lg border border-white/5">
              <div>
                <h4 className="text-white font-bold mb-1">AI Strategy Builder</h4>
                <p className="text-sm text-gray-400">Allow users to generate custom trading strategies using AI.</p>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input 
                  type="checkbox" 
                  className="sr-only peer"
                  checked={aiBuilderEnabled}
                  onChange={async (e) => {
                    const newVal = e.target.checked;
                    setAiBuilderEnabled(newVal);
                    try {
                      await api.post('/admin/config', { ai_strategy_builder_enabled: newVal });
                      showToast(`AI Strategy Builder ${newVal ? 'enabled' : 'disabled'}`, 'success');
                      if (user) {
                        setUser({ ...user, ai_strategy_builder_enabled: newVal } as any);
                      }
                    } catch (err) {
                      console.error("Failed to update config");
                      setAiBuilderEnabled(!newVal);
                      showToast("Failed to update system config", 'error');
                    }
                  }}
                />
                <div className="w-11 h-6 bg-gray-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-cyan-500"></div>
              </label>
            </div>
          </div>
        </div>
      )}

    </div>
  );
};

export default AdminPage;
