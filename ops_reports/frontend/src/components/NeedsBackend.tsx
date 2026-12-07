export interface BackendNeed { what: string; needs: string }

/** Marks a page or action that is not live yet and says exactly what the backend still needs (no migration has been applied). */
export function NeedsBackend({ items, title = 'Not live yet: what the backend needs' }: { items: BackendNeed[]; title?: string }) {
  return (
    <section className="card needs" aria-label={title}>
      <h3>{title}</h3>
      <ul>{items.map(i => <li key={i.what}><b>{i.what}</b><span>{i.needs}</span></li>)}</ul>
      <p className="sub">Nothing here changes data. The details are in docs/DASHBOARD_FEATURES_MIGRATIONS.md.</p>
    </section>
  );
}
