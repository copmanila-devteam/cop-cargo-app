import { StrictMode, useCallback, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';
import { App } from './App';
import { AppSkeleton } from './components/Skeleton';
import { ReportsProvider } from './state/ReportsContext';
import { buildDataset, type Dataset } from './lib/dataset';
import { fetchRecords } from './lib/api';
import { parseCashierExport } from './lib/xlsxio';

type Load =
  | { s: 'loading' }
  | { s: 'ready'; ds: Dataset; source: 'api' | 'upload' }
  | { s: 'need-upload'; reason: string };

const today = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Manila' }); // YYYY-MM-DD

/** Loads from the API; if that fails (or the user asks), falls back to uploading a cashier export. */
function Root() {
  const [load, setLoad] = useState<Load>({ s: 'loading' });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  const fromApi = useCallback(async (signal?: AbortSignal) => {
    setLoad({ s: 'loading' });
    try {
      const year = today().slice(0, 4);
      const r = await fetchRecords({ start: `${year}-01-01`, end: today() }, signal);
      if (!r.records.length) throw new Error('The CarGo API returned no records.');
      setLoad({ s: 'ready', ds: buildDataset(r.records, r.exported_at || today(), r.approvals), source: 'api' });
    } catch (e) {
      if ((e as Error).name === 'AbortError') return;
      setLoad({ s: 'need-upload', reason: (e as Error).message });
    }
  }, []);

  useEffect(() => { const c = new AbortController(); fromApi(c.signal); return () => c.abort(); }, [fromApi]);

  const onFile = async (file?: File) => {
    if (!file) return;
    setBusy(true); setErr('');
    try {
      const recs = await parseCashierExport(file);
      if (!recs.length) throw new Error('That file has no records.');
      setLoad({ s: 'ready', ds: buildDataset(recs, today()), source: 'upload' });
    } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };

  if (load.s === 'loading') return <AppSkeleton />;
  if (load.s === 'need-upload') {
    return (
      <div style={{ maxWidth: 560, margin: '10vh auto', padding: 16 }}>
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <h1 style={{ margin: 0 }}>CarGo Operations Reports</h1>
          <p className="sub">Live data isn't available: {load.reason}</p>
          <p>Upload a cashier export instead (CarGo portal → Cashier dashboard → Export, saved as “Cashier Report … .xlsx”).</p>
          <label className="btn" style={{ alignSelf: 'flex-start' }}>
            {busy ? 'Reading…' : 'Choose .xlsx file'}
            <input type="file" accept=".xlsx" hidden onChange={e => onFile(e.target.files?.[0])} />
          </label>
          {err ? <p className="w">{err}</p> : null}
          <button className="go plain" style={{ alignSelf: 'flex-start' }} onClick={() => fromApi()}>Try the API again</button>
        </div>
      </div>
    );
  }
  return (
    <ReportsProvider key={load.ds.exported + load.ds.rows.length + load.source} ds={load.ds} source={load.source}
      reload={() => fromApi()} replaceData={() => setLoad({ s: 'need-upload', reason: 'you chose to upload an export.' })}>
      <App />
    </ReportsProvider>
  );
}

createRoot(document.getElementById('root')!).render(<StrictMode><Root /></StrictMode>);
