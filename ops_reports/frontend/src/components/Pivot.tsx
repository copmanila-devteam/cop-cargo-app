import { useReports } from '../state/ReportsContext';
import { useTable } from '../lib/useTable';
import type { DateRange, RecordFilter, Trip } from '../lib/types';

export interface PivotCol { label: string; test: (trip: Trip) => boolean; f?: RecordFilter; dr?: DateRange }
interface Props {
  title: string; sub: string;
  cols: PivotCol[];
  cell: (trips: Trip[]) => { main: string; sub: string };
}

/** Campus × column table; every cell opens the matching cashier records. */
export function Pivot({ title, sub, cols, cell }: Props) {
  const { dataset, currentTrips: cur, go } = useReports();
  const base = dataset.campuses.filter(c => cur.some(trip => trip.campus === c));
  const size = (c: string, key: string) => {
    const trips = cur.filter(trip => trip.campus === c);
    const col = cols.find(x => x.label === key);
    return (col ? trips.filter(col.test) : trips).length;
  };
  const table = useTable(base, { pageSize: 6, text: campusName => campusName, placeholder: 'Filter campuses', get: (campusName, columnKey) => (columnKey === '__campus' ? campusName : size(campusName, columnKey)) });
  const visibleCampuses = table.items;
  const Th = table.Th;
  const Td = ({ l, f, dr }: { l: Trip[]; f: RecordFilter; dr?: DateRange }) => {
    const x = l.length ? cell(l) : null;
    return <td>{x
      ? <button className="cell" onClick={() => go('records', f, dr)}><b>{x.main}</b><span>{x.sub}</span></button>
      : <span style={{ color: 'var(--line)' }}>–</span>}</td>;
  };
  return (
    <div className="card flush">
      <div className="hd"><div><h2>{title}</h2><p className="sub">{sub}</p></div>{table.search}</div>
      <div className="scroll"><table><thead><tr><Th k="__campus">Campus</Th>{cols.map(c => <Th key={c.label} k={c.label} first={-1}>{c.label}</Th>)}<Th k="__total" first={-1}>Total</Th></tr></thead><tbody>
        {visibleCampuses.map(c => {
          const trips = cur.filter(trip => trip.campus === c);
          return <tr key={c}><td><b>{c}</b></td>
            {cols.map(col => <Td key={col.label} l={trips.filter(col.test)} f={{ campus: c, ...col.f }} dr={col.dr} />)}
            <Td l={trips} f={{ campus: c }} /></tr>;
        })}
        <tr className="tot"><td>{visibleCampuses.length > 1 ? 'All campuses' : 'Total'}</td>
          {cols.map(col => <Td key={col.label} l={cur.filter(col.test)} f={col.f ?? {}} dr={col.dr} />)}
          <Td l={cur} f={{}} /></tr>
      </tbody></table></div>
      {table.pager}
    </div>
  );
}
