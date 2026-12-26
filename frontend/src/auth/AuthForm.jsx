
import React, { useState } from 'react';
import { ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuth } from './AuthContext';
import { resendVerification } from '../api/client';

export default function AuthForm({ mode, state, onDone }) {
  const auth = useAuth();

  const [values, setValues] = useState({
    full_name: '',
    username: '',
    email: '',
    identifier: '',
    password: '',
    account_type: 'buyer'
  });

  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [registered, setRegistered] = useState(false);
  const [resendMessage, setResendMessage] = useState('');
  const [showResend, setShowResend] = useState(false);
  const [resendEmail, setResendEmail] = useState('');

  const signup = mode === 'register';

  const field = (name, label, props = {}) => (
    <>
      <label htmlFor={name}>{label}</label>
      <input
        id={name}
        value={values[name]}
        onChange={e => setValues({
          ...values,
          [name]: e.target.value
        })}
        required
        {...props}
      />
    </>
  );

  async function submit(e) {
    e.preventDefault();
    setError('');
    setBusy(true);
    setShowResend(false);
    setResendMessage('');

    try {
      const { identifier, ...details } = values;

      if (signup) {
        await auth.register(details);
        setRegistered(true);
        return;
      }

      await auth.login(identifier, values.password);
      onDone();
    } catch (err) {
      setError(err.message);
      setShowResend(err.code === 'EMAIL_NOT_VERIFIED');
    } finally {
      setBusy(false);
    }
  }

  async function resend() {
    const email = signup ? values.email : resendEmail;

    if (!email.trim()) {
      setError('Please enter your registered email address.');
      return;
    }

    setBusy(true);
    setError('');
    setResendMessage('');

    try {
      await resendVerification(email.trim());

      setResendMessage(
        'If your account needs verification, a new verification email will be sent.'
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (registered) {
    return (
      <div className="dialog-content">
        <div className="eyebrow">Email verification</div>

        <h2>Check your email</h2>

        <p>
          Your LiveBid account has been created.
          Please check your inbox and click the verification
          link before signing in.
        </p>

        <p>
          Registered email: <strong>{values.email}</strong>
        </p>

        {resendMessage && (
          <p role="status">{resendMessage}</p>
        )}

        {error && (
          <p className="error" role="alert">{error}</p>
        )}

        <button
          className="btn dark full"
          type="button"
          onClick={resend}
          disabled={busy}
        >
          {busy ? 'Please wait...' : 'Resend verification email'}
          <ArrowRight size={16} />
        </button>

        <Link
          className="text-btn watch-action"
          to="/login"
          state={state}
          replace
        >
          Back to sign in
        </Link>
      </div>
    );
  }

  return (
    <div className="dialog-content">
      <div className="eyebrow">Your account</div>

      <h2>
        {signup ? 'Create your account' : 'Sign in to LiveBid'}
      </h2>

      <form onSubmit={submit}>
        {signup ? (
          <>
            {field('full_name', 'Full name', {
              autoComplete: 'name',
              maxLength: 100
            })}

            {field('username', 'Username', {
              autoComplete: 'username',
              minLength: 3,
              maxLength: 50
            })}

            {field('email', 'Email', {
              type: 'email',
              autoComplete: 'email',
              maxLength: 120
            })}
          </>
        ) : (
          field('identifier', 'Username or email', {
            autoComplete: 'username'
          })
        )}

        {field('password', 'Password', {
          type: 'password',
          autoComplete: signup ? 'new-password' : 'current-password',
          minLength: signup ? 8 : undefined
        })}

        {signup && (
          <>
            <label htmlFor="account_type">Account type</label>

            <select
              id="account_type"
              value={values.account_type}
              onChange={e => setValues({
                ...values,
                account_type: e.target.value
              })}
            >
              <option value="buyer">Buyer</option>
              <option value="seller">Seller</option>
            </select>
          </>
        )}

        {error && (
          <p className="error" role="alert">{error}</p>
        )}

        {showResend && (
          <>
            <label htmlFor="resend-email">
              Registered email address
            </label>

            <input
              id="resend-email"
              type="email"
              placeholder="Enter your registered email"
              autoComplete="email"
              value={resendEmail}
              onChange={e => setResendEmail(e.target.value)}
              required
            />

            <button
              className="text-btn watch-action"
              type="button"
              onClick={resend}
              disabled={busy}
            >
              {busy ? 'Sending...' : 'Resend verification email'}
            </button>
          </>
        )}

        {resendMessage && (
          <p role="status">{resendMessage}</p>
        )}

        <button
          className="btn dark full"
          type="submit"
          disabled={busy}
        >
          {busy ? 'Please wait...' : 'Continue'}
          <ArrowRight size={16} />
        </button>
      </form>

      {!signup && (
        <Link
          className="text-btn watch-action"
          to="/forgot-password"
        >
          Forgot your password?
        </Link>
      )}

      <Link
        className="text-btn watch-action"
        to={signup ? '/login' : '/register'}
        state={state}
        replace
      >
        {signup
          ? 'Already have an account? Sign in'
          : 'New here? Create an account'}
      </Link>
    </div>
  );
}
