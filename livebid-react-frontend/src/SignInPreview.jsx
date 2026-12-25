import React from 'react';
import { ArrowLeft, ArrowRight, Eye, Gavel, LockKeyhole, Mail, ShieldCheck } from 'lucide-react';
import './SignInPreview.css';

export default function SignInPreview({ onBack, onDemo }) {
  return <section className="signin-preview">
    <div className="signin-story">
      <div className="signin-story-brand"><span><Gavel size={22}/></span> LiveBid</div>
      <div className="signin-story-copy">
        <div className="signin-overline">AUCTION MARKETPLACE</div>
        <h1>Welcome back to LiveBid.</h1>
        <p>Explore live auctions, follow your favorite listings, and manage your bidding activity.</p>
      </div>
      <div className="signin-story-image"><img src="/images/vintage.jpg" alt="Camera featured in the marketplace"/></div>
    </div>
    <div className="signin-panel">
      <button className="signin-back" onClick={onBack}><ArrowLeft size={16}/> Back to marketplace</button>
      <div className="signin-heading">
        <div className="signin-overline">ACCOUNT PREVIEW</div>
        <h2>Sign in</h2>
        <p>Preview of the LiveBid account screen.</p>
      </div>
      <div className="signin-fields">
        <div className="signin-field-label">Email address</div>
        <div className="signin-field" aria-label="Email address field preview"><Mail size={18}/><span>you@example.com</span></div>
        <div className="signin-field-label">Password</div>
        <div className="signin-field" aria-label="Password field preview"><LockKeyhole size={18}/><span>••••••••••</span><Eye size={17} className="signin-eye"/></div>
        <div className="captcha-preview"><div className="captcha-square"/><div><strong>CAPTCHA preview</strong><small>Visual placeholder</small></div><ShieldCheck size={24}/></div>
        <button className="signin-demo" onClick={onDemo}>Continue to demo workspace <ArrowRight size={17}/></button>
        <p className="signin-disclaimer">This screen is a visual mockup. No credentials are collected.</p>
      </div>
    </div>
  </section>;
}
