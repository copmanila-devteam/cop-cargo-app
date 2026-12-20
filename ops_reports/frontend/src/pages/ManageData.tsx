import { Combobox } from '../components/Combobox';
import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { createManageRow, deleteManageRow, fetchDeletePlan, fetchManageTable, fetchManageTables, updateManageRow, type DeletePlan, type ManageField, type ManageRow, type ManageTable } from '../lib/api';
import { num } from '../lib/format';
import { useTable } from '../lib/useTable';

type FormValues = Record<string, unknown>;

const initialTableKey = () => new URLSearchParams(window.location.search).get('table') ?? '';

/** One input for one field of the schema the portal sent. */
function FieldInput({ field, value, onChange }: { field: ManageField; value: unknown; onChange: (next: unknown) => void }) {
  if (field.kind === 'bool') {
    return <label className="check"><input type="checkbox" checked={!!value} onChange={event => onChange(event.target.checked)} />{field.label}</label>;
  }
  const shown = value === null || value === undefined ? '' : String(value);
  return (
    <label>{field.label}{field.required ? ' *' : ''}
      {field.kind === 'select' ? (
        <Combobox value={shown} onChange={event => onChange(event.target.value)}>
          <option value="">{field.required ? 'Choose…' : 'None'}</option>
          {field.choices.map(choice => <option key={choice.value} value={choice.value}>{choice.label}</option>)}
        </Combobox>
      ) : field.kind === 'textarea' ? (
        <textarea value={shown} rows={3} onChange={event => onChange(event.target.value)} />
      ) : (
        <input value={shown} step={field.kind === 'decimal' ? '0.01' : undefined} autoComplete={field.kind === 'password' ? 'new-password' : 'off'}
          type={field.kind === 'number' || field.kind === 'decimal' ? 'number' : field.kind === 'password' ? 'password' : field.kind === 'email' ? 'email' : field.kind === 'date' ? 'date' : field.kind === 'time' ? 'time' : 'text'}
          onChange={event => onChange(event.target.value)} />
      )}
    </label>
  );
}

/** Add or change one row. The portal checks every value again and answers with a plain message. */
function RowForm({ table, row, onSaved, onCancel }: { table: ManageTable; row: ManageRow | null; onSaved: () => void; onCancel: () => void }) {
  const [values, setValues] = useState<FormValues>(() => ({ ...(row?.values ?? {}) }));
  const [errorText, setErrorText] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const save = async () => {
    setIsSaving(true); setErrorText('');
    try {
      if (row) await updateManageRow(table.key, row.id, values); else await createManageRow(table.key, values);
      onSaved();
    } catch (error) { setErrorText((error as Error).message); } finally { setIsSaving(false); }
  };
  return (
    <div className="modal-back" onClick={onCancel}>
      <div className="modal" style={{ width: 'min(640px,100%)' }} role="dialog" aria-modal="true" aria-label={row ? 'Change row' : 'Add row'} onClick={event => event.stopPropagation()}>
        <header className="modal-head"><h3>{row ? 'Change' : 'Add'} · {table.label}</h3></header>
        <div className="modal-body">
          <div className="manage-form">
            {table.fields.map(field => <FieldInput key={field.name} field={field} value={values[field.name]} onChange={next => setValues(current => ({ ...current, [field.name]: next }))} />)}
          </div>
          {errorText ? <p className="w" style={{ margin: 0 }}>{errorText}</p> : null}
          <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
            <button className="btn ghost" onClick={onCancel} disabled={isSaving}>Cancel</button>
            <button className="btn" onClick={save} disabled={isSaving}>{isSaving ? 'Saving…' : 'Save'}</button>
          </div>
        </div>
      </div>
    </div>
  );
}

/** Confirms one delete: shows what else goes with the row, then asks for the password. Nothing is deleted before both. */
function DeleteDialog({ table, row, onDeleted, onCancel }: { table: ManageTable; row: ManageRow; onDeleted: () => void; onCancel: () => void }) {
  const [plan, setPlan] = useState<DeletePlan | null>(null);
  const [password, setPassword] = useState('');
  const [errorText, setErrorText] = useState('');
  const [isDeleting, setIsDeleting] = useState(false);
  useEffect(() => { fetchDeletePlan(table.key, row.id).then(setPlan).catch(error => setErrorText((error as Error).message)); }, [table.key, row.id]);

  const confirmDelete = async (event: FormEvent) => {
    event.preventDefault();
    if (!plan) return;
    setIsDeleting(true); setErrorText('');
    try { await deleteManageRow(table.key, row.id, password, plan.related_total); onDeleted(); }
    catch (error) {
      setErrorText((error as Error).message); setPassword('');
      // The related records may have changed since the window opened: show the current list before another try.
      fetchDeletePlan(table.key, row.id).then(setPlan).catch(() => undefined);
    } finally { setIsDeleting(false); }
  };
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
            {plan.can_delete ? <label className="decision-remarks">Your password, to confirm
              <input type="password" autoComplete="current-password" autoFocus value={password} disabled={isDeleting} onChange={event => setPassword(event.target.value)} /></label>
              : <div className="note"><span>{plan.reason}</span></div>}
            {errorText ? <div className="note"><span>{errorText}</span></div> : null}
          </>}
          <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
            <button type="button" className="btn ghost" onClick={onCancel} disabled={isDeleting}>Cancel</button>
            {plan?.can_delete ? <button type="submit" className="btn" style={{ background: '#c0392b' }} disabled={isDeleting || !password}>{isDeleting ? 'Deleting…' : 'Delete permanently'}</button> : null}
          </div>
        </div>
      </form>
    </div>
  );
}

