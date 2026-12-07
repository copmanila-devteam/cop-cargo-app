import { useEffect, useState } from 'react';
import { useTable } from '../lib/useTable';
import { NeedsBackend } from '../components/NeedsBackend';

interface Fare { city: string; campus: string; vehicle: string; price: number }

/** Fare matrix as stored, read only. Prices are changed in Django admin. */
export function Fares() {
  const [rows, setRows] = useState<Fare[] | null>(null);
  const [err, setErr] = useState('');
  useEffect(() => {
    const c = new AbortController();
    fetch('/reports/api/fares/', { credentials: 'same-origin', signal: c.signal })
      .then(r => (r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status))))
      .then(j => setRows(j.fares)).catch(e => { if ((e as Error).name !== 'AbortError') setErr((e as Error).message); });
    return () => c.abort();
  }, []);
  const table = useTable(rows ?? [], {
    text: f => `${f.city} ${f.campus} ${f.vehicle}`, placeholder: 'Search city, campus or vehicle',
    filters: [{ key: 'city', label: 'City', value: f => f.city }, { key: 'campus', label: 'Campus', value: f => f.campus }, { key: 'vehicle', label: 'Vehicle', value: f => f.vehicle }],
    get: (f, k) => (f as unknown as Record<string, unknown>)[k === 'fare' ? 'price' : k],
  });
  return (
    <section className="sec">
      <div className="hd"><div><h2>Fare matrix</h2><p className="sub">Fare per city, campus and vehicle. The subsidy is 50% of this fare.</p></div>
        <a className="btn reload" href="/admin/cashier/matrix/">Edit in Django admin</a></div>
      {err ? <div className="note"><span>Could not load fares: {err}</span></div> : null}
      {table.search}
      <div className="card flush">
        <div className="scroll"><table><thead><tr><table.Th k="city">City</table.Th><table.Th k="campus">Campus</table.Th><table.Th k="vehicle">Vehicle</table.Th><table.Th k="fare" first={-1}>Fare</table.Th></tr></thead><tbody>
          {table.items.map((f, i) => <tr key={i}><td>{f.city}</td><td>{f.campus}</td><td>{f.vehicle}</td><td>₱{f.price.toLocaleString('en-US', { minimumFractionDigits: 2 })}</td></tr>)}
        </tbody></table></div>
        {table.pager}
      </div>
      <NeedsBackend items={[
        { what: 'Edit fares here with old and new price', needs: 'A POST endpoint on Matrix and a price-history table (matrix, old price, new price, changed by, changed at).' },
      ]} />
    </section>
  );
}
