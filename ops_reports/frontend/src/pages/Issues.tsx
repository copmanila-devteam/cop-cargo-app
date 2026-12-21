import { Combobox } from '../components/Combobox';
import { useCallback, useEffect, useState } from 'react';
import { createIssue, fetchIssue, fetchIssues, updateIssue, type IssueDetail, type IssueList, type IssueStatus, type IssueSummary } from '../lib/api';
import { useTable } from '../lib/useTable';
import { IT_REQUEST_FORM_URL } from '../lib/url';

const inputStyle = { width: '100%', padding: '6px 8px', font: 'inherit', border: '1px solid var(--line,#ddd)', borderRadius: 6 } as const;

const statusLabelOf = (list: IssueList | null, status: IssueStatus) => list?.statuses.find(choice => choice.code === status)?.label ?? status;

/** Form for logging a new issue. */
function NewIssueForm({ campuses, onCreated, onCancel }: { campuses: string[]; onCreated: () => void; onCancel: () => void }) {
  const [subject, setSubject] = useState('');
  const [campus, setCampus] = useState('');
  const [message, setMessage] = useState('');
  const [errorText, setErrorText] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const save = async () => {
    setIsSaving(true); setErrorText('');
    try { await createIssue({ subject, campus, message }); onCreated(); } catch (error) { setErrorText((error as Error).message); } finally { setIsSaving(false); }
  };
  return (
    <div className="modal-back" onClick={onCancel}>
      <div className="modal" style={{ width: 'min(520px,100%)' }} role="dialog" aria-modal="true" aria-label="Log an issue" onClick={event => event.stopPropagation()}>
        <header className="modal-head"><h3>Log an issue</h3></header>
        <div className="modal-body">
          <label>Subject<input style={inputStyle} value={subject} maxLength={200} onChange={event => setSubject(event.target.value)} /></label>
          <label>Campus<Combobox style={inputStyle} value={campus} onChange={event => setCampus(event.target.value)}>
            <option value="">No campus</option>{campuses.map(campusName => <option key={campusName} value={campusName}>{campusName}</option>)}</Combobox></label>
          <label>Details<textarea style={{ ...inputStyle, minHeight: 80 }} value={message} onChange={event => setMessage(event.target.value)} /></label>
          {errorText ? <p className="w" style={{ margin: 0 }}>{errorText}</p> : null}
          <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
            <button className="btn ghost" onClick={onCancel} disabled={isSaving}>Cancel</button>
            <button className="btn" onClick={save} disabled={isSaving || !subject.trim()}>{isSaving ? 'Saving…' : 'Log issue'}</button>
          </div>
        </div>
      </div>
    </div>
  );
}

/** One issue: its thread, status, assignee and a reply box. */
function IssueDialog({ issueId, list, onClose, onChanged }: { issueId: number; list: IssueList; onClose: () => void; onChanged: () => void }) {
  const [detail, setDetail] = useState<IssueDetail | null>(null);
  const [reply, setReply] = useState('');
  const [errorText, setErrorText] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  useEffect(() => { fetchIssue(issueId).then(setDetail).catch(error => setErrorText((error as Error).message)); }, [issueId]);
  const save = async (changes: Parameters<typeof updateIssue>[1]) => {
    setIsSaving(true); setErrorText('');
    try { setDetail(await updateIssue(issueId, changes)); setReply(''); onChanged(); } catch (error) { setErrorText((error as Error).message); } finally { setIsSaving(false); }
  };
  const issue = detail?.issue;
  return (
    <div className="modal-back" onClick={onClose}>
      <div className="modal" role="dialog" aria-modal="true" aria-label="Issue details" onClick={event => event.stopPropagation()}>
        <header className="modal-head">
          <div><h3>{issue?.subject ?? 'Loading…'}</h3>{issue ? <p className="sub">{[issue.campus, `Opened ${issue.created_at}`, issue.raised_by && `by ${issue.raised_by}`].filter(Boolean).join(' · ')}</p> : null}</div>
          <button className="btn ghost" onClick={onClose}>Close</button>
        </header>
        <div className="modal-body">
          {issue ? <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
            <label style={{ flex: '1 1 180px' }}>Status<Combobox style={inputStyle} value={issue.status} disabled={isSaving} onChange={event => save({ status: event.target.value as IssueStatus })}>
              {list.statuses.map(choice => <option key={choice.code} value={choice.code}>{choice.label}</option>)}</Combobox></label>
            <label style={{ flex: '1 1 180px' }}>Assigned to<Combobox style={inputStyle} value={issue.assigned_to ?? ''} disabled={isSaving} onChange={event => save({ assigned_to: event.target.value ? Number(event.target.value) : null })}>
              <option value="">Nobody</option>{list.assignees.map(person => <option key={person.id} value={person.id}>{person.name}</option>)}</Combobox></label>
          </div> : null}
          {issue && (issue.page_url || issue.browser || issue.has_screenshot) ? <div className="issue-report">
            {issue.page_url ? <p><b>Page</b> <span className="issue-report-value">{issue.page_url}</span></p> : null}
            {issue.browser ? <p><b>Browser</b> <span className="issue-report-value">{issue.browser}</span></p> : null}
            {issue.has_screenshot ? <a href={`/reports/api/issues/${issue.id}/screenshot/`} target="_blank" rel="noopener noreferrer" title="Open the screenshot in a new tab">
              <img src={`/reports/api/issues/${issue.id}/screenshot/`} alt="Screenshot sent with the report" /></a> : null}
          </div> : null}
          {detail ? (detail.messages.length
            ? <ol style={{ margin: 0, paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 8 }}>{detail.messages.map(message => <li key={message.id}><b>{message.author}</b> <span className="sub">{message.created_at}</span><br /><span className="issue-message-body">{message.body}</span></li>)}</ol>
            : <p className="sub" style={{ margin: 0 }}>No messages yet.</p>) : null}
          {errorText ? <p className="w" style={{ margin: 0 }}>{errorText}</p> : null}
          {issue ? <>
            <textarea style={{ ...inputStyle, minHeight: 64 }} placeholder="Write a reply or a note" value={reply} onChange={event => setReply(event.target.value)} />
            <div style={{ display: 'flex', justifyContent: 'flex-end' }}><button className="btn" disabled={isSaving || !reply.trim()} onClick={() => save({ message: reply })}>Add message</button></div>
          </> : null}
        </div>
      </div>
    </div>
  );
}

