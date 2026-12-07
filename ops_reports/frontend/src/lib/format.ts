export const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export const DOW = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

export const iso = (d: Date) => d.toISOString().slice(0, 10);
export const utc = (s: string) => new Date(s + 'T00:00:00Z');
export const addDays = (s: string, n: number) => { const d = utc(s); d.setUTCDate(d.getUTCDate() + n); return iso(d); };
export const mondayIndex = (date: string) => (utc(date).getUTCDay() + 6) % 7;

export const peso = (n: number) => '₱' + Math.round(n).toLocaleString('en-US');
export const peso2 = (n: number) => '₱' + n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const num = (n: number) => n.toLocaleString('en-US');
export const pct = (a: number, b: number) => (b ? ((a / b) * 100).toFixed(1) + '%' : '–');

export const dShort = (s: string) => s.slice(8, 10) + ' ' + MON[+s.slice(5, 7) - 1];
export const dateLabel = (s: string) => dShort(s) + ' ' + s.slice(0, 4);
export const timeLabel = (ts: string) => {
  const h = +ts.slice(11, 13);
  return String(h % 12 || 12).padStart(2, '0') + ':' + ts.slice(14, 16) + (h < 12 ? ' AM' : ' PM');
};
export const wkLabel = (w: string) => {
  const e = addDays(w, 6);
  return (w.slice(5, 7) === e.slice(5, 7) ? w.slice(8, 10) : dShort(w)) + '–' + dShort(e) + ' ' + e.slice(0, 4);
};
/** "15 Nov 2026" */
export const exportLabel = (isoDate: string) => (isoDate ? dateLabel(isoDate.slice(0, 10)) : '–');
