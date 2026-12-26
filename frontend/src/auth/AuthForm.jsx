import React, { useState } from 'react';
import { ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuth } from './AuthContext';

export default function AuthForm({ mode, state, onDone }) {
  const auth = useAuth();
  const [values, setValues] = useState({ full_name: '', username: '', email: '', identifier: '', password: '', account_type: 'buyer' });
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const signup = mode === 'register';
  const field = (name, label, props) => <>
    <label htmlFor={name}>{label}</label>
    <input id={name} value={values[name]} onChange={e => setValues({ ...values, [name]: e.target.value })} required {...props} />
  </>;
  async function submit(e) {
    e.preventDefault(); setError(''); setBusy(true);
    try {
      const { identifier, ...details } = values;
      if (signup) await auth.register(details);
      else await auth.login(identifier, values.password);
      onDone();
    } catch (err) { setError(err.message); setBusy(false); }
  }
  return <div className="dialog-content">
    <div className="eyebrow">Your account</div>
    <h2>{signup ? 'Create your account' : 'Sign in to LiveBid'}</h2>
    <form onSubmit={submit}>
      {signup ? <>
        {field('full_name', 'Full name', { autoComplete: 'name', maxLength: 100 })}
        {field('username', 'Username', { autoComplete: 'username', minLength: 3, maxLength: 50 })}
        {field('email', 'Email', { type: 'email', autoComplete: 'email', maxLength: 120 })}
      </> : field('identifier', 'Username or email', { autoComplete: 'username' })}
      {field('password', 'Password', { type: 'password', autoComplete: signup ? 'new-password' : 'current-password', minLength: signup ? 8 : undefined })}
      {signup && <>
        <label htmlFor="account_type">Account type</label>
        <select id="account_type" value={values.account_type} onChange={e => setValues({ ...values, account_type: e.target.value })}>
          <option value="buyer">Buyer</option><option value="seller">Seller</option>
        </select>
      </>}
      {error && <p className="error" role="alert">{error}</p>}
      <button className="btn dark full" disabled={busy}>{busy ? 'Please wait…' : 'Continue'} <ArrowRight size={16} /></button>
    </form>
    <Link className="text-btn watch-action" to={signup ? '/login' : '/register'} state={state} replace>
      {signup ? 'Already have an account? Sign in' : 'New here? Create an account'}
    </Link>
  </div>;
}
