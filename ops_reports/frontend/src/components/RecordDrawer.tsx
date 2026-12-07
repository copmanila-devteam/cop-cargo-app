import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ProofModal } from './ProofModal';
import { useReports } from '../state/ReportsContext';
import { dateLabel, peso, peso2, timeLabel } from '../lib/format';
import { VIEWER } from '../lib/api';
import { canSeeAmounts, portalLinkFor } from '../lib/roles';
import type { RoleRemark, RoleRemarks } from '../lib/types';

const NA = <span className="na">Not recorded</span>;

export function RecordDrawer() {
  const portalLink = portalLinkFor(VIEWER);
  const { ds, ui, setUi, go } = useReports();
  const t = ui.open != null ? ds.rows.find(x => x.id === ui.open) : undefined;
  const closeRef = useRef<HTMLButtonElement>(null);
  const [proofOpen, setProofOpen] = useState(false);
  const close = () => { setProofOpen(false); setUi({ open: null }); };

  useEffect(() => {
    if (!t) return;
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') close(); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [t?.id]);

  if (!t) return null;
  const rem = ui.mode === 'rem';
  const roles: { who: string; code: keyof RoleRemarks }[] = [
    { who: 'Pastor', code: 'PTR' }, { who: 'Cashier', code: 'FI' }, { who: 'Accounting', code: 'ACNT' },
  ];
  const remarkCount = roles.filter(r => t.roleRemarks[r.code]).length + (t.remarks ? 1 : 0);
  const Box = ({ who, r }: { who: string; r: RoleRemark | null }) => (
    <div className="rmk"><div className="rh"><b>{who}</b>{r ? <span className="sub">{r.by} · {dateLabel(r.at.slice(0, 10))} {timeLabel(r.at)}</span> : null}</div>
      {r ? <p>{r.text}</p> : <p className="na">No {who} remark yet</p>}</div>
  );

  return (
    <div id="drawer">
      <div className="back" onClick={close} />
      <aside role="dialog" aria-label={rem ? 'Remarks' : 'Cashier record'}>
        <button ref={closeRef} className="btn ghost x" onClick={close}>Close</button>
        <div>
          <p className="sub">{rem ? 'Remarks' : 'Cashier record'} · {dateLabel(t.date)}, {timeLabel(t.timestamp)}</p>
          <h2 style={{ fontSize: 20, marginTop: 4 }}>{t.driverName}</h2>
          <p className="route"><span>{t.origin}</span><b>→</b><span>Campus {t.campus}</span></p>
        </div>
        <div className="tabs">
          <button className={rem ? '' : 'on'} onClick={() => setUi({ mode: 'view' })}>Details</button>
          <button className={rem ? 'on' : ''} onClick={() => setUi({ mode: 'rem' })}>Remarks ({remarkCount})</button>
        </div>
        {rem ? (
          <>
            {roles.map(r => <Box key={r.code} who={r.who} r={t.roleRemarks[r.code]} />)}
            <div className="rmk"><div className="rh"><b>System remark</b><span className="sub">Recorded by the portal</span></div>
              {t.remarks ? <p>{t.remarks}</p> : <p className="na">No system remark</p>}</div>
          </>
        ) : (
          <>
            <div>
              <h6 className="lbl">Proof of attendance</h6>
              <div className="gal">{[0, 1, 2].map(i => t.images[i] ? (
                <button type="button" key={t.images[i]} className="ph has" onClick={() => setProofOpen(true)} aria-label="Open photos and passengers">
                  <img src={t.images[i]} alt="" loading="lazy" />
                </button>
              ) : (
                <div className="ph" key={i}>
                  <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.6"><rect x="3" y="5" width="18" height="14" rx="2" /><circle cx="9" cy="11" r="2" /><path d="m21 17-5-5-8 8" /></svg>
                  <span>Photo {i + 1}</span>
                </div>
              ))}</div>
              <button type="button" className="btn ghost" style={{ width: '100%' }} onClick={() => setProofOpen(true)}>
                View {t.images.length ? `${t.images.length} photo${t.images.length > 1 ? 's' : ''} and ` : ''}{t.passengers.length} passenger{t.passengers.length === 1 ? '' : 's'}
              </button>
              {proofOpen ? createPortal(
                <ProofModal leader={t.driverName} subtitle={`${t.origin} → Campus ${t.campus} · ${dateLabel(t.date)} ${timeLabel(t.timestamp)}`} photos={t.images} passengers={t.passengers} onClose={() => setProofOpen(false)} />,
                document.body,
              ) : null}
            </div>
            <div>
              {canSeeAmounts(VIEWER) ? (t.releasedAmount ? <span className="pill">{peso(t.releasedAmount)} released</span> : <span className="pill w">Nothing released</span>) : null}{' '}
              {t.lateMinutes != null ? <span className="pill w">Late remark · {t.lateMinutes} mins</span> : null}
            </div>
            <div className="arr">
              <div><span>Date arrived</span><b>{dateLabel(t.date)}</b></div>
              <div><span>Time arrived</span><b>{timeLabel(t.timestamp)}</b></div>
              <div><span>Service schedule</span><b>{t.serviceDay.slice(0, 3)} {t.serviceTime}</b></div>
              <div><span>Passengers</span><b>{t.memberCount}</b></div>
            </div>
            <dl>
              <dt>Vehicle</dt><dd>{t.vehicle}</dd><dt>Plate number</dt><dd>{t.plate || NA}</dd><dt>Subsidy type</dt><dd>{t.subsidyType || NA}</dd>
              {canSeeAmounts(VIEWER) ? <><dt>Subsidy amount</dt><dd>{peso2(t.subsidyAmount)}</dd><dt>Amount released</dt><dd>{peso2(t.releasedAmount)}</dd></> : null}
            </dl>
          </>
        )}
        <button className="go" style={{ alignSelf: 'flex-start' }} onClick={() => go('records', { leader: t.driverName })}>All records for {t.driverName}</button>
        {portalLink ? <a className="btn" style={{ alignSelf: 'flex-start' }} href={portalLink.url}>{portalLink.label}</a> : null}
      </aside>
    </div>
  );
}
