import React, { useEffect } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { X } from 'lucide-react';
import AuthForm from '../auth/AuthForm';
import { useAuth } from '../auth/AuthContext';
import { useMarket } from '../state/MarketContext';
import MarketPage from '../pages/MarketPage';

// /login and /register show the existing dialog over the marketplace.
export default function AuthRoute({ mode }) {
 const { user, ready } = useAuth();
 const { notify, pending, setPending, detail, setBidAmount } = useMarket();
 const location = useLocation(), navigate = useNavigate();
 const from = location.state?.from || '/';
 const close = () => { setPending(null); navigate('/'); };
 useEffect(() => {
  const onKey = e => { if (e.key === 'Escape') close(); };
  window.addEventListener('keydown', onKey);
  return () => window.removeEventListener('keydown', onKey);
 }, []);
 useEffect(() => {
  if (!user || !pending) return;
  detail(pending);
  setBidAmount(pending.amount);
  setPending(null);
 }, [user]);
 if (ready && user) return <Navigate to={from} replace />;
 return <><MarketPage />{ready && <div className="overlay" onMouseDown={close}><div className="dialog" role="dialog" aria-modal="true" aria-label={mode} onMouseDown={e => e.stopPropagation()}>
  <button className="close" aria-label="Close dialog" onClick={close}><X size={20} /></button>
  <AuthForm key={mode} mode={mode} state={location.state} onDone={() => notify('Signed in')} />
 </div></div>}</>;
}
