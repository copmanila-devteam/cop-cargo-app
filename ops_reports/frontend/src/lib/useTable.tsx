import { Combobox } from '../components/Combobox';
import { useState, type ReactNode } from 'react';
import { useSort, type SortState } from './useSort';
import { DebouncedInput } from '../components/DebouncedInput';

/** A column with this many distinct values or fewer is filtered with a drop-down; more than this, with a combo box you can type in. */
const DROPDOWN_MAX_CHOICES = 10;

export interface ColumnFilter<T> {
  key: string;
  label: string;
  value: (row: T) => string;
}

interface Options<T> {
  /** Rows per page to start with. Default 6. */
  pageSize?: number;
  /** Rows-per-page choices in the footer. Default: the starting size, then double, then four times. */
  pageSizeChoices?: number[];
  /** Columns that get their own filter next to the search box. */
  filters?: ColumnFilter<T>[];
  /** Text the search box looks in. */
  text: (row: T) => string;
  /** Value a column sorts by. */
  get: (row: T, key: string) => unknown;
  initial?: SortState | null;
  placeholder?: string;
  /** Extra text shown at the left of the pager. */
  note?: string;
}

/** Page numbers to list in a pager: the first, the last, and the current page with its neighbours. */
function pageNumbersToShow(currentPage: number, totalPages: number): number[] {
  const wanted = new Set([1, totalPages, currentPage - 1, currentPage, currentPage + 1]);
  return [...wanted].filter(pageNumber => pageNumber >= 1 && pageNumber <= totalPages).sort((first, second) => first - second);
}

/** Rows-per-page value that means "show every row on one page". */
export const ALL_ROWS = 0;

/** Search, sort and pagination for one table. Render `search` above it, `items` as its rows, `pager` below, and `Th` for sortable headings. */
export function useTable<T>(rows: T[], options: Options<T>) {
  const startingPageSize = options.pageSize ?? 6;
  const pageSizeChoices = options.pageSizeChoices ?? [startingPageSize, startingPageSize * 2, startingPageSize * 4];
  const [pageSize, setPageSize] = useState(startingPageSize);
  const [searchText, setSearchText] = useState('');
  const [filterValues, setFilterValues] = useState<Record<string, string>>({});
  const columnFilters = options.filters ?? [];
  const filterChoices = columnFilters.map(filter => ({
    filter,
    choices: [...new Set(rows.map(filter.value).filter(Boolean))].sort((first, second) => first.localeCompare(second)),
  }));
  const [pageIndex, setPageIndex] = useState(0);
  const { sort, apply, Th } = useSort(options.initial ?? null);
  const searchNeedle = searchText.trim().toLowerCase();
  const filterMatches = ({ filter, choices }: (typeof filterChoices)[number], row: T) => {
    const wanted = (filterValues[filter.key] ?? '').trim().toLowerCase();
    if (!wanted) return true;
    const actual = filter.value(row).toLowerCase();
    return choices.length > DROPDOWN_MAX_CHOICES ? actual.includes(wanted) : actual === wanted;
  };
  const anyFilterActive = Boolean(searchNeedle) || Object.values(filterValues).some(value => value.trim());
  const matchingRows = anyFilterActive
    ? rows.filter(row => (!searchNeedle || options.text(row).toLowerCase().includes(searchNeedle)) && filterChoices.every(entry => filterMatches(entry, row)))
    : rows;
  const sortedRows = apply(matchingRows, options.get);
  const rowsPerPage = pageSize === ALL_ROWS ? Math.max(1, sortedRows.length) : pageSize;
  const pageCount = Math.max(1, Math.ceil(sortedRows.length / rowsPerPage));
  const page = Math.min(pageIndex, pageCount - 1);
  const items = sortedRows.slice(page * rowsPerPage, page * rowsPerPage + rowsPerPage);
  const firstShown = sortedRows.length ? page * rowsPerPage + 1 : 0;
  const searchBox = (
    <DebouncedInput className="search" type="search" aria-label="Filter this table" placeholder={options.placeholder ?? 'Filter this table'}
      value={searchText} onValue={typedText => { setSearchText(typedText); setPageIndex(0); }} />
  );
  const setFilterValue = (key: string, value: string) => { setFilterValues(current => ({ ...current, [key]: value })); setPageIndex(0); };
  const filterControls = filterChoices.filter(({ choices }) => choices.length > 1).map(({ filter, choices }) => (
    <label className="tf" key={filter.key}>
      <span>{filter.label}</span>
      {choices.length > DROPDOWN_MAX_CHOICES
        ? <DebouncedInput type="text" aria-label={`Filter by ${filter.label.toLowerCase()}`} placeholder={`Any ${filter.label.toLowerCase()}`}
            suggestions={choices} value={filterValues[filter.key] ?? ''} onValue={typedText => setFilterValue(filter.key, typedText)} />
        : <Combobox aria-label={`Filter by ${filter.label.toLowerCase()}`} value={filterValues[filter.key] ?? ''} onChange={event => setFilterValue(filter.key, event.target.value)}>
            <option value="">All</option>{choices.map(choice => <option key={choice} value={choice}>{choice}</option>)}</Combobox>}
    </label>
  ));
  const search: ReactNode = filterControls.length ? <div className="tbl-filters">{searchBox}{filterControls}</div> : searchBox;
  const shownPageNumbers = pageNumbersToShow(page + 1, pageCount);
  const lastShown = Math.min(sortedRows.length, page * rowsPerPage + rowsPerPage);
  const pager: ReactNode = (
    <div className="pager">
      <span>
        Rows per page <Combobox className="pager-size" aria-label="Rows per page" value={pageSize}
          onChange={event => { setPageSize(Number(event.target.value)); setPageIndex(0); }}>
          {pageSizeChoices.map(choice => <option key={choice} value={choice}>{choice}</option>)}
          <option value={ALL_ROWS}>All</option></Combobox>
        {options.note ? options.note + ' · ' : ''}{sortedRows.length ? `Showing ${firstShown}–${lastShown} of ${sortedRows.length.toLocaleString('en-US')} entries` : anyFilterActive ? 'No matches' : 'No rows'}
      </span>
      <span>
        <button disabled={page === 0} onClick={() => setPageIndex(page - 1)}>← Previous</button>
        {shownPageNumbers.map((pageNumber, position) => (
          <span key={pageNumber}>{position > 0 && pageNumber - shownPageNumbers[position - 1] > 1 ? ' … ' : ''}
            <button className={pageNumber === page + 1 ? 'on' : ''} aria-current={pageNumber === page + 1 ? 'page' : undefined} onClick={() => setPageIndex(pageNumber - 1)}>{pageNumber}</button></span>))}
        <button disabled={page >= pageCount - 1} onClick={() => setPageIndex(page + 1)}>Next →</button>
      </span>
    </div>
  );
  return { items, total: sortedRows.length, search, pager, Th, sort, reset: () => { setSearchText(''); setFilterValues({}); setPageIndex(0); } };
}
