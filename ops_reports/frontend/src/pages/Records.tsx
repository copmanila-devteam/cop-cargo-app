import { useMemo } from 'react';
import { useReports, type SortKey } from '../state/ReportsContext';
import { approvalCounts, base, FLAG_LABEL, matchFilter, agg, notClaimedOf } from '../lib/metrics';
import { MON, dShort, dateLabel, num, peso, peso2, timeLabel, wkLabel } from '../lib/format';
import { VIEWER } from '../lib/api';
import { DebouncedInput } from '../components/DebouncedInput';
import { canFilterByCampus, canSeeAmounts, portalLinkFor, recordsLabel } from '../lib/roles';
import { pLabel } from '../lib/dataset';
import { isoWeek } from '../lib/email';
import type { Flag, RecordFilter, Trip } from '../lib/types';

/** Records matching every filter on the cashier page, sorted. Also used by Export. */
export function useTableRows(): Trip[] {
  const { ds, ui, scope } = useReports();
  return useMemo(() => {
    const q = ui.q.trim().toLowerCase();
    let l = base(ds, ui.d0 || ui.d1 ? 'all' : ui.period, scope)!
      .filter(t => matchFilter(t, ui.f) && (!ui.d0 || t.date >= ui.d0) && (!ui.d1 || t.date <= ui.d1));
    if (q) l = l.filter(t => (t.driverName + ' ' + t.origin).toLowerCase().includes(q));
    const { k, d } = ui.sort;
    return [...l].sort((a, b) => (a[k]! > b[k]! ? 1 : a[k]! < b[k]! ? -1 : a.id - b.id) * d);
  }, [ds, ui.q, ui.d0, ui.d1, ui.period, ui.f, ui.sort, scope]);
}

const CHIP_LABEL: Record<keyof RecordFilter, (v: string) => string> = {
  leader: v => 'Leader: ' + v, campus: v => 'Campus: ' + v, vehicle: v => 'Vehicle: ' + v,
  service: v => v + ' service', flag: v => FLAG_LABEL[v],
};

