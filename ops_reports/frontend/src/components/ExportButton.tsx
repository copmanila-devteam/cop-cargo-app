import { VIEWER } from '../lib/api';
import { exportRangeOf } from '../lib/exportWeeks';
import { roleFromViewer } from '../lib/roles';
import { useReports } from '../state/ReportsContext';

type ExportButtonProps = { label: string; className: string; onExportView: () => void };

/** A Pastor downloads the Pastor's own Excel sheet for the selected period; other roles export what is on the page. */
export function ExportButton({ label, className, onExportView }: ExportButtonProps) {
  const { dataset, ui } = useReports();
  if (roleFromViewer(VIEWER) !== 'pastor') return <button className={className} onClick={onExportView}>{label}</button>;
  const range = exportRangeOf(dataset.year, ui.period, ui.d0, ui.d1);
  return (
    <form method="POST" action="/approval-history/">
      <input type="hidden" name="csrfmiddlewaretoken" value={VIEWER?.csrf || ''} />
      <input type="hidden" name="start_date" value={range.start} />
      <input type="hidden" name="end_date" value={range.end} />
      <button type="submit" className={className}>{label}</button>
    </form>
  );
}
