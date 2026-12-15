/**
 * Draws the CarGo Weekly Brief (PNG) attached to the weekly report email.
 * Canvas only, no libraries. Every number comes from buildOpsBriefFacts() in lib/email.ts.
 * Layout follows the Week 50 brief: headline, 4 tiles, service days, 12-week bars, campus money,
 * late rule, special events and the decisions.
 */
import type { OpsBriefFacts } from './email';
import { num, peso } from './format';

const WIDTH = 1000;
const MARGIN = 40;
const CONTENT_WIDTH = WIDTH - MARGIN * 2;
const FONT = 'Inter, "Segoe UI", Arial, sans-serif';
/** CarGo brand colours, the same as the portal's styles.css (--accent, --ink, --muted, --line, --warn). */
const COLORS = {
  ink: '#15211c', muted: '#63716b', line: '#e2e8e4', panel: '#f3f6f4', header: '#e6f3ed',
  brand: '#0a7d5a', good: '#0a7d5a', goodSoft: '#8cc7b2', below: '#b05c06', bad: '#c0392b', blue: '#2f6f9f', blueSoft: '#8fb5d1',
};

type Context = CanvasRenderingContext2D;

function setFont(context: Context, size: number, weight = 400) { context.font = `${weight} ${size}px ${FONT}`; }

function text(context: Context, value: string, x: number, y: number, size: number, options: { weight?: number; color?: string; align?: CanvasTextAlign; maxWidth?: number } = {}) {
  setFont(context, size, options.weight ?? 400);
  context.fillStyle = options.color ?? COLORS.ink;
  context.textAlign = options.align ?? 'left';
  context.fillText(value, x, y, options.maxWidth);
  context.textAlign = 'left';
}

/** Writes text wrapped to a width; returns the y after the last line. */
function wrappedText(context: Context, value: string, x: number, y: number, maxWidth: number, size: number, options: { weight?: number; color?: string; lineHeight?: number; measureOnly?: boolean } = {}): number {
  setFont(context, size, options.weight ?? 400);
  context.fillStyle = options.color ?? COLORS.ink;
  const lineHeight = options.lineHeight ?? Math.round(size * 1.4);
  let line = '';
  for (const word of value.split(' ')) {
    const attempt = line ? `${line} ${word}` : word;
    if (context.measureText(attempt).width > maxWidth && line) {
      if (!options.measureOnly) context.fillText(line, x, y);
      line = word; y += lineHeight;
    } else line = attempt;
  }
  if (line) { if (!options.measureOnly) context.fillText(line, x, y); y += lineHeight; }
  return y;
}

function box(context: Context, x: number, y: number, width: number, height: number, options: { fill?: string; stroke?: string; topColor?: string; leftColor?: string } = {}) {
  context.fillStyle = options.fill ?? '#ffffff';
  context.fillRect(x, y, width, height);
  if (options.stroke) { context.strokeStyle = options.stroke; context.lineWidth = 1; context.strokeRect(x + 0.5, y + 0.5, width - 1, height - 1); }
  if (options.topColor) { context.fillStyle = options.topColor; context.fillRect(x, y, width, 4); }
  if (options.leftColor) { context.fillStyle = options.leftColor; context.fillRect(x, y, 5, height); }
}

/** A grey note box sized to its text; returns the y below it. */
function noteBox(context: Context, value: string, x: number, y: number, width: number): number {
  const textEnd = wrappedText(context, value, x + 16, y + 26, width - 32, 13, { measureOnly: true });
  box(context, x, y, width, textEnd - y + 2, { fill: COLORS.panel });
  wrappedText(context, value, x + 16, y + 26, width - 32, 13);
  return textEnd + 2;
}

const shortPeso = (amount: number) => (amount >= 1000 ? `₱${(amount / 1000).toFixed(1)}K` : peso(amount));
const percent = (part: number, whole: number) => (whole ? Math.round((part / whole) * 100) : 0);

function sectionTitle(context: Context, title: string, subtitle: string, y: number): number {
  text(context, title, MARGIN, y, 22, { weight: 700 });
  return wrappedText(context, subtitle, MARGIN, y + 24, CONTENT_WIDTH, 14, { color: COLORS.muted }) + 8;
}

