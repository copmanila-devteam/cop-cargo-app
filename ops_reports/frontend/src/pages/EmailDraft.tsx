import { useEffect, useMemo, useRef, useState } from 'react';
import { buildManagementEmail, emailDocument, emailFragment, isoWeek, mainCampusOf, regularTripsOf, reportWeeks, suggestDecisions, weekRange } from '../lib/email';
import { useReports } from '../state/ReportsContext';
import { useInsights } from '../lib/useInsights';
import { addDays } from '../lib/format';

/** Admin-only page (see routes.ts). The email itself is built in lib/email.ts. */
const STORAGE_KEY = 'ops-mail-v1';
/** The weekly report counts a trip as unpaid when nothing was released, whatever the dashboard's own unpaid setting is. */
const MAIL_UNPAID_RULE = 'zero';
interface Fields { from: string; signatureLines: string; to: string; cc: string; decisions: string }
const DEFAULT_FIELDS: Fields = {
  from: 'Emmanuel Callado',
  signatureLines: 'I.T. Programmer\nSystems Design and Development\nCathedral of Praise, Inc.',
  to: 'Leonardo III T. Lagazon; RJ Jaurigue',
  cc: 'John David Jara; Atoy Mojal; Horris Mangoba',
  decisions: '1. \n2. \n3. ',
};
function loadFields(): Fields {
  try { return { ...DEFAULT_FIELDS, ...JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}') }; } catch { return DEFAULT_FIELDS; }
}
function saveFields(f: Fields) {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(f)); } catch { /* storage unavailable: keep in memory */ }
}
function downloadFile(name: string, html: string) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([html], { type: 'text/html' }));
  a.download = name; a.click(); URL.revokeObjectURL(a.href);
}

