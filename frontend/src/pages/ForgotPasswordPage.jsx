import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, ArrowRight } from 'lucide-react';
import { requestPasswordReset } from '../api/client';

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [sent, setSent] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');

    try {
      await requestPasswordReset(email.trim());
      setSent(true);
    } catch (err) {
      setError(err.message || 'Could not process your request.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="container">
      <div className="page-intro">
        <div className="eyebrow">Account recovery</div>
        <h1>Forgot your password?</h1>
        <p>Enter your registered email address to request a password reset link.</p>
      </div>

      <section className="settings-box" style={{ maxWidth: 480 }}>
        {sent ? (
          <>
            <h2>Check your inbox</h2>
            <p>
              If an account exists for that email, a password reset link will be sent.
              Please check your inbox.
            </p>
          </>
        ) : (
          <form className="profile-form" onSubmit={submit}>
            <label htmlFor="reset-email">Email address</label>
            <input
              id="reset-email"
              type="email"
              autoComplete="email"
              maxLength={120}
              required
              value={email}
              onChange={event => setEmail(event.target.value)}
            />

            {error && <p className="error" role="alert">{error}</p>}

            <button className="btn dark" type="submit" disabled={busy}>
              {busy ? 'Sending...' : 'Send reset link'}
              <ArrowRight size={16} />
            </button>
          </form>
        )}

        <Link className="text-btn" to="/login">
          <ArrowLeft size={15} /> Back to sign in
        </Link>
      </section>
    </main>
  );
}
