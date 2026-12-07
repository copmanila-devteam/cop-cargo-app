import { useState } from 'react';
import { RELEASES, type Release } from '../data/releases';
import { VIEWER } from '../lib/api';
import { ROLE_LABEL, roleFromViewer } from '../lib/roles';
import { Carousel } from '../components/Carousel';
import { dateLabel } from '../lib/format';

/** Release notes page. The content lives in src/data/releases.ts. */
export function ReleaseNotes() {
  const role = roleFromViewer(VIEWER);
  const [all, setAll] = useState(false);
  const mine = RELEASES.filter(r => !r.audience || r.audience.includes(role));
  const list = all ? RELEASES : mine;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="hd"><div><h2>What's new for {ROLE_LABEL[role]}</h2>
        <p className="sub">{all ? 'Every update' : `${mine.length} of ${RELEASES.length} updates matter to your role`}</p></div>
        <button className="btn" onClick={() => setAll(!all)}>{all ? 'Show only mine' : 'Show all updates'}</button></div>
      <Carousel label="Release notes">{list.map(r => <ReleaseCard key={r.version} release={r} />)}</Carousel>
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
