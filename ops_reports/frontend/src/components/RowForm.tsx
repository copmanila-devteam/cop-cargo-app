import { useState } from 'react';
import { Combobox } from './Combobox';
import { createManageRow, fetchManageTable, rowNameOf, updateManageRow, type ManageField, type ManageRow, type ManageTable } from '../lib/api';

type FormValues = Record<string, unknown>;

/** One input for one field of the schema the portal sent. */
export function FieldInput({ field, value, onChange }: { field: ManageField; value: unknown; onChange: (next: unknown) => void }) {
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

/**
 * Add, look at or change one row. The portal checks every value again and answers with a plain message.
 * 1.24.52: `onDelete` puts a Delete button in the window; `readOnly` shows the values without Save.
 */
export function RowForm({ table, row, onSaved, onCancel, onDelete, readOnly = false }: { table: ManageTable; row: ManageRow | null; onSaved: () => void; onCancel: () => void; onDelete?: () => void; readOnly?: boolean }) {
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
        <header className="modal-head"><h3>{!row ? 'Add' : readOnly ? 'View' : 'View or change'} · {table.label}{row ? ` · ${rowNameOf(table, row)}` : ''}</h3></header>
        <div className="modal-body">
          <fieldset className="manage-form" disabled={readOnly || isSaving} style={{ border: 0, padding: 0, margin: 0, minWidth: 0 }}>
            {table.fields.map(field => <FieldInput key={field.name} field={field} value={values[field.name]} onChange={next => setValues(current => ({ ...current, [field.name]: next }))} />)}
          </fieldset>
          {errorText ? <p className="w" style={{ margin: 0 }}>{errorText}</p> : null}
          <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end', flexWrap: 'wrap' }}>
            {onDelete ? <button type="button" className="btn ghost" style={{ marginRight: 'auto', color: '#c0392b', borderColor: '#c0392b' }} onClick={onDelete} disabled={isSaving}>Delete</button> : null}
            <button type="button" className="btn ghost" onClick={onCancel} disabled={isSaving}>{readOnly ? 'Close' : 'Cancel'}</button>
            {readOnly ? null : <button type="button" className="btn" onClick={save} disabled={isSaving}>{isSaving ? 'Saving…' : 'Save'}</button>}
          </div>
        </div>
      </div>
    </div>
  );
}

/**
 * 1.24.44: opens the same form on the page the person is on (User permissions, Fare matrix), so a row is changed
 * without going to Manage data. The list is asked from the portal each time, so the form starts from the saved values.
 */
export function useRowEditor(tableKey: string, onSaved: () => void) {
  const [table, setTable] = useState<ManageTable | null>(null);
  const [rowId, setRowId] = useState(0);
  const [errorText, setErrorText] = useState('');
  const close = () => setRowId(0);
  const open = async (id: number) => {
    setErrorText('');
    try {
      const loadedTable = await fetchManageTable(tableKey);
      if (!loadedTable.rows.some(candidate => candidate.id === id)) { setErrorText('This row could not be opened. Reload the page and try again.'); return; }
      setTable(loadedTable); setRowId(id);
    } catch (error) { setErrorText((error as Error).message); }
  };
  const row = table?.rows.find(candidate => candidate.id === rowId) ?? null;
  const form = table && row ? <RowForm table={table} row={row} onSaved={() => { close(); onSaved(); }} onCancel={close} /> : null;
  return { open, form, errorText };
}