function drawHeader(context: Context, facts: OpsBriefFacts): number {
  box(context, 0, 0, WIDTH, 130, { fill: COLORS.header });
  text(context, 'CATHEDRAL OF PRAISE · CARGO OPERATIONS', MARGIN, 34, 12, { weight: 700, color: COLORS.brand });
  text(context, `CarGo Weekly Brief · Week ${facts.weekNumber}`, MARGIN, 76, 34, { weight: 700 });
  text(context, `Week of ${facts.dateRange} · Regular services (special events shown separately)`, MARGIN, 106, 14, { color: COLORS.muted });
  text(context, 'Week of', WIDTH - MARGIN, 40, 14, { color: COLORS.muted, align: 'right' });
  text(context, facts.dateRange, WIDTH - MARGIN, 66, 20, { weight: 700, align: 'right' });
  text(context, `Year to date ${facts.yearToDateRange}`, WIDTH - MARGIN, 88, 13, { color: COLORS.muted, align: 'right' });
  return 130;
}

function drawHeadline(context: Context, facts: OpsBriefFacts, y: number): number {
  const week = facts.thisWeek;
  const direction = week.released > facts.previousWeek.released ? 'up' : week.released < facts.previousWeek.released ? 'down' : 'flat';
  const headline = `Week ${facts.weekNumber}: ${peso(week.released)} released to ${num(week.trips)} trips${direction === 'flat' ? '' : `, ${direction} ${facts.releasedChange.replace(/^[+−]/, '')}`} from Week ${facts.weekNumber - 1}.`;
  y = wrappedText(context, headline, MARGIN, y + 44, CONTENT_WIDTH, 26, { weight: 700, lineHeight: 32 });
  const campusLine = facts.campusesThisWeek.map(row => `${row.campus}: ${row.trips} trip${row.trips === 1 ? '' : 's'} · ${peso(row.released)}`).join('. ');
  return wrappedText(context, `${num(week.members)} members (${facts.membersChange}). ${campusLine}.`, MARGIN, y, CONTENT_WIDTH, 14, { color: COLORS.muted });
}

function drawTiles(context: Context, facts: OpsBriefFacts, y: number): number {
  const weeks = facts.lastThreeWeeks, week = facts.thisWeek;
  const labels = weeks.map(row => row.label.replace('Wk ', '')).join(' · ');
  const tiles = [
    { title: 'Released this week', big: peso(week.released), small: '', lines: [`Wk ${labels}:`, weeks.map(row => peso(row.released)).join(' · '), `Usual week ≈${peso(facts.usualWeekly)}`], good: week.released >= facts.usualWeekly },
    { title: 'Trips · members', big: num(week.trips), small: ` trips · ${num(week.members)} members`, lines: [`Trips ${weeks.map(row => row.trips).join(' · ')}`, `Members ${weeks.map(row => num(row.members)).join(' · ')}`], good: true },
    { title: 'Late check-ins', big: num(week.late), small: ` of ${week.trips}`, lines: [`Wk ${labels}: ${weeks.map(row => row.late).join(' · ')}`, `(${weeks.map(row => `${percent(row.late, row.trips)}%`).join(' · ')})`], good: week.late === 0 },
    { title: 'Unpaid trips', big: num(week.unpaid), small: ` of ${week.trips}`, lines: [`Wk ${labels}: ${weeks.map(row => row.unpaid).join(' · ')}`, facts.unpaidCampusesThisWeek.length ? `${facts.unpaidCampusesThisWeek.join(', ')}: ₱0 released` : 'All trips paid'], good: week.unpaid === 0 },
  ];
  const gap = 16, tileWidth = (CONTENT_WIDTH - gap * 3) / 4, tileHeight = 150;
  tiles.forEach((tile, index) => {
    const x = MARGIN + index * (tileWidth + gap);
    box(context, x, y + 16, tileWidth, tileHeight, { stroke: COLORS.line, topColor: tile.good ? COLORS.good : COLORS.bad });
    text(context, tile.title, x + 16, y + 46, 15, { weight: 500 });
    text(context, tile.big, x + 16, y + 86, 32, { weight: 700 });
    setFont(context, 32, 700);
    const bigWidth = context.measureText(tile.big).width;
    if (tile.small) text(context, tile.small, x + 16 + bigWidth, y + 86, 14, { color: COLORS.muted, maxWidth: tileWidth - 32 - bigWidth });
    tile.lines.forEach((line, lineIndex) => text(context, line, x + 16, y + 110 + lineIndex * 18, 13, { color: COLORS.muted, maxWidth: tileWidth - 32 }));
  });
  return y + 16 + tileHeight;
}

