import React from 'react';
import { Check } from 'lucide-react';
import Header from './components/Header';
import Footer from './components/Footer';
import Dialogs from './components/Dialogs';
import AppRoutes from './routes/AppRoutes';
import { useMarket } from './state/MarketContext';

export default function App() {
 const { toast } = useMarket();
 return <>
  <Header />
  <main className="container"><AppRoutes /></main>
  <Footer />
  {toast && <div className="toast"><Check size={17} />{toast}</div>}
  <Dialogs />
 </>;
}
