import { useEffect, useState } from 'react';
import { fetchAuditLog, needsSetup, type AuditEntry } from '../lib/api';
import { useTable } from '../lib/useTable';

/** Readable text for the old or new values of one entry, e.g. "amount_released: 150.00". */
const valuesText = (values: AuditEntry['old_value']) =>
  values ? Object.entries(values).map(([field, value]) => `${field}: ${value ?? '—'}`).join(', ') : '—';

/** Who changed what: approvals, subsidy amounts, fares, roles and backups. System Admin only. */
export function AuditLog() {
  const [entries, setEntries] = useState<AuditEntry[] | null>(null);
  const [totalCount, setTotalCount] = useState(0);
  const [notice, setNotice] = useState('');
  useEffect(() => {
    fetchAuditLog()
      .then(answer => { if (needsSetup(answer)) { setNotice(answer.message); setEntries([]); } else { setEntries(answer.rows); setTotalCount(answer.total); } })
      .catch(error => { setNotice(`Could not load the audit log: ${(error as Error).message}`); setEntries([]); });
  }, []);
  const table = useTable(entries ?? [], {
    pageSize: 10, text: entry => `${entry.who} ${entry.action} ${entry.record} ${valuesText(entry.old_value)} ${valuesText(entry.new_value)}`,
    placeholder: 'Search person, action or record',
    filters: [{ key: 'action', label: 'Action', value: entry => entry.action }, { key: 'who', label: 'Who', value: entry => entry.who }],
    get: (entry, key) => (entry as unknown as Record<string, unknown>)[key],
    initial: { k: 'when', d: -1 },
  });
  return (
    <section className="sec">
      <div className="hd"><div><h2>Audit log</h2><p className="sub">Who changed what: approvals, subsidy amounts, fares, roles and backups.</p></div></div>
      {notice ? <div className="note"><span>{notice}</span></div> : null}
      {entries && totalCount > entries.length ? <div className="note"><span>Showing the newest {entries.length.toLocaleString('en-US')} of {totalCount.toLocaleString('en-US')} entries.</span></div> : null}
      {table.search}
      <div className="card flush">
        <div className="scroll"><table><thead><tr><table.Th k="when">When</table.Th><table.Th k="who">Who</table.Th><table.Th k="action">Action</table.Th><table.Th k="record">Record</table.Th><th>Old value</th><th>New value</th></tr></thead><tbody>
          {table.items.map(entry => <tr key={entry.id}><td>{entry.when}</td><td>{entry.who}</td><td><span className="pill">{entry.action}</span></td><td>{entry.record}</td><td>{valuesText(entry.old_value)}</td><td>{valuesText(entry.new_value)}</td></tr>)}
        </tbody></table></div>
        {entries && !entries.length && !notice ? <div className="empty">No changes recorded yet. Entries appear from the moment this release goes live.</div> : null}
        {table.pager}
      </div>
    </section>
  );
}