function drawServiceDays(context: Context, facts: OpsBriefFacts, y: number): number {
  if (!facts.serviceDays.length) return y;
  const busyDays = facts.serviceDays.filter(day => day.trips).map(day => day.day);
  y = sectionTitle(context, 'Bookings by service day', busyDays.length ? `Week ${facts.weekNumber} trips arrived on ${busyDays.join(', ')}.` : `No trips arrived in Week ${facts.weekNumber}.`, y + 44);
  const gap = 16, count = facts.serviceDays.length, cardWidth = (CONTENT_WIDTH - gap * (count - 1)) / count, cardHeight = 116;
  facts.serviceDays.forEach((day, index) => {
    const x = MARGIN + index * (cardWidth + gap);
    box(context, x, y, cardWidth, cardHeight, { stroke: COLORS.line });
    text(context, `${day.day.slice(0, 3)}, ${day.date}`, x + 16, y + 26, 14, { color: COLORS.muted });
    text(context, day.trips ? `${day.trips} trips · ${num(day.members)} members` : '0 bookings', x + 16, y + 52, 19, { weight: 700, maxWidth: cardWidth - 32 });
    const lineY = wrappedText(context, day.times || 'No bookings', x + 16, y + 76, cardWidth - 32, 13, { color: COLORS.muted });
    if (day.pending) wrappedText(context, `${day.pending} booking${day.pending === 1 ? '' : 's'} awaiting approval (not counted)`, x + 16, lineY, cardWidth - 32, 13, { color: COLORS.bad });
  });
  return y + cardHeight;
}

function drawRecentWeeks(context: Context, facts: OpsBriefFacts, y: number): number {
  if (!facts.recentWeeks.length) return y;
  y = sectionTitle(context, 'Is the weekly amount holding up?', `Subsidy released each regular week, last ${facts.recentWeeks.length} weeks. Event weeks are left out. Green = at or above usual; brown = below usual.`, y + 44);
  const chartHeight = 240, axisX = MARGIN + 40, chartWidth = CONTENT_WIDTH - 110;
  const highest = Math.max(facts.usualWeekly, ...facts.recentWeeks.map(week => week.released), 1) * 1.15;
  const yOf = (amount: number) => y + chartHeight - (amount / highest) * (chartHeight - 30);
  [0, 0.5, 1].forEach(step => {
    const amount = highest * step * 0.87, lineY = yOf(amount);
    context.strokeStyle = '#eceff3'; context.beginPath(); context.moveTo(axisX, lineY); context.lineTo(axisX + chartWidth, lineY); context.stroke();
    text(context, shortPeso(amount), MARGIN, lineY + 4, 12, { color: COLORS.muted });
  });
  const slot = chartWidth / facts.recentWeeks.length, barWidth = slot * 0.72;
  facts.recentWeeks.forEach((week, index) => {
    const x = axisX + index * slot + (slot - barWidth) / 2, top = yOf(week.released);
    const isLatest = index === facts.recentWeeks.length - 1;
    context.fillStyle = week.released >= facts.usualWeekly ? (isLatest ? COLORS.good : COLORS.goodSoft) : COLORS.below;
    context.fillRect(x, top, barWidth, y + chartHeight - top);
    text(context, shortPeso(week.released), x + barWidth / 2, top - 6, 12, { weight: 700, align: 'center' });
    text(context, week.label, x + barWidth / 2, y + chartHeight + 18, 12, { align: 'center' });
  });
  const usualY = yOf(facts.usualWeekly);
  context.setLineDash([6, 4]); context.strokeStyle = COLORS.ink;
  context.beginPath(); context.moveTo(axisX, usualY); context.lineTo(axisX + chartWidth, usualY); context.stroke(); context.setLineDash([]);
  text(context, 'Usual', axisX + chartWidth + 8, usualY + 4, 13, { weight: 700 });
  text(context, `≈${peso(facts.usualWeekly)}`, axisX + chartWidth + 8, usualY + 20, 11, { color: COLORS.muted });
  return y + chartHeight + 26;
}

