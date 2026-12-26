import React from 'react';
import { ArrowRight, Clock3, Gavel, Heart } from 'lucide-react';
import { imageUrl, money, remaining, shortTime } from '../lib/format';
import { useMarket } from '../state/MarketContext';

export default function AuctionCard({ a }) {
 const {db,now,watch,detail}=useMarket();
  const saved=db.watch.includes(a.id);
  return <article className="auction-card">
   <div className="card-photo" onClick={()=>detail(a)} role="button" tabIndex={0} onKeyDown={e=>{if(e.key==='Enter')detail(a)}} aria-label={'View '+a.title}>
    <img src={imageUrl(a)} alt={a.title}/>
    <span className={'live-badge '+(a.end<=now||a.status!=='Live'?'ended':'')}><i/>{a.end<=now?'Ended':a.status}</span>
    <button className={'heart '+(saved?'saved':'')} aria-label={saved?'Remove from watchlist':'Add to watchlist'} onClick={e=>{e.stopPropagation();watch(a.id)}}><Heart size={18} fill={saved?'currentColor':'none'}/></button>
   </div>
   <div className="card-body">
    <div className="eyebrow">{a.category}</div>
    <button className="card-title" onClick={()=>detail(a)}>{a.title}</button>
    <div className="card-stats"><div><span className="muted">Current bid</span><strong>{money(a.bid,a.currency)}</strong></div><div className="timer-stat"><span className="muted"><Clock3 size={13}/> Time left</span><strong className={a.end-now<3600000?'urgent':''}>{shortTime(a.end,now)}</strong></div></div>
    <div className="card-footer"><span><Gavel size={14}/> {a.bids} bids</span><button onClick={()=>detail(a)}>View auction <ArrowRight size={15}/></button></div>
   </div>
  </article>
}
