// @vitest-environment jsdom
import { describe, expect, it } from 'vitest';
import { detailsOfRow, markRowDetailTables, tableTakesPart } from './RowDetails';

function containerWith(html: string) {
  const container = document.createElement('div');
  container.innerHTML = html;
  document.body.appendChild(container);
  return container;
}
const SIGN_INS = `<table><thead><tr><th><button>Name ↕</button></th><th>Role</th><th>Campus</th><th>Last sign-in</th><th>Browser</th><th></th></tr></thead>
  <tbody><tr><td><b>Ana Cruz</b><br><span>ana@example.org</span></td><td>Leader</td><td>Main</td><td>2026-12-21 10:58</td><td>Edge 131</td><td><button>Delete</button></td></tr></tbody></table>`;

describe('row details', () => {
  it('keeps the first three columns and the buttons, and hides the rest', () => {
    const container = containerWith(SIGN_INS);
    markRowDetailTables(container);
    const cells = Array.from(container.querySelectorAll('tbody td'));
    expect(cells.map(cell => cell.hasAttribute('data-rd-hidden'))).toEqual([false, false, false, true, true, false]);
    expect(cells.map(cell => cell.hasAttribute('data-rd-last'))).toEqual([false, false, true, false, false, false]);
    expect(container.querySelector('tr[data-rd-row]')?.getAttribute('tabindex')).toBe('0');
    expect(container.querySelectorAll('th[data-rd-hidden]').length).toBe(2);
  });
  it('keeps more columns when the table asks for it', () => {
    const container = containerWith(SIGN_INS.replace('<table>', '<table data-keep-columns="4">'));
    markRowDetailTables(container);
    expect(Array.from(container.querySelectorAll('tbody td')).map(cell => cell.hasAttribute('data-rd-hidden'))).toEqual([false, false, false, false, true, false]);
  });
  it('leaves out tables that opt out or whose rows already open something', () => {
    const optedOut = containerWith(SIGN_INS.replace('<table>', '<table data-row-details="off">')).querySelector('table')!;
    const ownRows = containerWith(SIGN_INS.replace('<tr><td>', '<tr role="button"><td>')).querySelector('table')!;
    const clickable = containerWith(SIGN_INS.replace('<tr><td>', '<tr class="clickable"><td>')).querySelector('table')!;
    expect([tableTakesPart(optedOut), tableTakesPart(ownRows), tableTakesPart(clickable)]).toEqual([false, false, false]);
  });
  it('gives the panel every column but the buttons, titled by the first line of the first cell', () => {
    const container = containerWith(SIGN_INS);
    const details = detailsOfRow(container.querySelector('tbody tr') as HTMLTableRowElement);
    expect(details.title).toBe('Ana Cruz');
    expect(details.details.map(detail => detail.label)).toEqual(['Name', 'Role', 'Campus', 'Last sign-in', 'Browser']);
  });
});
