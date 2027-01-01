import React from 'react';
import { ArrowRight, Package } from 'lucide-react';
import { imageUrl, money, remaining } from '../lib/format';
import { useMarket } from '../state/MarketContext';

export default function AuctionTable({ rows }) {
 const {now,go,detail}=useMarket();
  if(!rows.length)return <div className="empty"><Package size={30}/><h3>Nothing here yet</h3><p>Items will appear here when activity is available.</p><button className="btn dark" onClick={()=>go('Auctions')}>Browse auctions <ArrowRight size={16}/></button></div>;
  return <div className="table-wrap"><table><thead><tr><th>Auction</th><th>Current bid</th><th>Bids</th><th>Status</th><th></th></tr></thead><tbody>{rows.map(a=><tr key={a.id}><td><div className="table-item"><img src={imageUrl(a)} alt=""/><span>{a.title}<small>{a.category}</small></span></div></td><td>{money(a.bid,a.currency)}</td><td>{a.bids}</td><td><span className="status">{a.deletedAt ? 'Deleted' : a.status === 'Cancelled' ? 'Cancelled' : a.end <= now ? 'Ended' : a.status}</span></td><td>{a.deletedAt ? <span className="text-btn" aria-label="Deleted auction">Unavailable</span> : <button className="text-btn" onClick={()=>detail(a)}>View <ArrowRight size={14}/></button>}</td></tr>)}</tbody></table></div>
}
