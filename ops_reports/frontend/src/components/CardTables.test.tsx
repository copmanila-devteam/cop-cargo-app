// @vitest-environment jsdom
import { describe, expect, it } from 'vitest';
import { labelCardTables } from './CardTables';

const containerWith = (tableMarkup: string) => {
  const container = document.createElement('div');
  container.innerHTML = tableMarkup;
  return container;
};

describe('card tables', () => {
  it('copies each column name onto the cells below it', () => {
    const container = containerWith('<table><thead><tr><th>#</th><th><button>Leader ↕</button></th><th>Campus</th></tr></thead><tbody><tr><td>1</td><td>Ana Cruz</td><td>Main</td></tr></tbody><tfoot><tr><td>Total</td><td>1</td><td></td></tr></tfoot></table>');
    labelCardTables(container);
    expect(Array.from(container.querySelectorAll('tbody td'), cell => cell.getAttribute('data-label'))).toEqual(['#', 'Leader', 'Campus']);
    expect(container.querySelector('tfoot td')?.getAttribute('data-label')).toBe('#');
  });
  it('leaves a row that spans the table without labels', () => {
    const container = containerWith('<table><thead><tr><th>A</th><th>B</th></tr></thead><tbody><tr><td colspan="2">Nothing to show</td></tr></tbody></table>');
    labelCardTables(container);
    expect(container.querySelector('td')?.hasAttribute('data-label')).toBe(false);
  });
  it('ignores a table without a header', () => {
    const container = containerWith('<table><tbody><tr><td>1</td></tr></tbody></table>');
    expect(() => labelCardTables(container)).not.toThrow();
    expect(container.querySelector('td')?.hasAttribute('data-label')).toBe(false);
  });
});
