import { useCallback, useEffect, useState } from 'react';
import { DeleteDialog } from '../components/DeleteDialog';
import { PageNotLoaded } from '../components/PageNotLoaded';
import { RowForm } from '../components/RowForm';
import { fetchManageTable, fetchManageTables, rowNameOf, setUnusedOriginsHidden, type ManageRow, type ManageTable } from '../lib/api';
import { num } from '../lib/format';
import { useTable } from '../lib/useTable';
import { Loader } from '../components/Skeleton';

const initialTableKey = () => new URLSearchParams(window.location.search).get('table') ?? '';

/** The rows of one list, newest first. View opens a row in a window, where it is changed or deleted (1.24.52). A long list is searched on the portal. */
function ManageList({ table, onChanged, onSearchAll }: { table: ManageTable; onChanged: () => void; onSearchAll: (searchText: string) => void }) {
  const [deleting, setDeleting] = useState<ManageRow | null>(null);
  const [searchAllText, setSearchAllText] = useState('');
  const canChange = table.can_change !== false;
  const isShortened = !!table.row_limit && (table.total_rows ?? 0) > table.rows.length;
  const [editing, setEditing] = useState<ManageRow | 'new' | null>(null);
  const [message, setMessage] = useState('');
  const [isHidingOrigins, setIsHidingOrigins] = useState(false);
  const unusedOrigins = table.unused_origins;
  // 1.24.53: one tick hides (or shows again) every origin that no trip ever started from
  const toggleUnusedOrigins = async (shouldHide: boolean) => {
    setIsHidingOrigins(true); setMessage('');
    try {
      const answer = await setUnusedOriginsHidden(shouldHide);
      setMessage(`${num(answer.changed)} origin${answer.changed === 1 ? '' : 's'} ${shouldHide ? 'hidden' : 'shown again'}.`);
      onChanged();
    } catch (error) { setMessage((error as Error).message); } finally { setIsHidingOrigins(false); }
  };
  const tableView = useTable(table.rows, {
    pageSize: 10, text: row => Object.values(row.text).join(' '), placeholder: `Search ${table.label.toLowerCase()}`,
    get: (row, columnKey) => (columnKey === 'id' ? row.id : row.text[columnKey]),
    initial: { k: 'id', d: -1 },
  });
  const Th = tableView.Th;
  const shownFields = table.fields.filter(field => field.kind !== 'password');
  return (
    <div className="card flush">
      <div className="hd"><div><h2>{table.label}</h2><p className="sub">{isShortened ? `The newest ${num(table.rows.length)} of ${num(table.total_rows ?? 0)} rows.` : `${num(table.rows.length)} rows, newest first.`}{message ? ` ${message}` : ''}</p></div>
        <div className="hd-act">{tableView.search}{canChange ? <button className="btn" onClick={() => setEditing('new')}>Add</button> : null}</div></div>
      {unusedOrigins && unusedOrigins.count > 0 ? <div className="chip-row">
        <label className="check"><input type="checkbox" checked={unusedOrigins.all_hidden} disabled={isHidingOrigins} onChange={event => toggleUnusedOrigins(event.target.checked)} />
          Hide the {num(unusedOrigins.count)} origin{unusedOrigins.count === 1 ? '' : 's'} never used in a trip from the dropdowns{unusedOrigins.hidden > 0 && !unusedOrigins.all_hidden ? ` (${num(unusedOrigins.hidden)} already hidden)` : ''}</label>
      </div> : null}
      {table.row_limit ? <form className="chip-row" onSubmit={event => { event.preventDefault(); onSearchAll(searchAllText.trim()); }}>
        <label className="chip-label" htmlFor="manage-search-all">Search every row</label>
        <input id="manage-search-all" className="manage-search-all" value={searchAllText} onChange={event => setSearchAllText(event.target.value)} placeholder="Trip number, date (2026-12-20), leader or campus" />
        <button type="submit" className="btn ghost">Search</button>
      </form> : null}
      <div className="scroll named-table-wrap"><table data-row-details="off" className="named-table"><thead><tr>
        <Th k="id" first={-1} className="l">Added</Th>
        {shownFields.map(field => <Th key={field.name} k={field.name} className="l">{field.label}</Th>)}
        <th className="l end">Action</th>
      </tr></thead><tbody>
        {tableView.items.map(row => (
          <tr key={row.id}>
            <td className="l">#{row.id}</td>
            {shownFields.map((field, fieldIndex) => <td key={field.name} className="l">{field.kind === 'bool' ? (row.values[field.name] ? 'Yes' : 'No') : fieldIndex === 0 ? <b>{row.text[field.name]}</b> : row.text[field.name]}</td>)}
            <td className="l end"><button type="button" className="btn ghost" aria-label={`View ${rowNameOf(table, row)}`} onClick={() => setEditing(row)}>View</button></td>
          </tr>))}
      </tbody></table></div>
      <ul className="named-cards" aria-label={table.label}>
        {tableView.items.map(row => (
          <li key={row.id}>
            <div><b>{rowNameOf(table, row)}</b><small>{shownFields.slice(1, 4).map(field => (field.kind === 'bool' ? (row.values[field.name] ? 'Yes' : 'No') : row.text[field.name])).filter(Boolean).join(' · ')}</small></div>
            <button type="button" className="btn ghost" aria-label={`View ${rowNameOf(table, row)}`} onClick={() => setEditing(row)}>View</button>
          </li>))}
      </ul>
      {tableView.pager}
      {deleting ? <DeleteDialog table={table} row={deleting} onCancel={() => setDeleting(null)} onDeleted={() => { setDeleting(null); setMessage('Deleted.'); onChanged(); }} /> : null}
      {editing ? <RowForm table={table} row={editing === 'new' ? null : editing} readOnly={!canChange} onCancel={() => setEditing(null)} onSaved={() => { setEditing(null); setMessage('Saved.'); onChanged(); }}
        onDelete={table.can_delete && editing !== 'new' ? () => { setDeleting(editing); setEditing(null); } : undefined} /> : null}
    </div>
  );
}

