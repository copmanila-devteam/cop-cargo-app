import { useCallback, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { Loader } from './Skeleton';
import { fetchPermissionMatrix, savePermission, type PermissionMatrix } from '../lib/api';
import { PEOPLE_PAGE_SIZE, peopleMatching, personalChangeCount } from '../lib/people';
import { DeleteDialog } from './DeleteDialog';
import { PageNotLoaded } from './PageNotLoaded';
import { PersonPanel } from './PersonPanel';
import { useRowEditor } from './RowForm';

/** The user role matrix: which role may do what, then every account with a side panel for its details and its own matrix. Asks for the password again (15 minutes). */
export function PermissionsPanel({ children }: { children?: ReactNode }) {
  const [matrix, setMatrix] = useState<PermissionMatrix | null>(null);
  const [errorText, setErrorText] = useState('');
  const [savedText, setSavedText] = useState('');
  const [personId, setPersonId] = useState(0);
  const [deletingPersonId, setDeletingPersonId] = useState(0);
  const [personSearch, setPersonSearch] = useState('');
  const [shownPeopleCount, setShownPeopleCount] = useState(PEOPLE_PAGE_SIZE);
  const closePersonPanel = useCallback(() => setPersonId(0), []);

  const load = useCallback(() => fetchPermissionMatrix().then(loaded => { setMatrix(loaded); setErrorText(''); }).catch(error => setErrorText((error as Error).message)), []);
  useEffect(() => { load(); }, [load]);
  // 1.24.44: account details are changed here, in the same form Manage data uses
  const accountEditor = useRowEditor('users', () => { setSavedText('Saved.'); load(); });

  const cellOf = useMemo(() => {
    const cells = new Map<string, { allowed: boolean; default: boolean }>();
    for (const cell of matrix?.cells ?? []) cells.set(`${cell.role}|${cell.permission}`, cell);
    return cells;
  }, [matrix]);

  const change = async (change: Parameters<typeof savePermission>[0]) => {
    setSavedText(''); setErrorText('');
    try { await savePermission(change); setSavedText('Saved.'); await load(); } catch (error) { setErrorText((error as Error).message); }
  };

  if (!matrix) return errorText ? <><PageNotLoaded text={errorText} onRetry={load} />{children}</> : <div className="card"><Loader message="Loading user permissions…" /></div>;

  const groups = [...new Set(matrix.permissions.map(permission => permission.group))];
  const people = peopleMatching(matrix.people, personSearch);
  const shownPeople = people.slice(0, shownPeopleCount);
  const person = matrix.people.find(candidate => candidate.id === personId) ?? null;

  return (
    <>
      <div className="card flush">
        <div className="hd"><div><h2>Role matrix</h2><p className="sub">Tick what each role may do. A dot marks a cell changed from the default. Fare changes are limited to the campus each person is assigned to.</p></div>
          {savedText ? <span className="tag">{savedText}</span> : null}</div>
        {errorText ? <div className="note"><span>{errorText}</span></div> : null}
        <div className="scroll"><table className="matrix" data-row-details="off"><thead><tr><th>Permission</th>{matrix.roles.map(role => <th key={role.code} className="c">{role.name}</th>)}</tr></thead><tbody>
          {groups.map(group => (
            <GroupRows key={group} group={group} matrix={matrix} cellOf={cellOf} onToggle={(role, permission, allowed) => change({ role, permission, allowed })} />))}
        </tbody></table></div>
      </div>

      <div className="card flush">
        <div className="hd"><div><h2>People</h2><p className="sub">Every account. Press View to open a person's details and their own permissions on the right. Edit and Delete are inside.</p></div>
          <span className="filters">
            <input type="search" aria-label="Search people" placeholder="Search name, email, role or campus" value={personSearch}
              onChange={event => { setPersonSearch(event.target.value); setShownPeopleCount(PEOPLE_PAGE_SIZE); }} /></span></div>
        {people.length ? <div className="scroll"><table className="people-table named-table" data-row-details="off"><thead><tr><th className="l">Name</th><th className="l">Email</th><th className="l">Role</th><th className="l">Campus</th><th className="l">Account</th><th className="l">Permissions</th><th className="l end">Action</th></tr></thead><tbody>
          {shownPeople.map(listedPerson => (
            <tr key={listedPerson.id} className={listedPerson.id === personId ? 'on' : undefined}>
              <td className="l"><b>{listedPerson.name}</b></td><td className="l">{listedPerson.email}</td><td className="l">{listedPerson.details.role_name}</td><td className="l">{listedPerson.campus || '–'}</td>
              <td className="l">{listedPerson.details.is_active ? 'Active' : <span className="pill w">Turned off</span>}</td>
              <td className="l">{personalChangeCount(listedPerson) ? <span className="pill">{personalChangeCount(listedPerson)} changed</span> : 'Follows the role'}</td>
              <td className="l end"><button type="button" className="btn ghost view-person" aria-label={`View ${listedPerson.name}`} onClick={() => setPersonId(listedPerson.id)}>View</button></td></tr>))}
        </tbody></table></div> : <div className="empty" style={{ padding: 16 }}>No one matches that search.</div>}
        <div className="people-foot"><span className="sub">Showing {shownPeople.length} of {people.length}{people.length !== matrix.people.length ? ` (${matrix.people.length} accounts in all)` : ''}</span>
          {shownPeople.length < people.length ? <button type="button" className="btn ghost" onClick={() => setShownPeopleCount(count => count + PEOPLE_PAGE_SIZE)}>Show {Math.min(PEOPLE_PAGE_SIZE, people.length - shownPeople.length)} more</button> : null}</div>
      </div>
      {person ? <PersonPanel person={person} matrix={matrix} roleAllows={permissionCode => !!cellOf.get(`${person.role}|${permissionCode}`)?.allowed}
        onChangePermission={(permissionCode, allowed) => change({ user_id: person.id, permission: permissionCode, allowed })}
        onEditAccount={() => accountEditor.open(person.id)} onDeleteAccount={() => setDeletingPersonId(person.id)} onClose={closePersonPanel} /> : null}
      {deletingPersonId ? <DeleteDialog table={{ key: 'users', label: 'User accounts' }} row={{ id: deletingPersonId }} onCancel={() => setDeletingPersonId(0)}
        onDeleted={() => { setDeletingPersonId(0); closePersonPanel(); setSavedText('Deleted.'); load(); }} /> : null}
      {accountEditor.errorText ? <div className="note" role="alert"><span>{accountEditor.errorText}</span></div> : null}
      {accountEditor.form}
      {children}
    </>
  );
}

function GroupRows({ group, matrix, cellOf, onToggle }: {
  group: string; matrix: PermissionMatrix; cellOf: Map<string, { allowed: boolean; default: boolean }>; onToggle: (role: string, permission: string, allowed: boolean) => void;
}) {
  return (
    <>
      <tr className="matrix-group"><td colSpan={matrix.roles.length + 1}>{group}</td></tr>
      {matrix.permissions.filter(permission => permission.group === group).map(permission => (
        <tr key={permission.code}><td>{permission.label}</td>
          {matrix.roles.map(role => {
            const cell = cellOf.get(`${role.code}|${permission.code}`);
            const isChanged = !!cell && cell.allowed !== cell.default;
            return (
              <td key={role.code} className="c">
                <input type="checkbox" aria-label={`${permission.label} for ${role.name}`} checked={!!cell?.allowed} onChange={event => onToggle(role.code, permission.code, event.target.checked)} />
                {isChanged ? <span title="Changed from the default" aria-hidden="true"> •</span> : null}
              </td>);
          })}</tr>))}
    </>
  );
}
