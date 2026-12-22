import { useEffect, useState } from 'react';
import { fetchServerSettings, saveBrevoKey, saveServerSettings, sendBrevoTestEmail, type ServerSettings } from '../lib/api';

/** System Admin: the server's .env values that are safe to change. Empty a box to return to the server's own value. */
export function ServerSettingsPanel() {
  const [saved, setSaved] = useState<ServerSettings | null>(null);
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState<{ isError: boolean; text: string } | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [typedKey, setTypedKey] = useState('');

  useEffect(() => { fetchServerSettings().then(setSaved).catch(error => setFeedback({ isError: true, text: (error as Error).message })); }, []);

  // People who may not open this get no card at all.
  if (!saved?.settings) return null;

  const save = async () => {
    setIsBusy(true); setFeedback(null);
    try { setSaved(await saveServerSettings(edits)); setEdits({}); setFeedback({ isError: false, text: 'Saved. Timers pick up the change within a few minutes.' }); }
    catch (error) { setFeedback({ isError: true, text: (error as Error).message }); } finally { setIsBusy(false); }
  };

  // One place for the busy state and the message of every button.
  const run = async (action: () => Promise<string>) => {
    setIsBusy(true); setFeedback(null);
    try { setFeedback({ isError: false, text: await action() }); }
    catch (error) { setFeedback({ isError: true, text: (error as Error).message }); } finally { setIsBusy(false); }
  };
  const storeKey = (key: string) => run(async () => {
    setSaved(await saveBrevoKey(key)); setTypedKey('');
    return key ? 'Brevo key saved. Send a test email to confirm it works.' : 'Saved key removed.';
  });
  const sendTest = () => run(async () => `Test email sent to ${(await sendBrevoTestEmail()).sent_to}. Check the inbox and spam folder.`);
  const keyState = !saved.brevo?.is_set ? 'No key is set.'
    : `A key is set ${saved.brevo.source === 'page' ? 'here' : 'in the server’s .env file'}${saved.brevo.ends_with ? `, ending in ${saved.brevo.ends_with}` : ''}.`;

  return (
    <div className="card">
      <div className="hd"><div><h2>Server settings</h2><p className="sub">Saved here, these replace the values in the server’s .env file. Empty a box to go back. Keys, passwords and addresses of the server are not shown.</p></div></div>
      <div className="server-settings">
        {saved.settings.map(row => (
          <label key={row.key}>{row.label}
            <input type={row.kind} disabled={!saved.can_change} value={edits[row.key] ?? row.value} placeholder={row.server_value}
              onChange={event => setEdits({ ...edits, [row.key]: event.target.value })} />
            <small>{row.help}{row.is_changed ? ` Changed here; server value: ${row.server_value}.` : ''}</small></label>))}
      </div>
      <div className="actions"><button className="btn" onClick={save} disabled={isBusy || !saved.can_change || !Object.keys(edits).length}>Save</button></div>
      {saved.brevo ? <>
        <div className="server-settings">
          <label>Brevo API key
            <input type="password" autoComplete="new-password" value={typedKey} placeholder="Paste a new key" onChange={event => setTypedKey(event.target.value)} />
            <small>{keyState} The key is never shown again.</small></label>
        </div>
        <div className="actions">
          <button className="btn" onClick={() => storeKey(typedKey.trim())} disabled={isBusy || !typedKey.trim()}>Save key</button>
          <button className="btn ghost" onClick={sendTest} disabled={isBusy || !saved.brevo.is_set}>Send test email</button>
          {saved.brevo.source === 'page' ? <button className="btn ghost" onClick={() => storeKey('')} disabled={isBusy}>Remove saved key</button> : null}
        </div>
      </> : null}
      {!saved.can_change ? <div className="note"><span>Only the System Admin (superuser) can change these.</span></div> : null}
      {feedback ? <div className={'note' + (feedback.isError ? '' : ' ok')}><span className={feedback.isError ? 'w' : undefined}>{feedback.text}</span></div> : null}
    </div>
  );
}