function drawCampusPanels(context: Context, facts: OpsBriefFacts, y: number): number {
  const columnWidth = (CONTENT_WIDTH - 32) / 2, rightX = MARGIN + columnWidth + 32, top = y + 44;
  // Where does the money go?
  text(context, 'Where does the money go?', MARGIN, top, 22, { weight: 700 });
  text(context, `Released by campus, ${facts.yearToDateRange} (${peso(facts.regularReleasedYtd)})`, MARGIN, top + 24, 14, { color: COLORS.muted });
  const topCampus = facts.releasedByCampus[0]?.released || 1;
  let leftY = top + 50;
  for (const row of facts.releasedByCampus.slice(0, 6)) {
    text(context, row.campus, MARGIN + 80, leftY + 14, 14, { align: 'right', maxWidth: 76 });
    if (row.released) {
      const barWidth = Math.max(4, (row.released / topCampus) * (columnWidth - 220));
      context.fillStyle = row === facts.releasedByCampus[0] ? COLORS.good : COLORS.blueSoft;
      context.fillRect(MARGIN + 90, leftY, barWidth, 18);
      text(context, `${peso(row.released)} ${percent(row.released, facts.regularReleasedYtd)}%`, MARGIN + 98 + barWidth, leftY + 14, 14);
    } else text(context, '₱0 · no rate set', MARGIN + 90, leftY + 14, 14, { weight: 700, color: COLORS.bad });
    leftY += 28;
  }
  const neverPaid = facts.releasedByCampus.filter(row => !row.released);
  const leader = facts.releasedByCampus[0];
  const moneyNote = leader ? `Campus ${leader.campus} gets ${percent(leader.released, facts.regularReleasedYtd)}% of regular releases.${neverPaid.length ? ` ${neverPaid.map(row => `${row.campus} (${row.trips} trips, ${num(row.members)} members)`).join(', ')} ${neverPaid.length === 1 ? 'has' : 'have'} never been paid because no rate is set.` : ''}` : 'No releases yet.';
  const noteEndLeft = noteBox(context, moneyNote, MARGIN, leftY + 8, columnWidth);

  // Is the late rule being followed?
  text(context, 'Is the late rule being followed?', rightX, top, 22, { weight: 700 });
  text(context, `Late trips by campus, ${facts.yearToDateRange}. Rule: late trips get no subsidy.`, rightX, top + 24, 14, { color: COLORS.muted, maxWidth: columnWidth });
  const mostLate = Math.max(1, ...facts.lateByCampus.map(row => row.paid + row.notPaid));
  let rightY = top + 50;
  for (const row of facts.lateByCampus.slice(0, 6)) {
    text(context, row.campus, rightX + 80, rightY + 14, 14, { align: 'right', maxWidth: 76 });
    const scale = (columnWidth - 200) / mostLate;
    context.fillStyle = COLORS.bad; context.fillRect(rightX + 90, rightY, row.paid * scale, 18);
    context.fillStyle = COLORS.blue; context.fillRect(rightX + 90 + row.paid * scale, rightY, Math.max(row.notPaid ? 4 : 0, row.notPaid * scale), 18);
    if (row.paid) text(context, `${row.paid} paid`, rightX + 96, rightY + 14, 12, { color: '#ffffff' });
    text(context, `${row.notPaid} not paid`, rightX + 98 + (row.paid + row.notPaid) * scale, rightY + 14, 14);
    rightY += 28;
  }
  const breakers = facts.lateByCampus.filter(row => row.paid);
  const lateNote = !facts.lateByCampus.length ? 'No late trips this year.'
    : breakers.length ? `${breakers.map(row => `${row.campus} paid ${row.paid} of its ${row.paid + row.notPaid} late trips (${peso(row.paidAmount)})`).join('; ')}. Every other campus follows the rule.`
      : 'Every campus follows the rule.';
  const noteEndRight = noteBox(context, lateNote, rightX, rightY + 8, columnWidth);
  return Math.max(noteEndLeft, noteEndRight) + 12;
}

