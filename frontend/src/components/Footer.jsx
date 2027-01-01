import React from 'react';
import { useMarket } from '../state/MarketContext';

export default function Footer() {
 const {open}=useMarket();
 return <footer className="site-footer"><div className="footer-inner"><span>© LiveBid Marketplace</span><div><button onClick={()=>open({type:'about',title:'About us'})}>About</button><button onClick={()=>open({type:'about',title:'Terms & conditions'})}>Terms</button><button onClick={()=>open({type:'about',title:'Privacy policy'})}>Privacy</button><button onClick={()=>open({type:'about',title:'Contact us'})}>Contact</button></div></div></footer>;
}