/** The rows of one list, newest first, with add, change and delete. A long list is searched on the portal. */
function ManageList({ table, onChanged, onSearchAll }: { table: ManageTable; onChanged: () => void; onSearchAll: (searchText: string) => void }) {
  const [deleting, setDeleting] = useState<ManageRow | null>(null);
  const [searchAllText, setSearchAllText] = useState('');
  const canChange = table.can_change !== false;
  const isShortened = !!table.row_limit && (table.total_rows ?? 0) > table.rows.length;
  const [editing, setEditing] = useState<ManageRow | 'new' | null>(null);
  const [message, setMessage] = useState('');
  const tableView = useTable(table.rows, {
    pageSize: 10, text: row => Object.values(row.text).join(' '), placeholder: `Search ${table.label.toLowerCase()}`,
    get: (row, columnKey) => (columnKey === 'id' ? row.id : row.text[columnKey]),
    initial: { k: 'id', d: -1 },
  });
  const Th = tableView.Th;
  return (
    <div className="card flush">
      <div className="hd"><div><h2>{table.label}</h2><p className="sub">{isShortened ? `The newest ${num(table.rows.length)} of ${num(table.total_rows ?? 0)} rows.` : `${num(table.rows.length)} rows, newest first.`}{message ? ` ${message}` : ''}</p></div>
        <div className="hd-act">{tableView.search}{canChange ? <button className="btn" onClick={() => setEditing('new')}>Add</button> : null}</div></div>
      {table.row_limit ? <form className="chip-row" onSubmit={event => { event.preventDefault(); onSearchAll(searchAllText.trim()); }}>
        <label className="chip-label" htmlFor="manage-search-all">Search every row</label>
        <input id="manage-search-all" className="manage-search-all" value={searchAllText} onChange={event => setSearchAllText(event.target.value)} placeholder="Trip number, date (2026-12-20), leader or campus" />
        <button type="submit" className="btn ghost">Search</button>
      </form> : null}
      <div className="scroll"><table><thead><tr>
        <Th k="id" first={-1}>Added</Th>
        {table.fields.filter(field => field.kind !== 'password').map(field => <Th key={field.name} k={field.name}>{field.label}</Th>)}
        <th />
      </tr></thead><tbody>
        {tableView.items.map(row => (
          <tr key={row.id}>
            <td>#{row.id}</td>
            {table.fields.filter(field => field.kind !== 'password').map(field => <td key={field.name}>{field.kind === 'bool' ? (row.values[field.name] ? 'Yes' : 'No') : row.text[field.name]}</td>)}
            <td style={{ whiteSpace: 'nowrap' }}>
              {canChange ? <><button className="btn ghost" onClick={() => setEditing(row)}>Change</button>{' '}</> : null}
              {table.can_delete ? <button className="btn ghost" onClick={() => setDeleting(row)}>Delete</button> : null}
            </td>
          </tr>))}
      </tbody></table></div>
      {tableView.pager}
      {deleting ? <DeleteDialog table={table} row={deleting} onCancel={() => setDeleting(null)} onDeleted={() => { setDeleting(null); setMessage('Deleted.'); onChanged(); }} /> : null}
      {editing ? <RowForm table={table} row={editing === 'new' ? null : editing} onCancel={() => setEditing(null)} onSaved={() => { setEditing(null); setMessage('Saved.'); onChanged(); }} /> : null}
    </div>
  );
}

/** Manage data: add, change and delete the lists that used to need the Django admin site. Asks for the password again (15 minutes), and once more for every delete. */
export function ManageData() {
  const [tables, setTables] = useState<{ key: string; label: string }[]>([]);
  const [activeKey, setActiveKey] = useState(initialTableKey);
  const [table, setTable] = useState<ManageTable | null>(null);
  const [errorText, setErrorText] = useState('');

  useEffect(() => {
    fetchManageTables().then(list => { setTables(list.tables); setActiveKey(current => (list.tables.some(item => item.key === current) ? current : list.tables[0]?.key ?? '')); })
      .catch(error => setErrorText((error as Error).message));
  }, []);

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
      {errorText ? <div className="note"><span>{errorText}</span></div> : null}
      {table ? <ManageList key={table.key} table={table} onChanged={loadTable} onSearchAll={setSearchAllText} /> : !errorText ? <div className="card empty">Loading…</div> : null}
    </section>
  );
}
