import { useState, type ReactNode } from 'react';

export interface SortState { k: string; d: 1 | -1 }

/** Compare two cells: numbers numerically, everything else as text (case-insensitive, numeric-aware). */
export function cmp(a: unknown, b: unknown): number {
  if (typeof a === 'number' && typeof b === 'number') return a - b;
  return String(a ?? '').localeCompare(String(b ?? ''), undefined, { numeric: true, sensitivity: 'base' });
}

/** Click-to-sort state for a table. First click on a column sorts ascending (or `first`), second flips it. */
export function useSort(initial: SortState | null = null) {
  const [sort, setSort] = useState<SortState | null>(initial);
  const toggle = (k: string, first: 1 | -1 = 1) =>
    setSort(s => (s && s.k === k ? { k, d: s.d === 1 ? -1 : 1 } : { k, d: first }));
  const apply = <T,>(rows: T[], get: (row: T, k: string) => unknown): T[] =>
    sort ? [...rows].sort((a, b) => cmp(get(a, sort.k), get(b, sort.k)) * sort.d) : rows;
  /** A sortable header cell. */
  const Th = ({ k, children, className, title, first }: { k: string; children: ReactNode; className?: string; title?: string; first?: 1 | -1 }) => (
    <th className={className} title={title} aria-sort={sort?.k === k ? (sort.d === 1 ? 'ascending' : 'descending') : 'none'}>
      <button className={sort?.k === k ? 'on' : ''} onClick={() => toggle(k, first)}>
        {children} {sort?.k === k ? (sort.d > 0 ? '↑' : '↓') : '↕'}
      </button>
    </th>
  );
  return { sort, apply, Th };
}