function drawSpending(context: Context, facts: OpsBriefFacts, y: number): number {
  if (facts.spending.length < 2) return y;
  y = sectionTitle(context, 'How much did special events cost?', `All subsidy released this year, ${peso(facts.totalReleasedYtd)} (as of ${facts.yearToDateRange.split('– ')[1]})`, y + 44);
  const palette = [COLORS.good, COLORS.blue, COLORS.blueSoft, '#9db6e4', '#c2d1ee'];
  let x = MARGIN;
  facts.spending.forEach((part, index) => {
    const width = (part.released / (facts.totalReleasedYtd || 1)) * CONTENT_WIDTH;
    context.fillStyle = palette[index % palette.length]; context.fillRect(x, y, width, 30);
    if (width > 60) text(context, `${percent(part.released, facts.totalReleasedYtd)}%`, x + 12, y + 21, 14, { weight: 700, color: '#ffffff' });
    if (width > 90) {
      text(context, peso(part.released), x, y + 56, 16, { weight: 700 });
      wrappedText(context, `${part.label} · ${part.detail}`, x, y + 76, Math.max(width - 12, 80), 13, { color: COLORS.muted });
    }
    x += width;
  });
  return y + 110;
}

function drawDecisions(context: Context, facts: OpsBriefFacts, y: number): number {
  if (!facts.decisions.length) return y;
  text(context, 'Decisions needed', MARGIN, y + 44, 22, { weight: 700 });
  const shown = facts.decisions.slice(0, 3), gap = 16, cardWidth = (CONTENT_WIDTH - gap * (shown.length - 1)) / shown.length;
  const cardTop = y + 62, cardHeight = 170;
  shown.forEach((decision, index) => {
    const x = MARGIN + index * (cardWidth + gap);
    box(context, x, cardTop, cardWidth, cardHeight, { stroke: COLORS.line, leftColor: index === 2 ? COLORS.below : COLORS.bad });
    const afterTitle = wrappedText(context, `${index + 1} · ${decision.title}`, x + 22, cardTop + 30, cardWidth - 40, 16, { weight: 700, lineHeight: 21 });
    wrappedText(context, decision.detail, x + 22, afterTitle + 4, cardWidth - 40, 13, { color: COLORS.muted, lineHeight: 18 });
  });
  return cardTop + cardHeight;
}

function drawFooter(context: Context, facts: OpsBriefFacts, y: number): number {
  context.strokeStyle = COLORS.line; context.beginPath(); context.moveTo(MARGIN, y + 24); context.lineTo(WIDTH - MARGIN, y + 24); context.stroke();
  const pendingNote = facts.pendingThisWeek ? ` ${facts.pendingThisWeek} booking${facts.pendingThisWeek === 1 ? ' is' : 's are'} awaiting approval and not counted; Week ${facts.weekNumber} may change when they are approved.` : '';
  return wrappedText(context, `Source: CarGo Operations Reports, data loaded ${facts.dataDate}. Mon–Sun weeks.${pendingNote}`, MARGIN, y + 46, CONTENT_WIDTH, 12, { color: COLORS.muted });
}

function drawAll(context: Context, facts: OpsBriefFacts): number {
  let y = drawHeader(context, facts);
  y = drawHeadline(context, facts, y);
  y = drawTiles(context, facts, y);
  y = drawServiceDays(context, facts, y);
  y = drawRecentWeeks(context, facts, y);
  y = drawCampusPanels(context, facts, y);
  y = drawSpending(context, facts, y);
  y = drawDecisions(context, facts, y);
  return drawFooter(context, facts, y) + 24;
}

/* ---------- Email summary: the short picture shown inside the email body ---------- */

function drawSummaryHeader(context: Context, facts: OpsBriefFacts): number {
  box(context, 0, 0, WIDTH, 100, { fill: COLORS.header });
  text(context, 'CATHEDRAL OF PRAISE · CARGO OPERATIONS', MARGIN, 28, 12, { weight: 700, color: COLORS.brand });
  text(context, `CarGo Weekly Brief · Week ${facts.weekNumber}`, MARGIN, 64, 30, { weight: 700 });
  text(context, `Week of ${facts.dateRange} · Regular services`, MARGIN, 88, 14, { color: COLORS.muted });
  text(context, 'Week of', WIDTH - MARGIN, 30, 13, { color: COLORS.muted, align: 'right' });
  text(context, facts.dateRange, WIDTH - MARGIN, 56, 19, { weight: 700, align: 'right' });
  text(context, `Year to date ${facts.yearToDateRange}`, WIDTH - MARGIN, 78, 12, { color: COLORS.muted, align: 'right' });
  return 100;
}

