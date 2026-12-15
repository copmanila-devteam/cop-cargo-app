import { Combobox } from './Combobox';
import { useEffect, useState } from 'react';
import { fetchMaintenance, needsSetup, saveMaintenance, type MaintenanceState } from '../lib/api';

interface Feedback { isError: boolean; text: string }

/** System Admin: switch maintenance mode on or off and set what visitors read on the maintenance page. */
export function MaintenancePanel() {
  const [saved, setSaved] = useState<MaintenanceState | null>(null);
  const [isTurnedOn, setIsTurnedOn] = useState(false);
  const [message, setMessage] = useState('');
  const [expectedBack, setExpectedBack] = useState('');
  const [feedback, setFeedback] = useState<Feedback | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  const showState = (state: MaintenanceState) => {
    setSaved(state); setIsTurnedOn(state.is_enabled); setMessage(state.message); setExpectedBack(state.expected_back);
  };
  const showAnswer = (answer: MaintenanceState | { setup_needed: true; message: string }, successText?: string) => {
    if (needsSetup(answer)) { setFeedback({ isError: true, text: answer.message }); return; }
    showState(answer);
    if (successText) setFeedback({ isError: false, text: successText });
  };
  useEffect(() => { fetchMaintenance().then(answer => showAnswer(answer)).catch(error => setFeedback({ isError: true, text: (error as Error).message })); }, []);

  if (!saved) return <div className="card empty">{feedback ? feedback.text : 'Loading maintenance settings…'}</div>;

  const hasUnsavedChanges = isTurnedOn !== saved.is_enabled || message !== saved.message || expectedBack !== saved.expected_back;
  const save = async () => {
    setIsBusy(true); setFeedback(null);
    try {
      showAnswer(await saveMaintenance({ is_enabled: isTurnedOn, message, expected_back: expectedBack }), isTurnedOn ? 'Maintenance mode is ON. Everyone except you now sees the maintenance page (allow about 10 seconds).' : 'Maintenance mode is OFF.');
    } catch (error) { setFeedback({ isError: true, text: (error as Error).message }); } finally { setIsBusy(false); }
  };

  return (
    <div className="card">
      <div className="hd"><div><h2>Maintenance mode</h2>
        <p className="sub">While on, everyone except the System Admin sees the maintenance page. The Django admin and static files keep working.</p></div>
        <span className={'pill' + (saved.is_enabled ? ' w' : '')}>{saved.is_enabled ? 'On' : 'Off'}</span></div>
      <div className="filters">
        <label>Maintenance mode
          <Combobox value={isTurnedOn ? 'on' : 'off'} disabled={!saved.can_change} onChange={event => setIsTurnedOn(event.target.value === 'on')}><option value="off">Off</option><option value="on">On</option></Combobox></label>
        <label>Expected back (optional)
          <input type="text" maxLength={100} disabled={!saved.can_change} value={expectedBack} onChange={event => setExpectedBack(event.target.value)} placeholder="around 4:30 PM" /></label>
        <label className="wide">Message (optional)
          <input type="text" maxLength={500} disabled={!saved.can_change} value={message} onChange={event => setMessage(event.target.value)} placeholder="Leave blank for the standard wording" /></label>
      </div>
      <div className="actions"><button className="btn" onClick={save} disabled={isBusy || !saved.can_change || !hasUnsavedChanges}>Save</button></div>
      {!saved.can_change ? <div className="note"><span>Only the System Admin (superuser) can change this.</span></div> : null}
      {saved.forced_by_settings_file ? <div className="note"><span className="w">MAINTENANCE_MODE is True in settings.py, so maintenance stays on whatever you choose here.</span></div> : null}
      {feedback ? <div className={'note' + (feedback.isError ? '' : ' ok')}><span className={feedback.isError ? 'w' : undefined}>{feedback.text}</span></div> : null}
      {saved.updated_at ? <p className="sub">Last changed {saved.updated_at}{saved.updated_by ? ` by ${saved.updated_by}` : ''}.</p> : null}
    </div>
  );
}
