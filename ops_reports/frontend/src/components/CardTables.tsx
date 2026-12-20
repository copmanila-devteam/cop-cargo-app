import { useEffect, useRef, type ReactNode } from 'react';

/** A column name without the sort arrow its header button shows. */
const columnNameOf = (headerText: string) => headerText.replace(/[\u2190-\u21ff\u25b2-\u25bf]/g, '').trim();

/**
 * Copies each column name onto the cells below it (data-label), so the style sheet can show a table row as a card on a
 * phone: "Leader · Ana Cruz" on one line. Only cells whose label is missing or out of date are touched.
 */
export function labelCardTables(container: HTMLElement) {
  container.querySelectorAll('table').forEach(table => {
    const headerRows = table.tHead?.rows;
    if (!headerRows?.length) return;
    const columnNames = Array.from(headerRows[headerRows.length - 1].cells, headerCell => columnNameOf(headerCell.textContent ?? ''));
    [...Array.from(table.tBodies), ...(table.tFoot ? [table.tFoot] : [])].forEach(section => {
      Array.from(section.rows).forEach(row => {
        // A row that spans the table ("Nothing to show") has nothing to label.
        if (row.cells.length !== columnNames.length) return;
        Array.from(row.cells).forEach((cell, columnIndex) => {
          if (cell.getAttribute('data-label') !== columnNames[columnIndex]) cell.setAttribute('data-label', columnNames[columnIndex]);
        });
      });
    });
  });
}

/** Wrap a page section in this to show its tables as cards on a phone (rules under ".card-tables" in styles.css). Wider screens are unchanged. */
export function CardTables({ children }: { children: ReactNode }) {
  const containerRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return undefined;
    labelCardTables(container);
    // Rows change after a search, a sort or a new page. Attribute changes are not watched, so labelling cannot loop.
    const rowObserver = new MutationObserver(() => labelCardTables(container));
    rowObserver.observe(container, { childList: true, subtree: true });
    return () => rowObserver.disconnect();
  }, []);
  return <div ref={containerRef} className="card-tables">{children}</div>;
}
