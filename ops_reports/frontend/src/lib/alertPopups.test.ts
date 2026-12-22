import { describe, expect, it } from 'vitest';
import { popupForNewAlerts } from './alertPopups';
import type { ServerAlert } from './api';

const alert = (id: string, count: number) => ({ id, count, title: `${count} ${id}`, view: 'approvals' }) as ServerAlert;

describe('popupForNewAlerts', () => {
  it('shows nothing when nothing grew', () => {
    expect(popupForNewAlerts(new Map([['issues', 2]]), [alert('issues', 2)])).toBeNull();
    expect(popupForNewAlerts(new Map([['issues', 2]]), [alert('issues', 1)])).toBeNull();
  });
  it('names the first new alert and counts the rest', () => {
    expect(popupForNewAlerts(new Map([['issues', 1]]), [alert('issues', 2)])?.text).toBe('2 issues');
    expect(popupForNewAlerts(new Map(), [alert('a', 1), alert('b', 1)])?.text).toBe('1 a, and 1 more alert');
  });
});
