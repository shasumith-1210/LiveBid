import React from 'react';
import { tabsFor } from '../routes/paths';
import DashboardContent from './DashboardContent';
import { useMarket } from '../state/MarketContext';

export default function DashboardPage() {
 const {page,tab,go,selected,newListing}=useMarket();
 const selectTab=t=>{go(page,t);if(t==='Create auction')newListing()};
 return <><div className="page-intro"><div className="eyebrow">LiveBid workspace</div><h1>{page}</h1><p>Manage your auction activity and account.</p></div><div className="dashboard-layout"><aside className="side-nav">{tabsFor[page].map(t=><button className={tab===t?'selected':''} key={t} onClick={()=>selectTab(t)}>{t}</button>)}</aside><section className="dash-content"><DashboardContent/></section></div></>;
}
