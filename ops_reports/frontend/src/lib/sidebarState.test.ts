import { describe, expect, it } from 'vitest';
import { startsExpanded } from './sidebarState';

describe('sidebar', () => {
  it('starts with labels on a wide screen unless the person collapsed it', () => {
    expect(startsExpanded(false, null)).toBe(true);
    expect(startsExpanded(false, 'expanded')).toBe(true);
    expect(startsExpanded(false, 'collapsed')).toBe(false);
  });
  it('always starts as an icon rail on a phone', () => {
    expect(startsExpanded(true, null)).toBe(false);
    expect(startsExpanded(true, 'expanded')).toBe(false);
  });
});
