import React from 'react';
import { Bell, ChevronDown, Gavel, LogIn, LogOut, Menu, Search, UserRound, X } from 'lucide-react';
import { useMarket } from '../state/MarketContext';

export default function Header() {
 const {db,auth,user,navigate,page,setPage,query,setQuery,menu,setMenu,mobile,setMobile,setPending,notify,go,open,active}=useMarket();
 const nav=['Explore','Auctions','Categories'];
 const isMarket=nav.includes(page);
 const unread=db.notifications.filter(n=>!n.read).length;
 const openProfile=()=>{navigate('/profile');setMenu(false);setMobile(false)};
 return <header className="topbar"><div className="header-inner">
   <button className="brand" onClick={()=>go('Explore')} aria-label="LiveBid home"><span className="brand-mark"><Gavel size={23} strokeWidth={2.5}/></span><span>Live<span className="brand-bid">Bid</span></span></button>
   <nav className={mobile?'nav open':'nav'}>{nav.map(n=><button key={n} className={page===n?'active':''} onClick={()=>go(n)}>{n}</button>)}</nav>
   <div className="header-actions">
    <div className="searchbox"><Search size={18}/><input aria-label="Search auctions" placeholder="Search auctions..." value={query} onChange={e=>{setQuery(e.target.value);if(!isMarket)setPage('Auctions');else if(page==='Categories')setPage('Auctions')}}/>{query&&<button aria-label="Clear search" onClick={()=>setQuery('')}><X size={15}/></button>}</div>
    {user?<><button className="icon-btn notification-btn" aria-label="Notifications" onClick={()=>go('Buyer dashboard','Notifications')}><Bell size={19}/>{unread>0&&<i/>}</button><div className="account-wrap"><button className="account-btn" onClick={()=>setMenu(!menu)}><UserRound size={17}/>{user.name.split(' ')[0]}<ChevronDown size={15}/></button>{menu&&<div className="dropdown"><button onClick={openProfile}><UserRound size={15}/> My profile</button>{user?.role==='admin'&&<button onClick={()=>{navigate('/admin');setMenu(false);setMobile(false)}}>Admin dashboard</button>}{(user?.role==='seller'?['Buyer','Seller']:user?.role==='admin'?[]:['Buyer']).map(r=><button key={r} onClick={()=>go(r+' dashboard')}>{r} dashboard</button>)}<button onClick={()=>{go('Explore');auth.logout().then(()=>notify('Signed out')).catch(e=>notify(e.message))}}><LogOut size={15}/> Sign out</button></div>}</div></>:<button className="btn dark sign-in" onClick={()=>{setPending(null);navigate('/login')}}><LogIn size={16}/> Sign in</button>}
    <button className="mobile-toggle icon-btn" aria-label="Toggle navigation" onClick={()=>setMobile(!mobile)}><Menu size={22}/></button>
   </div>
  </div></header>;
}
