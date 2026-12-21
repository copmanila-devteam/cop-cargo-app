import { useCallback, useEffect, useState } from 'react';
import { useRowEditor } from '../components/RowForm';
import { useTable } from '../lib/useTable';

interface Fare { id: number; city: string; campus: string; vehicle: string; price: number; can_edit: boolean }

/** Fare matrix as stored. Since 1.24.44 a fare is changed here with Edit, limited to the campus assigned to the person.
 *  People with view_fares only (Accounting by default) see the same table without the Edit button. */
export function Fares() {
  const [rows, setRows] = useState<Fare[] | null>(null);
  const [err, setErr] = useState('');
  const [canEdit, setCanEdit] = useState(false);
  const loadFares = useCallback((signal?: AbortSignal) => fetch('/reports/api/fares/', { credentials: 'same-origin', signal })
    .then(response => (response.ok ? response.json() : Promise.reject(new Error('HTTP ' + response.status))))
    .then(payload => { setRows(payload.fares); setCanEdit(!!payload.can_edit); setErr(''); })
    .catch(error => { if ((error as Error).name !== 'AbortError') setErr((error as Error).message); }), []);
  useEffect(() => {
    const abortController = new AbortController();
    loadFares(abortController.signal);
    return () => abortController.abort();
  }, [loadFares]);
  const fareEditor = useRowEditor('fares', () => { loadFares(); });
  const table = useTable(rows ?? [], {
    text: fare => `${fare.city} ${fare.campus} ${fare.vehicle}`, placeholder: 'Search city, campus or vehicle',
    filters: [{ key: 'city', label: 'City', value: fare => fare.city }, { key: 'campus', label: 'Campus', value: fare => fare.campus }, { key: 'vehicle', label: 'Vehicle', value: fare => fare.vehicle }],
    get: (fare, key) => (fare as unknown as Record<string, unknown>)[key === 'fare' ? 'price' : key],
  });
  return (
    <section className="sec">
      <div className="hd"><div><h2>Fare matrix</h2><p className="sub">Fare per city, campus and vehicle. The subsidy is 50% of this fare.</p></div>
        {canEdit ? <a className="btn reload" href="/reports/manage/?table=fares">Add or delete fares</a> : <span className="pill">View only</span>}</div>
      {err ? <div className="note"><span>Could not load fares: {err}</span></div> : null}
      {fareEditor.errorText ? <div className="note" role="alert"><span>{fareEditor.errorText}</span></div> : null}
      {table.search}
      <div className="card flush">
        <div className="scroll"><table data-keep-columns="4"><thead><tr><table.Th k="city">City</table.Th><table.Th k="campus">Campus</table.Th><table.Th k="vehicle">Vehicle</table.Th><table.Th k="fare" first={-1}>Fare</table.Th>{canEdit ? <th>Action</th> : null}</tr></thead><tbody>
          {table.items.map(fare => <tr key={fare.id}><td>{fare.city}</td><td>{fare.campus}</td><td>{fare.vehicle}</td><td>₱{fare.price.toLocaleString('en-US', { minimumFractionDigits: 2 })}</td>
            {canEdit ? <td>{fare.can_edit ? <button type="button" className="btn ghost" aria-label={`Edit the fare from ${fare.city} to ${fare.campus} by ${fare.vehicle}`} onClick={() => fareEditor.open(fare.id)}>Edit</button> : <span className="sub">Other campus</span>}</td> : null}</tr>)}
        </tbody></table></div>
        {table.pager}
      </div>
      {fareEditor.form}
    </section>
  );
}
