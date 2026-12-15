import { useEffect, useState, type FormEvent } from 'react';
import { confirmPassword } from '../lib/api';
import { REAUTH_EVENT, type ReauthRequest } from '../lib/reauth';

const inputStyle = { width: '100%', padding: '6px 8px', font: 'inherit', border: '1px solid var(--line,#ddd)', borderRadius: 6 } as const;

/** Listens for "password needed" requests from the API layer and asks the person to confirm their password. Mounted once in App. */
export function ReauthHost() {
  const [request, setRequest] = useState<ReauthRequest | null>(null);
  const [password, setPassword] = useState('');
  const [errorText, setErrorText] = useState('');
  const [isChecking, setIsChecking] = useState(false);

  useEffect(() => {
    const openPrompt = (event: Event) => { setPassword(''); setErrorText(''); setRequest((event as CustomEvent<ReauthRequest>).detail); };
    window.addEventListener(REAUTH_EVENT, openPrompt);
    return () => window.removeEventListener(REAUTH_EVENT, openPrompt);
  }, []);

  if (!request) return null;
  const finish = (confirmed: boolean) => { request.resolve(confirmed); setRequest(null); };
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setIsChecking(true); setErrorText('');
    try { await confirmPassword(password); finish(true); } catch (error) { setErrorText((error as Error).message); } finally { setIsChecking(false); }
  };
  return (
    <div className="modal-back" onClick={() => finish(false)}>
      <form className="modal" style={{ width: 'min(420px,100%)' }} role="dialog" aria-modal="true" aria-label="Confirm your password" onClick={event => event.stopPropagation()} onSubmit={submit}>
        <header className="modal-head"><h3>Confirm your password</h3></header>
        <div className="modal-body">
          <p className="sub" style={{ margin: 0 }}>This page changes important data. Enter your password to continue; you will not be asked again for 15 minutes.</p>
          <label>Password<input style={inputStyle} type="password" autoFocus autoComplete="current-password" value={password} onChange={event => setPassword(event.target.value)} /></label>
          {errorText ? <p className="w" style={{ margin: 0 }}>{errorText}</p> : null}
          <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
            <button type="button" className="btn ghost" onClick={() => finish(false)} disabled={isChecking}>Cancel</button>
            <button type="submit" className="btn" disabled={isChecking || !password}>{isChecking ? 'Checking…' : 'Confirm'}</button>
          </div>
        </div>
      </form>
    </div>
  );
}
