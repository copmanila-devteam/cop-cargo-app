import { Combobox } from './Combobox';
import { useEffect, useState } from 'react';
import {
  fetchTeamsAlertSettings, saveTeamsAlertSettings, sendAlertsToTeams, sendTeamsTestMessage,
  type AlertLevel, type TeamsAlertSettings,
} from '../lib/api';
import type { Alert } from '../lib/alerts';

interface TeamsAlertsPanelProps {
  /** The alerts shown on the page right now: what "Send these alerts" posts. */
  alerts: Alert[];
  /** Date of the latest data, shown in the Teams message. */
  dataDate: string;
}

interface Feedback { isError: boolean; text: string }

/** System Admin only: keep the Microsoft Teams webhook for Alerts, test it, and post the alerts to the channel. */
export function TeamsAlertsPanel({ alerts, dataDate }: TeamsAlertsPanelProps) {
  const [savedSettings, setSavedSettings] = useState<TeamsAlertSettings | null>(null);
  const [webhookLinkInput, setWebhookLinkInput] = useState('');
  const [isTurnedOn, setIsTurnedOn] = useState(false);
  const [minimumLevel, setMinimumLevel] = useState<AlertLevel>('warn');
  const [sendTimesInput, setSendTimesInput] = useState('');
  const [feedback, setFeedback] = useState<Feedback | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  const showSettings = (settings: TeamsAlertSettings) => {
    setSavedSettings(settings);
    setIsTurnedOn(settings.is_enabled);
    setMinimumLevel(settings.minimum_level);
    setSendTimesInput((settings.send_times ?? []).join(', '));
    setWebhookLinkInput('');
  };

  useEffect(() => {
    fetchTeamsAlertSettings().then(showSettings).catch(error => setFeedback({ isError: true, text: (error as Error).message }));
  }, []);

  /** Runs one request: disables the buttons meanwhile and shows what the server answered. */
  const run = async (request: () => Promise<string>) => {
    setIsBusy(true); setFeedback(null);
    try {
      setFeedback({ isError: false, text: await request() });
    } catch (error) {
      setFeedback({ isError: true, text: (error as Error).message });
      fetchTeamsAlertSettings().then(setSavedSettings).catch(() => undefined); // the server keeps the reason the last send failed
    } finally {
      setIsBusy(false);
    }
  };

  if (!savedSettings) return <div className="card empty">{feedback ? feedback.text : 'Loading Teams settings…'}</div>;

  const hasUnsavedChanges = webhookLinkInput.trim() !== '' || isTurnedOn !== savedSettings.is_enabled || minimumLevel !== savedSettings.minimum_level
    || sendTimesInput.split(/[\s,]+/).filter(Boolean).join(',') !== (savedSettings.send_times ?? []).join(',');
  const isReadyToSend = savedSettings.is_enabled && savedSettings.is_configured && !hasUnsavedChanges;

  const saveChanges = () => run(async () => {
    const newLink = webhookLinkInput.trim();
    showSettings(await saveTeamsAlertSettings({ is_enabled: isTurnedOn, minimum_level: minimumLevel, send_times: sendTimesInput, ...(newLink ? { webhook_url: newLink } : {}) }));
    return 'Saved.';
  });
  const removeLink = () => run(async () => {
    showSettings(await saveTeamsAlertSettings({ is_enabled: false, webhook_url: '' }));
    return 'The Teams webhook link was removed and Teams alerts are off.';
  });
  const sendTestMessage = () => run(async () => {
    const answer = await sendTeamsTestMessage();
    setSavedSettings(answer.settings);
    return 'Test message sent. Check the Teams channel.';
  });
  const sendCurrentAlerts = () => run(async () => {
    const answer = await sendAlertsToTeams(alerts.map(({ level, title, detail }) => ({ level, title, detail })), dataDate);
    setSavedSettings(answer.settings);
    return answer.sent ? `Sent ${answer.sent} alert${answer.sent === 1 ? '' : 's'} to Teams.` : answer.message;
  });

  return (
    <div className="card teams-panel">
      <div className="hd">
        <div><h2>Send alerts to Microsoft Teams</h2>
          <p className="sub">Paste the webhook link from your Teams channel (Workflows, “Post to a channel when a webhook request is received”, or an Incoming Webhook).</p></div>
        <span className={'pill' + (savedSettings.is_enabled ? '' : ' w')}>{savedSettings.is_enabled ? 'On' : 'Off'}</span>
      </div>
      <div className="filters">
        <label className="wide">Teams webhook link
          <input type="url" autoComplete="off" spellCheck={false} value={webhookLinkInput} onChange={event => setWebhookLinkInput(event.target.value)}
            placeholder={savedSettings.is_configured ? `Saved: ${savedSettings.webhook_preview}  (paste a new link to replace it)` : 'https://…webhook.office.com/…'} /></label>
        <label>Teams alerts
          <Combobox value={isTurnedOn ? 'on' : 'off'} onChange={event => setIsTurnedOn(event.target.value === 'on')}><option value="off">Off</option><option value="on">On</option></Combobox></label>
        <label>Send alerts that are
          <Combobox value={minimumLevel} onChange={event => setMinimumLevel(event.target.value as AlertLevel)}>
            {savedSettings.levels.map(level => <option key={level.code} value={level.code}>{level.label}</option>)}</Combobox></label>
        <label className="wide">Send times (24-hour, split by commas)
          <input type="text" inputMode="numeric" autoComplete="off" value={sendTimesInput} onChange={event => setSendTimesInput(event.target.value)} placeholder="08:00, 12:00, 17:00" aria-describedby="teams-send-times-help" />
          <span id="teams-send-times-help" className="sub">New alerts are posted at these times only. Leave empty to post as soon as an alert appears. Send to Teams below always posts at once.</span></label>
      </div>
      <div className="actions">
        <button className="btn" onClick={saveChanges} disabled={isBusy || !hasUnsavedChanges}>Save</button>
        <button className="btn ghost" onClick={sendTestMessage} disabled={isBusy || !savedSettings.is_configured || hasUnsavedChanges}>Send test message</button>
        <button className="btn ghost" onClick={sendCurrentAlerts} disabled={isBusy || !isReadyToSend || !alerts.length}>Send these alerts to Teams</button>
        {savedSettings.is_configured ? <button className="btn ghost" onClick={removeLink} disabled={isBusy}>Remove link</button> : null}
      </div>
      {feedback ? <div className={'note' + (feedback.isError ? '' : ' ok')}><span className={feedback.isError ? 'w' : undefined}>{feedback.text}</span></div> : null}
      {savedSettings.last_result ? <p className="sub">Last send{savedSettings.last_sent_at ? ` ${savedSettings.last_sent_at}` : ''}: {savedSettings.last_result}</p> : null}
    </div>
  );
}
