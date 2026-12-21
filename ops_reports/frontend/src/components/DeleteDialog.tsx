import { useEffect, useState, type FormEvent } from 'react';
import { deleteManageRow, fetchDeletePlan, type DeletePlan } from '../lib/api';
import { num } from '../lib/format';

/** Confirms one delete: shows what else goes with the row, then asks for the password. Nothing is deleted before both. */
export function DeleteDialog({ table, row, onDeleted, onCancel }: { table: { key: string; label: string }; row: { id: number }; onDeleted: () => void; onCancel: () => void }) {
  const [plan, setPlan] = useState<DeletePlan | null>(null);
  const [password, setPassword] = useState('');
  const [typedConfirmText, setTypedConfirmText] = useState('');
  const [errorText, setErrorText] = useState('');
  const [isDeleting, setIsDeleting] = useState(false);
  useEffect(() => { fetchDeletePlan(table.key, row.id).then(setPlan).catch(error => setErrorText((error as Error).message)); }, [table.key, row.id]);

  const confirmDelete = async (event: FormEvent) => {
    event.preventDefault();
    if (!plan) return;
    setIsDeleting(true); setErrorText('');
    try { await deleteManageRow(table.key, row.id, password, plan.related_total, typedConfirmText); onDeleted(); }
    catch (error) {
      setErrorText((error as Error).message); setPassword('');
      // The related records may have changed since the window opened: show the current list before another try.
      fetchDeletePlan(table.key, row.id).then(setPlan).catch(() => undefined);
    } finally { setIsDeleting(false); }
  };
  const textToType = plan?.confirm_text ?? '';
  const hasTypedConfirmText = !textToType || typedConfirmText.trim().toLowerCase() === textToType.toLowerCase();
  return (
    <div className="modal-back" onClick={onCancel}>
      <form className="modal" style={{ width: 'min(520px,100%)' }} role="dialog" aria-modal="true" aria-label="Delete this record" onClick={event => event.stopPropagation()} onSubmit={confirmDelete}>
        <header className="modal-head"><h3>Delete · {table.label}</h3></header>
        <div className="modal-body">
          {!plan ? <p style={{ margin: 0 }}>{errorText || 'Checking what this delete would remove…'}</p> : <>
            <p style={{ margin: 0 }}>Delete <b>{plan.label}</b> (#{row.id})? This cannot be undone.</p>
            {plan.related_total > 0 ? <div className="delete-related" role="alert">
              <b>{num(plan.related_total)} other record{plan.related_total === 1 ? '' : 's'} will be deleted with it:</b>
              <ul>{plan.related.map(record => <li key={record.name}>{num(record.count)} · {record.name}</li>)}</ul>
              <span>Make a backup first if you may need them again.</span>
            </div> : null}
            {plan.can_delete && textToType ? <>
              <div className="delete-related" role="alert"><b>This deletes the account for good.</b><span>The person can no longer sign in, and every record listed above goes with it. To keep the records, cancel and untick Active instead.</span></div>
              <label className="decision-remarks">To confirm, type this email: <b style={{ userSelect: 'all' }}>{textToType}</b>
                <input type="text" autoComplete="off" autoCapitalize="off" spellCheck={false} aria-label={`Type ${textToType} to confirm`} value={typedConfirmText} disabled={isDeleting} onChange={event => setTypedConfirmText(event.target.value)} /></label>
            </> : null}
            {plan.can_delete ? <label className="decision-remarks">Your password, to confirm
              <input type="password" autoComplete="current-password" autoFocus={!textToType} value={password} disabled={isDeleting} onChange={event => setPassword(event.target.value)} /></label>
              : <div className="note"><span>{plan.reason}</span></div>}
            {errorText ? <div className="note"><span>{errorText}</span></div> : null}
          </>}
          <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
            <button type="button" className="btn ghost" onClick={onCancel} disabled={isDeleting}>Cancel</button>
            {plan?.can_delete ? <button type="submit" className="btn" style={{ background: '#c0392b' }} disabled={isDeleting || !password || !hasTypedConfirmText}>{isDeleting ? 'Deleting…' : textToType ? 'Delete this account' : 'Delete permanently'}</button> : null}
          </div>
        </div>
      </form>
    </div>
  );
}
