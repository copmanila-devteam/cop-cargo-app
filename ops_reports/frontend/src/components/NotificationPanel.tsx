import { Combobox } from './Combobox';
import { useEffect, useState } from 'react';
import { fetchNotificationPreferences, saveNotificationPreferences, type AlertLevel, type NotificationPreferences } from '../lib/api';

/** Toggle one value in a list of chosen values. */
const toggled = (chosen: string[], value: string) => (chosen.includes(value) ? chosen.filter(item => item !== value) : [...chosen, value]);

/** Each person chooses whether alerts reach their email, and which kinds and campuses. The Teams channel is set by the System Admin below. */
export function NotificationPanel() {
  const [preferences, setPreferences] = useState<NotificationPreferences | null>(null);
  const [statusText, setStatusText] = useState('');

  useEffect(() => { fetchNotificationPreferences().then(setPreferences).catch(error => setStatusText((error as Error).message)); }, []);

  const save = async (changes: Parameters<typeof saveNotificationPreferences>[0]) => {
    setStatusText('');
    try { setPreferences(await saveNotificationPreferences(changes)); setStatusText('Saved.'); } catch (error) { setStatusText((error as Error).message); }
  };

  if (!preferences) return statusText ? <div className="note"><span>{statusText}</span></div> : null;
  return (
    <div className="card">
      <div className="hd"><div><h2>Notify me</h2>
        <p className="sub">Alerts are checked every few minutes. Teams channel: <b>{preferences.teams_channel_on ? 'on' : 'off'}</b>. Email goes to {preferences.email || 'your account email'}.</p></div>
        {statusText ? <span className="tag">{statusText}</span> : null}</div>
      <label className="check" style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 10 }}>
        <input type="checkbox" checked={preferences.email_enabled} onChange={event => save({ email_enabled: event.target.checked })} />Email me new alerts
      </label>
      <div className="chip-row"><span className="chip-label">Types</span>
        {preferences.available_categories.map(category => (
          <button key={category.code} type="button" className={'chip' + (preferences.categories.includes(category.code) ? ' on' : '')} aria-pressed={preferences.categories.includes(category.code)}
            onClick={() => save({ categories: toggled(preferences.categories, category.code) })}>{category.label}</button>))}
        <span className="sub" style={{ fontSize: 12 }}>{preferences.categories.length ? '' : 'None chosen: you get every type.'}</span></div>
      <div className="chip-row"><span className="chip-label">Campuses</span>
        {preferences.available_campuses.map(campusName => (
          <button key={campusName} type="button" className={'chip' + (preferences.campuses.includes(campusName) ? ' on' : '')} aria-pressed={preferences.campuses.includes(campusName)}
            onClick={() => save({ campuses: toggled(preferences.campuses, campusName) })}>{campusName}</button>))}
        <span className="sub" style={{ fontSize: 12 }}>{preferences.campuses.length ? '' : 'None chosen: you get every campus you can see.'}</span></div>
      <label>Lowest level to email
        <Combobox value={preferences.minimum_level} onChange={event => save({ minimum_level: event.target.value as AlertLevel })} style={{ marginLeft: 8 }}>
          {preferences.levels.map(level => <option key={level.code} value={level.code}>{level.label}</option>)}</Combobox></label>
    </div>
  );
}
