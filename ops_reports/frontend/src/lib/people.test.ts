import { describe, expect, it } from 'vitest';
import type { MatrixPerson } from './api';
import { accountFacts, peopleMatching, personalChangeCount } from './people';

const personOf = (id: number, name: string, roleName: string, campus: string, changes: Record<string, boolean> = {}): MatrixPerson => ({
  id, name, email: `${name.split(' ')[0].toLowerCase()}@example.org`, role: 'FI', campus, changes, effective: {},
  details: { first_name: name.split(' ')[0], last_name: name.split(' ')[1] ?? '', role_name: roleName, is_active: id !== 3, is_active_leader: false, is_system_admin: id === 1,
    go_group_id: id === 2 ? 77 : null, date_joined: '2026-01-05', date_approved: '', last_sign_in: id === 3 ? '' : '2026-12-20 09:00' },
});
const PEOPLE = [personOf(1, 'Ana Cruz', 'Administrator', 'Campus Main'), personOf(2, 'Paul Reyes', 'Cashier', 'Campus North', { approve_bookings: true }), personOf(3, 'Nora New', 'Leader', 'Campus Main')];

describe('people in User permissions', () => {
  it('keeps everyone for an empty search', () => { expect(peopleMatching(PEOPLE, '  ')).toEqual(PEOPLE); });
  it('finds by name, email, role and campus, every word needed', () => {
    expect(peopleMatching(PEOPLE, 'cashier north').map(person => person.id)).toEqual([2]);
    expect(peopleMatching(PEOPLE, 'MAIN').map(person => person.id)).toEqual([1, 3]);
    expect(peopleMatching(PEOPLE, 'nora@example').map(person => person.id)).toEqual([3]);
    expect(peopleMatching(PEOPLE, 'cashier main')).toEqual([]);
  });
  it('counts personal permission changes', () => { expect(PEOPLE.map(personalChangeCount)).toEqual([0, 1, 0]); });
  it('writes the account facts in plain words', () => {
    const facts = Object.fromEntries(accountFacts(PEOPLE[2]));
    expect(facts).toMatchObject({ Account: 'Turned off', 'Last sign-in': 'Never signed in', 'Go Group ID': 'Not set', 'Approved on': 'Not recorded', 'Personal permissions': 'Follows the role' });
    expect(Object.fromEntries(accountFacts(PEOPLE[0])).Role).toBe('Administrator (System Admin)');
    expect(Object.fromEntries(accountFacts(PEOPLE[1]))['Personal permissions']).toBe('1 changed from the role');
  });
});
