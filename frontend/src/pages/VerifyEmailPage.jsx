
import React, { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight } from 'lucide-react';
import {
  verifyEmail,
  resendVerification
} from '../api/client';

export default function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token');

  const started = useRef(false);

  const [status, setStatus] = useState('verifying');
  const [message, setMessage] = useState('');
  const [email, setEmail] = useState('');
  const [resendMessage, setResendMessage] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!token || started.current) {
      if (!token) {
        setStatus('error');
        setMessage('The verification link is missing its token.');
      }
      return;
    }

    started.current = true;

    verifyEmail(token)
      .then(() => {
        setStatus('success');
        setMessage('Your email has been successfully verified. You can now sign in.');
      })
      .catch(err => {
        setStatus('error');
        setMessage(err.message || 'Verification failed. The link may have expired.');
      });
  }, [token]);

  async function resend(event) {
    event.preventDefault();
    setBusy(true);
    setResendMessage('');

    try {
      await resendVerification(email.trim());
      setResendMessage(
        'If your account needs verification, a new email will be sent.'
      );
    } catch (err) {
      setResendMessage(err.message || 'Could not process the request.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="container">
      <div className="page-intro">
        <div className="eyebrow">Email verification</div>
        <h1>
          {status === 'verifying'
            ? 'Verifying your email...'
            : status === 'success'
              ? 'Email verified!'
              : 'Verification unsuccessful'}
        </h1>

        <p role="status">
          {status === 'verifying'
            ? 'Please wait while we verify your email address.'
            : message}
        </p>
      </div>

      <section className="settings-box" style={{ maxWidth: 480 }}>
        {status === 'success' && (
          <Link className="btn dark" to="/login">
            Sign in to LiveBid
            <ArrowRight size={16} />
          </Link>
        )}

        {status === 'error' && (
          <>
            <h2>Request another verification email</h2>

            <form className="profile-form" onSubmit={resend}>
              <label htmlFor="verification-email">
                Email address
              </label>

              <input
                id="verification-email"
                type="email"
                autoComplete="email"
                maxLength={120}
                required
                value={email}
                onChange={event => setEmail(event.target.value)}
              />

              <button
                className="btn dark"
                type="submit"
                disabled={busy}
              >
                {busy ? 'Sending...' : 'Resend verification email'}
                <ArrowRight size={16} />
              </button>
            </form>

            {resendMessage && (
              <p role="status">{resendMessage}</p>
            )}
          </>
        )}

        <Link className="text-btn" to="/login">
          <ArrowLeft size={15} />
          Back to sign in
        </Link>
      </section>
    </main>
  );
}
