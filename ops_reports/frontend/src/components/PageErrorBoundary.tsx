import { Component, type ErrorInfo, type ReactNode } from 'react';

interface PageErrorBoundaryProps { children: ReactNode }
interface PageErrorBoundaryState { hasFailed: boolean }

/** Keeps the menu and the other pages usable when one page fails to draw, instead of leaving a blank screen. */
export class PageErrorBoundary extends Component<PageErrorBoundaryProps, PageErrorBoundaryState> {
  state: PageErrorBoundaryState = { hasFailed: false };

  static getDerivedStateFromError(): PageErrorBoundaryState { return { hasFailed: true }; }

  componentDidCatch(error: Error, info: ErrorInfo) { console.error('A page could not be shown.', error, info.componentStack); }

  render() {
    if (!this.state.hasFailed) return this.props.children;
    return (
      <div className="card empty" role="alert">
        <p><b>This page could not be shown.</b></p>
        <p className="sub">The other pages still work. Reload to try again. If it keeps happening, report it to I.T.</p>
        <button type="button" className="btn" onClick={() => window.location.reload()}>Reload the page</button>
      </div>
    );
  }
}
