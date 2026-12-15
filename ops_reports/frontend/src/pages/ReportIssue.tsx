import { Combobox } from '../components/Combobox';
import { useEffect, useState } from 'react';
import { fetchReportedIssues, reportIssue, type ReportedIssue } from '../lib/api';

const inputStyle = { width: '100%', padding: '6px 8px', font: 'inherit', border: '1px solid var(--line,#ddd)', borderRadius: 6 } as const;

/**
 * Report an issue: any signed-in person tells the System Admin what went wrong. Reports arrive on the Issues page.
 * `embedded` drops the page heading when it is shown as a tab of the Issues page.
 */
export function ReportIssue({ embedded = false }: { embedded?: boolean }) {
  const [categories, setCategories] = useState<string[]>([]);
  const [reports, setReports] = useState<ReportedIssue[]>([]);
  const [category, setCategory] = useState('Other');
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  const [statusText, setStatusText] = useState('');
  const [isSending, setIsSending] = useState(false);

  const load = () => fetchReportedIssues().then(list => { setCategories(list.categories); setReports(list.issues); }).catch(error => setStatusText((error as Error).message));
  useEffect(() => { load(); }, []);

  const send = async () => {
    setIsSending(true); setStatusText('');
    try {
      await reportIssue({ category, subject, message, page: document.referrer || window.location.pathname });
      setSubject(''); setMessage(''); setStatusText('Thank you. The System Admin has your report.');
      await load();
    } catch (error) { setStatusText((error as Error).message); } finally { setIsSending(false); }
  };

  return (
    <section className="sec">
      {embedded
        ? <p className="sub">Tell the System Admin about a problem or a wrong figure. Say what you did and what you expected.</p>
        : <div className="hd"><div><h2>Report an issue</h2><p className="sub">Tell the System Admin about a problem or a wrong figure. Say what you did and what you expected.</p></div></div>}
      <div className="card">
        <div className="manage-form">
          <label>What kind of problem?<Combobox value={category} onChange={event => setCategory(event.target.value)}>{categories.map(name => <option key={name}>{name}</option>)}</Combobox></label>
          <label>Short title *<input style={inputStyle} value={subject} maxLength={160} onChange={event => setSubject(event.target.value)} /></label>
        </div>
        <label style={{ display: 'block', marginTop: 12, fontSize: 12, fontWeight: 600 }}>Details *
          <textarea style={{ ...inputStyle, minHeight: 110, marginTop: 4 }} value={message} maxLength={4000} onChange={event => setMessage(event.target.value)} /></label>
        <div style={{ display: 'flex', gap: 12, alignItems: 'center', marginTop: 12 }}>
          <button className="btn" onClick={send} disabled={isSending || !subject.trim() || !message.trim()}>{isSending ? 'Sending…' : 'Send report'}</button>
          {statusText ? <span className="sub">{statusText}</span> : null}
        </div>
      </div>
      <div className="card flush">
        <div className="hd"><div><h2>Your reports</h2><p className="sub">Newest first.</p></div></div>
        {reports.length ? <div className="scroll"><table><thead><tr><th>Sent</th><th>Title</th><th>Status</th><th>Resolved</th></tr></thead><tbody>
          {reports.map(report => <tr key={report.id}><td>{report.created_at}</td><td>{report.subject}</td><td><span className="pill">{report.status}</span></td><td>{report.resolved_at || '—'}</td></tr>)}
        </tbody></table></div> : <div className="empty" style={{ padding: 16 }}>You have not reported anything yet.</div>}
      </div>
    </section>
  );
}
