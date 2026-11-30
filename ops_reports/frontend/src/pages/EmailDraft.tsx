import { useMemo, useState } from 'react';
import { buildManagementEmail, emailDocument, emailFragment, isoWeek, reportWeeks, weekRange } from '../lib/email';
import { useReports } from '../state/ReportsContext';

/** Admin-only page (see routes.ts). The email itself is built in lib/email.ts. */
const STORAGE_KEY = 'ops-mail-v1';
interface Fields { from: string; to: string; cc: string; decisions: string }
const DEFAULT_FIELDS: Fields = {
  from: 'Frances Emmanuel Callado',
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
  const { ds, settings } = useReports();
  const weeks = useMemo(() => reportWeeks(ds), [ds]);
  const [week, setWeek] = useState(weeks[0] ?? '');
  const [fields, setFields] = useState<Fields>(loadFields);
  const [status, setStatus] = useState('');

  const update = (k: keyof Fields, v: string) => { const next = { ...fields, [k]: v }; setFields(next); saveFields(next); };
  const flash = (m: string) => { setStatus(m); setTimeout(() => setStatus(''), 2600); };

  const mail = useMemo(
    () => (week ? buildManagementEmail(ds, week, settings.unpaid, { from: fields.from, decisions: fields.decisions }) : null),
    [ds, week, settings.unpaid, fields.from, fields.decisions],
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
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <p className="sub" style={{ margin: 0 }}>The weekly report email for management, filled in from the current data. Edit the recipients and decisions, then copy it into Outlook. Nothing is sent from here.</p>
      <div className="card" style={{ display: 'grid', gridTemplateColumns: '90px 1fr', gap: '8px 12px', alignItems: 'center' }}>
        <b>Week</b>
        <select style={input} value={week} onChange={e => setWeek(e.target.value)}>
          {weeks.map(w => <option key={w} value={w}>Week {isoWeek(w)} · {weekRange(w)}</option>)}
        </select>
        <b>Subject</b><span>{mail.subject}</span>
        <b>From</b><input style={input} value={fields.from} onChange={e => update('from', e.target.value)} />
        <b>To</b><input style={input} value={fields.to} onChange={e => update('to', e.target.value)} />
        <b>Cc</b><input style={input} value={fields.cc} onChange={e => update('cc', e.target.value)} />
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
    </div>
  );
}