export function Records() {
  const { ds, ui, setUi, settings, scope } = useReports();
  const ap = approvalCounts(ds, ui.period, scope);
  const l = useTableRows();
  const pages = Math.max(1, Math.ceil(l.length / ui.per));
  const page = Math.min(ui.page, pages);
  const s = (page - 1) * ui.per;
  const pg = l.slice(s, s + ui.per);
  const a = agg(pg, settings.unpaid);
  const money = canSeeAmounts(VIEWER);
  const portal = portalLinkFor(VIEWER);
  // When opened from the disbursement breakdown, show how these records add up to the figure on that card.
  const nc = ui.f.flag === 'late' || ui.f.flag === 'absent' || ui.f.flag === 'partial' || ui.f.flag === 'notclaimed'
    ? l.reduce((x, t) => { const n = notClaimedOf(t); return { late: x.late + n.late, absent: x.absent + n.absent, partial: x.partial + n.partial }; }, { late: 0, absent: 0, partial: 0 }) : null;
  const ds2 = pg.map(t => t.date).sort();
  const fl = ui.f.flag === 'paid' || ui.f.flag === 'zero' ? ui.f.flag : '';
  const months = Array.from({ length: ds.M1 - ds.M0 + 1 }, (_, i) => ds.M1 - i);
  const pn = [...new Set([1, 2, 3, page - 1, page, page + 1, pages])].filter(n => n >= 1 && n <= pages).sort((x, y) => x - y);

  const chips = (Object.keys(ui.f) as (keyof RecordFilter)[])
    .filter(k => ui.f[k] != null && k !== 'campus' && !(k === 'flag' && (ui.f.flag === 'paid' || ui.f.flag === 'zero')));
  const removeChip = (k: keyof RecordFilter) => setUi(st => { const f = { ...st.f }; delete f[k]; return { f, page: 1 }; });
  const sortBy = (k: SortKey) => setUi(st => ({ sort: st.sort.k === k ? { k, d: st.sort.d === 1 ? -1 : 1 } : { k, d: 1 }, page: 1 }));
  const Th = ({ k, t, c = '' }: { k: SortKey; t: string; c?: string }) => (
    <th className={c}><button className={ui.sort.k === k ? 'on' : ''} onClick={() => sortBy(k)}>{t} {ui.sort.k === k ? (ui.sort.d > 0 ? '↑' : '↓') : '↕'}</button></th>
  );
  const open = (id: number, mode: 'view' | 'rem') => setUi({ open: id, mode });
  const reset = () => setUi({ f: {}, d0: '', d1: '', q: '', campus: 'All', service: 'All', period: settings.period, sort: { k: 'timestamp', d: -1 }, page: 1 });

  return (
    <>
      <div className="card strip sum">
        <div><span>Source entries</span><b>{num(ds.rows.length)}</b><em>{num(l.length)} match the filters</em></div>
        <div><span>This page only · {pg.length} records</span><b style={{ fontSize: 16 }}>{pg.length ? (ds2[0] === ds2[ds2.length - 1] ? dateLabel(ds2[0]) : dShort(ds2[0]) + '–' + dateLabel(ds2[ds2.length - 1])) : '–'}</b></div>
        {money ? <><div><span>Subsidy · page subtotal</span><b>{peso2(a.requested)}</b></div>
        <div><span>Released · page subtotal</span><b style={{ color: 'var(--accent)' }}>{peso2(a.released)}</b></div></> : null}
        <div><span>Booking approvals · {pLabel(ds, ui.period)}</span><b>{num(ap.approved)}</b>
          <em>{ap.known ? `${num(ap.pending)} pending · ${num(ap.rejected)} rejected` : 'pending and rejected not in this export'}</em></div>
      </div>
      <div className="card flush">
        <div className="hd"><div><h2 style={{ fontSize: 19 }}>{recordsLabel(VIEWER)}</h2><p className="sub">{pg.length} visible source records · Original values retained · All amounts in PHP</p></div>
          <span className="sub">Arrival · {ui.sort.k === 'timestamp' && ui.sort.d < 0 ? 'Newest first' : 'Custom sort'}{portal ? <> · <a href={portal.url}>{portal.label}</a></> : null}</span></div>
        <div className="filters" style={{ padding: '0 22px 16px' }}>
          <label>Search records<DebouncedInput type="search" placeholder="Search leader or origin" value={ui.q} style={{ minWidth: 240 }} onValue={typedText => setUi({ q: typedText, page: 1 })} /></label>
          {canFilterByCampus(VIEWER) ? <label>Campus<select value={ui.f.campus ?? ui.campus} onChange={e => setUi(st => ({ campus: e.target.value, f: { ...st.f, campus: undefined }, page: 1 }))}>
            <option value="All">All campuses</option>{ds.campuses.map(c => <option key={c}>{c}</option>)}</select></label> : null}
          <label>Service<select value={ui.service} onChange={e => setUi({ service: e.target.value, page: 1 })}>
            <option value="All">All services</option>{ds.services.map(c => <option key={c}>{c}</option>)}</select></label>
          <label>Period<select value={ui.period} disabled={!!(ui.d0 || ui.d1)} title={ui.d0 || ui.d1 ? 'Clear the date range to use a period' : undefined} onChange={e => setUi({ period: e.target.value, page: 1 })}>
            <option value="all">All dates</option>
            {months.map(m => <option key={m} value={'m' + m}>{MON[m]} {ds.year}</option>)}
            {ds.weeks.map(w => <option key={w} value={'w' + w}>CW {isoWeek(w)} · {wkLabel(w)}</option>)}
          </select></label>
          <label>Released<select value={fl} onChange={e => setUi(st => { const f = { ...st.f }; if (e.target.value) f.flag = e.target.value as Flag; else delete f.flag; return { f, page: 1 }; })}>
            <option value="">All records</option><option value="paid">Released</option><option value="zero">Nothing released</option></select></label>
          <label>Arrival date range<span className="dr">
            <input type="date" aria-label="Start date" min={ds.dmin} max={ds.dmax} value={ui.d0} onChange={e => setUi({ d0: e.target.value, page: 1 })} /> →{' '}
            <input type="date" aria-label="End date" min={ds.dmin} max={ds.dmax} value={ui.d1} onChange={e => setUi({ d1: e.target.value, page: 1 })} />
          </span></label>
          <button className="go plain" style={{ paddingBottom: 11 }} onClick={reset}>Reset filters</button>
        </div>
        {chips.length ? <div className="chips" style={{ padding: '0 22px 14px' }}>Also filtered by {chips.map(k => {
          const t = CHIP_LABEL[k](String(ui.f[k]));
          return <button key={k} className="chip" aria-label={'Remove filter ' + t} onClick={() => removeChip(k)}>{t}</button>;
        })}</div> : null}
        {nc ? <div className="note recon" role="status"><span>
          <b>{num(l.length)} record{l.length === 1 ? '' : 's'}</b> in {ui.d0 || ui.d1 ? 'the chosen dates' : pLabel(ds, ui.period)}
          {scope.campus !== 'All' || scope.service !== 'All' ? ' (campus and service filters apply)' : ''} add up to{' '}
          <b>{peso(ui.f.flag === 'late' ? nc.late : ui.f.flag === 'absent' ? nc.absent : ui.f.flag === 'partial' ? nc.partial : nc.late + nc.absent + nc.partial)} not claimed</b>
          {ui.f.flag === 'notclaimed' ? <> ({peso(nc.late)} late + {peso(nc.absent)} absent + {peso(nc.partial)} partly released)</> : null}
          , the same figure as the disbursement breakdown: the gap between each record's release and 50% of its fare. Records with no fare saved count as trips but add ₱0.
        </span></div> : null}
        {l.length ? <>
          <div className="scroll"><table><thead><tr>
            <th>#</th><Th k="driverName" t="Leader" c="l" /><Th k="timestamp" t="Date & time arrived" c="l" /><Th k="campus" t="Campus" c="l" />
            <Th k="memberCount" t="Members" />{money ? <><Th k="subsidyAmount" t="Subsidy amount" /><Th k="releasedAmount" t="Amount released" />
            <th className="c">Released</th></> : null}<th className="l">Actions</th>
          </tr></thead><tbody>
            {pg.map((t, i) => (
              <tr key={t.id} className="row" tabIndex={0} role="button" onClick={() => open(t.id, 'view')}
                onKeyDown={e => { if ((e.key === 'Enter' || e.key === ' ') && e.target === e.currentTarget) { e.preventDefault(); open(t.id, 'view'); } }}>
                <td style={{ color: 'var(--muted)' }}>{s + i + 1}</td>
                <td className="l"><b>{t.driverName}</b></td>
                <td className="l">{dateLabel(t.date)}<br /><span style={{ color: 'var(--muted)', fontSize: 12 }}>{timeLabel(t.timestamp)}</span></td>
                <td className="l">Campus {t.campus}</td><td>{t.memberCount}</td>{money ? <><td>{peso2(t.subsidyAmount)}</td><td><b>{peso2(t.releasedAmount)}</b></td>
                <td className="c">{t.releasedAmount ? <span className="ck" title="Released">✓</span> : <span className="ck no" title="Nothing released">–</span>}</td></> : null}
                <td className="l"><span className="acts">
                  <button className="a-view" onClick={e => { e.stopPropagation(); open(t.id, 'view'); }}>View</button>
                  <button className={`a-rem ${t.remarks ? '' : 'none'}`} onClick={e => { e.stopPropagation(); open(t.id, 'rem'); }}>Remarks <i>{t.remarks ? 1 : 0}</i></button>
                </span></td>
              </tr>
            ))}
          </tbody></table></div>
          <div className="note" style={{ margin: 0, borderRadius: 0 }}><span>ⓘ Released shows whether an amount was released on the record. Subsidy and released amounts are independent source values.</span></div>
          <div className="pager">
            <span>Rows per page <select value={ui.per} style={{ minWidth: 0, padding: '5px 8px', margin: '0 10px' }} onChange={e => setUi({ per: +e.target.value, page: 1 })}>
              {[12, 25, 50].map(n => <option key={n} value={n}>{n}</option>)}</select> Showing {s + 1}–{s + pg.length} of {l.length} entries</span>
            <span>
              <button disabled={page < 2} onClick={() => setUi({ page: page - 1 })}>← Previous</button>
              {pn.map((n, i) => <span key={n}>{i && n - pn[i - 1] > 1 ? ' … ' : ''}<button className={n === page ? 'on' : ''} onClick={() => setUi({ page: n })}>{n}</button></span>)}
              <button disabled={page >= pages} onClick={() => setUi({ page: page + 1 })}>Next →</button>
            </span>
          </div>
        </> : <div className="empty">No records match these filters. Reset the filters to see all source entries.</div>}
      </div>
    </>
  );
}
