import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ProofModal } from './ProofModal';
import { useReports } from '../state/ReportsContext';
import { dateLabel, peso, peso2, timeLabel } from '../lib/format';
import { VIEWER } from '../lib/api';
import { canSeeAmounts, roleFromViewer } from '../lib/roles';
import { VoucherVerifier } from './VoucherVerifier';
import { AmountEditor } from './AmountEditor';
import { remarkCountOf } from '../lib/metrics';
import type { RoleRemark, RoleRemarks } from '../lib/types';

const NOT_RECORDED = <span className="na">Not recorded</span>;

export function RecordDrawer() {
  const { dataset, ui, setUi, go, reload } = useReports();
  const openTrip = ui.open != null ? dataset.rows.find(trip => trip.id === ui.open) : undefined;
  const closeRef = useRef<HTMLButtonElement>(null);
  const [proofOpen, setProofOpen] = useState(false);
  const close = () => { setProofOpen(false); setUi({ open: null }); };

  useEffect(() => {
    if (!openTrip) return;
    closeRef.current?.focus();
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') close(); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [openTrip?.id]);

  if (!openTrip) return null;
  const rem = ui.mode === 'rem';
  const roles: { who: string; code: keyof RoleRemarks }[] = [
    { who: 'Pastor', code: 'PTR' }, { who: 'Cashier', code: 'FI' }, { who: 'Accounting', code: 'ACNT' },
  ];
  const remarkCount = remarkCountOf(openTrip);
  // Finance, or a Pastor who was also given voucher releases, and only until the voucher is verified. The server checks the same rules.
  const canAdjustAmount = ['cashier', 'pastor'].includes(roleFromViewer(VIEWER)) && (VIEWER?.permissions ?? []).includes('release_vouchers') && !openTrip.isCompleted && openTrip.cashierId > 0;
  // A voucher is issued when a trip is approved and stays pending until someone allowed to release it verifies the code.
  const hasVoucher = !['', 'N/A'].includes(openTrip.voucherCode);
  const canVerifyVoucher = (VIEWER?.permissions ?? []).includes('release_vouchers') && hasVoucher && !openTrip.isCompleted && openTrip.cashierId > 0;
  const Box = ({ who, remark }: { who: string; remark: RoleRemark | null }) => (
    <div className="rmk"><div className="rh"><b>{who}</b>{remark ? <span className="sub">{remark.by} · {dateLabel(remark.at.slice(0, 10))} {timeLabel(remark.at)}</span> : null}</div>
      {remark ? <p>{remark.text}</p> : <p className="na">No {who} remark yet</p>}</div>
  );

  return (
    <div id="drawer">
      <div className="back" onClick={close} />
      <aside role="dialog" aria-label={rem ? 'Remarks' : 'Cashier record'}>
        <button ref={closeRef} className="btn ghost x" onClick={close}>Close</button>
        <div>
          <p className="sub">{rem ? 'Remarks' : 'Cashier record'} · {dateLabel(openTrip.date)}, {timeLabel(openTrip.timestamp)}</p>
          <h2 style={{ fontSize: 20, marginTop: 4 }}>{openTrip.driverName}</h2>
          <p className="route"><span>{openTrip.origin}</span><b>→</b><span>Campus {openTrip.campus}</span></p>
        </div>
        <div className="tabs">
          <button className={rem ? '' : 'on'} onClick={() => setUi({ mode: 'view' })}>Details</button>
          <button className={rem ? 'on' : ''} onClick={() => setUi({ mode: 'rem' })}>Remarks ({remarkCount})</button>
        </div>
        {rem ? (
          <>
            {roles.map(roleInfo => <Box key={roleInfo.code} who={roleInfo.who} remark={openTrip.roleRemarks[roleInfo.code]} />)}
            <div className="rmk"><div className="rh"><b>System remark</b><span className="sub">Recorded by the portal</span></div>
              {openTrip.remarks ? <p>{openTrip.remarks}</p> : <p className="na">No system remark</p>}</div>
          </>
        ) : (
          <>
            <div>
              <h6 className="lbl">Proof of attendance</h6>
              <div className="gal">{[0, 1, 2].map(index => openTrip.images[index] ? (
                <button type="button" key={openTrip.images[index]} className="ph has" onClick={() => setProofOpen(true)} aria-label="Open photos and passengers">
                  <img src={openTrip.images[index]} alt="" loading="lazy" />
                </button>
              ) : (
                <div className="ph" key={index}>
                  <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.6"><rect x="3" y="5" width="18" height="14" rx="2" /><circle cx="9" cy="11" r="2" /><path d="m21 17-5-5-8 8" /></svg>
                  <span>Photo {index + 1}</span>
                </div>
              ))}</div>
              <button type="button" className="btn ghost" style={{ width: '100%' }} onClick={() => setProofOpen(true)}>
                View {openTrip.images.length ? `${openTrip.images.length} photo${openTrip.images.length > 1 ? 's' : ''} and ` : ''}{openTrip.passengers.length} passenger{openTrip.passengers.length === 1 ? '' : 's'}
              </button>
              {proofOpen ? createPortal(
                <ProofModal leader={openTrip.driverName} subtitle={`${openTrip.origin} → Campus ${openTrip.campus} · ${dateLabel(openTrip.date)} ${timeLabel(openTrip.timestamp)}`} photos={openTrip.images} passengers={openTrip.passengers} onClose={() => setProofOpen(false)} />,
                document.body,
              ) : null}
            </div>
            <div>
              {canSeeAmounts(VIEWER) ? (openTrip.releasedAmount ? <span className="pill">{peso(openTrip.releasedAmount)} released</span> : <span className="pill w">Nothing released</span>) : null}{' '}
              {hasVoucher ? <span className={openTrip.isCompleted ? 'pill' : 'pill w'}>{openTrip.isCompleted ? 'Voucher verified' : 'Voucher pending'}</span> : null}{' '}
              {openTrip.lateMinutes != null ? <span className="pill w">Late remark · {openTrip.lateMinutes} mins</span> : null}
            </div>
            <div className="arr">
              <div><span>Date arrived</span><b>{dateLabel(openTrip.date)}</b></div>
              <div><span>Time arrived</span><b>{timeLabel(openTrip.timestamp)}</b></div>
              <div><span>Service schedule</span><b>{openTrip.serviceDay.slice(0, 3)} {openTrip.serviceTime}</b></div>
              <div><span>Passengers</span><b>{openTrip.memberCount}</b></div>
            </div>
            <dl>
              <dt>Vehicle</dt><dd>{openTrip.vehicle}</dd><dt>Plate number</dt><dd>{openTrip.plate || NOT_RECORDED}</dd><dt>Subsidy type</dt><dd>{openTrip.subsidyType || NOT_RECORDED}</dd>
              {canSeeAmounts(VIEWER) ? <><dt>Subsidy amount</dt><dd>{peso2(openTrip.subsidyAmount)}</dd><dt>Amount released</dt><dd>{peso2(openTrip.releasedAmount)}</dd></> : null}
            </dl>
            {canVerifyVoucher ? <VoucherVerifier key={`voucher-${openTrip.cashierId}`} trip={openTrip} onVerified={reload} /> : null}
            {canAdjustAmount ? <AmountEditor key={openTrip.cashierId} trip={openTrip} onSaved={reload} /> : null}
          </>
        )}
        <button className="go" style={{ alignSelf: 'flex-start' }} onClick={() => go('records', { leader: openTrip.driverName })}>All records for {openTrip.driverName}</button>
      </aside>
    </div>
  );
}
