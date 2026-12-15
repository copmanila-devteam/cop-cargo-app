import { useMemo, useState } from 'react';
import { useReports } from '../state/ReportsContext';
import { useInsights } from '../lib/useInsights';
import { VIEWER } from '../lib/api';
import { approvalCounts } from '../lib/metrics';
import { buildChecks, modelRecs, rank } from '../lib/checks';
import { recordsLabel, roleFromViewer } from '../lib/roles';
import { Bar } from './Skeleton';
import { ROUTES } from '../routes';
import { FLAG_LABEL } from '../lib/metrics';
import { dShort } from '../lib/format';
import type { Rec } from '../lib/checks';

const PAGE = 3;

/** Says where a card's button leads and what will be on that page, e.g. "Opens Cashier records: Campus Main · Released below subsidy · 16 Nov–6 Dec". */
function destinationHint(action: Rec['action']): string {
  const { filter, range } = action;
  const parts = [
    filter?.campus ? `Campus ${filter.campus}` : '',
    filter?.leader ? filter.leader : '',
    filter?.flag ? FLAG_LABEL[filter.flag] ?? filter.flag : '',
    range ? `${dShort(range.d0)}–${dShort(range.d1)}` : '',
  ].filter(Boolean);
  const pageName = action.view === 'records' ? recordsLabel(VIEWER) : ROUTES[action.view].label;
  return `Opens ${pageName}${parts.length ? ': ' + parts.join(' · ') : ''}`;
}
const FB_KEY = 'ops-rec-feedback';
type Fb = Record<string, { v: 'up' | 'down'; note?: string; at: string }>;
const loadFb = (): Fb => { try { return JSON.parse(localStorage.getItem(FB_KEY) || '{}') as Fb; } catch { return {}; } };
const saveFb = (f: Fb) => { try { localStorage.setItem(FB_KEY, JSON.stringify(f)); } catch { /* storage unavailable: feedback lasts for this visit only */ } };

/**
 * The one recommendation system. Rule-based "Check" cards (facts from this period) and model-based
 * "Forecast" cards (scikit-learn on the server) share one ranked list, shown three at a time.
 * "Not relevant" removes a card and the next one moves up.
 */
export function Recommendations() {
  const { currentTotals: totals, dataset, ui, scope, settings, go } = useReports();
  const { data, err, live } = useInsights();
  const [fb, setFb] = useState<Fb>(loadFb);
  const [open, setOpen] = useState<string | null>(null);
  const [draft, setDraft] = useState('');
  const mark = (id: string, value: 'up' | 'down') => { const n = { ...fb, [id]: { v: value, note: fb[id]?.note, at: new Date().toISOString() } }; setFb(n); saveFb(n); setOpen(id); setDraft(fb[id]?.note ?? ''); };
  const note = (id: string) => { const n = { ...fb, [id]: { ...fb[id], note: draft.trim() || undefined } }; setFb(n); saveFb(n); setOpen(null); };
  const [offset, setOffset] = useState(0);
  const role = roleFromViewer(VIEWER);

  const all = useMemo(() => {
    const checks = buildChecks(totals, approvalCounts(dataset, ui.period, scope), settings.unpaid === 'short' ? 'short' : 'zero', role);
    const pending: Record<string, number> = {};
    for (const booking of dataset.approvals ?? []) if (booking.status === 'pending') pending[booking.campus] = (pending[booking.campus] ?? 0) + 1;
    const models = data && data.available ? modelRecs(data.insights, role, pending) : [];
    return rank([...checks, ...models]);
  }, [totals, dataset, ui.period, scope, settings.unpaid, data, role]);

  const left = all.filter(r => fb[r.id]?.v !== 'down').sort((first, second) => Number(fb[second.id]?.v === 'up') - Number(fb[first.id]?.v === 'up'));
  const start = left.length ? offset % left.length : 0;
  const shown = left.length <= PAGE ? left : Array.from({ length: PAGE }, (_, index) => left[(start + index) % left.length]);
  const waiting = live && !data && !err;

  return (
    <section className="sec" aria-label="Recommended for you">
      <div className="hd"><div><h2>Recommended for you</h2>
        <p className="sub">Checks are facts from this period. Forecasts come from models trained on past bookings, and plans from an optimiser working within the budget: patterns to check, not facts.</p></div></div>
      {waiting ? <div className="grid g3" aria-busy="true">{[0, 1, 2].map(index => <div key={index} className="card" style={{ display: 'grid', gap: 10 }}><Bar w="40%" h={18} /><Bar w="85%" h={16} /><Bar /></div>)}</div>
        : shown.length ? <div className="grid g3">
          {shown.map(r => (
            <div key={r.id} className="card rec">
              <div><span className={`pill${r.source === 'check' ? ' w' : ''}`}>{{ forecast: 'Forecast', plan: 'Plan', check: 'Check' }[r.source]}</span></div>
              <h3>{r.title}</h3><p>{r.detail}</p>
              {r.impact ? <p className="impact">{r.impact}</p> : null}
              <p className="sub rec-goes">{destinationHint(r.action)}</p>
              <div className="rec-foot">
                <button className="go" onClick={() => go(r.action.view, r.action.filter, r.action.range)}>{r.action.label}</button>
                <button className={'skip' + (fb[r.id]?.v === 'up' ? ' on' : '')} aria-pressed={fb[r.id]?.v === 'up'} onClick={() => mark(r.id, 'up')}>Helpful</button>
                <button className="skip" onClick={() => mark(r.id, 'down')}>Not relevant</button>
              </div>
              {open === r.id ? (
                <form className="rec-fb" onSubmit={event => { event.preventDefault(); note(r.id); }}>
                  <input aria-label="Tell us why (optional)" placeholder="Tell us why (optional)" value={draft} onChange={event => setDraft(event.target.value)} />
                  <button className="btn" type="submit">Send</button></form>
              ) : fb[r.id]?.note ? <p className="sub rec-fb-done">Feedback saved: {fb[r.id].note}</p> : null}
            </div>))}
        </div> : <div className="note"><span>Nothing to recommend for this selection.</span></div>}
      {left.length > PAGE ? (
        <div className="rec-more"><button className="btn" onClick={() => setOffset(start + PAGE)}>Show {PAGE} more <span className="sub">({left.length - PAGE} waiting)</span> ↻</button></div>
      ) : null}
      {err ? <div className="note"><span>Forecasts are unavailable right now: {err}</span></div> : null}
      {data && data.available && data.notes.length ? <div className="note"><span>{data.notes.join(' ')}</span></div> : null}
    </section>
  );
}
