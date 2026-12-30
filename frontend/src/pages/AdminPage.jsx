import React, { useCallback, useEffect, useState } from 'react';
import { api, BASE } from '../api/client';
import './AdminPage.css';

const dateText = value => value ? new Date(value).toLocaleString() : '—';

const moneyText = (value, currency = 'INR') => {
  if (value == null) return '—';
  return `${currency} ${Number(value).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
};

const imageUrl = auction => {
  if (!auction?.image_url) return '';
  return /^https?:\/\//i.test(auction.image_url)
    ? auction.image_url
    : `${BASE}${auction.image_url}`;
};

const statusLabel = auction => {
  if (auction.deleted_at) return 'Deleted';
  return ({
    active: 'Live',
    upcoming: 'Upcoming',
    completed: 'Completed',
    cancelled: 'Cancelled',
  })[String(auction.status || '').toLowerCase()] || auction.status || 'Unknown';
};

function Status({ auction }) {
  const label = statusLabel(auction);
  const type = auction.deleted_at
    ? 'deleted'
    : String(auction.status || '').toLowerCase();

  return <span className={`admin-status ${type}`}>{label}</span>;
}

function AuctionImage({ auction, large = false }) {
  const [failed, setFailed] = useState(false);
  const src = imageUrl(auction);

  if (!src || failed) {
    return (
      <div className={`admin-auction-image admin-image-placeholder ${large ? 'large' : ''}`}>
        <span>LIVEBID</span>
        <strong>{auction?.title?.slice(0, 1)?.toUpperCase() || '?'}</strong>
      </div>
    );
  }

  return (
    <img
      className={`admin-auction-image ${large ? 'large' : ''}`}
      src={src}
      alt={auction?.title || 'Auction item'}
      onError={() => setFailed(true)}
    />
  );
}

export default function AdminPage() {
  const [overview, setOverview] = useState(null);
  const [users, setUsers] = useState([]);
  const [userPagination, setUserPagination] = useState({
    page: 1, per_page: 20, total: 0, pages: 1,
  });

  const [auctions, setAuctions] = useState([]);
  const [auctionPagination, setAuctionPagination] = useState({
    page: 1, per_page: 20, total: 0, pages: 1,
  });
  const [auctionPage, setAuctionPage] = useState(1);
  const [search, setSearch] = useState('');
  const [searchInput, setSearchInput] = useState('');
  const [includeDeleted, setIncludeDeleted] = useState(true);
  const [selected, setSelected] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadAuctions = useCallback(async (
    page = 1,
    term = search,
    showDeleted = includeDeleted
  ) => {
    const params = new URLSearchParams({
      page: String(page),
      per_page: '20',
      include_deleted: String(showDeleted),
    });

    if (term.trim()) params.set('search', term.trim());

    const result = await api(`/api/admin/auctions?${params}`);
    setAuctions(result.auctions || []);
    setAuctionPagination(result.pagination);
    setAuctionPage(page);
  }, [search, includeDeleted]);

  const loadData = useCallback(async (userPage = 1) => {
    setLoading(true);
    setError('');

    try {
      const [stats, userResult] = await Promise.all([
        api('/api/admin/overview'),
        api(`/api/admin/users?page=${userPage}&per_page=20`),
      ]);

      setOverview(stats);
      setUsers(userResult.users || []);
      setUserPagination(userResult.pagination);
      await loadAuctions(auctionPage);
    } catch (e) {
      setError(e.message || 'Unable to load admin dashboard.');
    } finally {
      setLoading(false);
    }
  }, [loadAuctions, auctionPage]);

  useEffect(() => {
    loadData(1);
  }, []);

  async function changeStatus(user) {
    const nextStatus = !user.is_active;
    const action = nextStatus ? 'restore' : 'suspend';

    if (!window.confirm(`Are you sure you want to ${action} ${user.username}?`)) return;

    setBusyId(user.id);
    setError('');
    setNotice('');

    try {
      await api(`/api/admin/users/${user.id}/status`, {
        method: 'PATCH',
        body: { is_active: nextStatus },
      });

      setNotice(`${user.username} has been ${nextStatus ? 'restored' : 'suspended'}.`);

      const result = await api(`/api/admin/users?page=${userPagination.page}&per_page=20`);
      setUsers(result.users || []);
      setUserPagination(result.pagination);
    } catch (e) {
      setError(e.message || 'Unable to update account.');
    } finally {
      setBusyId(null);
    }
  }

  async function openAuction(auction) {
    setSelected(null);
    setDetailLoading(true);
    setError('');

    try {
      const result = await api(`/api/admin/auctions/${auction.id}`);
      setSelected(result.auction);
    } catch (e) {
      setError(e.message || 'Unable to load auction details.');
    } finally {
      setDetailLoading(false);
    }
  }

  async function deleteAuction(auction) {
    if (!window.confirm(
      `Delete "${auction.title}" from the marketplace? Its bids and history will be retained for records.`
    )) return;

    setBusyId(auction.id);
    setError('');
    setNotice('');

    try {
      await api(`/api/admin/auctions/${auction.id}/soft-delete`, {
        method: 'DELETE',
      });

      setNotice(`"${auction.title}" has been deleted from the marketplace. Its records are retained.`);

      await loadAuctions(auctionPage);

      if (selected?.id === auction.id) {
        const result = await api(`/api/admin/auctions/${auction.id}`);
        setSelected(result.auction);
      }

      const stats = await api('/api/admin/overview');
      setOverview(stats);
    } catch (e) {
      setError(e.message || 'Unable to delete auction.');
    } finally {
      setBusyId(null);
    }
  }

  async function applySearch(e) {
    e.preventDefault();
    setSearch(searchInput);
    setLoading(true);
    setError('');

    try {
      await loadAuctions(1, searchInput, includeDeleted);
    } catch (e) {
      setError(e.message || 'Unable to search auctions.');
    } finally {
      setLoading(false);
    }
  }

  async function toggleDeleted(value) {
    setIncludeDeleted(value);
    setLoading(true);
    setError('');

    try {
      await loadAuctions(1, search, value);
    } catch (e) {
      setError(e.message || 'Unable to filter auctions.');
    } finally {
      setLoading(false);
    }
  }

  async function changeAuctionPage(nextPage) {
    setLoading(true);
    setError('');

    try {
      await loadAuctions(nextPage);
    } catch (e) {
      setError(e.message || 'Unable to load auctions.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="admin-page">
      <div className="admin-heading">
        <div>
          <span className="admin-eyebrow">LIVEBID CONTROL CENTER</span>
          <h1>Admin dashboard</h1>
          <p>Manage your marketplace, monitor auctions and oversee users.</p>
        </div>
        <button
          className="admin-btn admin-btn-dark"
          onClick={() => loadData(userPagination.page)}
          disabled={loading}
        >
          <span>↻</span> Refresh dashboard
        </button>
      </div>

      {error && <div className="admin-alert error" role="alert">{error}</div>}
      {notice && <div className="admin-alert success" role="status">{notice}</div>}

      <div className="admin-metrics">
        {[
          { label: 'Total users', value: overview?.total_users, icon: '♙', tone: 'green' },
          { label: 'Total auctions', value: overview?.total_auctions, icon: '◇', tone: 'gold' },
          { label: 'Active auctions', value: overview?.active_auctions, icon: '↗', tone: 'blue' },
          { label: 'Total bids', value: overview?.total_bids, icon: '⇧', tone: 'purple' },
        ].map(item => (
          <div className="admin-metric" key={item.label}>
            <div className={`admin-metric-icon ${item.tone}`}>{item.icon}</div>
            <div>
              <span>{item.label}</span>
              <strong>
                {loading && item.value === undefined
                  ? '—'
                  : (item.value ?? 0).toLocaleString()}
              </strong>
            </div>
          </div>
        ))}
      </div>

      <section className="admin-panel">
        <div className="admin-panel-heading">
          <div>
            <span className="admin-eyebrow">MARKETPLACE</span>
            <h2>Platform auctions</h2>
            <p>View listings, sellers, activity and complete auction records.</p>
          </div>
          <span className="admin-count">{auctionPagination.total} auctions</span>
        </div>

        <form className="admin-toolbar" onSubmit={applySearch}>
          <input
            value={searchInput}
            onChange={e => setSearchInput(e.target.value)}
            placeholder="Search auction or seller..."
            aria-label="Search auctions"
          />
          <button className="admin-btn admin-btn-primary" type="submit" disabled={loading}>
            Search
          </button>
          <label className="admin-checkbox">
            <input
              type="checkbox"
              checked={includeDeleted}
              onChange={e => toggleDeleted(e.target.checked)}
            />
            <span>Show deleted listings</span>
          </label>
        </form>

        {loading ? (
          <div className="admin-empty">Loading auctions...</div>
        ) : auctions.length === 0 ? (
          <div className="admin-empty">
            <strong>No auctions found</strong>
            <span>Try changing your search or filter.</span>
          </div>
        ) : (
          <div className="admin-auction-list">
            {auctions.map(auction => (
              <article className="admin-auction-row" key={auction.id}>
                <AuctionImage auction={auction} />

                <div className="admin-auction-main">
                  <div className="admin-auction-title">
                    <strong>{auction.title}</strong>
                    <Status auction={auction} />
                  </div>
                  <span className="admin-subtext">
                    #{auction.id} · {auction.category || 'Uncategorised'}
                  </span>
                  <span className="admin-seller-line">
                    Seller: <strong>{auction.seller?.full_name || auction.seller?.username || '—'}</strong>
                    {auction.seller?.username && ` (@${auction.seller.username})`}
                  </span>
                </div>

                <div className="admin-auction-stat">
                  <span>BIDS</span>
                  <strong>{auction.bid_count ?? 0}</strong>
                </div>

                <div className="admin-auction-stat admin-created">
                  <span>CREATED</span>
                  <strong>{dateText(auction.created_at)}</strong>
                </div>

                <div className="admin-row-actions">
                  <button
                    className="admin-btn admin-btn-primary"
                    onClick={() => openAuction(auction)}
                  >
                    View details
                  </button>

                  {!auction.deleted_at && (
                    <button
                      className="admin-btn admin-btn-danger"
                      disabled={busyId === auction.id}
                      onClick={() => deleteAuction(auction)}
                    >
                      {busyId === auction.id ? 'Deleting...' : 'Delete listing'}
                    </button>
                  )}
                </div>
              </article>
            ))}
          </div>
        )}

        <div className="admin-pagination">
          <span>
            Page {auctionPagination.page} of {Math.max(1, auctionPagination.pages)}
          </span>
          <div>
            <button
              className="admin-btn admin-btn-light"
              disabled={loading || auctionPage <= 1}
              onClick={() => changeAuctionPage(auctionPage - 1)}
            >
              Previous
            </button>
            <button
              className="admin-btn admin-btn-light"
              disabled={loading || auctionPage >= auctionPagination.pages}
              onClick={() => changeAuctionPage(auctionPage + 1)}
            >
              Next
            </button>
          </div>
        </div>
      </section>

      {detailLoading && <div className="admin-alert">Loading auction details...</div>}

      {selected && (
        <section className="admin-panel admin-detail-panel">
          <div className="admin-panel-heading">
            <div>
              <span className="admin-eyebrow">AUCTION RECORD #{selected.id}</span>
              <h2>{selected.title}</h2>
              <Status auction={selected} />
            </div>
            <button
              className="admin-btn admin-btn-light"
              onClick={() => setSelected(null)}
            >
              Close details
            </button>
          </div>

          <div className="admin-detail-hero">
            <AuctionImage auction={selected} large />
            <div className="admin-detail-summary">
              <span className="admin-eyebrow">LISTING INFORMATION</span>
              <h3>{selected.title}</h3>
              <p>{selected.description || 'No description provided.'}</p>
              <div className="admin-detail-tags">
                <span>{selected.category || 'Uncategorised'}</span>
                <span>{selected.currency || 'INR'}</span>
                <span>{selected.bids?.length || 0} bids</span>
              </div>
            </div>
          </div>

          <div className="admin-detail-grid">
            <div className="admin-info-card">
              <span className="admin-eyebrow">SELLER</span>
              <h3>{selected.seller?.full_name || '—'}</h3>
              <p>@{selected.seller?.username || '—'}</p>
              <p>{selected.seller?.email || '—'}</p>
            </div>

            <div className="admin-info-card">
              <span className="admin-eyebrow">PRICING</span>
              <div className="admin-info-line">
                <span>Starting price</span>
                <strong>{moneyText(selected.starting_price, selected.currency)}</strong>
              </div>
              <div className="admin-info-line">
                <span>Highest bid</span>
                <strong>{moneyText(selected.highest_bid, selected.currency)}</strong>
              </div>
              <div className="admin-info-line">
                <span>Minimum increment</span>
                <strong>{moneyText(selected.minimum_increment, selected.currency)}</strong>
              </div>
            </div>

            <div className="admin-info-card">
              <span className="admin-eyebrow">SCHEDULE</span>
              <div className="admin-info-line">
                <span>Starts</span>
                <strong>{dateText(selected.start_time)}</strong>
              </div>
              <div className="admin-info-line">
                <span>Ends</span>
                <strong>{dateText(selected.end_time)}</strong>
              </div>
              <div className="admin-info-line">
                <span>Created</span>
                <strong>{dateText(selected.created_at)}</strong>
              </div>
              <div className="admin-info-line">
                <span>Extensions</span>
                <strong>{selected.total_extension_seconds ?? 0}s</strong>
              </div>
            </div>
          </div>

          {selected.deleted_at && (
            <div className="admin-alert warning">
              This listing was deleted on {dateText(selected.deleted_at)}. Its auction and bid records are retained.
            </div>
          )}

          {selected.result && (
            <div className="admin-result-card">
              <span className="admin-eyebrow">AUCTION RESULT</span>
              <div className="admin-result-grid">
                <div><span>Winner</span><strong>{selected.result.winner_username || '—'}</strong></div>
                <div><span>Final price</span><strong>{moneyText(selected.result.final_price, selected.currency)}</strong></div>
                <div><span>Completed</span><strong>{dateText(selected.result.completed_at)}</strong></div>
              </div>
            </div>
          )}

          <div className="admin-bid-heading">
            <div>
              <span className="admin-eyebrow">ACTIVITY RECORD</span>
              <h3>Complete bid history</h3>
            </div>
            <span className="admin-count">{selected.bids?.length || 0} bids</span>
          </div>

          {!selected.bids?.length ? (
            <div className="admin-empty">No bids have been recorded for this auction.</div>
          ) : (
            <div className="admin-table-wrap">
              <table className="admin-table">
                <thead>
                  <tr>
                    <th>Bidder</th>
                    <th>Bid amount</th>
                    <th>Date and time</th>
                    <th>Bid ID</th>
                  </tr>
                </thead>
                <tbody>
                  {selected.bids.map(bid => (
                    <tr key={bid.id}>
                      <td>
                        <strong>{bid.bidder_full_name || bid.bidder_username || '—'}</strong>
                        <small>@{bid.bidder_username || '—'}</small>
                      </td>
                      <td className="admin-bid-amount">
                        {moneyText(bid.amount, selected.currency)}
                      </td>
                      <td>{dateText(bid.created_at)}</td>
                      <td>#{bid.id}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      <section className="admin-panel admin-users-panel">
        <div className="admin-panel-heading">
          <div>
            <span className="admin-eyebrow">ACCOUNTS</span>
            <h2>User management</h2>
            <p>Manage platform access and account status.</p>
          </div>
          <span className="admin-count">{userPagination.total} registered users</span>
        </div>

        {loading ? (
          <div className="admin-empty">Loading users...</div>
        ) : users.length === 0 ? (
          <div className="admin-empty">No users found.</div>
        ) : (
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>User</th>
                  <th>Role</th>
                  <th>Verification</th>
                  <th>Status</th>
                  <th>Joined</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {users.map(user => (
                  <tr key={user.id}>
                    <td>
                      <strong>{user.full_name || user.username}</strong>
                      <small>@{user.username}</small>
                    </td>
                    <td><span className="admin-role">{user.role}</span></td>
                    <td>
                      <span className={`admin-status ${user.is_verified ? 'active' : 'upcoming'}`}>
                        {user.is_verified ? 'Verified' : 'Unverified'}
                      </span>
                    </td>
                    <td>
                      <span className={`admin-status ${user.is_active ? 'active' : 'cancelled'}`}>
                        {user.is_active ? 'Active' : 'Suspended'}
                      </span>
                    </td>
                    <td>{dateText(user.created_at)}</td>
                    <td>
                      {user.role === 'admin' ? (
                        <span className="admin-subtext">Protected</span>
                      ) : (
                        <button
                          className={`admin-btn ${user.is_active ? 'admin-btn-danger' : 'admin-btn-success'}`}
                          disabled={busyId === user.id}
                          onClick={() => changeStatus(user)}
                        >
                          {busyId === user.id
                            ? 'Saving...'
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

        <div className="admin-pagination">
          <span>
            Page {userPagination.page} of {Math.max(1, userPagination.pages)}
          </span>
          <div>
            <button
              className="admin-btn admin-btn-light"
              disabled={loading || userPagination.page <= 1}
              onClick={() => loadData(userPagination.page - 1)}
            >
              Previous
            </button>
            <button
              className="admin-btn admin-btn-light"
              disabled={loading || userPagination.page >= userPagination.pages}
              onClick={() => loadData(userPagination.page + 1)}
            >
              Next
            </button>
          </div>
        </div>
      </section>
    </section>
  );
}
