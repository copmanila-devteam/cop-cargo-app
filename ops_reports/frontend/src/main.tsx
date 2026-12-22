import './polyfills';
import { StrictMode, useCallback, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';
import { App } from './App';
import { AppSkeleton } from './components/Skeleton';
import { ReportsProvider } from './state/ReportsContext';
import { buildDataset, type Dataset } from './lib/dataset';
import { fetchRecords, rememberViewer } from './lib/api';
import { trackLiveRequest } from './lib/liveActivity';
import { currentSignInToken, readCachedRecords, saveCachedRecords } from './lib/recordsCache';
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
    const range = { start: `${today().slice(0, 4)}-01-01`, end: today() };
    // Show the remembered data straight away when there is some, then replace it with the fresh download.
    const rememberedResponse = readCachedRecords(range.start, range.end);
    if (rememberedResponse?.records.length) {
      // The CSRF token is not stored with the records; the cookie holds it, so Log out works straight away.
      rememberViewer(rememberedResponse.viewer && { ...rememberedResponse.viewer, csrf: currentSignInToken() });
      setLoad({ s: 'ready', ds: buildDataset(rememberedResponse.records, rememberedResponse.exported_at || today(), rememberedResponse.approvals), source: 'api' });
    } else {
      setLoad({ s: 'loading' });
    }
    try {
      const response = await fetchRecords(range, signal);
      if (!response.records.length) throw new Error('The CarGo API returned no records.');
      saveCachedRecords(range.start, range.end, response);
      setLoad({ s: 'ready', ds: buildDataset(response.records, response.exported_at || today(), response.approvals), source: 'api' });
    } catch (error) {
      if ((error as Error).name === 'AbortError') return;
      if (rememberedResponse) return; // keep showing what is on screen when only the refresh failed
      setLoad({ s: 'need-upload', reason: (error as Error).message });
    }
  }, []);

  useEffect(() => { const abortController = new AbortController(); fromApi(abortController.signal); return () => abortController.abort(); }, [fromApi]);

  // Real time: re-download today's records every minute. Shows the new data only when it arrives; a failed refresh keeps the screen as it is.
  useEffect(() => {
    if (load.s !== 'ready' || load.source !== 'api') return;
    const refreshEveryMs = 60_000;
    const timer = window.setInterval(async () => {
      try {
        const range = { start: `${today().slice(0, 4)}-01-01`, end: today() };
        const fresh = await trackLiveRequest(fetchRecords(range));
        if (!fresh.records.length) return;
        saveCachedRecords(range.start, range.end, fresh);
        setLoad({ s: 'ready', ds: buildDataset(fresh.records, fresh.exported_at || today(), fresh.approvals), source: 'api' });
      } catch { /* keep the data on screen; the next tick retries */ }
    }, refreshEveryMs);
    return () => window.clearInterval(timer);
  }, [load.s, load.s === 'ready' ? load.source : '']);

  const onFile = async (file?: File) => {
    if (!file) return;
    setBusy(true); setErr('');
    try {
      const recs = await parseCashierExport(file);
      if (!recs.length) throw new Error('That file has no records.');
      setLoad({ s: 'ready', ds: buildDataset(recs, today()), source: 'upload' });
    } catch (error) { setErr((error as Error).message); } finally { setBusy(false); }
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
            <input type="file" accept=".xlsx" hidden onChange={event => onFile(event.target.files?.[0])} />
          </label>
          {err ? <p className="w">{err}</p> : null}
          <button className="go plain" style={{ alignSelf: 'flex-start' }} onClick={() => fromApi()}>Try the API again</button>
        </div>
      </div>
    );
  }
  return (
    <ReportsProvider key={load.ds.exported + load.ds.rows.length + load.source} dataset={load.ds} source={load.source}
      reload={() => fromApi()} replaceData={() => setLoad({ s: 'need-upload', reason: 'you chose to upload an export.' })}>
      <App />
    </ReportsProvider>
  );
}

createRoot(document.getElementById('root')!).render(<StrictMode><Root /></StrictMode>);
