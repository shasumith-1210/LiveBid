// Browser checks for Phase 3A. Needs the API and the frontend running on a FRESH database.
//   npm i --no-save playwright-core && node e2e/phase3a.mjs
// BASE_URL defaults to http://localhost:5173. Uses installed Chrome, or CHROME_PATH.
import { chromium } from 'playwright-core';

const BASE = process.env.BASE_URL || 'http://localhost:5173';
const browser = await chromium.launch({
  ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'chrome' }),
  args: (process.env.CHROME_ARGS || '').split('|').filter(Boolean)
});
let failed = 0;
const errors = [];
const check = (name, ok) => { console.log((ok ? 'PASS ' : 'FAIL ') + name); if (!ok) failed++; };
const settle = page => page.waitForTimeout(900);
const at = (page, path) => new URL(page.url()).pathname === path;
const visible = (page, text) => page.getByText(text, { exact: false }).first().isVisible();

async function open(context, path) {
  const page = await context.newPage();
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(BASE + path); await settle(page);
  return page;
}
async function signUp(page, name, type) {
  await page.goto(BASE + '/register'); await settle(page);
  await page.fill('#full_name', name); await page.fill('#username', name); await page.fill('#email', name + '@example.com');
  await page.fill('#password', 'password123'); await page.selectOption('#account_type', type);
  await page.click('.dialog button.btn'); await settle(page); await settle(page);
}
const newContext = () => browser.newContext({ ignoreHTTPSErrors: true });

const buyer = await newContext();
const page = await open(buyer, '/dashboard/buyer/watchlist');
check('guest is sent to /login', at(page, '/login'));
await signUp(page, 'buyer1', 'buyer');
await page.goto(BASE + '/dashboard/buyer/watchlist'); await settle(page);
check('direct URL to a tab works when signed in', at(page, '/dashboard/buyer/watchlist') && await visible(page, 'Watchlist'));
await page.reload(); await settle(page);
check('session survives reload', at(page, '/dashboard/buyer/watchlist'));
const stored = await page.evaluate(() => JSON.stringify(localStorage) + JSON.stringify(sessionStorage) + document.cookie);
check('no token readable by scripts', !/eyJ|livebid_refresh|csrf/.test(stored));
await page.goto(BASE + '/dashboard/seller'); await settle(page);
check('buyer is blocked from seller pages', at(page, '/unauthorized'));
await page.goto(BASE + '/nope'); await settle(page);
check('unknown URL shows not found', await visible(page, 'Page not found'));
await page.goto(BASE + '/'); await settle(page);
await page.goto(BASE + '/auctions'); await settle(page);
await page.goBack(); await settle(page);
check('browser back', at(page, '/'));
await page.goForward(); await settle(page);
check('browser forward', at(page, '/auctions'));

const second = await open(buyer, '/dashboard/buyer');
await Promise.all([page.goto(BASE + '/dashboard/buyer'), second.reload()]); await settle(page); await settle(second);
check('two tabs reloading together stay signed in', at(page, '/dashboard/buyer') && at(second, '/dashboard/buyer'));

await buyer.addInitScript(() => Object.defineProperty(navigator, 'locks', { value: undefined }));
const tabs = await Promise.all([1, 2, 3].map(() => open(buyer, '/dashboard/buyer')));
await tabs[0].waitForTimeout(2500);
check('three tabs without Web Locks stay signed in', tabs.every(t => at(t, '/dashboard/buyer')));
await tabs[0].reload(); await settle(tabs[0]);
check('session still valid after the race', at(tabs[0], '/dashboard/buyer'));

await tabs[0].click('.account-btn');
const signOut = tabs[0].getByRole('button', { name: /sign out|log out/i }).first();
check('sign out control found', await signOut.isVisible().catch(() => false));
await signOut.click().catch(() => {}); await settle(tabs[0]); await settle(tabs[0]);
check('sign out reaches other tabs', at(tabs[1], '/login'));
await tabs[0].goto(BASE + '/dashboard/buyer'); await settle(tabs[0]);
check('signed out after reload', at(tabs[0], '/login'));

const seller = await newContext();
const s = await open(seller, '/');
await signUp(s, 'seller1', 'seller');
await s.goto(BASE + '/dashboard/seller/my-listings'); await settle(s);
check('seller can open seller pages', at(s, '/dashboard/seller/my-listings'));

check('no uncaught page errors', errors.length === 0);
if (errors.length) console.log(errors);
await browser.close();
process.exit(failed ? 1 : 0);