/** Leader issues and escalations: logged, assigned and resolved here by Operations Admin and System Admin. */
/** Issues inbox for people who resolve issues. New problems are reported through the IT request form. */
export function Issues() {
  return (
    <section className="sec">
      <div className="hd"><div><h2>Issues</h2><p className="sub">Resolve reported problems. To report a new one, use the IT request form.</p></div>
        <a className="btn ghost" href={IT_REQUEST_FORM_URL} target="_blank" rel="noopener noreferrer">Raise a Ticket to IT</a></div>
      <IssuesInbox />
    </section>
  );
}

/** Old /reports/reportissue/ links: forward to the IT request form. */
export function ReportIssuePage() {
  window.location.replace(IT_REQUEST_FORM_URL);
  return <div className="card empty">Opening the IT request form…</div>;
}

function IssuesInbox() {
  const [list, setList] = useState<IssueList | null>(null);
  const [errorText, setErrorText] = useState('');
  const [openIssueId, setOpenIssueId] = useState<number | null>(null);
  const [isLogging, setIsLogging] = useState(false);
  const load = useCallback(() => { fetchIssues().then(setList).catch(error => setErrorText((error as Error).message)); }, []);
  useEffect(load, [load]);
  const table = useTable<IssueSummary>(list?.issues ?? [], {
    text: issue => `${issue.subject} ${issue.campus} ${issue.raised_by} ${issue.assigned_to_name}`, placeholder: 'Search issues',
    filters: [
      { key: 'status', label: 'Status', value: issue => statusLabelOf(list, issue.status) },
      { key: 'campus', label: 'Campus', value: issue => issue.campus },
      { key: 'assigned', label: 'Assigned to', value: issue => issue.assigned_to_name },
    ],
    get: (issue, columnKey) => (issue as unknown as Record<string, unknown>)[columnKey === 'opened' ? 'created_at' : columnKey === 'assigned' ? 'assigned_to_name' : columnKey],
    initial: { k: 'opened', d: -1 },
  });
  const unresolvedCount = (list?.issues ?? []).filter(issue => issue.status !== 'resolved').length;
  return (
    <div className="sec">
      <div className="hd"><p className="sub">Leader issues and escalations to resolve.{list ? ` ${unresolvedCount} not resolved yet.` : ''}</p>
        <button className="btn" onClick={() => setIsLogging(true)} disabled={!list}>Log an issue</button></div>
      {errorText ? <div className="note"><span>Could not load issues: {errorText}</span></div> : null}
      {table.search}
      <div className="card flush">
        <div className="scroll"><table><thead><tr>
          <table.Th k="opened">Opened</table.Th><table.Th k="campus">Campus</table.Th><table.Th k="raised_by">Raised by</table.Th><table.Th k="subject">Issue</table.Th>
          <table.Th k="status">Status</table.Th><table.Th k="assigned">Assigned to</table.Th><table.Th k="message_count" first={-1}>Messages</table.Th>
        </tr></thead><tbody>
          {table.items.map(issue => (
            <tr key={issue.id} className="row" tabIndex={0} role="button" onClick={() => setOpenIssueId(issue.id)}
              onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); setOpenIssueId(issue.id); } }}>
              <td>{issue.created_at}</td><td>{issue.campus || '–'}</td><td>{issue.raised_by || '–'}</td><td><b>{issue.subject}</b></td>
              <td><span className={`pill${issue.status === 'resolved' ? '' : ' w'}`}>{statusLabelOf(list, issue.status)}</span></td>
              <td>{issue.assigned_to_name || '–'}</td><td>{issue.message_count}</td>
            </tr>))}
        </tbody></table></div>
        {list && !list.issues.length ? <div className="empty">No issues yet. Use “Log an issue” to add the first one.</div> : null}
        {!list && !errorText ? <div className="empty">Loading issues…</div> : null}
        {table.pager}
      </div>
      {isLogging && list ? <NewIssueForm campuses={list.campuses} onCancel={() => setIsLogging(false)} onCreated={() => { setIsLogging(false); load(); }} /> : null}
      {openIssueId !== null && list ? <IssueDialog issueId={openIssueId} list={list} onClose={() => setOpenIssueId(null)} onChanged={load} /> : null}
    </div>
  );
}