function drawSummaryHeadline(context: Context, facts: OpsBriefFacts, y: number): number {
  const week = facts.thisWeek;
  const quietDays = facts.serviceDays.filter(day => !day.trips).map(day => day.day.slice(0, 3));
  const headline = `Week ${facts.weekNumber}: ${peso(week.released)} released to ${num(week.trips)} trips, ${num(week.members)} members, ${facts.releasedChange}.${quietDays.length ? ` No ${quietDays.join('/')} bookings.` : ''}`;
  return wrappedText(context, headline, MARGIN, y + 34, CONTENT_WIDTH, 22, { weight: 700, lineHeight: 28 }) - 18;
}

function drawSummaryWeeks(context: Context, facts: OpsBriefFacts, x: number, y: number, width: number): number {
  const weeks = facts.recentWeeks.slice(-8);
  text(context, `Weekly released, last ${weeks.length} regular weeks (₱)`, x, y, 17, { weight: 700 });
  const chartTop = y + 20, chartHeight = 190, axisX = x + 36, chartWidth = width - 110;
  const highest = Math.max(facts.usualWeekly, ...weeks.map(week => week.released), 1) * 1.15;
  const yOf = (amount: number) => chartTop + chartHeight - (amount / highest) * (chartHeight - 26);
  [0, 0.5, 1].forEach(step => {
    const amount = highest * step * 0.87, lineY = yOf(amount);
    context.strokeStyle = '#eceff3'; context.beginPath(); context.moveTo(axisX, lineY); context.lineTo(axisX + chartWidth, lineY); context.stroke();
    text(context, shortPeso(amount), x, lineY + 4, 11, { color: COLORS.muted });
  });
  const slot = chartWidth / Math.max(weeks.length, 1), barWidth = slot * 0.78;
  weeks.forEach((week, index) => {
    const barX = axisX + index * slot + (slot - barWidth) / 2, top = yOf(week.released);
    context.fillStyle = week.released >= facts.usualWeekly ? (index === weeks.length - 1 ? COLORS.good : COLORS.goodSoft) : COLORS.below;
    context.fillRect(barX, top, barWidth, chartTop + chartHeight - top);
    text(context, shortPeso(week.released), barX + barWidth / 2, top - 5, 11, { weight: 700, align: 'center' });
    text(context, week.label, barX + barWidth / 2, chartTop + chartHeight + 16, 11, { align: 'center' });
  });
  const usualY = yOf(facts.usualWeekly);
  context.setLineDash([6, 4]); context.strokeStyle = COLORS.ink;
  context.beginPath(); context.moveTo(axisX, usualY); context.lineTo(axisX + chartWidth, usualY); context.stroke(); context.setLineDash([]);
  text(context, 'Usual', axisX + chartWidth + 8, usualY + 4, 12, { weight: 700 });
  text(context, `≈${peso(facts.usualWeekly)}`, axisX + chartWidth + 8, usualY + 19, 11, { color: COLORS.muted });
  return chartTop + chartHeight + 22;
}

function drawSummaryCampuses(context: Context, facts: OpsBriefFacts, x: number, y: number, width: number): number {
  text(context, `Released by campus, YTD (${peso(facts.regularReleasedYtd)})`, x, y, 17, { weight: 700 });
  const topCampus = facts.releasedByCampus[0]?.released || 1;
  let rowY = y + 20;
  for (const row of facts.releasedByCampus.slice(0, 7)) {
    text(context, row.campus, x + 74, rowY + 13, 13, { align: 'right', maxWidth: 70 });
    if (row.released) {
      const barWidth = Math.max(4, (row.released / topCampus) * (width - 220));
      context.fillStyle = row === facts.releasedByCampus[0] ? COLORS.good : COLORS.blueSoft;
      context.fillRect(x + 82, rowY, barWidth, 16);
      text(context, `${peso(row.released)} ${percent(row.released, facts.regularReleasedYtd)}%`, x + 90 + barWidth, rowY + 13, 13);
    } else text(context, '₱0 · no rate set', x + 82, rowY + 13, 13, { weight: 700, color: COLORS.bad });
    rowY += 24;
  }
  return rowY;
}

