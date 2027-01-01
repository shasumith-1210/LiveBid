import React from 'react';
import { ArrowDownUp, ArrowRight, ChevronDown, Clock3, Search } from 'lucide-react';
import { categories } from '../data/catalog';
import { imageUrl, money, remaining, shortTime } from '../lib/format';
import AuctionCard from '../components/AuctionCard';
import { useMarket } from '../state/MarketContext';

export default function MarketPage() {
 const {now,page,setPage,category,setCategory,query,setQuery,sort,setSort,detail,featured,filtered,market,pageNo,setPageNo,refresh}=useMarket();
 return <>
    {page==='Explore'&&!query&&featured&&<section className="hero">
     <div className="hero-art"><img src={imageUrl(featured)} alt="Featured auction"/></div>
     <div className="hero-copy"><div className="feature-label"><span/> FEATURED AUCTION</div><h1>{featured.title}</h1><p>{featured.description}</p>
      <div className="hero-bottom"><div className="hero-stat"><span>Current bid</span><strong>{money(featured.bid,featured.currency)}</strong></div><div className="hero-stat"><span><Clock3 size={13}/> Ends in</span><strong className="countdown">{remaining(featured.end,now)}</strong></div><button className="btn dark hero-btn" onClick={()=>detail(featured)}>View auction <ArrowRight size={17}/></button></div>
     </div><div className="hero-index"><span className="index-line"/> FEATURED LOT</div>
    </section>}
    {page==='Categories'&&<div className="page-intro"><div className="eyebrow">Marketplace</div><h1>Browse categories</h1><p>Explore auctions by the things you love.</p></div>}
    <section className="category-section"><div className="section-kicker">Browse categories</div><div className="category-list">{categories.map(({name,icon:Icon})=><button className={'category-chip '+(category===name?'selected':'')} key={name} onClick={()=>{setCategory(name);if(page==='Categories')setPage('Auctions')}}><Icon size={17}/>{name}</button>)}</div></section>
    <section className="listing-section"><div className="section-heading"><div><div className="heading-line"><h2>{query?'Search results':category==='All categories'?'Live auctions':category}</h2><span className="count-pill">{market.total} live</span></div><p>{query?'Results for “'+query+'”':'Discover items you can bid on right now.'}</p></div>
     <div className="sort-wrap"><ArrowDownUp size={16}/><select aria-label="Sort auctions" value={sort} onChange={e=>setSort(e.target.value)}>{['Ending soon','Lowest bid','Highest bid','Most bids'].map(s=><option key={s}>{s}</option>)}</select><ChevronDown size={14}/></div>
    </div>
    {market.error?<div className="empty" role="alert"><h3>Could not load auctions</h3><p>{market.error}</p><button className="btn dark" onClick={refresh}>Try again</button></div>:market.loading?<div className="empty" role="status">Loading auctions…</div>:filtered.length?<div className="card-grid">{filtered.map(a=><AuctionCard key={a.id} a={a}/>)}</div>:<div className="empty"><Search size={28}/><h3>No auctions found</h3><p>Try another search or category.</p><button className="btn dark" onClick={()=>{setQuery('');setCategory('All categories')}}>Clear filters</button></div>}
    {market.pages>1&&<div className="section-heading"><button className="text-btn" disabled={pageNo<=1} onClick={()=>setPageNo(pageNo-1)}>Previous</button><span>Page {pageNo} of {market.pages}</span><button className="text-btn" disabled={pageNo>=market.pages} onClick={()=>setPageNo(pageNo+1)}>Next</button></div>}
    </section>
   </>;
}
