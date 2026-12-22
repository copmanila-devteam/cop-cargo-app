/**
 * Phone layout for tables (static/css/table-cards.css). Loaded on the Pastor, Cashier and Accounting pages.
 * Marks every table as a card table and copies each column name onto its cells (data-label), so the style sheet can show
 * "Leader: Ana Cruz" on one line of a card. The tables are filled later by the page's own script, and again after a search,
 * a sort or a new page, so the labels are refreshed whenever rows change.
 */
(function () {
    'use strict';

    const CARD_TABLE_CLASS = 'cargo-table-cards';
    const PAGE_CLASS = 'cargo-table-cards-page';
    const RELABEL_DELAY_MS = 50;

    document.documentElement.classList.add(PAGE_CLASS);

    /** Column names of a table, read from its last header row (a DataTable keeps one). */
    function columnNamesOf(table) {
        const headerRows = table.tHead ? table.tHead.rows : [];
        if (!headerRows.length) return [];
        return Array.prototype.map.call(headerRows[headerRows.length - 1].cells, columnNameOf);
    }

    /** A header's words without its icons (the Accounting table puts a sort-arrow icon, written as text, in each one). */
    function columnNameOf(headerCell) {
        const headerCopy = headerCell.cloneNode(true);
        headerCopy.querySelectorAll('i, .q-icon, .material-icons').forEach(function (icon) { icon.remove(); });
        return headerCopy.textContent.trim();
    }

    function labelTable(table) {
        table.classList.add(CARD_TABLE_CLASS);
        const columnNames = columnNamesOf(table);
        Array.prototype.forEach.call(table.tBodies, function (body) {
            Array.prototype.forEach.call(body.rows, function (row) {
                // A row that spans the table ("No data available") has nothing to label.
                if (row.cells.length !== columnNames.length) return;
                Array.prototype.forEach.call(row.cells, function (cell, columnIndex) {
                    const columnName = columnNames[columnIndex] || '';
                    if (cell.getAttribute('data-label') !== columnName) cell.setAttribute('data-label', columnName);
                });
            });
        });
    }

    function labelEveryTable() {
        Array.prototype.forEach.call(document.querySelectorAll('table'), labelTable);
    }

    let relabelTimer = null;
    function relabelSoon() {
        clearTimeout(relabelTimer);
        relabelTimer = setTimeout(labelEveryTable, RELABEL_DELAY_MS);
    }

    function start() {
        labelEveryTable();
        // Only rows coming and going matter. Attribute changes are not watched, so setting data-label cannot loop.
        new MutationObserver(relabelSoon).observe(document.body, { childList: true, subtree: true });
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
    else start();
})();
