/** The portal's answer when the password window was closed without confirming (ops_reports/reauth.py). */
export const PASSWORD_NEEDED_TEXT = 'Enter your password to open this page.';

/**
 * 1.24.49: shown in place of a page that could not load. Says why, and gives one button to try again.
 * When the reason is the password, the button opens the password window again.
 */
export function PageNotLoaded({ text, onRetry }: { text: string; onRetry: () => void }) {
  const needsPassword = text === PASSWORD_NEEDED_TEXT;
  return (
    <div className="card empty" role="alert">
      <p style={{ margin: '0 0 12px' }}>{text}</p>
      <button type="button" className="btn" onClick={onRetry}>{needsPassword ? 'Enter password' : 'Try again'}</button>
    </div>
  );
}