export function EmailDraft() {
  const { ds } = useReports();
  const weeks = useMemo(() => reportWeeks(ds), [ds]);
  const [week, setWeek] = useState(weeks[0] ?? '');
  const [fields, setFields] = useState<Fields>(loadFields);
  const [status, setStatus] = useState('');
  const [withModels, setWithModels] = useState(true);
  const [withInterpretation, setWithInterpretation] = useState(true);
  const { data: ins, err: insErr, live } = useInsights();

  const update = (k: keyof Fields, v: string) => { const next = { ...fields, [k]: v }; setFields(next); saveFields(next); };
  const flash = (m: string) => { setStatus(m); setTimeout(() => setStatus(''), 2600); };

  // Decisions start as the ones the data points to; once management edits them, their wording is kept.
  const lastSuggestedDecisions = useRef('');
  useEffect(() => {
    if (!week) return;
    const yearToDateRegularTrips = regularTripsOf(ds.rows.filter(trip => trip.date <= addDays(week, 6)));
    const suggestion = suggestDecisions(week, yearToDateRegularTrips, mainCampusOf(yearToDateRegularTrips));
    const isBlankOrUntouched = /^(\s*\d+\.\s*)+$/.test(fields.decisions) || fields.decisions === lastSuggestedDecisions.current;
    lastSuggestedDecisions.current = suggestion;
    if (isBlankOrUntouched && fields.decisions !== suggestion) setFields(current => ({ ...current, decisions: suggestion }));
  }, [ds, week, fields.decisions]);
  // The models describe the latest complete week, so they only belong in that week's email.
  const modelsApply = !!ins?.available && ins.last_week === week && ins.insights.length > 0;
  const insights = withModels && modelsApply ? ins!.insights : undefined;
  const mail = useMemo(
    () => (week ? buildManagementEmail(ds, week, MAIL_UNPAID_RULE, { from: fields.from, signatureLines: fields.signatureLines, decisions: fields.decisions, insights, interpretation: withInterpretation, dashboardUrl: `${window.location.origin}/reports/` }) : null),
    [ds, week, fields.from, fields.signatureLines, fields.decisions, insights, withInterpretation],
  );
  if (!mail) return <div className="card empty">No records to report on yet.</div>;

  const copy = async () => {
    const plain = document.createElement('div'); plain.innerHTML = mail.body;
    try {
      await navigator.clipboard.write([new ClipboardItem({
        'text/html': new Blob([emailFragment(mail.body)], { type: 'text/html' }),
        'text/plain': new Blob([plain.innerText], { type: 'text/plain' }),
      })]);
      flash('Copied – paste into a new Outlook email');
    } catch { flash('Copy not allowed here – use Download as HTML'); }
  };
  const download = () => downloadFile(mail.subject.replace(/[\\/:*?"<>|]/g, '') + '.html', emailDocument(mail, fields.to, fields.cc));
  const openMailApp = () => {
    window.location.href = `mailto:${encodeURIComponent(fields.to)}?cc=${encodeURIComponent(fields.cc)}&subject=${encodeURIComponent(mail.subject)}`;
  };

  const input = { width: '100%', padding: '6px 8px', font: 'inherit', border: '1px solid var(--line,#ddd)', borderRadius: 6 } as const;
  return (
    <section className="sec">
      <p className="sub" style={{ margin: 0 }}>The weekly report email for management, filled in from the current data. Edit the recipients and decisions, then copy it into Outlook. Nothing is sent from here.</p>
      <div className="card" style={{ display: 'grid', gridTemplateColumns: '90px 1fr', gap: '8px 12px', alignItems: 'center' }}>
        <b>Week</b>
        <select style={input} value={week} onChange={e => setWeek(e.target.value)}>
          {weeks.map(w => <option key={w} value={w}>Week {isoWeek(w)} · {weekRange(w)}</option>)}
        </select>
        <b>Subject</b><span>{mail.subject}</span>
        <b>From</b><input style={input} value={fields.from} onChange={e => update('from', e.target.value)} />
        <b style={{ alignSelf: 'start' }}>Signature</b><textarea style={{ ...input, minHeight: 56 }} value={fields.signatureLines} onChange={e => update('signatureLines', e.target.value)} />
        <b>To</b><input style={input} value={fields.to} onChange={e => update('to', e.target.value)} />
        <b>Cc</b><input style={input} value={fields.cc} onChange={e => update('cc', e.target.value)} />
        <b>Interpretation</b>
        <label style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <input type="checkbox" checked={withInterpretation} onChange={e => setWithInterpretation(e.target.checked)} />
          <span>Include "What this means" <span className="sub">(plain-language reading of the week: cause of the change, campus movers, trend, next-week range)</span></span>
        </label>
        <b>Outlook</b>
        <label style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <input type="checkbox" checked={withModels && modelsApply} disabled={!modelsApply} onChange={e => setWithModels(e.target.checked)} />
          <span>Include model-based outlook <span className="sub">({
            !live ? 'not available for uploaded data'
            : insErr ? 'could not load'
            : !ins ? 'loading…'
            : !ins.available ? 'scikit-learn is not installed on the server'
            : ins.last_week !== week ? `only for the latest complete week (${weekRange(ins.last_week ?? '')})`
            : ins.insights.length ? `${ins.insights.length} item${ins.insights.length > 1 ? 's' : ''}` : 'nothing flagged this week'})</span></span>
        </label>
        <b style={{ alignSelf: 'start' }}>Decisions</b>
        <textarea style={{ ...input, minHeight: 80 }} value={fields.decisions} onChange={e => update('decisions', e.target.value)} />
      </div>
      <div className="card"><div dangerouslySetInnerHTML={{ __html: emailFragment(mail.body) }} /></div>
      <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
        <button className="btn" onClick={copy}>Copy email (HTML)</button>
        <button className="btn ghost" onClick={download}>Download as HTML</button>
        <button className="btn ghost" onClick={openMailApp}>Open in mail app</button>
        <span className="sub" role="status">{status}</span>
      </div>
    </section>
  );
}
