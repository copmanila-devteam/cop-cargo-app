import { useEffect, useState } from 'react';
import { useTable } from '../lib/useTable';

interface Fare { city: string; campus: string; vehicle: string; price: number }

/** Fare matrix as stored. Prices are changed under Manage data, limited to the campus assigned to the person.
 *  People with view_fares only (Accounting by default) see the same table without the Edit button. */
export function Fares() {
  const [rows, setRows] = useState<Fare[] | null>(null);
  const [err, setErr] = useState('');
  const [canEdit, setCanEdit] = useState(false);
  useEffect(() => {
    const abortController = new AbortController();
    fetch('/reports/api/fares/', { credentials: 'same-origin', signal: abortController.signal })
      .then(response => (response.ok ? response.json() : Promise.reject(new Error('HTTP ' + response.status))))
      .then(payload => { setRows(payload.fares); setCanEdit(!!payload.can_edit); }).catch(error => { if ((error as Error).name !== 'AbortError') setErr((error as Error).message); });
    return () => abortController.abort();
  }, []);
  const table = useTable(rows ?? [], {
    text: fare => `${fare.city} ${fare.campus} ${fare.vehicle}`, placeholder: 'Search city, campus or vehicle',
    filters: [{ key: 'city', label: 'City', value: fare => fare.city }, { key: 'campus', label: 'Campus', value: fare => fare.campus }, { key: 'vehicle', label: 'Vehicle', value: fare => fare.vehicle }],
    get: (fare, key) => (fare as unknown as Record<string, unknown>)[key === 'fare' ? 'price' : key],
  });
  return (
    <section className="sec">
      <div className="hd"><div><h2>Fare matrix</h2><p className="sub">Fare per city, campus and vehicle. The subsidy is 50% of this fare.</p></div>
        {canEdit ? <a className="btn reload" href="/reports/manage/?table=fares">Edit fares</a> : <span className="pill">View only</span>}</div>
      {err ? <div className="note"><span>Could not load fares: {err}</span></div> : null}
      {table.search}
      <div className="card flush">
        <div className="scroll"><table data-keep-columns="4"><thead><tr><table.Th k="city">City</table.Th><table.Th k="campus">Campus</table.Th><table.Th k="vehicle">Vehicle</table.Th><table.Th k="fare" first={-1}>Fare</table.Th></tr></thead><tbody>
          {table.items.map((fare, index) => <tr key={index}><td>{fare.city}</td><td>{fare.campus}</td><td>{fare.vehicle}</td><td>₱{fare.price.toLocaleString('en-US', { minimumFractionDigits: 2 })}</td></tr>)}
        </tbody></table></div>
        {table.pager}
      </div>
    </section>
  );
}
