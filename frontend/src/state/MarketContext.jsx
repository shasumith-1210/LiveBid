import React, { createContext, useContext, useEffect, useState } from 'react';
import { useLocation, useNavigate, useNavigationType } from 'react-router-dom';
import { io } from 'socket.io-client';
import { api, BASE, getAccessToken, refreshSession } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { sorts, toView } from '../lib/market';
import { pageFor, paths, slug, tabPath, tabsFor } from '../routes/paths';

const MarketContext = createContext(null);
export const useMarket = () => useContext(MarketContext);
const emptyMine = { auctions: [], bids: [], watch: [] };

export function MarketProvider({ children }) {
 const auth = useAuth();
 const userId = auth.user?.id;
 const user = auth.user && { id: userId, name: auth.user.full_name, role: auth.user.role };
 const location = useLocation(), navigate = useNavigate(), navigationType = useNavigationType();
 const page = pageFor(location.pathname);
 const setPage = p => navigate(paths[p]);
 const tab = (tabsFor[page] || []).find(t => location.pathname.endsWith('/' + slug(t))) || 'Overview';
 const [category, setCategory] = useState('All categories');
 const [query, setQuery] = useState('');
 const [sort, setSort] = useState('Ending soon');
 const [pageNo, setPageNo] = useState(1);
 const [market, setMarket] = useState({ items: [], total: 0, pages: 1, loading: true, error: '' });
 const [mine, setMine] = useState(emptyMine);
 const [notifications, setNotifications] = useState([]);
 const [detailData, setDetailData] = useState(null);
 const [offset, setOffset] = useState(0);
 const [clock, setClock] = useState(Date.now());
 const [tick, setTick] = useState(0);
 const [socket, setSocket] = useState(null);
 const [modal, setModal] = useState(null);
 const [menu, setMenu] = useState(false);
 const [mobile, setMobile] = useState(false);
 const [toast, setToast] = useState('');
 const [pending, setPending] = useState(null);
 const [bidAmount, setBidAmount] = useState('');
 const [form, setForm] = useState({});
 const [error, setError] = useState('');
 const [busy, setBusy] = useState(false);
 const now = clock + offset;
 const notify = setToast;
 const refresh = () => setTick(t => t + 1);

 useEffect(() => { const t = setInterval(() => setClock(Date.now()), 1000); return () => clearInterval(t); }, []);
 // Polling covers guests and auction closing, which happens in the scheduler process.
 useEffect(() => { const t = setInterval(() => { if (!document.hidden) refresh(); }, 10000); return () => clearInterval(t); }, []);
 useEffect(() => { if (!toast) return; const t = setTimeout(() => setToast(''), 3000); return () => clearTimeout(t); }, [toast]);
 useEffect(() => { const f = e => { if (e.key === 'Escape') { setModal(null); setMenu(false); setMobile(false); } }; window.addEventListener('keydown', f); return () => window.removeEventListener('keydown', f); }, []);
 useEffect(() => { if (navigationType === 'POP') { setModal(null); setMenu(false); setMobile(false); setPending(null); } }, [location.key]);
 useEffect(() => setPageNo(1), [category, query, sort]);

 useEffect(() => {
  let current = true;
  const timer = setTimeout(async () => {
   const params = new URLSearchParams({ status: 'active', sort: sorts[sort], page: pageNo, per_page: 12 });
   if (category !== 'All categories') params.set('category', category);
   if (query.trim()) params.set('search', query.trim());
   try {
    const data = await api('/api/auctions/?' + params);
    if (!current) return;
    setOffset(Date.parse(data.server_time) - Date.now());
    setMarket({ items: data.auctions.map(toView), total: data.pagination.total_items, pages: data.pagination.total_pages, loading: false, error: '' });
   } catch (e) { if (current) setMarket(m => ({ ...m, loading: false, error: e.message })); }
  }, 250);
  return () => { current = false; clearTimeout(timer); };
 }, [category, query, sort, pageNo, tick]);

 useEffect(() => {
  if (!userId) { setMine(emptyMine); setNotifications([]); return; }
  let current = true;
  Promise.all(['/api/me/auctions', '/api/me/bids', '/api/me/watchlist', '/api/notifications/'].map(p => api(p)))
   .then(([a, b, c, n]) => {
    if (!current) return;
    setMine({ auctions: a.auctions.map(toView), bids: b.auctions.map(toView), watch: c.auctions.map(toView) });
    setNotifications(n.notifications.map(x => ({ id: x.id, text: x.message, read: x.is_read, auctionId: x.auction_id })));
   }).catch(e => { if (current) notify(e.message); });
  return () => { current = false; };
 }, [userId, tick]);

 useEffect(() => {
  const id = modal?.type === 'detail' && modal.id;
  if (!id) { setDetailData(null); return; }
  let current = true;
  (async () => {
   try {
    const [{ auction }, history] = await Promise.all([api('/api/auctions/' + id), api('/api/auctions/' + id + '/bids')]);
    const result = auction.status === 'completed' ? await api('/api/auctions/' + id + '/result').catch(() => null) : null;
    if (!current) return;
    setDetailData({ auction: toView(auction), history: history.bids, result });
    setBidAmount(v => v || auction.minimum_next_bid);
   } catch (e) { if (current) setError(e.message); }
  })();
  return () => { current = false; };
 }, [modal?.type, modal?.id, tick]);

 useEffect(() => {
  if (!userId) return;
  const s = io(BASE || undefined, { auth: done => done({ token: getAccessToken() }) });
  let retry;
  s.on('connect', () => setSocket(s));
  s.on('disconnect', () => setSocket(null));
  s.on('connect_error', () => { if (!s.active) retry = setTimeout(() => refreshSession().then(u => u && s.connect()).catch(() => {}), 5000); });
  s.on('bid_update', refresh);

  // Instant notification when someone outbids the current user.
  s.on('outbid_notification', data => {
   notify(data.message);
   refresh();
  });

  // Instant notification when someone bids on the user's auction.
  s.on('new_bid_notification', data => {
   notify(data.message);
   refresh();
  });

  // Instant notification when an auction ends.
  s.on('auction_result_notification', data => {
   notify(data.message);
   refresh();
  });
  return () => { clearTimeout(retry); s.disconnect(); setSocket(null); };
 }, [userId]);
 useEffect(() => { if (socket && modal?.id) socket.emit('join_auction', { auction_id: modal.id }); }, [socket, modal?.id]);

 const go = (p, t = 'Overview') => { navigate(tabPath(p, t)); setMenu(false); setMobile(false); setModal(null); setError(''); setQuery(''); setCategory('All categories'); window.scrollTo({ top: 0, behavior: 'smooth' }); };
 const open = m => { setError(''); setModal(m); setMenu(false); };
 const toLogin = () => { setModal(null); navigate('/login', { state: { from: location.pathname } }); };

 // Run a server action; report success only after the server confirms it.
 async function act(work, success) {
  setBusy(true); setError('');
  try { await work(); if (success) notify(success); return true; }
  catch (e) { setError(e.message); notify(e.message); return false; }
  finally { setBusy(false); refresh(); }
 }

 const watched = mine.watch.map(a => a.id);
 const watch = id => {
  if (!user) return toLogin();
  const on = watched.includes(id);
  act(() => api('/api/me/watchlist/' + id, { method: on ? 'DELETE' : 'PUT' }), on ? 'Removed from watchlist' : 'Added to watchlist');
 };
 const detail = a => { setBidAmount(''); setDetailData(null); open({ type: 'detail', id: a.id }); };
 const startBid = async a => {
  if (!user) { setPending({ id: a.id, amount: bidAmount }); return toLogin(); }
  if (await act(() => api('/api/auctions/' + a.id + '/bids', { method: 'POST', body: { amount: String(bidAmount) } }), 'Bid placed')) setBidAmount('');
 };
 function newListing() { setForm({ title: '', description: '', category: 'Electronics', image: 'vintage', days: 1, hours: 0, minutes: 0, delay: 0, start: 100 }); open({ type: 'create' }); }
 function editListing(a) { setForm({ id: a.id, title: a.title, description: a.description, category: a.category, start: a.start }); open({ type: 'create' }); }
 async function saveAuction(e) {
  e.preventDefault();
  const start = Number(form.start);
  let durationMs = 0;
  if (!form.id) {
   const days = Number(form.days ?? 0);
   const hours = Number(form.hours ?? 0);
   const minutes = Number(form.minutes ?? 0);
   if (!Number.isInteger(days) || days < 0 ||
       !Number.isInteger(hours) || hours < 0 || hours > 23 ||
       !Number.isInteger(minutes) || minutes < 0 || minutes > 59) {
    setError('Enter valid days, hours and minutes.');
    return;
   }
   durationMs = ((days * 24 + hours) * 60 + minutes) * 60000;
   if (durationMs < 60000) {
    setError('Auction duration must be at least 1 minute.');
    return;
   }
  }
  const body = { title: form.title, description: form.description, category: form.category, starting_price: String(start), minimum_increment: String(Math.max(1, Math.round(start * 0.05))) };
  const ok = await act(async () => {
   if (form.id) return api('/api/auctions/' + form.id, { method: 'PUT', body });
   let key = 'preset:' + form.image;
   if (form.file) { const data = new FormData(); data.append('file', form.file); key = (await api('/api/uploads/', { method: 'POST', body: data })).key; }
   const from = now + Number(form.delay || 0) * 60000;
   return api('/api/auctions/', { method: 'POST', body: { ...body, image_key: key, ...(Number(form.delay) > 0 && { start_time: new Date(from).toISOString() }), end_time: new Date(from + durationMs).toISOString() } });
  }, form.id ? 'Auction updated' : 'Auction created');
  if (ok) go('Seller dashboard', 'My listings');
 }
 const cancelAuction = id => act(() => api('/api/auctions/' + id, { method: 'DELETE' }), 'Auction cancelled');
 const softDeleteAuction = id => act(() => api('/api/auctions/' + id + '/soft-delete', { method: 'DELETE' }), 'Auction moved to deleted records');
 const readNotification = n => { if (!n.read) act(() => api('/api/notifications/' + n.id + '/read', { method: 'PATCH' })); if (n.auctionId) detail({ id: n.auctionId }); };
 const readAll = () => act(() => api('/api/notifications/read-all', { method: 'POST' }));
 const deleteNotification = id => act(() => api('/api/notifications/' + id, { method: 'DELETE' }));

 const active = market.items;
 const featured = sort === 'Ending soon' && category === 'All categories' && pageNo === 1 ? active[0] : undefined;
 const selected = detailData && detailData.auction.id === modal?.id ? detailData.auction : null;
 const db = { watch: watched, notifications };

 const value = { db, now, auth, user, location, navigate, page, setPage, tab, category, setCategory, query, setQuery, sort, setSort, pageNo, setPageNo, market, mine, modal, setModal, menu, setMenu, mobile, setMobile, toast, pending, setPending, bidAmount, setBidAmount, form, setForm, error, setError, busy, notify, refresh, go, open, watch, detail, startBid, saveAuction, newListing, editListing, cancelAuction, softDeleteAuction, readNotification, readAll, deleteNotification, active, featured, filtered: active, selected, history: detailData?.history || [], result: detailData?.result };
 return <MarketContext.Provider value={value}>{children}</MarketContext.Provider>;
}
