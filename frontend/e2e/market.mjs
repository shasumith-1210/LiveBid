// Full auction journey. Needs API, scheduler (python -m app.scheduler.runner) and frontend on a FRESH database.
// DATABASE_URL_PSQL (e.g. postgresql://user:pass@localhost/db) is used to end the test auction early.
import { chromium } from 'playwright-core';
import { execFileSync } from 'child_process';
import fs from 'fs';

const BASE = process.env.BASE_URL || 'http://localhost:5173';
const browser = await chromium.launch({
  ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'chrome' }),
  args: (process.env.CHROME_ARGS || '').split('|').filter(Boolean)
});
let failed = 0; const errors = [];
const check = (n, ok) => { console.log((ok ? 'PASS ' : 'FAIL ') + n); if (!ok) failed++; };
const wait = (ms = 1200) => new Promise(r => setTimeout(r, ms));
const see = async (p, text, ms = 4000) => p.getByText(text).first().waitFor({ timeout: ms }).then(() => true, () => false);

async function signUp(name, type) {
  const p = await (await browser.newContext()).newPage();
  p.on('pageerror', e => errors.push(e.message));
  await p.goto(BASE + '/register'); await wait();
  for (const [k, v] of [['full_name', name], ['username', name], ['email', name + '@example.com'], ['password', 'password123']]) await p.fill('#' + k, v);
  await p.selectOption('#account_type', type); await p.click('.dialog button.btn'); await wait();
  return p;
}
const openCard = async p => { await p.goto(BASE + '/auctions'); await p.locator('.card-title', { hasText: 'Brass lamp' }).click(); await p.locator('#bid').waitFor(); };
const bid = async (p, amount) => { await p.fill('#bid', String(amount)); await p.click('.dialog form button'); };

const seller = await signUp('sella', 'seller');
fs.writeFileSync('/tmp/lamp.png', Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhWmjnQAAAABJRU5ErkJggg==', 'base64'));
await seller.goto(BASE + '/dashboard/seller'); await wait();
await seller.getByRole('button', { name: 'New listing' }).click();
await seller.fill('#title', 'Brass lamp'); await seller.fill('#description', 'A lamp'); await seller.fill('#start', '1000');
await seller.setInputFiles('#file', '/tmp/lamp.png'); await seller.click('.dialog form button'); await wait(2000);
check('seller creates a listing', await see(seller, 'Brass lamp'));

const amy = await signUp('amy', 'buyer'), ben = await signUp('ben', 'buyer');
await amy.goto(BASE + '/'); await wait();
check('listing is on the marketplace in INR', await see(amy, 'Brass lamp') && await see(amy, '₹1,000'));
check('uploaded image loads', await amy.locator('.auction-card img').first().evaluate(i => i.complete && i.naturalWidth > 0));
await amy.locator('.auction-card .heart').first().click(); await wait();
await amy.goto(BASE + '/dashboard/buyer/watchlist'); await wait();
check('watchlist persists on the server', await see(amy, 'Brass lamp'));

await openCard(amy); await bid(amy, 1000); 
check('first bid confirmed', await see(amy, '@amy'));
await openCard(ben); await bid(ben, 1001);
check('low bid is blocked in the form', await ben.locator('#bid').evaluate(i => !i.checkValidity()));
await bid(ben, 1050);
check('open dialog updates live for the other buyer', await see(amy, '@ben', 5000));
await amy.goto(BASE + '/dashboard/buyer/notifications'); await wait();
check('outbid notification', await see(amy, /outbid/));

execFileSync('psql', [process.env.DATABASE_URL_PSQL, '-qc', "update auctions set end_time = now() - interval '1 second'"]);
await wait(8000);
await ben.goto(BASE + '/dashboard/buyer/won-auctions'); await wait(2000);
check('winner sees it under Won auctions', await see(ben, 'Brass lamp'));
await ben.locator('.table-wrap .text-btn').first().click();
check('result shows the winner', await see(ben, /Won by @ben/));
await amy.reload(); await wait(2000);
check('loser is notified', await see(amy, /did not win/));
await seller.goto(BASE + '/dashboard/buyer/notifications'); await wait(2000);
check('seller is notified', await see(seller, /ended with a winner/));
check('no uncaught page errors', errors.length === 0);
if (errors.length) console.log(errors);
await browser.close(); process.exit(failed ? 1 : 0);
