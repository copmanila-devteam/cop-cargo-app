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
  const mine = RELEASES.filter(release => !release.audience || release.audience.includes(role));
  const list = all ? RELEASES : mine;
  // Back to where the person came from; opened directly (no page before it on this site), go to the overview.
  const goBack = () => { if (document.referrer.startsWith(window.location.origin)) window.history.back(); else window.location.assign('/reports/'); };
  return (
    <section className="sec">
      <div className="hd"><div><h2>What's new for {ROLE_LABEL[role]}</h2>
        <p className="sub">{all ? 'Every update' : `${mine.length} of ${RELEASES.length} updates matter to your role`}</p></div>
        <span className="hd-act">
          <button className="btn ghost" onClick={goBack}>← Back to previous page</button>
          <button className="btn" onClick={() => setAll(!all)}>{all ? 'Show only mine' : 'Show all updates'}</button>
        </span></div>
      <Carousel label="Release notes">{list.map(release => <ReleaseCard key={release.version} release={release} />)}</Carousel>
    </section>
  );
}

function ReleaseCard({ release }: { release: Release }) {
  return (
    <article className="card">
      <header style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap', alignItems: 'baseline' }}>
        <h3 style={{ margin: 0 }}>v{release.version} · {release.title}</h3>
        <span className="sub">{dateLabel(release.date)}</span>
      </header>
      <ul style={{ margin: '10px 0 0', paddingLeft: 18, lineHeight: 1.6 }}>
        {release.changes.map((change, index) => <li key={index}>{change}</li>)}
      </ul>
    </article>
  );
}
