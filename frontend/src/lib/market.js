import { BASE } from '../api/client';

const labels = { active: 'Live', upcoming: 'Upcoming', completed: 'Ended', cancelled: 'Cancelled' };

// API record -> the shape the existing components render.
export const toView = a => ({
  id: a.id, title: a.title, description: a.description, category: a.category, currency: a.currency,
  image: a.image_url ? BASE + a.image_url : a.image || 'vintage',
  bid: Number(a.highest_bid ?? a.starting_price), start: Number(a.starting_price),
  step: Number(a.minimum_increment), min: Number(a.minimum_next_bid), bids: a.bid_count,
  begin: Date.parse(a.start_time), end: Date.parse(a.end_time), status: labels[a.status],
  seller: a.seller?.full_name, sellerId: a.seller_id, outcome: a.outcome,
  deletedAt: a.deleted_at || null, deletedById: a.deleted_by_id ?? null
});
export const sorts = { 'Ending soon': 'ending', 'Lowest bid': 'lowest', 'Highest bid': 'highest', 'Most bids': 'bids' };
