export const money = (n, currency = 'INR') => new Intl.NumberFormat('en-IN', { style: 'currency', currency, minimumFractionDigits: 0, maximumFractionDigits: 2 }).format(n);
export const imageUrl = a => /^(https?:|\/)/.test(a.image) ? a.image : '/images/' + a.image + '.jpg';
export function remaining(end,now){
 const s=Math.max(0,Math.floor((end-now)/1000));
 return [Math.floor(s/3600),Math.floor(s%3600/60),s%60].map(n=>String(n).padStart(2,'0')).join(':');
}
export function shortTime(end,now){return end<=now?'Ended':remaining(end,now)}
