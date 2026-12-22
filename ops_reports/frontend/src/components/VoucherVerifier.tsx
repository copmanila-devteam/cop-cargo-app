import { useState } from 'react';
import { verifyVoucher } from '../lib/api';
import type { Trip } from '../lib/types';

/** Releases a pending voucher: the verifier types the code the Leader presents, and the server checks it. */
export function VoucherVerifier({ trip, onVerified }: { trip: Trip; onVerified: () => void }) {
  const [isOpen, setIsOpen] = useState(false);
  const [voucherText, setVoucherText] = useState('');
  const [isChecking, setIsChecking] = useState(false);
  const [errorText, setErrorText] = useState('');

  async function verify() {
    setIsChecking(true);
    setErrorText('');
    const result = await verifyVoucher(trip.cashierId, voucherText.trim());
    setIsChecking(false);
    if (!result.ok) { setErrorText(result.message); return; }
    setIsOpen(false);
    onVerified();
  }

  if (!isOpen) return <button type="button" className="btn" onClick={() => setIsOpen(true)}>Verify voucher</button>;
  return (
    <form className="rmk voucher-verifier" aria-label="Verify voucher" onSubmit={event => { event.preventDefault(); verify(); }}>
      <label className="decision-remarks">Voucher code from the Leader
        <input type="text" autoComplete="off" autoCapitalize="characters" spellCheck={false} value={voucherText} disabled={isChecking}
          onChange={event => setVoucherText(event.target.value)} placeholder="Type the code" /></label>
      {errorText ? <p className="w" role="alert" style={{ margin: 0 }}>{errorText}</p> : null}
      <p className="sub" style={{ margin: 0 }}>Verifying marks the trip completed. The amount can no longer change.</p>
      <div className="actions">
        <button type="submit" className="btn" disabled={isChecking || !voucherText.trim()}>{isChecking ? 'Checking…' : 'Verify'}</button>
        <button type="button" className="btn ghost" disabled={isChecking} onClick={() => setIsOpen(false)}>Cancel</button>
      </div>
    </form>
  );
}
