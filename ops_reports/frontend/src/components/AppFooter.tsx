import { VIEWER } from '../lib/api';
import { RELEASES } from '../data/releases';
import { viewUrl, IT_REQUEST_FORM_URL } from '../lib/url';

/** Footer shown under every Operations Intelligence page: the version (opens the release notes) and Report an issue. */
export function AppFooter() {
  return (
    <footer className="app-footer">
      <a href={viewUrl('releases')} title="Release notes">CarGO v{RELEASES[0].version}</a>
      {VIEWER ? <a href={IT_REQUEST_FORM_URL} target="_blank" rel="noopener noreferrer">Report an issue</a> : null}
    </footer>
  );
}
