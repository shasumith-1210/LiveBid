import React, { useState } from 'react';
import { CalendarDays, LockKeyhole, Save, UserRound } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../auth/AuthContext';

export default function ProfilePage() {
  const { user, updateUser } = useAuth();

  const [profile, setProfile] = useState({
    full_name: user?.full_name || '',
    username: user?.username || '',
    email: user?.email || ''
  });
  const [password, setPassword] = useState({
    current_password: '',
    new_password: '',
    confirm_password: ''
  });
  const [profileBusy, setProfileBusy] = useState(false);
  const [passwordBusy, setPasswordBusy] = useState(false);
  const [profileMessage, setProfileMessage] = useState('');
  const [passwordMessage, setPasswordMessage] = useState('');
  const [profileError, setProfileError] = useState('');
  const [passwordError, setPasswordError] = useState('');

  const updateField = (field, value) =>
    setProfile(previous => ({ ...previous, [field]: value }));

  const saveProfile = async event => {
    event.preventDefault();
    setProfileBusy(true);
    setProfileError('');
    setProfileMessage('');

    try {
      const result = await api('/api/auth/me', {
        method: 'PATCH',
        body: profile
      });
      updateUser(result.user);
      setProfileMessage('Your profile has been updated successfully.');
    } catch (error) {
      setProfileError(error.message || 'Could not update your profile.');
    } finally {
      setProfileBusy(false);
    }
  };

  const changePassword = async event => {
    event.preventDefault();
    setPasswordError('');
    setPasswordMessage('');

    if (password.new_password !== password.confirm_password) {
      setPasswordError('The new passwords do not match.');
      return;
    }

    if (password.new_password.length < 8) {
      setPasswordError('Your new password must be at least 8 characters.');
      return;
    }

    setPasswordBusy(true);
    try {
      const { confirm_password, ...body } = password;
      const result = await api('/api/auth/change-password', {
        method: 'POST',
        body
      });
      setPasswordMessage(result.message || 'Password changed successfully.');
      setPassword({
        current_password: '',
        new_password: '',
        confirm_password: ''
      });
    } catch (error) {
      setPasswordError(error.message || 'Could not change your password.');
    } finally {
      setPasswordBusy(false);
    }
  };

  const created = user?.created_at
    ? new Date(user.created_at).toLocaleDateString(undefined, {
        day: 'numeric',
        month: 'long',
        year: 'numeric'
      })
    : 'Not available';

  return (
    <>
      <div className="page-intro">
        <div className="eyebrow">Account settings</div>
        <h1>My profile</h1>
        <p>Manage your personal information and account security.</p>
      </div>

      <div className="profile-layout">
        <section className="profile-card">
          <div className="profile-heading">
            <div className="profile-avatar"><UserRound size={27} /></div>
            <div>
              <h2>{user?.full_name}</h2>
              <p>@{user?.username}</p>
            </div>
          </div>
          <div className="profile-meta">
            <div><span>Account type</span><strong>{user?.role}</strong></div>
            <div><span>Email address</span><strong>{user?.email}</strong></div>
            <div><span>Member since</span><strong><CalendarDays size={15} /> {created}</strong></div>
          </div>
        </section>

        <section className="profile-card">
          <div className="profile-section-title">
            <UserRound size={19} />
            <div><h2>Edit profile</h2><p>Update your name and account details.</p></div>
          </div>
          <form className="profile-form" onSubmit={saveProfile}>
            <label htmlFor="profile-name">Full name</label>
            <input id="profile-name" value={profile.full_name}
              onChange={e => updateField('full_name', e.target.value)}
              maxLength={100} required />

            <label htmlFor="profile-username">Username</label>
            <input id="profile-username" value={profile.username}
              onChange={e => updateField('username', e.target.value)}
              minLength={3} maxLength={50} required />

            <label htmlFor="profile-email">Email address</label>
            <input id="profile-email" type="email" value={profile.email}
              onChange={e => updateField('email', e.target.value)}
              maxLength={120} required />

            {profileError && <p className="error" role="alert">{profileError}</p>}
            {profileMessage && <p className="success-message" role="status">{profileMessage}</p>}

            <button className="btn dark" type="submit" disabled={profileBusy}>
              <Save size={16} /> {profileBusy ? 'Saving...' : 'Save changes'}
            </button>
          </form>
        </section>

        <section className="profile-card">
          <div className="profile-section-title">
            <LockKeyhole size={19} />
            <div><h2>Change password</h2><p>Choose a strong password you haven't used before.</p></div>
          </div>
          <form className="profile-form" onSubmit={changePassword}>
            <label htmlFor="current-password">Current password</label>
            <input id="current-password" type="password"
              autoComplete="current-password"
              value={password.current_password}
              onChange={e => setPassword(p => ({ ...p, current_password: e.target.value }))}
              required />

            <label htmlFor="new-password">New password</label>
            <input id="new-password" type="password"
              autoComplete="new-password" minLength={8}
              value={password.new_password}
              onChange={e => setPassword(p => ({ ...p, new_password: e.target.value }))}
              required />

            <label htmlFor="confirm-password">Confirm new password</label>
            <input id="confirm-password" type="password"
              autoComplete="new-password"
              value={password.confirm_password}
              onChange={e => setPassword(p => ({ ...p, confirm_password: e.target.value }))}
              required />

            {passwordError && <p className="error" role="alert">{passwordError}</p>}
            {passwordMessage && <p className="success-message" role="status">{passwordMessage}</p>}

            <button className="btn dark" type="submit" disabled={passwordBusy}>
              <LockKeyhole size={16} /> {passwordBusy ? 'Updating...' : 'Update password'}
            </button>
          </form>
        </section>
      </div>
    </>
  );
}
