import { useEffect, useState } from 'react';
import { backUpNow, fetchBackups, needsSetup, restoreBackup, type BackupFile, type BackupList, type SetupNeeded } from '../lib/api';
import { useTable } from '../lib/useTable';

interface Feedback { isError: boolean; text: string }

/** Recent backups, Back up now and Restore. System Admin only; a restore needs the file name typed to confirm. */
export function Backups() {
  const [backups, setBackups] = useState<BackupFile[] | null>(null);
  const [feedback, setFeedback] = useState<Feedback | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [backupToRestore, setBackupToRestore] = useState<BackupFile | null>(null);
  const [typedConfirmation, setTypedConfirmation] = useState('');

  const showAnswer = (answer: BackupList | SetupNeeded) => {
    if (needsSetup(answer)) { setBackups([]); setFeedback({ isError: true, text: answer.message }); return; }
    setBackups(answer.backups);
    if (answer.message) setFeedback({ isError: false, text: answer.message });
  };
  /** Runs one request: disables the buttons meanwhile and shows what the server answered. */
  const run = async (request: () => Promise<BackupList | SetupNeeded>) => {
    setIsBusy(true); setFeedback(null);
    try { showAnswer(await request()); } catch (error) { setFeedback({ isError: true, text: (error as Error).message }); } finally { setIsBusy(false); }
  };
  useEffect(() => { run(fetchBackups).then(() => undefined); }, []);

  const confirmRestore = async () => {
    if (!backupToRestore) return;
    const chosen = backupToRestore;
    setBackupToRestore(null); setTypedConfirmation('');
    await run(() => restoreBackup(chosen.id, typedConfirmation));
  };
  const table = useTable(backups ?? [], {
    pageSize: 10, text: backup => `${backup.file} ${backup.type} ${backup.status}`, placeholder: 'Search file or type',
    filters: [{ key: 'type', label: 'Type', value: backup => backup.type }],
    get: (backup, key) => (backup as unknown as Record<string, unknown>)[key],
    initial: { k: 'taken', d: -1 },
  });
  return (
    <section className="sec">
      <div className="hd"><div><h2>Backups</h2><p className="sub">Recent database backups. Back up now takes a copy before you change anything.</p></div>
        <button className="btn reload" onClick={() => run(backUpNow)} disabled={isBusy}>Back up now</button></div>
      {feedback ? <div className={'note' + (feedback.isError ? '' : ' ok')}><span className={feedback.isError ? 'w' : undefined}>{feedback.text}</span></div> : null}
      {table.search}
      <div className="card flush">
        <div className="scroll"><table><thead><tr><table.Th k="taken">Taken</table.Th><table.Th k="file">File</table.Th><table.Th k="size">Size</table.Th><table.Th k="type">Type</table.Th><table.Th k="status">Status</table.Th><th></th></tr></thead><tbody>
          {table.items.map(backup => <tr key={backup.id}><td>{backup.taken}</td><td>{backup.file}</td><td>{backup.size}</td><td>{backup.type}</td>
            <td><span className={'pill' + (backup.status === 'ok' ? '' : ' w')}>{backup.status === 'ok' ? 'OK' : 'File missing'}</span></td>
            <td>{backup.restorable ? <button className="btn ghost" disabled={isBusy} onClick={() => { setBackupToRestore(backup); setTypedConfirmation(''); }}>Restore</button> : null}</td></tr>)}
        </tbody></table></div>
        {backups && !backups.length && !feedback ? <div className="empty">No backups yet. Use Back up now.</div> : null}
        {table.pager}
      </div>
      {backupToRestore ? (
        <div className="card">
          <div className="hd"><div><h2>Restore {backupToRestore.file}?</h2>
            <p className="sub">This replaces the live database with this backup. Everything entered after {backupToRestore.taken} will be lost. A safety backup of the current data is taken first. Type the file name to confirm.</p></div></div>
          <div className="filters"><label className="wide">File name
            <input type="text" autoComplete="off" spellCheck={false} value={typedConfirmation} onChange={event => setTypedConfirmation(event.target.value)} placeholder={backupToRestore.file} /></label></div>
          <div className="actions">
            <button className="btn" onClick={confirmRestore} disabled={isBusy || typedConfirmation !== backupToRestore.file}>Restore this backup</button>
            <button className="btn ghost" onClick={() => setBackupToRestore(null)}>Cancel</button>
          </div>
        </div>
      ) : null}
    </section>
  );
}
