import { Combobox } from '../components/Combobox';
import { useEffect, useMemo, useRef, useState } from 'react';
import {
  buildDecisions, buildManagementEmail, buildOpsBriefFacts, emailDocument, emailFragment, isoWeek, mainCampusOf,
  defaultReportWeek, regularTripsOf, reportWeeks, weekRange, SUMMARY_IMAGE_PLACEHOLDER,
} from '../lib/email';
import { useReports } from '../state/ReportsContext';
import { useInsights } from '../lib/useInsights';
import { addDays } from '../lib/format';
import { drawEmailSummary, drawOpsBrief } from '../lib/opsBrief';
import { sendReportEmail, VIEWER } from '../lib/api';

/** Admin-only page (see routes.ts). The email is built in lib/email.ts, the Ops Brief picture in lib/opsBrief.ts. */
const STORAGE_KEY = 'ops-mail-v1';
/** The weekly report counts a trip as unpaid when nothing was released, whatever the dashboard's own unpaid setting is. */
const MAIL_UNPAID_RULE = 'zero';
interface Fields { from: string; signatureLines: string; to: string; cc: string }
const DEFAULT_FIELDS: Fields = {
  from: 'Emmanuel Callado',
  signatureLines: 'I.T. Programmer\nSystems Design and Development\nCathedral of Praise, Inc.',
  to: 'ltlagazon@cathedralofpraise.com.ph; rjaurigue@cathedralofpraise.com.ph',
  cc: 'jcjara@cathedralofpraise.com.ph; lcmojal@cathedralofpraise.com.ph; hmmangoba@cathedralofpraise.com.ph',
};
function loadFields(): Fields {
  try {
    const saved: Partial<Fields> = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
    // Older saves kept names in To/Cc; sending through Brevo needs email addresses.
    if (saved.to && !saved.to.includes('@')) delete saved.to;
    if (saved.cc && !saved.cc.includes('@')) delete saved.cc;
    return { from: saved.from ?? DEFAULT_FIELDS.from, signatureLines: saved.signatureLines ?? DEFAULT_FIELDS.signatureLines, to: saved.to ?? DEFAULT_FIELDS.to, cc: saved.cc ?? DEFAULT_FIELDS.cc };
  } catch { return DEFAULT_FIELDS; }
}
function saveFields(fields: Fields) {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(fields)); } catch { /* storage unavailable: keep in memory */ }
}
const splitAddresses = (addresses: string) => addresses.split(/[;,]/).map(address => address.trim()).filter(Boolean);
function downloadLink(name: string, href: string) {
  const link = document.createElement('a');
  link.href = href; link.download = name; link.click();
}
function downloadHtml(name: string, html: string) {
  const href = URL.createObjectURL(new Blob([html], { type: 'text/html' }));
  downloadLink(name, href); URL.revokeObjectURL(href);
}
/** Plain-text copy of the email. DOMParser builds an inert document, so nothing in the HTML (images, handlers) runs. */
const plainTextOf = (html: string) => new DOMParser().parseFromString(html, 'text/html').body.textContent?.replace(/\n{3,}/g, '\n\n').trim() ?? '';

