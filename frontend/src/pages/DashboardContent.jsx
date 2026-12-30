import React from 'react';
import { Bell, Gavel, Plus, Trash2 } from 'lucide-react';
import AuctionTable from '../components/AuctionTable';
import { money } from '../lib/format';
import { useMarket } from '../state/MarketContext';

export default function DashboardContent() {
 const { db, auth, page, tab, detail, newListing, editListing, cancelAuction, softDeleteAuction, mine, market, busy, readNotification, readAll, deleteNotification } = useMarket();
 if (tab === 'Manage bids') return <><h2>Manage bids</h2>{mine.auctions.length ? mine.auctions.map(a => <div className="notice" key={a.id}><Gavel size={18} /><span>{a.title} · {a.bids} bids</span><strong>{money(a.bid, a.currency)}</strong><button className="text-btn" onClick={() => detail(a)}>View</button></div>) : <div className="empty">Create a listing to receive bids.</div>}</>;
 if (tab === 'Notifications') return <><div className="panel-heading"><h2>Notifications</h2><button className="text-btn" onClick={readAll}>Mark all read</button></div>{db.notifications.length ? db.notifications.map(n => <div className="notice" key={n.id}><Bell size={18} /><span><button className="text-btn" onClick={() => readNotification(n)}>{n.read ? n.text : <strong>{n.text}</strong>}</button></span><button aria-label="Delete notification" onClick={() => deleteNotification(n.id)}><Trash2 size={16} /></button></div>) : <div className="empty">No notifications yet.</div>}</>;
 if (tab === 'My profile') return <div className="settings-box"><h2>My profile</h2><p>{auth.user.full_name} · @{auth.user.username}</p><p>{auth.user.email}</p></div>;

 const seller = page === 'Seller dashboard';
 let rows = seller ? mine.auctions : mine.bids;
 if (tab === 'Watchlist') rows = mine.watch;
 if (tab === 'Won auctions') rows = mine.bids.filter(a => a.outcome === 'won');
 if (tab === 'Lost auctions') rows = mine.bids.filter(a => a.outcome === 'lost');
 if (tab === 'Auction results') rows = mine.auctions.filter(a => a.status === 'Ended');
 const metrics = seller
  ? [['My listings', mine.auctions.length], ['Active listings', mine.auctions.filter(a => a.status === 'Live').length], ['Bids received', mine.auctions.reduce((s, a) => s + a.bids, 0)]]
  : [['Auctions bid on', mine.bids.length], ['Watchlist', mine.watch.length], ['Active auctions', market.total]];
 return <>
  {tab === 'Overview' && <div className="metrics">{metrics.map(([l, v]) => <div className="metric" key={l}><span>{l}</span><strong>{v}</strong></div>)}</div>}
  <div className="panel-heading"><h2>{tab === 'Overview' ? 'Auction activity' : tab}</h2>{seller && <button className="btn dark" onClick={newListing}><Plus size={16} /> New listing</button>}</div>
  <AuctionTable rows={rows} />
  {tab === 'Manage auctions' && <div className="admin-actions">
   {rows.filter(a => a.deletedAt).map(a => <div key={a.id}><span>{a.title} ? Deleted</span><span className="status">Deleted</span></div>)}
   {rows.filter(a => !a.deletedAt && a.status === 'Upcoming' && !a.bids).map(a => <div key={a.id}>
    <span>{a.title}</span>
    <button className="text-btn" onClick={() => editListing(a)}>Edit</button>
    <button className="text-btn" disabled={busy} onClick={() => cancelAuction(a.id)}>Cancel auction</button>
    <button className="text-btn" disabled={busy} onClick={() => {
     if (window.confirm(`Move "${a.title}" to deleted records? This cannot be undone from the seller dashboard.`)) softDeleteAuction(a.id);
    }}>Delete listing</button>
   </div>)}
   <p>Only upcoming auctions with no bids can be edited, cancelled or deleted. Deleted listings remain visible here for your records.</p>
  </div>}
 </>;
}
