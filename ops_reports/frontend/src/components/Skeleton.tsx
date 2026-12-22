/** Shimmer placeholders shown while data loads. */
export const Bar = ({ width = '100%', height = 14 }: { width?: number | string; height?: number }) =>
  <div className="sk" style={{ width, height }} />;

export function TableSkeleton({ rows = 6, cols = 5 }: { rows?: number; cols?: number }) {
  return (
    <div className="card" aria-busy="true" aria-label="Loading" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <Bar width="30%" height={18} />
      {Array.from({ length: rows }, (_, rowIndex) =>
        <div key={rowIndex} className="sk-row" style={{ gridTemplateColumns: `repeat(${cols}, 1fr)` }}>
          {Array.from({ length: cols }, (_, columnIndex) => <Bar key={columnIndex} width={columnIndex === 0 ? '80%' : '60%'} />)}
        </div>)}
    </div>
  );
}

/** Plain CarGO logo, a bar that keeps moving and the same caption as the page loader. */
export function Loader() {
  return (
    <div className="loader" role="status"><img className="loader-logo" src="/static/img/cargo_logo.png" alt="" /><span className="loader-bar" aria-hidden="true" /><span>Your data is on the way</span></div>
  );
}

export function AppSkeleton() {
  return <div className="loader-screen" aria-busy="true"><Loader /></div>;
}
