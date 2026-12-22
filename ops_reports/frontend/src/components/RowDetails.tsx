import { useCallback, useEffect, useRef, useState, type KeyboardEvent, type MouseEvent, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { labelCardTables } from './CardTables';

/**
 * The standard for every table of Operations Intelligence (1.24.32): a row keeps its first few columns and its buttons;
 * the other columns move into a details panel that opens when the row is pressed. The panel is a side panel on a
 * computer and a pop-up window on a phone (rules under "Row details" in styles.css).
 *
 * A table takes part unless it says data-row-details="off", or its rows already open something of their own
 * (role="button", class "clickable", or a pointer cursor). data-keep-columns="4" keeps more columns in the row.
 */
export const KEPT_COLUMNS = 3;
/** Clicks on these do their own job and never open the panel. */
const INTERACTIVE = 'a[href],button,input,select,textarea,label,.combobox,[role=button]:not(tr)';

/** A column name without the sort arrow its header button shows. */
export const columnNameOf = (headerText: string) => headerText.replace(/[\u2190-\u21ff\u25b2-\u25bf]/g, '').trim();

const hasOwnRowAction = (row: HTMLTableRowElement) => row.getAttribute('role') === 'button' || row.classList.contains('clickable') || row.style.cursor === 'pointer';
const isActionCell = (cell: HTMLTableCellElement) => !!cell.querySelector('button,input,select,textarea,.combobox');

function setFlag(element: Element, attribute: string, isOn: boolean, value = '') {
  if (isOn && element.getAttribute(attribute) !== value) element.setAttribute(attribute, value);
  else if (!isOn && element.hasAttribute(attribute)) element.removeAttribute(attribute);
}

function columnNamesOf(table: HTMLTableElement): string[] {
  const headerRows = table.tHead?.rows;
  return headerRows?.length ? Array.from(headerRows[headerRows.length - 1].cells, cell => columnNameOf(cell.textContent ?? '')) : [];
}

function bodyRowsOf(table: HTMLTableElement, columnCount: number): HTMLTableRowElement[] {
  return Array.from(table.tBodies).flatMap(body => Array.from(body.rows)).filter(row => row.cells.length === columnCount);
}

/** Which columns are buttons (kept in the row, left out of the panel). */
function actionColumnsOf(rows: HTMLTableRowElement[], columnNames: string[]): Set<number> {
  const actionColumns = new Set<number>();
  columnNames.forEach((name, index) => { if (!name || rows.some(row => isActionCell(row.cells[index]))) actionColumns.add(index); });
  return actionColumns;
}

export function tableTakesPart(table: HTMLTableElement): boolean {
  if (table.closest('[data-row-details="off"]')) return false;
  const columnNames = columnNamesOf(table);
  if (!columnNames.length) return false;
  const rows = bodyRowsOf(table, columnNames.length);
  return !rows.some(hasOwnRowAction);
}

/** Marks the hidden columns, the column that shows "View", and the rows that open the panel. Only changed attributes are written. */
export function markRowDetailTables(container: HTMLElement) {
  labelCardTables(container); // the column names the phone cards show
  container.querySelectorAll('table').forEach(table => {
    const takesPart = tableTakesPart(table);
    setFlag(table, 'data-rd', takesPart, 'on');
    // <CardTables> has its own phone layout (one line per column); every other table gets the compact card.
    setFlag(table, 'data-rd-cards', takesPart && !table.closest('.card-tables'), 'on');
    // 1.24.84: a table without the compact card (its rows already open something, or it opted out) still shows as cards on a phone.
    setFlag(table, 'data-cards', !takesPart && !table.closest('.card-tables, .mail-paper'), 'on');
    if (!takesPart) return;
    const columnNames = columnNamesOf(table);
    const rows = bodyRowsOf(table, columnNames.length);
    const actionColumns = actionColumnsOf(rows, columnNames);
    const keptCount = Math.max(1, Number(table.getAttribute('data-keep-columns')) || KEPT_COLUMNS);
    const dataColumns = columnNames.map((_name, index) => index).filter(index => !actionColumns.has(index));
    const keptDataColumns = dataColumns.slice(0, keptCount);
    const lastKeptColumn = keptDataColumns[keptDataColumns.length - 1];
    const isHidden = (index: number) => !actionColumns.has(index) && !keptDataColumns.includes(index);
    const headerRows = table.tHead!.rows;
    Array.from(headerRows[headerRows.length - 1].cells).forEach((cell, index) => setFlag(cell, 'data-rd-hidden', isHidden(index)));
    rows.forEach(row => {
      setFlag(row, 'data-rd-row', true);
      if (row.getAttribute('tabindex') !== '0') row.setAttribute('tabindex', '0');
      Array.from(row.cells).forEach((cell, index) => {
        setFlag(cell, 'data-rd-hidden', isHidden(index));
        setFlag(cell, 'data-rd-last', index === lastKeptColumn);
      });
    });
  });
}

interface Detail { label: string; cell: HTMLTableCellElement }
interface OpenRow { title: string; details: Detail[]; row: HTMLTableRowElement }

/** Everything a row says, column by column, without its buttons. */
export function detailsOfRow(row: HTMLTableRowElement): OpenRow {
  const table = row.closest('table') as HTMLTableElement;
  const columnNames = columnNamesOf(table);
  const actionColumns = actionColumnsOf(bodyRowsOf(table, columnNames.length), columnNames);
  const details = Array.from(row.cells).map((cell, index) => ({ label: columnNames[index], cell })).filter((_detail, index) => !actionColumns.has(index));
  // A bold name ("Ana Cruz" above the email) is the title; otherwise the first line of the cell.
  const firstCell = details[0]?.cell;
  const title = (firstCell?.querySelector('b,strong')?.textContent || firstCell?.innerText || firstCell?.textContent || 'Details').split('\n')[0].trim();
  return { title, details, row };
}

function DetailPanel({ openRow, onClose }: { openRow: OpenRow; onClose: () => void }) {
  const panel = useRef<HTMLElement>(null);
  const facts = useRef<HTMLDListElement>(null);
  useEffect(() => {
    const list = facts.current;
    if (!list) return;
    list.replaceChildren(...openRow.details.map(detail => {
      const pair = document.createElement('div');
      const term = document.createElement('dt');
      term.textContent = detail.label;
      const description = document.createElement('dd');
      // A copy of what the cell shows (text, pills, links). The copy is not managed by React, so it never clashes with the table.
      Array.from(detail.cell.childNodes).forEach(node => description.appendChild(node.cloneNode(true)));
      if (!description.textContent?.trim()) description.textContent = '–';
      pair.append(term, description);
      return pair;
    }));
    panel.current?.focus();
  }, [openRow]);
  useEffect(() => {
    const closeOnEscape = (event: globalThis.KeyboardEvent) => { if (event.key === 'Escape') onClose(); };
    document.addEventListener('keydown', closeOnEscape);
    return () => document.removeEventListener('keydown', closeOnEscape);
  }, [onClose]);
  return createPortal(
    <div className="detail-panel-back" onClick={onClose}>
      <aside ref={panel} className="detail-panel" role="dialog" aria-modal="true" aria-label={`Details for ${openRow.title}`} tabIndex={-1} onClick={event => event.stopPropagation()}>
        <div className="detail-panel-head"><h3>{openRow.title}</h3><button type="button" className="btn ghost" onClick={onClose}>Close</button></div>
        <dl ref={facts} className="detail-panel-facts" />
      </aside>
    </div>, document.body);
}

/** Wrap the page in this. It marks the tables, opens the panel for a pressed row, and keeps up when rows change. */
export function RowDetails({ children }: { children: ReactNode }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [openRow, setOpenRow] = useState<OpenRow | null>(null);
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return undefined;
    markRowDetailTables(container);
    // Rows change after a search, a sort or a new page. Attribute changes are not watched, so marking cannot loop.
    const rowObserver = new MutationObserver(() => markRowDetailTables(container));
    rowObserver.observe(container, { childList: true, subtree: true });
    return () => rowObserver.disconnect();
  }, []);
  const rowFrom = (target: EventTarget | null) => {
    const element = target as Element | null;
    if (!element?.closest || element.closest(INTERACTIVE)) return null;
    const row = element.closest('tr[data-rd-row]') as HTMLTableRowElement | null;
    return row && containerRef.current?.contains(row) && row.closest('table[data-rd="on"]') ? row : null;
  };
  const onClick = (event: MouseEvent) => { const row = rowFrom(event.target); if (row) setOpenRow(detailsOfRow(row)); };
  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    const row = event.target instanceof HTMLTableRowElement ? rowFrom(event.target) : null;
    if (row) { event.preventDefault(); setOpenRow(detailsOfRow(row)); }
  };
  const close = useCallback(() => setOpenRow(current => { current?.row.focus(); return null; }), []);
  return (
    <div ref={containerRef} className="row-details" onClick={onClick} onKeyDown={onKeyDown}>
      {children}
      {openRow ? <DetailPanel openRow={openRow} onClose={close} /> : null}
    </div>
  );
}
