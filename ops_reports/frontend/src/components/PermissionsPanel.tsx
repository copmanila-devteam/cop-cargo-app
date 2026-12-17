import { Combobox } from './Combobox';
import { useCallback, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { Loader } from './Skeleton';
import { fetchPermissionMatrix, savePermission, type PermissionMatrix } from '../lib/api';

type PersonChoice = 'role' | 'allow' | 'deny';
const choiceOf = (changes: Record<string, boolean>, code: string): PersonChoice => (code in changes ? (changes[code] ? 'allow' : 'deny') : 'role');
const allowedFromChoice = (choice: PersonChoice): boolean | null => (choice === 'role' ? null : choice === 'allow');

/** The user role matrix: which role may do what, plus changes for one person. Asks for the password again (15 minutes). */
export function PermissionsPanel({ children }: { children?: ReactNode }) {
  const [matrix, setMatrix] = useState<PermissionMatrix | null>(null);
  const [errorText, setErrorText] = useState('');
  const [savedText, setSavedText] = useState('');
  const [personId, setPersonId] = useState(0);
  const [personSearch, setPersonSearch] = useState('');

  const load = useCallback(() => fetchPermissionMatrix().then(loaded => { setMatrix(loaded); setErrorText(''); }).catch(error => setErrorText((error as Error).message)), []);
  useEffect(() => { load(); }, [load]);

  const cellOf = useMemo(() => {
    const cells = new Map<string, { allowed: boolean; default: boolean }>();
    for (const cell of matrix?.cells ?? []) cells.set(`${cell.role}|${cell.permission}`, cell);
    return cells;
  }, [matrix]);

  const change = async (change: Parameters<typeof savePermission>[0]) => {
    setSavedText(''); setErrorText('');
    try { await savePermission(change); setSavedText('Saved.'); await load(); } catch (error) { setErrorText((error as Error).message); }
  };

  if (!matrix) return errorText ? <><div className="card empty">{errorText}</div>{children}</> : <div className="card"><Loader message="Loading user permissions…" /></div>;

  const groups = [...new Set(matrix.permissions.map(permission => permission.group))];
  const people = matrix.people.filter(person => !personSearch.trim() || `${person.name} ${person.email}`.toLowerCase().includes(personSearch.trim().toLowerCase()));
  const person = matrix.people.find(candidate => candidate.id === personId) ?? null;

  return (
    <>
      <div className="card flush">
        <div className="hd"><div><h2>Role matrix</h2><p className="sub">Tick what each role may do. A dot marks a cell changed from the default. Fare changes are limited to the campus each person is assigned to.</p></div>
          {savedText ? <span className="tag">{savedText}</span> : null}</div>
        {errorText ? <div className="note"><span>{errorText}</span></div> : null}
        <div className="scroll"><table className="matrix"><thead><tr><th>Permission</th>{matrix.roles.map(role => <th key={role.code} className="c">{role.name}</th>)}</tr></thead><tbody>
          {groups.map(group => (
            <GroupRows key={group} group={group} matrix={matrix} cellOf={cellOf} onToggle={(role, permission, allowed) => change({ role, permission, allowed })} />))}
        </tbody></table></div>
      </div>

      <div className="card flush">
        <div className="hd"><div><h2>Permissions for one person</h2><p className="sub">Give or take away a permission for a single account. "Follow role" removes the personal change.</p></div>
          <span className="filters">
            <input type="search" aria-label="Search people" placeholder="Search name or email" value={personSearch} onChange={event => setPersonSearch(event.target.value)} />
            <Combobox aria-label="Person" value={personId} onChange={event => setPersonId(Number(event.target.value))}>
              <option value={0}>Choose a person…</option>
              {people.map(candidate => <option key={candidate.id} value={candidate.id}>{candidate.name} · {candidate.role}{candidate.campus ? ` · ${candidate.campus}` : ''}</option>)}
            </Combobox></span></div>
        {person ? <div className="scroll"><table className="matrix"><thead><tr><th>Permission</th><th className="c">Role default</th><th className="c">This person</th><th className="c">Result</th></tr></thead><tbody>
          {matrix.permissions.map(permission => {
            const roleCell = cellOf.get(`${person.role}|${permission.code}`);
            return (
              <tr key={permission.code}><td>{permission.label}</td>
                <td className="c">{roleCell?.allowed ? <span className="ck">✓</span> : <span className="ck no">–</span>}</td>
                <td className="c"><Combobox aria-label={`${permission.label} for ${person.name}`} value={choiceOf(person.changes, permission.code)}
                  onChange={event => change({ user_id: person.id, permission: permission.code, allowed: allowedFromChoice(event.target.value as PersonChoice) })}>
                  <option value="role">Follow role</option><option value="allow">Allow</option><option value="deny">Do not allow</option></Combobox></td>
                <td className="c">{person.effective[permission.code] ? <span className="ck">✓</span> : <span className="ck no">–</span>}</td></tr>);
          })}
        </tbody></table></div> : <div className="empty" style={{ padding: 16 }}>Choose a person to see and change their permissions.</div>}
      </div>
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
