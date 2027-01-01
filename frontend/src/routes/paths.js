export const paths = { Explore: '/', Auctions: '/auctions', Categories: '/categories', 'Buyer dashboard': '/dashboard/buyer', 'Seller dashboard': '/dashboard/seller' };
export const tabsFor = {
  'Buyer dashboard': ['Overview', 'My bids', 'Won auctions', 'Lost auctions', 'Watchlist', 'Notifications', 'My profile'],
  'Seller dashboard': ['Overview', 'My listings', 'Create auction', 'Manage auctions', 'Manage bids', 'Auction results']
};
export const slug = tab => tab.toLowerCase().replaceAll(' ', '-');
export const tabPath = (page, tab) => tab && tab !== 'Overview' ? paths[page] + '/' + slug(tab) : paths[page];
export const pageFor = path => Object.keys(paths).find(k => paths[k] !== '/' && (path === paths[k] || path.startsWith(paths[k] + '/'))) || 'Explore';
