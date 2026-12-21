import { useEffect, useRef, useState } from 'react';
import { Combobox } from './Combobox';
import type { MatrixPerson, PermissionMatrix } from '../lib/api';
import { accountFacts } from '../lib/people';

type PersonChoice = 'role' | 'allow' | 'deny';
const choiceOf = (changes: Record<string, boolean>, code: string): PersonChoice => (code in changes ? (changes[code] ? 'allow' : 'deny') : 'role');
const allowedFromChoice = (choice: PersonChoice): boolean | null => (choice === 'role' ? null : choice === 'allow');

interface PersonPanelProps {
  person: MatrixPerson;
  matrix: PermissionMatrix;
  /** Whether the person's role allows a permission before any personal change. */
  roleAllows: (permissionCode: string) => boolean;
  onChangePermission: (permissionCode: string, allowed: boolean | null) => void;
  onEditAccount: () => void;
  onDeleteAccount: () => void;
  onClose: () => void;
}

/**
 * The right side panel of User permissions: one person's account details and their own permission matrix.
 * "Expand" makes it wide enough to read the whole matrix; Escape or a click outside closes it.
 */
export function PersonPanel({ person, matrix, roleAllows, onChangePermission, onEditAccount, onDeleteAccount, onClose }: PersonPanelProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const panel = useRef<HTMLElement>(null);

  useEffect(() => { panel.current?.focus(); }, [person.id]);
  useEffect(() => {
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose(); };
    document.addEventListener('keydown', closeOnEscape);
    return () => document.removeEventListener('keydown', closeOnEscape);
  }, [onClose]);

  const groups = [...new Set(matrix.permissions.map(permission => permission.group))];
  return (
    <div className="side-panel-back" onClick={onClose}>
      <aside ref={panel} className={'side-panel' + (isExpanded ? ' wide' : '')} role="dialog" aria-modal="true" aria-label={`Details for ${person.name}`} tabIndex={-1} onClick={event => event.stopPropagation()}>
        <div className="side-panel-head">
          <div><h3>{person.name}</h3><p>{person.details.role_name}{person.campus ? ` · ${person.campus}` : ''}</p></div>
          <div className="side-panel-actions">
            <button type="button" className="btn ghost" aria-pressed={isExpanded} onClick={() => setIsExpanded(wasExpanded => !wasExpanded)}>{isExpanded ? 'Make smaller' : 'Expand'}</button>
            <button type="button" className="btn ghost" onClick={onClose}>Close</button>
          </div>
        </div>
        <div className="side-panel-body">
          <section aria-label="Account details">
            <h4>Account details</h4>
            <dl className="person-facts">{accountFacts(person).map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginTop: 12 }}>
              <button type="button" className="btn ghost" onClick={onEditAccount}>Edit account details</button>
              <button type="button" className="btn ghost" style={{ color: '#c0392b', borderColor: '#c0392b' }} onClick={onDeleteAccount}>Delete account</button>
            </div>
          </section>
          <section aria-label="User matrix">
            <h4>User matrix</h4>
            <p className="sub" style={{ marginTop: 0 }}>Give or take away a permission for this person only. "Follow role" removes the personal change.</p>
            <div className="scroll"><table className="matrix" data-row-details="off"><thead><tr><th>Permission</th><th className="c">Role</th><th className="c">This person</th><th className="c">Result</th></tr></thead><tbody>
              {groups.map(group => [
                <tr key={group} className="matrix-group"><td colSpan={4}>{group}</td></tr>,
                ...matrix.permissions.filter(permission => permission.group === group).map(permission => (
                  <tr key={permission.code}><td>{permission.label}</td>
                    <td className="c">{roleAllows(permission.code) ? <span className="ck" aria-label="Allowed by the role">✓</span> : <span className="ck no" aria-label="Not allowed by the role">–</span>}</td>
                    <td className="c"><Combobox aria-label={`${permission.label} for ${person.name}`} value={choiceOf(person.changes, permission.code)}
                      onChange={event => onChangePermission(permission.code, allowedFromChoice(event.target.value as PersonChoice))}>
                      <option value="role">Follow role</option><option value="allow">Allow</option><option value="deny">Do not allow</option></Combobox></td>
                    <td className="c">{person.effective[permission.code] ? <span className="ck" aria-label="Allowed">✓</span> : <span className="ck no" aria-label="Not allowed">–</span>}</td></tr>)),
              ])}
            </tbody></table></div>
          </section>
        </div>
      </aside>
    </div>
  );
}
