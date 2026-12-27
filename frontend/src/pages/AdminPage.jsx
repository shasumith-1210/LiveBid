import React, { useCallback, useEffect, useState } from 'react';
import { api } from '../api/client';

const cardStyle = {
  background: '#fff',
  border: '1px solid #e5e7eb',
  borderRadius: 12,
  padding: 20,
};

const buttonStyle = {
  border: '1px solid #d1d5db',
  borderRadius: 7,
  padding: '7px 12px',
  cursor: 'pointer',
  background: '#fff',
};

export default function AdminPage() {
  const [overview, setOverview] = useState(null);
  const [users, setUsers] = useState([]);
  const [pagination, setPagination] = useState({
    page: 1, per_page: 20, total: 0, pages: 1,
  });
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadData = useCallback(async (page = 1) => {
    setLoading(true);
    setError('');

    try {
      const [stats, result] = await Promise.all([
        api('/api/admin/overview'),
        api(`/api/admin/users?page=${page}&per_page=20`),
      ]);

      setOverview(stats);
      setUsers(result.users);
      setPagination(result.pagination);
    } catch (e) {
      setError(e.message || 'Unable to load admin dashboard.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData(1);
  }, [loadData]);

  async function changeStatus(user) {
    const nextStatus = !user.is_active;
    const action = nextStatus ? 'restore' : 'suspend';

    if (!window.confirm(`Are you sure you want to ${action} ${user.username}?`)) {
      return;
    }

    setBusyId(user.id);
    setError('');
    setNotice('');

    try {
      await api(`/api/admin/users/${user.id}/status`, {
        method: 'PATCH',
        body: { is_active: nextStatus },
      });

      setNotice(`${user.username} has been ${nextStatus ? 'restored' : 'suspended'}.`);
      await loadData(pagination.page);
    } catch (e) {
      setError(e.message || 'Unable to update account.');
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section style={{ padding: '28px 0 48px' }}>
      <div style={{
        display: 'flex', justifyContent: 'space-between',
        alignItems: 'center', flexWrap: 'wrap', gap: 12,
        marginBottom: 24,
      }}>
        <div>
          <h1 style={{ margin: 0 }}>Admin dashboard</h1>
          <p style={{ color: '#64748b', marginBottom: 0 }}>
            Platform overview and user management
          </p>
        </div>
        <button style={buttonStyle} onClick={() => loadData(pagination.page)} disabled={loading}>
          Refresh
        </button>
      </div>

      {error && (
        <div role="alert" style={{
          padding: 12, marginBottom: 16, borderRadius: 8,
          background: '#fef2f2', color: '#991b1b',
        }}>
          {error}
        </div>
      )}

      {notice && (
        <div role="status" style={{
          padding: 12, marginBottom: 16, borderRadius: 8,
          background: '#f0fdf4', color: '#166534',
        }}>
          {notice}
        </div>
      )}

      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))',
        gap: 14,
        marginBottom: 28,
      }}>
        {[
          ['Total users', overview?.total_users],
          ['Total auctions', overview?.total_auctions],
          ['Active auctions', overview?.active_auctions],
          ['Total bids', overview?.total_bids],
        ].map(([label, value]) => (
          <div key={label} style={cardStyle}>
            <div style={{ color: '#64748b', fontSize: 14 }}>{label}</div>
            <div style={{ fontSize: 30, fontWeight: 700, marginTop: 8 }}>
              {loading && value === undefined ? '—' : (value ?? 0).toLocaleString()}
            </div>
          </div>
        ))}
      </div>

      <div style={{ ...cardStyle, padding: 0, overflow: 'hidden' }}>
        <div style={{
          padding: 18, borderBottom: '1px solid #e5e7eb',
          display: 'flex', justifyContent: 'space-between',
          alignItems: 'center', gap: 12, flexWrap: 'wrap',
        }}>
          <h2 style={{ margin: 0, fontSize: 19 }}>User management</h2>
          <span style={{ color: '#64748b', fontSize: 14 }}>
            {pagination.total} registered users
          </span>
        </div>

        {loading ? (
          <p role="status" style={{ padding: 20 }}>Loading users…</p>
        ) : users.length === 0 ? (
          <p style={{ padding: 20 }}>No users found.</p>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{
              width: '100%', borderCollapse: 'collapse',
              textAlign: 'left', minWidth: 650,
            }}>
              <thead>
                <tr style={{ background: '#f8fafc' }}>
                  {['User', 'Role', 'Verification', 'Status', 'Joined', 'Action'].map(label => (
                    <th key={label} style={{
                      padding: 12, fontSize: 13, color: '#475569',
                      borderBottom: '1px solid #e5e7eb',
                    }}>
                      {label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {users.map(user => (
                  <tr key={user.id}>
                    <td style={{ padding: 12, borderBottom: '1px solid #e5e7eb' }}>
                      <strong>{user.full_name || user.username}</strong>
                      <div style={{ color: '#64748b', fontSize: 13 }}>
                        @{user.username}
                      </div>
                    </td>
                    <td style={{ padding: 12, borderBottom: '1px solid #e5e7eb' }}>
                      {user.role}
                    </td>
                    <td style={{ padding: 12, borderBottom: '1px solid #e5e7eb' }}>
                      {user.is_verified ? 'Verified' : 'Unverified'}
                    </td>
                    <td style={{ padding: 12, borderBottom: '1px solid #e5e7eb' }}>
                      {user.is_active ? 'Active' : 'Suspended'}
                    </td>
                    <td style={{ padding: 12, borderBottom: '1px solid #e5e7eb', whiteSpace: 'nowrap' }}>
                      {user.created_at
                        ? new Date(user.created_at).toLocaleDateString()
                        : '—'}
                    </td>
                    <td style={{ padding: 12, borderBottom: '1px solid #e5e7eb' }}>
                      {user.role === 'admin' ? (
                        <span style={{ color: '#64748b', fontSize: 13 }}>Protected</span>
                      ) : (
                        <button
                          style={buttonStyle}
                          disabled={busyId === user.id}
                          onClick={() => changeStatus(user)}
                        >
                          {busyId === user.id
                            ? 'Saving…'
                            : user.is_active ? 'Suspend' : 'Restore'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div style={{
          padding: 14, borderTop: '1px solid #e5e7eb',
          display: 'flex', justifyContent: 'space-between',
          alignItems: 'center', gap: 12,
        }}>
          <span style={{ color: '#64748b', fontSize: 14 }}>
            Page {pagination.page} of {Math.max(1, pagination.pages)}
          </span>
          <div style={{ display: 'flex', gap: 8 }}>
            <button
              style={buttonStyle}
              disabled={loading || pagination.page <= 1}
              onClick={() => loadData(pagination.page - 1)}
            >
              Previous
            </button>
            <button
              style={buttonStyle}
              disabled={loading || pagination.page >= pagination.pages}
              onClick={() => loadData(pagination.page + 1)}
            >
              Next
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
