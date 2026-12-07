import { NeedsBackend, type BackendNeed } from '../components/NeedsBackend';

interface PlannedProps { title: string; sub: string; columns: string[]; needs: BackendNeed[] }

/** A page whose layout is settled but whose data does not exist yet. It shows the columns and what is missing; no sample data. */
function Planned({ title, sub, columns, needs }: PlannedProps) {
  return (
    <section className="sec">
      <div className="hd"><div><h2>{title}</h2><p className="sub">{sub}</p></div></div>
      <div className="card flush"><div className="scroll"><table><thead><tr>{columns.map(c => <th key={c}>{c}</th>)}</tr></thead></table></div>
        <div className="empty">Not live yet. This view fills in once the backend below exists.</div></div>
      <NeedsBackend items={needs} />
    </section>
  );
}

export const Issues = () => <Planned title="Issues" sub="Leader issues and escalations to resolve." columns={['Opened', 'Leader', 'Issue', 'Status', 'Assigned to']}
  needs={[{ what: 'Issue tickets', needs: 'An Issue table (leader, campus, subject, status open / in progress / resolved, assigned_to, created_at, resolved_at) and an IssueMessage table for the thread.' },
    { what: 'Leader side', needs: 'A way for leaders to raise an issue from the leader page or app, which replaces the in-app contact.' }]} />;

export const AuditLog = () => <Planned title="Audit log" sub="Who changed what: approvals, subsidy amounts, fares and roles." columns={['When', 'Who', 'Action', 'Record', 'Old value', 'New value']}
  needs={[{ what: 'AuditLog table', needs: 'actor, action, model, object id, old and new values (JSON), created_at, written from the approve, reject, update_amount, update_remarks and fare-edit views.' },
    { what: 'Read endpoint', needs: 'A paged, filterable GET at /reports/api/audit/ limited to System Admin.' }]} />;

export const SystemHealth = () => <Planned title="System health" sub="Backups, errors and sign-in activity." columns={['Check', 'Status', 'Last run', 'Detail']}
  needs={[{ what: 'Health checks', needs: 'An endpoint reporting database reachable, last backup time, recent 500 errors and failed sign-ins in 24 hours.' },
    { what: 'Failed sign-in counts', needs: 'A login-attempt record (user, ip, success, time) or a package such as django-axes.' }]} />;

export const Backups = () => <Planned title="Backups" sub="Recent backups and restore." columns={['Taken', 'Size', 'Type', 'Status']}
  needs={[{ what: 'Backup records', needs: 'A Backup table (file, size, taken_at, status) written by the backup script; today the backups are loose files and .bat scripts.' },
    { what: 'Back up now and Restore', needs: 'System Admin-only POST endpoints that run the script, each with a confirm step and an audit entry.' }]} />;