/** Manage data: add, change and delete the lists that used to need the Django admin site. Asks for the password again (15 minutes), and once more for every delete. */
export function ManageData() {
  const [tables, setTables] = useState<{ key: string; label: string }[]>([]);
  const [activeKey, setActiveKey] = useState(initialTableKey);
  const [table, setTable] = useState<ManageTable | null>(null);
  const [errorText, setErrorText] = useState('');

  const loadTables = useCallback(() => {
    fetchManageTables().then(list => { setErrorText(''); setTables(list.tables); setActiveKey(current => (list.tables.some(item => item.key === current) ? current : list.tables[0]?.key ?? '')); })
      .catch(error => setErrorText((error as Error).message));
  }, []);
  useEffect(() => { loadTables(); }, [loadTables]);

  const [searchAllText, setSearchAllText] = useState('');
  const loadTable = useCallback(() => {
    if (!activeKey) return;
    fetchManageTable(activeKey, searchAllText).then(loaded => { setTable(loaded); setErrorText(''); }).catch(error => setErrorText((error as Error).message));
  }, [activeKey, searchAllText]);
  useEffect(() => { setTable(null); setSearchAllText(''); }, [activeKey]);
  useEffect(() => { loadTable(); }, [loadTable]);

  return (
    <section className="sec">
      <div className="hd"><div><h2>Manage data</h2><p className="sub">Accounts, fares, campuses, cities, vehicles, services, events and subsidies. The System Admin also sees trips and bookings. Every delete asks for your password, and every change is written to the audit log.</p></div></div>
      <div className="chip-row" role="tablist" aria-label="Lists">
        {tables.map(item => <button key={item.key} role="tab" aria-selected={item.key === activeKey} className={'chip' + (item.key === activeKey ? ' on' : '')} onClick={() => setActiveKey(item.key)}>{item.label}</button>)}
      </div>
      {errorText && table ? <div className="note"><span>{errorText}</span></div> : null}
      {errorText && !table ? <PageNotLoaded text={errorText} onRetry={() => { loadTables(); loadTable(); }} /> : null}
      {table ? <ManageList key={table.key} table={table} onChanged={loadTable} onSearchAll={setSearchAllText} /> : !errorText ? <div className="card"><Loader message="Loading the table…" /></div> : null}
    </section>
  );
}