function drawSummarySpending(context: Context, facts: OpsBriefFacts, y: number): number {
  if (facts.spending.length < 2) return y;
  const eventShare = 100 - percent(facts.spending[0].released, facts.totalReleasedYtd);
  text(context, `All subsidy this year: ${peso(facts.totalReleasedYtd)} · special events took ${eventShare}%`, MARGIN, y + 30, 17, { weight: 700 });
  const palette = [COLORS.good, COLORS.blue, COLORS.blueSoft, '#a9c5da', '#c9dbe8'];
  let x = MARGIN;
  const barTop = y + 42;
  facts.spending.forEach((part, index) => {
    const width = (part.released / (facts.totalReleasedYtd || 1)) * CONTENT_WIDTH;
    context.fillStyle = palette[index % palette.length]; context.fillRect(x, barTop, width, 26);
    if (width > 50) text(context, `${percent(part.released, facts.totalReleasedYtd)}%${index === 0 ? ' Regular' : ''}`, x + 10, barTop + 18, 13, { weight: 700, color: '#ffffff' });
    if (width > 90) {
      text(context, peso(part.released), x, barTop + 50, 15, { weight: 700 });
      wrappedText(context, `${part.label} · ${part.detail}`, x, barTop + 68, Math.max(width - 12, 80), 12, { color: COLORS.muted });
    }
    x += width;
  });
  return barTop + 100;
}

function drawSummaryFooter(context: Context, facts: OpsBriefFacts, y: number): number {
  context.strokeStyle = COLORS.line; context.beginPath(); context.moveTo(MARGIN, y + 6); context.lineTo(WIDTH - MARGIN, y + 6); context.stroke();
  const breakers = facts.lateByCampus.filter(row => row.paid);
  const lateNote = breakers.length ? `${breakers.map(row => `${row.campus} paid ${row.paid} of its ${row.paid + row.notPaid} late trips (${peso(row.paidAmount)})`).join('; ')}. Others follow the rule.` : 'Every campus follows the late rule.';
  const pendingNote = facts.pendingThisWeek ? ` ${facts.pendingThisWeek} booking${facts.pendingThisWeek === 1 ? '' : 's'} awaiting approval, not counted.` : '';
  return wrappedText(context, `${lateNote}${pendingNote} Full brief attached.`, MARGIN, y + 26, CONTENT_WIDTH, 12, { color: COLORS.muted });
}

function drawSummaryAll(context: Context, facts: OpsBriefFacts): number {
  let y = drawSummaryHeader(context, facts);
  y = drawSummaryHeadline(context, facts, y);
  y = drawTiles(context, facts, y) + 34;
  const columnWidth = (CONTENT_WIDTH - 40) / 2;
  const leftEnd = drawSummaryWeeks(context, facts, MARGIN, y, columnWidth + 60);
  const rightEnd = drawSummaryCampuses(context, facts, MARGIN + columnWidth + 100, y, columnWidth - 60);
  y = drawSummarySpending(context, facts, Math.max(leftEnd, rightEnd));
  return drawSummaryFooter(context, facts, y) + 16;
}

function renderPng(draw: (context: Context) => number): string {
  // First pass measures the height on a throwaway canvas, second pass draws at that height.
  const measuringContext = document.createElement('canvas').getContext('2d');
  if (!measuringContext) throw new Error('This browser cannot draw the Ops Brief.');
  const height = Math.ceil(draw(measuringContext));
  const canvas = document.createElement('canvas');
  const scale = 2; // sharp when zoomed or printed
  canvas.width = WIDTH * scale; canvas.height = height * scale;
  const context = canvas.getContext('2d');
  if (!context) throw new Error('This browser cannot draw the Ops Brief.');
  context.scale(scale, scale);
  context.fillStyle = '#ffffff'; context.fillRect(0, 0, WIDTH, height);
  draw(context);
  return canvas.toDataURL('image/png');
}

/** The short picture shown inside the email body (PNG data URL). */
export function drawEmailSummary(facts: OpsBriefFacts): string {
  return renderPng(context => drawSummaryAll(context, facts));
}

/** Returns the brief as a PNG data URL ("data:image/png;base64,..."). */
export function drawOpsBrief(facts: OpsBriefFacts): string {
  return renderPng(context => drawAll(context, facts));
}
