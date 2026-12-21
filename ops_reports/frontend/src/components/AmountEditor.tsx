import { useState } from 'react';
import { releaseAmount } from '../lib/api';
import { peso2 } from '../lib/format';
import type { Trip } from '../lib/types';

const REMARK_MAX_LENGTH = 300;

/** Finance only: change the amount released for an approved trip whose voucher is not yet verified, with an optional reason. */
export function AmountEditor({ trip, onSaved }: { trip: Trip; onSaved: () => void }) {
  const [isOpen, setIsOpen] = useState(false);
  const [amountText, setAmountText] = useState(String(trip.releasedAmount));
  const [remarkText, setRemarkText] = useState(trip.roleRemarks.FI?.text ?? '');
  const [isSaving, setIsSaving] = useState(false);
  const [errorText, setErrorText] = useState('');

  const amount = Number(amountText);
  const isAmountValid = amountText.trim() !== '' && Number.isFinite(amount) && amount >= 0;

  async function save() {
    setIsSaving(true);
    setErrorText('');
    const result = await releaseAmount(trip.cashierId, amount, remarkText.trim());
    setIsSaving(false);
    if (!result.ok) { setErrorText(result.message); return; }
    setIsOpen(false);
    onSaved();
  }

  if (!isOpen) {
    return <button type="button" className="btn" onClick={() => setIsOpen(true)}>Amount · {peso2(trip.releasedAmount)}</button>;
  }
  return (
    <div className="rmk amount-editor" role="group" aria-label="Change the amount released">
      <div className="rh"><b>Amount released</b></div>
      <p className="sub" style={{ margin: 0 }}>Suggested: {peso2(trip.subsidyAmount * 0.5)} (50% of the subsidy)</p>
      <label className="decision-remarks">Amount (PHP)
        <input type="number" min="0" step="0.01" inputMode="decimal" value={amountText} disabled={isSaving} onChange={event => setAmountText(event.target.value)} /></label>
      <label className="decision-remarks">Remarks (Optional)
        <textarea rows={3} maxLength={REMARK_MAX_LENGTH} value={remarkText} disabled={isSaving} onChange={event => setRemarkText(event.target.value)}
          placeholder="Say why the amount changed" />
        <span className="sub">{remarkText.length}/{REMARK_MAX_LENGTH}</span></label>
      {errorText ? <p className="w" role="alert" style={{ margin: 0 }}>{errorText}</p> : null}
      <div className="actions">
        <button type="button" className="btn" onClick={save} disabled={isSaving || !isAmountValid}>{isSaving ? 'Saving…' : 'Save amount'}</button>
        <button type="button" className="btn ghost" onClick={() => setIsOpen(false)} disabled={isSaving}>Cancel</button>
      </div>
    </div>
  );
}
