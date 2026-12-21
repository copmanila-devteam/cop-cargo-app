import type { MatrixPerson } from './api';

/** How many people the list shows before "Show more". */
export const PEOPLE_PAGE_SIZE = 25;

/** People whose name, email, role or campus holds every word typed. An empty search keeps everyone. */
export function peopleMatching(people: MatrixPerson[], searchText: string): MatrixPerson[] {
  const words = searchText.toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return people;
  return people.filter(person => {
    const searchable = `${person.name} ${person.email} ${person.details.role_name} ${person.campus}`.toLowerCase();
    return words.every(word => searchable.includes(word));
  });
}

/** How many permissions were set for this person only. */
export const personalChangeCount = (person: MatrixPerson) => Object.keys(person.changes).length;

/** Label and value pairs for the side panel, in reading order. */
export function accountFacts(person: MatrixPerson): [label: string, value: string][] {
  const details = person.details;
  const decision = details.decision;
  return [
    ['First name', details.first_name || 'Not set'],
    ['Last name', details.last_name || 'Not set'],
    ['Email', person.email],
    ['Role', details.role_name + (details.is_system_admin ? ' (System Admin)' : '')],
    ['Campus', person.campus || 'Not set'],
    ['Account', details.is_active ? 'Active' : 'Turned off'],
    ['Active leader', details.is_active_leader ? 'Yes' : 'No'],
    ['Go Group ID', details.go_group_id == null ? 'Not set' : String(details.go_group_id)],
    ['Joined', details.date_joined || 'Not recorded'],
    ['Approved on', details.date_approved || 'Not recorded'],
    ...(decision ? [[`${decision.role || 'Decision'} Remarks`, `${decision.decision}: ${decision.remarks || 'No remarks written'} (${decision.decided_by}, ${decision.decided_at})`] as [string, string]] : []),
    ['Last sign-in', details.last_sign_in || 'Never signed in'],
    ['Personal permissions', personalChangeCount(person) ? `${personalChangeCount(person)} changed from the role` : 'Follows the role'],
  ];
}
