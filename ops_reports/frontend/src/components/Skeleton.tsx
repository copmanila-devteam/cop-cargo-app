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

export function AppSkeleton() {
  return (
    <div className="sk-app" aria-busy="true" aria-label="Loading cashier records">
      <div className="sk-side"><Bar width="60%" height={26} /><Bar width="80%" height={10} />{Array.from({ length: 8 }, (_, index) => <Bar key={index} width="85%" />)}</div>
      <div className="sk-main">
        <Bar width="40%" height={30} /><Bar width="55%" />
        <div className="sk-row" style={{ gridTemplateColumns: 'repeat(4, 1fr)' }}>{Array.from({ length: 4 }, (_, index) => <div key={index} className="sk" style={{ height: 96 }} />)}</div>
        <div className="sk" style={{ height: 260 }} />
        <TableSkeleton />
      </div>
    </div>
  );
}
