/** Short month and weekday names used in labels. */
export const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export const DOW = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

/** "2026-12-15" from a Date (UTC). */
export const iso = (date: Date) => date.toISOString().slice(0, 10);
/** Midnight UTC of a "YYYY-MM-DD" date, so date maths never shifts with the viewer's time zone. */
export const utc = (isoDate: string) => new Date(isoDate + 'T00:00:00Z');
export const addDays = (isoDate: string, dayCount: number) => { const date = utc(isoDate); date.setUTCDate(date.getUTCDate() + dayCount); return iso(date); };
/** 0 for Monday … 6 for Sunday. */
export const mondayIndex = (isoDate: string) => (utc(isoDate).getUTCDay() + 6) % 7;

export const peso = (amount: number) => '₱' + Math.round(amount).toLocaleString('en-US');
export const peso2 = (amount: number) => '₱' + amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const num = (count: number) => count.toLocaleString('en-US');
/** "12.5%" of part in whole, or "–" when there is nothing to divide by. */
export const pct = (part: number, whole: number) => (whole ? ((part / whole) * 100).toFixed(1) + '%' : '–');

/** "15 Dec" */
export const dShort = (isoDate: string) => isoDate.slice(8, 10) + ' ' + MON[+isoDate.slice(5, 7) - 1];
/** "15 Dec 2026" */
export const dateLabel = (isoDate: string) => dShort(isoDate) + ' ' + isoDate.slice(0, 4);
/** "20 Dec 2026, 09:40 AM" in the time of this computer. Same shape as the date and time the portal sends with its alerts. */
export const momentLabel = (moment: Date) => {
  const hour = moment.getHours();
  const clock = String(hour % 12 || 12).padStart(2, '0') + ':' + String(moment.getMinutes()).padStart(2, '0') + (hour < 12 ? ' AM' : ' PM');
  return `${String(moment.getDate()).padStart(2, '0')} ${MON[moment.getMonth()]} ${moment.getFullYear()}, ${clock}`;
};
/** "03:05 PM" from "YYYY-MM-DDTHH:MM". */
export const timeLabel = (timestamp: string) => {
  const hour = +timestamp.slice(11, 13);
  return String(hour % 12 || 12).padStart(2, '0') + ':' + timestamp.slice(14, 16) + (hour < 12 ? ' AM' : ' PM');
};
/** "07–13 Dec 2026" for the week starting on that Monday. */
export const wkLabel = (weekMonday: string) => {
  const weekEnd = addDays(weekMonday, 6);
  return (weekMonday.slice(5, 7) === weekEnd.slice(5, 7) ? weekMonday.slice(8, 10) : dShort(weekMonday)) + '–' + dShort(weekEnd) + ' ' + weekEnd.slice(0, 4);
};
/** "15 Nov 2026" */
export const exportLabel = (isoDate: string) => (isoDate ? dateLabel(isoDate.slice(0, 10)) : '–');
