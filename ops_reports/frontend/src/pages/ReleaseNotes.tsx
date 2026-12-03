import { RELEASES, type Release } from '../data/releases';
import { dateLabel } from '../lib/format';

/** Release notes page. The content lives in src/data/releases.ts. */
export function ReleaseNotes() {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {RELEASES.map(r => <ReleaseCard key={r.version} release={r} />)}
    </div>
  );
}

function ReleaseCard({ release: r }: { release: Release }) {
  return (
    <article className="card">
      <header style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap', alignItems: 'baseline' }}>
        <h3 style={{ margin: 0 }}>v{r.version} · {r.title}</h3>
        <span className="sub">{dateLabel(r.date)}</span>
      </header>
      <ul style={{ margin: '10px 0 0', paddingLeft: 18, lineHeight: 1.6 }}>
        {r.changes.map((c, i) => <li key={i}>{c}</li>)}
      </ul>
    </article>
  );
}
