import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Activity, ArrowDownUp, ArrowLeft, ArrowRight, Bell, Bookmark, Camera, Check, ChevronDown, Clock3, Compass, Gavel, Grid2X2, Headphones, Heart, House, LayoutDashboard, List, LogIn, LogOut, Menu, Monitor, Package, Palette, Plus, Search, Settings, Shield, Shirt, ShoppingBag, Sparkles, Tag, Trash2, Trophy, UserRound, Users, X } from 'lucide-react';
import './styles.css';
import SignInPreview from './SignInPreview';

const categories = [
  {name:'All categories', icon:Grid2X2}, {name:'Electronics', icon:Monitor},
  {name:'Fashion', icon:Shirt}, {name:'Home & Living', icon:House},
  {name:'Collectibles', icon:Palette}
];
const seed = [
  {id:1,title:'Fujifilm X-T10 Camera',category:'Electronics',image:'vintage',bid:1250,start:850,step:50,hours:2.75,bids:24,description:'A compact mirrorless camera with classic styling, a versatile zoom lens, and excellent condition throughout.'},
  {id:2,title:'Classic Leather Wristwatch',category:'Fashion',image:'watch',bid:480,start:250,step:20,hours:5.4,bids:18,description:'An understated analog timepiece with a genuine leather strap and a clean, timeless dial.'},
  {id:3,title:'Wireless Studio Headphones',category:'Electronics',image:'headphones',bid:320,start:180,step:10,hours:8.2,bids:12,description:'Over-ear wireless headphones with rich sound and a comfortable cushioned fit.'},
  {id:4,title:'Modern Lounge Chair',category:'Home & Living',image:'chair',bid:690,start:400,step:25,hours:12.6,bids:9,description:'A sculptural lounge chair with a contemporary silhouette, ideal for a reading corner.'},
  {id:5,title:'Red Sport Sneakers',category:'Fashion',image:'sneakers',bid:210,start:120,step:10,hours:18,bids:14,description:'A bold pair of red athletic sneakers in excellent display condition.'},
  {id:6,title:'Abstract Gallery Canvas',category:'Collectibles',image:'art',bid:890,start:500,step:50,hours:24,bids:7,description:'A vibrant framed gallery artwork for a contemporary collection.'},
  {id:7,title:'Premium Slim Laptop',category:'Electronics',image:'laptop',bid:740,start:500,step:25,hours:30,bids:11,description:'A slim portable laptop with a crisp display and a clean metal finish.'},
  {id:8,title:'Camera Lens Collection',category:'Collectibles',image:'camera',bid:560,start:350,step:20,hours:36,bids:6,description:'A collection of photographic equipment for enthusiasts and collectors.'}
];
const money = n => new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0}).format(n);
const imageUrl = a => a.image?.startsWith('data:') ? a.image : '/images/'+(a.image||'vintage')+'.jpg';
function initial(){
 const now=Date.now();
 return {auctions:seed.map(a=>({...a,end:now+a.hours*3600000,seller:'Studio Finds',status:'Live'})),watch:[],myBids:[],notifications:[],user:null,users:[{name:'Alex Morgan',role:'Buyer',active:true},{name:'Studio Finds',role:'Seller',active:true},{name:'Jamie Lee',role:'Buyer',active:true}]};
}
function load(){try {const s=JSON.parse(localStorage.getItem('livebid-demo-v1'));return s?.auctions?s:initial()}catch{return initial()}}
function remaining(end,now){
 const s=Math.max(0,Math.floor((end-now)/1000));
 return [Math.floor(s/3600),Math.floor(s%3600/60),s%60].map(n=>String(n).padStart(2,'0')).join(':');
}
function shortTime(end,now){return end<=now?'Ended':remaining(end,now)}
function App(){
 const [db,setDb]=useState(load);
 const [now,setNow]=useState(Date.now());
 const [page,setPage]=useState('Explore');
 const [category,setCategory]=useState('All categories');
 const [query,setQuery]=useState('');
 const [sort,setSort]=useState('Ending soon');
 const [modal,setModal]=useState(null);
 const [menu,setMenu]=useState(false);
 const [mobile,setMobile]=useState(false);
 const [toast,setToast]=useState('');
 const [tab,setTab]=useState('Overview');
 const [pending,setPending]=useState(null);
 const [bidAmount,setBidAmount]=useState('');
 const [name,setName]=useState('Alex Morgan');
 const [role,setRole]=useState('Buyer');
 const [form,setForm]=useState({});
 const [error,setError]=useState('');
 useEffect(()=>{const t=setInterval(()=>setNow(Date.now()),1000);return()=>clearInterval(t)},[]);
 useEffect(()=>{try{localStorage.setItem('livebid-demo-v1',JSON.stringify(db))}catch{setToast('Browser storage is full. Changes may not persist.')}},[db]);
 useEffect(()=>{if(!toast)return;const t=setTimeout(()=>setToast(''),3000);return()=>clearTimeout(t)},[toast]);
 useEffect(()=>{const f=e=>{if(e.key==='Escape'){setModal(null);setMenu(false);setMobile(false)}};window.addEventListener('keydown',f);return()=>window.removeEventListener('keydown',f)},[]);
 const notify=msg=>setToast(msg);
 const go=(p,t='Overview')=>{setPage(p);setTab(t);setMenu(false);setMobile(false);setModal(null);setError('');setQuery('');setCategory('All categories');window.scrollTo({top:0,behavior:'smooth'})};
 const open=(m)=>{setError('');setModal(m);setMenu(false)};
 const watch=id=>{const exists=db.watch.includes(id);setDb(d=>({...d,watch:exists?d.watch.filter(x=>x!==id):[...d.watch,id]}));notify(exists?'Removed from watchlist':'Added to watchlist')};
 const detail=a=>{setBidAmount(String(a.bid+a.step));open({type:'detail',id:a.id})};
 const startBid=a=>{if(!db.user){setPending({id:a.id,amount:bidAmount});open({type:'login'});return} placeBid(a,Number(bidAmount))};
 function placeBid(a,amount){
  const current=db.auctions.find(x=>x.id===a.id);
  if(!current||current.end<=Date.now()||current.status!=='Live'){setError('This auction has ended.');return}
  if(!Number.isFinite(amount)||amount<current.bid+current.step){setError('Enter at least '+money(current.bid+current.step)+'.');return}
  setDb(d=>({...d,auctions:d.auctions.map(x=>x.id===a.id?{...x,bid:amount,bids:x.bids+1}:x),myBids:[...d.myBids,{id:a.id,amount,time:Date.now()}],notifications:[{id:Date.now(),text:'Your bid of '+money(amount)+' on '+a.title+' was placed.',read:false},...d.notifications]}));
  setModal(null);setError('');notify('Bid placed successfully');
 }
 function login(e){
  e.preventDefault(); if(!name.trim()){setError('Enter your name.');return}
  if(db.users?.some(u=>u.name===name.trim()&&!u.active)){setError('This demo account is suspended.');return} setDb(d=>({...d,user:{name:name.trim(),role},users:(d.users||[]).some(u=>u.name===name.trim())?d.users:[...(d.users||[]),{name:name.trim(),role,active:true}]}));setModal(null);notify('Signed in as '+role);
  if(pending){const a=db.auctions.find(x=>x.id===pending.id);if(a){setBidAmount(pending.amount);open({type:'detail',id:a.id})}setPending(null)}
  else go(role==='Buyer'?'Buyer dashboard':role==='Seller'?'Seller dashboard':'Admin panel');
 }
 function saveAuction(e){
  e.preventDefault(); const bid=Number(form.start),hours=Number(form.hours);
  if(!form.title?.trim()||!Number.isFinite(bid)||bid<=0||!Number.isFinite(hours)||hours<=0){setError('Enter a title, positive starting price and duration.');return}
  const a={id:Date.now(),title:form.title.trim(),category:form.category||'Electronics',image:form.image||'vintage',description:form.description||'New auction listing.',bid,start:bid,step:Math.max(1,Math.round(bid*.05)),end:Date.now()+hours*3600000,bids:0,seller:db.user?.name||'Demo Seller',status:'Live'};
  setDb(d=>({...d,auctions:[a,...d.auctions],notifications:[{id:Date.now(),text:'Listing created: '+a.title,read:false},...d.notifications]}));
  setModal(null);go('Seller dashboard','My listings');notify('Auction created');
 }
 const active=db.auctions.filter(a=>a.status==='Live'&&a.end>now);
 const featured=db.auctions.find(a=>a.id===1&&a.end>now&&a.status==='Live')||active[0];
 const filtered=useMemo(()=>{
  let list=active.filter(a=>(category==='All categories'||a.category===category)&&(!query||[a.title,a.category,a.description].join(' ').toLowerCase().includes(query.toLowerCase())));
  if(sort==='Lowest bid')list.sort((a,b)=>a.bid-b.bid);
  else if(sort==='Highest bid')list.sort((a,b)=>b.bid-a.bid);
  else if(sort==='Most bids')list.sort((a,b)=>b.bids-a.bids);
  else list.sort((a,b)=>a.end-b.end);
  return list;
 },[db.auctions,now,category,query,sort]);
 const selected=modal?.id?db.auctions.find(a=>a.id===modal.id):null;
 const rolePage=r=>r==='Buyer'?'Buyer dashboard':r==='Seller'?'Seller dashboard':'Admin panel';
 const requireRole=r=>{if(db.user?.role===r)go(rolePage(r));else{setRole(r);setName(r==='Seller'?'Studio Finds':r==='Admin'?'Demo Admin':'Alex Morgan');setPending(null);open({type:'login'})}};
 function newListing(){setForm({category:'Electronics',image:'vintage',hours:24,start:100});open({type:'create'})}
 function Card({a}){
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
    <div className="card-stats"><div><span className="muted">Current bid</span><strong>{money(a.bid)}</strong></div><div className="timer-stat"><span className="muted"><Clock3 size={13}/> Time left</span><strong className={a.end-now<3600000?'urgent':''}>{shortTime(a.end,now)}</strong></div></div>
    <div className="card-footer"><span><Gavel size={14}/> {a.bids} bids</span><button onClick={()=>detail(a)}>View auction <ArrowRight size={15}/></button></div>
   </div>
  </article>
 }
 const nav=['Explore','Auctions','Categories'];
 const dashboard=['Buyer dashboard','Seller dashboard','Admin panel'].includes(page);
 const isMarket=['Explore','Auctions','Categories'].includes(page);
 const unread=db.notifications.filter(n=>!n.read).length;
 const dashTabs=page==='Buyer dashboard'?['Overview','My bids','Won auctions','Lost auctions','Watchlist','Notifications','My profile']:page==='Seller dashboard'?['Overview','My listings','Create auction','Manage auctions','Manage bids','Auction results']:['Overview','User management','Auction management','Reports','System settings'];
 function selectTab(t){setTab(t);setError('');if(t==='Create auction')newListing()}
 function tableRows(rows){
  if(!rows.length)return <div className="empty"><Package size={30}/><h3>Nothing here yet</h3><p>Items will appear here when activity is available.</p><button className="btn dark" onClick={()=>go('Auctions')}>Browse auctions <ArrowRight size={16}/></button></div>;
  return <div className="table-wrap"><table><thead><tr><th>Auction</th><th>Current bid</th><th>Bids</th><th>Status</th><th></th></tr></thead><tbody>{rows.map(a=><tr key={a.id}><td><div className="table-item"><img src={imageUrl(a)} alt=""/><span>{a.title}<small>{a.category}</small></span></div></td><td>{money(a.bid)}</td><td>{a.bids}</td><td><span className="status">{a.end<=now?'Ended':a.status}</span></td><td><button className="text-btn" onClick={()=>detail(a)}>View <ArrowRight size={14}/></button></td></tr>)}</tbody></table></div>
 }
 function dashboardContent(){
  const mine=db.auctions.filter(a=>a.seller===(db.user?.name||'Demo Seller'));
  if(tab==='Manage bids')return <><h2>Manage bids</h2>{mine.length?mine.map(a=><div className="notice" key={a.id}><Gavel size={18}/><span>{a.title} · {a.bids} bids</span><strong>{money(a.bid)}</strong><button className="text-btn" onClick={()=>detail(a)}>View</button></div>):<div className="empty">Create a listing to receive bids.</div>}</>;
  if(tab==='Notifications')return <><div className="panel-heading"><h2>Notifications</h2><button className="text-btn" onClick={()=>setDb(d=>({...d,notifications:d.notifications.map(n=>({...n,read:true}))}))}>Mark all read</button></div>{db.notifications.length?db.notifications.map(n=><div className="notice" key={n.id}><Bell size={18}/><span>{n.text}</span><button aria-label="Delete notification" onClick={()=>setDb(d=>({...d,notifications:d.notifications.filter(x=>x.id!==n.id)}))}><Trash2 size={16}/></button></div>):<div className="empty">No notifications yet.</div>}</>;
  if(tab==='My profile'||tab==='System settings')return <div className="settings-box"><h2>{tab}</h2><p>{tab==='My profile'?'Your local demo account details.':'Manage the local demo workspace.'}</p>{tab==='My profile'?<><label>Name</label><input value={name} onChange={e=>setName(e.target.value)}/><button className="btn dark" onClick={()=>{if(name.trim()){setDb(d=>({...d,user:{...d.user,name:name.trim()}}));notify('Profile updated')}}}>Save profile</button></>:<button className="btn dark" onClick={()=>{setDb(initial());go('Explore');notify('Demo data reset')}}>Reset demo data</button>}</div>;
  if(tab==='User management')return <><h2>User management</h2>{(db.users||[]).map(u=><div className="notice" key={u.name}><UserRound size={18}/><span>{u.name} · {u.role}</span><small className="status">{u.active?'Active':'Suspended'}</small><button className="text-btn" disabled={u.name===db.user?.name} onClick={()=>setDb(d=>({...d,users:d.users.map(x=>x.name===u.name?{...x,active:!x.active}:x)}))}>{u.active?'Suspend':'Restore'}</button></div>)}</>;
  if(tab==='Reports')return <div className="settings-box"><h2>Reports</h2><p>{db.auctions.length} total auctions · {db.auctions.reduce((s,a)=>s+a.bids,0)} total bids · {active.length} active auctions</p></div>;
  let rows=db.auctions;
  if(tab==='Watchlist')rows=rows.filter(a=>db.watch.includes(a.id));
  if(tab==='My bids')rows=rows.filter(a=>db.myBids.some(b=>b.id===a.id));
  if(tab==='Won auctions')rows=rows.filter(a=>a.end<=now&&db.myBids.some(b=>b.id===a.id&&b.amount===a.bid));
  if(tab==='Lost auctions')rows=rows.filter(a=>a.end<=now&&db.myBids.some(b=>b.id===a.id)&&!db.myBids.some(b=>b.id===a.id&&b.amount===a.bid));
  if(['My listings','Manage auctions','Manage bids','Auction results'].includes(tab)||page==='Seller dashboard')rows=mine;
  if(tab==='Auction results')rows=rows.filter(a=>a.end<=now);
  return <>
   {tab==='Overview'&&<div className="metrics">
    {(page==='Buyer dashboard'?[['Bids placed',db.myBids.length],['Watchlist',db.watch.length],['Active auctions',active.length]]:page==='Seller dashboard'?[['My listings',mine.length],['Active listings',mine.filter(a=>a.end>now).length],['Bids received',mine.reduce((s,a)=>s+a.bids,0)]]:[['Total auctions',db.auctions.length],['Live auctions',active.length],['Total bids',db.auctions.reduce((s,a)=>s+a.bids,0)]]).map(([l,v])=><div className="metric" key={l}><span>{l}</span><strong>{v}</strong></div>)}
   </div>}
   <div className="panel-heading"><h2>{tab==='Overview'?'Auction activity':tab}</h2>{page==='Seller dashboard'&&<button className="btn dark" onClick={newListing}><Plus size={16}/> New listing</button>}</div>
   {tableRows(rows)}
   {['Auction management','Manage auctions'].includes(tab)&&<div className="admin-actions">{rows.map(a=><div key={a.id}><span>{a.title}</span><button className="text-btn" onClick={()=>{setDb(d=>({...d,auctions:d.auctions.map(x=>x.id===a.id?{...x,status:x.status==='Suspended'?'Live':'Suspended'}:x)}));notify('Auction status updated')}}>{a.status==='Suspended'?'Resume':'Suspend'}</button></div>)}</div>}
  </>;
 }
 return <>
  <header className="topbar"><div className="header-inner">
   <button className="brand" onClick={()=>go('Explore')} aria-label="LiveBid home"><span className="brand-mark"><Gavel size={23} strokeWidth={2.5}/></span><span>Live<span className="brand-bid">Bid</span></span></button>
   <nav className={mobile?'nav open':'nav'}>{nav.map(n=><button key={n} className={page===n?'active':''} onClick={()=>go(n)}>{n}</button>)}</nav>
   <div className="header-actions">
    <div className="searchbox"><Search size={18}/><input aria-label="Search auctions" placeholder="Search auctions..." value={query} onChange={e=>{setQuery(e.target.value);if(!isMarket)setPage('Auctions');else if(page==='Categories')setPage('Auctions')}}/>{query&&<button aria-label="Clear search" onClick={()=>setQuery('')}><X size={15}/></button>}</div>
    {db.user?<><button className="icon-btn notification-btn" aria-label="Notifications" onClick={()=>go('Buyer dashboard','Notifications')}><Bell size={19}/>{unread>0&&<i/>}</button><div className="account-wrap"><button className="account-btn" onClick={()=>setMenu(!menu)}><UserRound size={17}/>{db.user.name.split(' ')[0]}<ChevronDown size={15}/></button>{menu&&<div className="dropdown">{['Buyer','Seller','Admin'].map(r=><button key={r} onClick={()=>requireRole(r)}>{r} dashboard</button>)}<button onClick={()=>{setDb(d=>({...d,user:null}));setMenu(false);go('Explore');notify('Signed out')}}><LogOut size={15}/> Sign out</button></div>}</div></>:<button className="btn dark sign-in" onClick={()=>{setRole('Buyer');setName('Alex Morgan');setPending(null);go('Sign in preview')}}><LogIn size={16}/> Sign in</button>}
    <button className="mobile-toggle icon-btn" aria-label="Toggle navigation" onClick={()=>setMobile(!mobile)}><Menu size={22}/></button>
   </div>
  </div></header>
  <main className="container">
   {page==='Sign in preview'&&<SignInPreview onBack={()=>go('Explore')} onDemo={()=>open({type:'login'})}/>}
   {isMarket&&<>
    {page==='Explore'&&!query&&featured&&<section className="hero">
     <div className="hero-art"><img src={imageUrl(featured)} alt="Featured auction"/></div>
     <div className="hero-copy"><div className="feature-label"><span/> FEATURED AUCTION</div><h1>{featured.title}</h1><p>{featured.description}</p>
      <div className="hero-bottom"><div className="hero-stat"><span>Current bid</span><strong>{money(featured.bid)}</strong></div><div className="hero-stat"><span><Clock3 size={13}/> Ends in</span><strong className="countdown">{remaining(featured.end,now)}</strong></div><button className="btn dark hero-btn" onClick={()=>detail(featured)}>View auction <ArrowRight size={17}/></button></div>
     </div><div className="hero-index"><span className="index-line"/> FEATURED LOT</div>
    </section>}
    {page==='Categories'&&<div className="page-intro"><div className="eyebrow">Marketplace</div><h1>Browse categories</h1><p>Explore auctions by the things you love.</p></div>}
    <section className="category-section"><div className="section-kicker">Browse categories</div><div className="category-list">{categories.map(({name,icon:Icon})=><button className={'category-chip '+(category===name?'selected':'')} key={name} onClick={()=>{setCategory(name);if(page==='Categories')setPage('Auctions')}}><Icon size={17}/>{name}</button>)}</div></section>
    <section className="listing-section"><div className="section-heading"><div><div className="heading-line"><h2>{query?'Search results':category==='All categories'?'Live auctions':category}</h2><span className="count-pill">{filtered.length} live</span></div><p>{query?'Results for “'+query+'”':'Discover items you can bid on right now.'}</p></div>
     <div className="sort-wrap"><ArrowDownUp size={16}/><select aria-label="Sort auctions" value={sort} onChange={e=>setSort(e.target.value)}>{['Ending soon','Lowest bid','Highest bid','Most bids'].map(s=><option key={s}>{s}</option>)}</select><ChevronDown size={14}/></div>
    </div>
    {filtered.length?<div className="card-grid">{filtered.map(a=><Card key={a.id} a={a}/>)}</div>:<div className="empty"><Search size={28}/><h3>No auctions found</h3><p>Try another search or category.</p><button className="btn dark" onClick={()=>{setQuery('');setCategory('All categories')}}>Clear filters</button></div>}
    </section>
   </>}
   {dashboard&&<><div className="page-intro"><div className="eyebrow">LiveBid workspace</div><h1>{page}</h1><p>Manage your auction activity and account.</p></div><div className="dashboard-layout"><aside className="side-nav">{dashTabs.map(t=><button className={tab===t?'selected':''} key={t} onClick={()=>selectTab(t)}>{t}</button>)}</aside><section className="dash-content">{dashboardContent()}</section></div></>}
  </main>
  <footer className="site-footer"><div className="footer-inner"><span>© LiveBid Marketplace</span><div><button onClick={()=>open({type:'about',title:'About us'})}>About</button><button onClick={()=>open({type:'about',title:'Terms & conditions'})}>Terms</button><button onClick={()=>open({type:'about',title:'Privacy policy'})}>Privacy</button><button onClick={()=>open({type:'about',title:'Contact us'})}>Contact</button></div></div></footer>
  {toast&&<div className="toast"><Check size={17}/>{toast}</div>}
  {modal&&<div className="overlay" onMouseDown={()=>{setModal(null);setPending(null)}}><div className={'dialog '+(modal.type==='detail'?'detail-dialog':'')} role="dialog" aria-modal="true" aria-label={modal.type} onMouseDown={e=>e.stopPropagation()}>
   <button className="close" aria-label="Close dialog" onClick={()=>{setModal(null);setPending(null)}}><X size={20}/></button>
   {modal.type==='detail'&&selected&&<><img className="detail-image" src={imageUrl(selected)} alt={selected.title}/><div className="dialog-content"><div className="eyebrow">{selected.category}</div><h2>{selected.title}</h2><p>{selected.description}</p><div className="detail-stats"><div><span>Current bid</span><strong>{money(selected.bid)}</strong></div><div><span>Time left</span><strong>{shortTime(selected.end,now)}</strong></div><div><span>Bids</span><strong>{selected.bids}</strong></div></div>
   {selected.end>now&&selected.status==='Live'?<form onSubmit={e=>{e.preventDefault();startBid(selected)}}><label htmlFor="bid">Your bid (minimum {money(selected.bid+selected.step)})</label><input id="bid" type="number" min={selected.bid+selected.step} step="any" value={bidAmount} onChange={e=>setBidAmount(e.target.value)} required/>{error&&<p className="error">{error}</p>}<button className="btn dark full" type="submit"><Gavel size={17}/> Place bid</button></form>:<p>This auction is unavailable.</p>}
   <button className="text-btn watch-action" onClick={()=>watch(selected.id)}><Heart size={17} fill={db.watch.includes(selected.id)?'currentColor':'none'}/> {db.watch.includes(selected.id)?'Remove from watchlist':'Add to watchlist'}</button></div></>}
   {modal.type==='login'&&<div className="dialog-content"><div className="eyebrow">Demo account</div><h2>Sign in to LiveBid</h2><p>Choose a role to explore the frontend.</p><form onSubmit={login}><label>Your name</label><input value={name} onChange={e=>setName(e.target.value)} required/><label>Account role</label><select value={role} onChange={e=>{const r=e.target.value;setRole(r);setName(r==='Seller'?'Studio Finds':r==='Admin'?'Demo Admin':'Alex Morgan')}}>{['Buyer','Seller','Admin'].map(r=><option key={r}>{r}</option>)}</select>{error&&<p className="error">{error}</p>}<button className="btn dark full">Continue <ArrowRight size={16}/></button></form></div>}
   {modal.type==='create'&&<div className="dialog-content"><div className="eyebrow">Seller workspace</div><h2>Create auction</h2><form onSubmit={saveAuction}><label>Title</label><input value={form.title||''} onChange={e=>setForm({...form,title:e.target.value})} required/><label>Category</label><select value={form.category} onChange={e=>setForm({...form,category:e.target.value})}>{categories.slice(1).map(c=><option key={c.name}>{c.name}</option>)}</select><label>Description</label><textarea value={form.description||''} onChange={e=>setForm({...form,description:e.target.value})}/><div className="form-row"><div><label>Starting bid ($)</label><input type="number" min="1" value={form.start} onChange={e=>setForm({...form,start:e.target.value})} required/></div><div><label>Duration (hours)</label><input type="number" min="1" value={form.hours} onChange={e=>setForm({...form,hours:e.target.value})} required/></div></div><label>Product image</label><select value={form.image} onChange={e=>setForm({...form,image:e.target.value})}>{['vintage','watch','headphones','chair','sneakers','art','laptop','camera'].map(i=><option key={i} value={i}>{i}</option>)}</select><label>Upload image (optional)</label><input type="file" accept="image/*" onChange={e=>{const f=e.target.files?.[0];if(!f)return;if(f.size>1500000){setError('Choose an image smaller than 1.5 MB.');return}const r=new FileReader();r.onload=()=>{setForm(v=>({...v,image:r.result}));setError('')};r.readAsDataURL(f)}}/>{error&&<p className="error">{error}</p>}<button className="btn dark full">Create listing <Plus size={16}/></button></form></div>}
   {modal.type==='about'&&<div className="dialog-content"><h2>{modal.title}</h2><p>{modal.title==='About us'?'LiveBid is a frontend auction marketplace demo for browsing, bidding and managing listings.':modal.title==='Contact us'?'For help with this demo, contact your platform administrator.':modal.title==='Privacy policy'?'Demo account and auction activity are stored in this browser.':'This demo does not process payments or real auction transactions.'}</p></div>}
  </div></div>}
 </>;
}
createRoot(document.getElementById('root')).render(<App/>);





