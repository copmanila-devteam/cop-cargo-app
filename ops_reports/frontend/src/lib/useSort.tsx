import { useState, type ReactNode } from 'react';

export interface SortState { k: string; d: 1 | -1 }

/** Compare two cells: numbers numerically, everything else as text (case-insensitive, numeric-aware). */
export function cmp(first: unknown, second: unknown): number {
  if (typeof first === 'number' && typeof second === 'number') return first - second;
  return String(first ?? '').localeCompare(String(second ?? ''), undefined, { numeric: true, sensitivity: 'base' });
}

/** Click-to-sort state for a table. First click on a column sorts ascending (or `first`), second flips it. */
export function useSort(initial: SortState | null = null) {
  const [sort, setSort] = useState<SortState | null>(initial);
  const toggle = (key: string, first: 1 | -1 = 1) =>
    setSort(current => (current && current.k === key ? { k: key, d: current.d === 1 ? -1 : 1 } : { k: key, d: first }));
  const apply = <T,>(rows: T[], get: (row: T, key: string) => unknown): T[] =>
    sort ? [...rows].sort((first, second) => cmp(get(first, sort.k), get(second, sort.k)) * sort.d) : rows;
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
