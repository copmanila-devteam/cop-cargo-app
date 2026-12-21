// @vitest-environment jsdom
import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { afterEach, describe, expect, it } from 'vitest';
import { Combobox } from './Combobox';

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
let host: HTMLDivElement;
afterEach(() => host?.remove());

function renderRowsPerPage() {
  host = document.createElement('div');
  document.body.appendChild(host);
  act(() => { createRoot(host).render(<Combobox defaultValue="10" aria-label="Rows per page"><option value="10">10</option><option value="20">20</option><option value="all">All</option></Combobox>); });
  return host.querySelector('input[role=combobox]') as HTMLInputElement;
}

describe('combo box', () => {
  it('shows the chosen value as solid text when closed and when opened', () => {
    const input = renderRowsPerPage();
    expect(input.value).toBe('10');
    act(() => { input.focus(); });
    expect(input.getAttribute('aria-expanded')).toBe('true');
    expect(input.value).toBe('10');
    expect(input.placeholder).toBe('Type to filter');
  });
  it('lists every option until the person types, without a Filtering note', () => {
    const input = renderRowsPerPage();
    act(() => { input.focus(); });
    expect(Array.from(host.querySelectorAll('[role=option]'), option => option.textContent)).toEqual(['10', '20', 'All']);
    expect(host.querySelector('.combobox-note')).toBeNull();
  });
});