export function EmailDraft() {
  const { dataset } = useReports();
  const weeks = useMemo(() => reportWeeks(dataset), [dataset]);
  const [week, setWeek] = useState(() => defaultReportWeek(weeks));
  // New data can add the current week: move to it unless a week that still exists was picked.
  useEffect(() => { if (!weeks.includes(week)) setWeek(defaultReportWeek(weeks)); }, [weeks, week]);
  const [fields, setFields] = useState<Fields>(loadFields);
  const [status, setStatus] = useState('');
  const [isSending, setIsSending] = useState(false);
  const [withModels, setWithModels] = useState(true);
  const [withInterpretation, setWithInterpretation] = useState(true);
  const { data: insightsResponse, err: insightsError, live } = useInsights();

  const update = (key: keyof Fields, value: string) => { const next = { ...fields, [key]: value }; setFields(next); saveFields(next); };
  const flash = (message: string) => { setStatus(message); setTimeout(() => setStatus(''), 4000); };

  // The models describe the latest complete week, so they only belong in that week's email.
  const modelsApply = !!insightsResponse?.available && insightsResponse.last_week === week && insightsResponse.insights.length > 0;
  const insights = withModels && modelsApply ? insightsResponse!.insights : undefined;
  const siteUrl = window.location.origin;

  const decisions = useMemo(() => {
    if (!week) return [];
    const regularYtdTrips = regularTripsOf(dataset.rows.filter(trip => trip.date <= addDays(week, 6)));
    return buildDecisions(week, regularYtdTrips, mainCampusOf(regularYtdTrips), modelsApply ? insightsResponse!.insights : []);
  }, [dataset, week, modelsApply, insightsResponse]);

  // Full brief = PNG attachment. Summary = the shorter picture shown inside the email body.
  const pictures = useMemo(() => {
    if (!week) return { fullBrief: '', summary: '', error: '' };
    try {
      const facts = buildOpsBriefFacts(dataset, week, MAIL_UNPAID_RULE, decisions);
      return { fullBrief: drawOpsBrief(facts), summary: drawEmailSummary(facts), error: '' };
    } catch (error) { return { fullBrief: '', summary: '', error: error instanceof Error ? error.message : 'Could not draw the Ops Brief' }; }
  }, [dataset, week, decisions]);

  const mailOptions = { from: fields.from, signatureLines: fields.signatureLines, decisions, insights, interpretation: withInterpretation, siteUrl };
  const mailWithPicture = useMemo(() => (week ? buildManagementEmail(dataset, week, MAIL_UNPAID_RULE, { ...mailOptions, opsBriefDataUrl: pictures.summary || undefined }) : null),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [dataset, week, fields.from, fields.signatureLines, decisions, insights, withInterpretation, pictures.summary]);

  // Editing: the preview becomes editable; the edited body is what gets downloaded and sent.
  const [isEditing, setIsEditing] = useState(false);
  const [editedBody, setEditedBody] = useState<string | null>(null);
  const editorRef = useRef<HTMLDivElement>(null);
  useEffect(() => { setEditedBody(null); setIsEditing(false); }, [week]);
  const generatedBody = mailWithPicture?.body ?? '';
  const currentBody = editedBody ?? generatedBody;
  const finishEditing = () => { if (editorRef.current) setEditedBody(editorRef.current.innerHTML); setIsEditing(false); };
  const discardEdits = () => { if (window.confirm('Discard your edits and go back to the generated email?')) { setEditedBody(null); setIsEditing(false); } };
  if (!mailWithPicture) return <div className="card empty">No records to report on yet.</div>;

  const opsBriefName = `CarGo Weekly Brief - Week ${isoWeek(week)}.png`;
  const canSendWithBrevo = !!VIEWER?.permissions?.includes('send_report_email');

  const downloadEmail = () => downloadHtml(mailWithPicture.subject.replace(/[\\/:*?"<>|]/g, '') + '.html', emailDocument({ subject: mailWithPicture.subject, body: currentBody }, fields.to, fields.cc));
  const downloadOpsBrief = () => {
    if (!pictures.fullBrief) { flash(pictures.error || 'Could not draw the Ops Brief'); return; }
    downloadLink(opsBriefName, pictures.fullBrief); flash('Ops Brief saved');
  };
  const sendWithBrevo = async () => {
    const toAddresses = splitAddresses(fields.to), ccAddresses = splitAddresses(fields.cc);
    if (!window.confirm(`Send "${mailWithPicture.subject}" with the Ops Brief attached to ${toAddresses.length + ccAddresses.length} people? This cannot be undone.`)) return;
    if (isEditing) finishEditing();
    const bodyNow = isEditing && editorRef.current ? editorRef.current.innerHTML : currentBody;
    // The preview shows the summary as a data URL; the server swaps in a hosted address mail apps can load.
    const bodyForSending = pictures.summary ? bodyNow.split(pictures.summary).join(SUMMARY_IMAGE_PLACEHOLDER) : bodyNow;
    setIsSending(true);
    try {
      const result = await sendReportEmail({
        subject: mailWithPicture.subject, html_body: emailFragment(bodyForSending), text_body: plainTextOf(bodyNow),
        to: toAddresses, cc: ccAddresses, ops_brief_png: pictures.fullBrief || undefined, ops_brief_name: opsBriefName,
        summary_png: pictures.summary || undefined,
      });
      flash(result.message);
    } catch (error) { flash(error instanceof Error ? error.message : 'Could not send the email'); }
    finally { setIsSending(false); }
  };

  const outlookNote = !live ? 'not available for uploaded data'
    : insightsError ? 'could not load'
      : !insightsResponse ? 'loading…'
        : !insightsResponse.available ? 'not available on the server'
          : insightsResponse.last_week !== week ? `only for the latest complete week (${weekRange(insightsResponse.last_week ?? '')})`
            : insightsResponse.insights.length ? `${insightsResponse.insights.length} item${insightsResponse.insights.length > 1 ? 's' : ''}` : 'nothing flagged this week';

  return (
    <section className="sec mail-page">
      <p className="sub">The weekly report email for management, filled in from the current data. Edit it if needed, then send it with Brevo. The full Ops Brief goes as a PNG attachment.</p>

      <div className="mail-layout">
        <div className="card mail-form">
          <label className="mail-field">
            <span>Week</span>
            <Combobox value={week} onChange={event => setWeek(event.target.value)}>
              {weeks.map(monday => <option key={monday} value={monday}>CW {isoWeek(monday)} · {weekRange(monday)}</option>)}
            </Combobox>
          </label>
          <div className="mail-field"><span>Subject</span><p className="mail-subject">{mailWithPicture.subject}</p></div>
          <label className="mail-field"><span>To</span><input type="text" value={fields.to} onChange={event => update('to', event.target.value)} placeholder="name@cathedralofpraise.com.ph; …" /></label>
          <label className="mail-field"><span>Cc</span><input type="text" value={fields.cc} onChange={event => update('cc', event.target.value)} /></label>
          <label className="mail-field"><span>From</span><input type="text" value={fields.from} onChange={event => update('from', event.target.value)} /></label>
          <label className="mail-field"><span>Signature</span><textarea rows={3} value={fields.signatureLines} onChange={event => update('signatureLines', event.target.value)} /></label>

          <div className="mail-field">
            <span>Include</span>
            <div className="mail-checks">
              <label><input type="checkbox" checked={withInterpretation} onChange={event => setWithInterpretation(event.target.checked)} /> "What this means" <small className="sub">plain-language reading of the week</small></label>
              <label><input type="checkbox" checked={withModels && modelsApply} disabled={!modelsApply} onChange={event => setWithModels(event.target.checked)} /> Outlook <small className="sub">{outlookNote}</small></label>
            </div>
          </div>

          <div className="mail-field">
            <span>Decisions</span>
            <div>
              <ol className="mail-decisions">{decisions.map(decision => <li key={decision.title}><b>{decision.title}.</b> {decision.detail}{decision.link ? <> <a href={decision.link.path}>{decision.link.label} →</a></> : null}</li>)}</ol>
              <small className="sub">Drawn from the data and the outlook. They update with the week; nobody types them.</small>
            </div>
          </div>

          <div className="mail-actions">
            <button className="btn ghost" onClick={downloadEmail}>Download as HTML</button>
            <button className="btn ghost" onClick={downloadOpsBrief}>Download Ops Brief (PNG)</button>
            {canSendWithBrevo && <button className="btn" onClick={sendWithBrevo} disabled={isSending}>{isSending ? 'Sending…' : 'Send with Brevo'}</button>}
          </div>
          <p className="sub mail-status" role="status">{status}</p>
        </div>

        <div className="card mail-preview">
          <div className="mail-preview-bar">
            <p className="sub">{isEditing ? 'Editing – click into the email to change the text' : editedBody ? 'Preview (edited)' : 'Preview'}</p>
            <div className="mail-preview-tools">
              {isEditing
                ? <button className="btn" onClick={finishEditing}>Done editing</button>
                : <button className="btn ghost" onClick={() => setIsEditing(true)}>Edit email</button>}
              {editedBody != null && !isEditing && <button className="btn ghost" onClick={discardEdits}>Discard edits</button>}
            </div>
          </div>
          {isEditing
            ? <div ref={editorRef} className="mail-paper editing" contentEditable suppressContentEditableWarning dangerouslySetInnerHTML={{ __html: currentBody }} />
            : <div className="mail-paper" dangerouslySetInnerHTML={{ __html: emailFragment(currentBody) }} />}
          <p className="sub">The full Ops Brief is attached as a PNG when you send.</p>
        </div>
      </div>
    </section>
  );
}
