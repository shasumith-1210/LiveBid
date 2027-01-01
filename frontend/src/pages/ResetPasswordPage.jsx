import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { resetPassword } from '../api/client';

export default function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token') || '';

  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setError('');

    if (password !== confirmPassword) {
      setError('The passwords do not match.');
      return;
    }

    if (password.length < 8) {
      setError('Password must be at least 8 characters.');
      return;
    }

    setBusy(true);

    try {
      await resetPassword(token, password);
      setSuccess(true);
    } catch (err) {
      setError(err.message || 'Could not reset your password.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="container">
      <div className="page-intro">
        <div className="eyebrow">Account security</div>
        <h1>Reset your password</h1>
        <p>Choose a new password for your LiveBid account.</p>
      </div>

      <section className="settings-box" style={{ maxWidth: 480 }}>
        {success ? (
          <>
            <h2>Password updated</h2>
            <p>Your password has been reset successfully. Please sign in with your new password.</p>
            <Link className="btn dark" to="/login">Sign in</Link>
          </>
        ) : !token ? (
          <>
            <p className="error">This password reset link is missing its token.</p>
            <Link className="text-btn" to="/forgot-password">Request another reset link</Link>
          </>
        ) : (
          <form className="profile-form" onSubmit={submit}>
            <label htmlFor="new-password">New password</label>
            <input
              id="new-password"
              type="password"
              autoComplete="new-password"
              minLength={8}
              required
              value={password}
              onChange={event => setPassword(event.target.value)}
            />

            <label htmlFor="confirm-password">Confirm new password</label>
            <input
              id="confirm-password"
              type="password"
              autoComplete="new-password"
              minLength={8}
              required
              value={confirmPassword}
              onChange={event => setConfirmPassword(event.target.value)}
            />

            {error && <p className="error" role="alert">{error}</p>}

            <button className="btn dark" type="submit" disabled={busy}>
              {busy ? 'Updating...' : 'Update password'}
              <ArrowRight size={16} />
            </button>
          </form>
        )}
      </section>
    </main>
  );
}
