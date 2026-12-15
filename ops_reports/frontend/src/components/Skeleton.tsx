/** Shimmer placeholders shown while data loads. */
export const Bar = ({ w = '100%', h = 14 }: { w?: number | string; h?: number }) =>
  <div className="sk" style={{ width: w, height: h }} />;

export function TableSkeleton({ rows = 6, cols = 5 }: { rows?: number; cols?: number }) {
  return (
    <div className="card" aria-busy="true" aria-label="Loading" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <Bar w="30%" h={18} />
      {Array.from({ length: rows }, (_, rowIndex) =>
        <div key={rowIndex} className="sk-row" style={{ gridTemplateColumns: `repeat(${cols}, 1fr)` }}>
          {Array.from({ length: cols }, (_, columnIndex) => <Bar key={columnIndex} w={columnIndex === 0 ? '80%' : '60%'} />)}
        </div>)}
    </div>
  );
}

export function AppSkeleton() {
  return (
    <div className="sk-app" aria-busy="true" aria-label="Loading cashier records">
      <div className="sk-side"><Bar w="60%" h={26} /><Bar w="80%" h={10} />{Array.from({ length: 8 }, (_, index) => <Bar key={index} w="85%" />)}</div>
      <div className="sk-main">
        <Bar w="40%" h={30} /><Bar w="55%" />
        <div className="sk-row" style={{ gridTemplateColumns: 'repeat(4, 1fr)' }}>{Array.from({ length: 4 }, (_, index) => <div key={index} className="sk" style={{ height: 96 }} />)}</div>
        <div className="sk" style={{ height: 260 }} />
        <TableSkeleton />
      </div>
    </div>
  );
}
