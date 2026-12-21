import {
  Children, isValidElement, useEffect, useId, useMemo, useRef, useState,
  type CSSProperties, type KeyboardEvent, type ReactNode,
} from 'react';

/** Style keys that place the control (go on the wrapper); the rest (padding, font, colours) style the text box itself. */
const WRAPPER_STYLE_KEYS = new Set(['margin', 'marginTop', 'marginRight', 'marginBottom', 'marginLeft', 'width', 'minWidth', 'maxWidth', 'flex', 'flexBasis', 'alignSelf', 'gridColumn']);
function splitStyle(style: CSSProperties | undefined): [CSSProperties, CSSProperties] {
  const wrapperStyle: CSSProperties = {}, inputStyle: CSSProperties = {};
  for (const [key, styleValue] of Object.entries(style ?? {})) (WRAPPER_STYLE_KEYS.has(key) ? wrapperStyle : inputStyle)[key as 'width'] = styleValue;
  return [wrapperStyle, inputStyle];
}

/** Typing filters the list only after this pause, so the list does not jump on every keystroke. */
export const COMBOBOX_FILTER_DEBOUNCE_MS = 1000;

interface ComboboxOption { value: string; label: string; group: string; disabled: boolean }

/** Plain text of an <option>'s children, e.g. <option>CW {50} · Dec 7</option> -> "CW 50 · Dec 7". */
function textOf(node: ReactNode): string {
  if (node == null || typeof node === 'boolean') return '';
  if (typeof node === 'string' || typeof node === 'number') return String(node);
  if (Array.isArray(node)) return node.map(textOf).join('');
  if (isValidElement<{ children?: ReactNode }>(node)) return textOf(node.props.children);
  return '';
}

/** Reads <option> and <optgroup> children, so a <select> can become a <Combobox> without rewriting its options. */
function optionsOf(children: ReactNode, group = ''): ComboboxOption[] {
  const options: ComboboxOption[] = [];
  Children.forEach(children, child => {
    if (!isValidElement<{ value?: string | number; label?: string; disabled?: boolean; children?: ReactNode }>(child)) return;
    if (child.type === 'optgroup') options.push(...optionsOf(child.props.children, child.props.label ?? ''));
    else if (child.type === 'option') {
      const label = textOf(child.props.children);
      options.push({ value: child.props.value != null ? String(child.props.value) : label, label, group, disabled: !!child.props.disabled });
    } else if (child.props.children) options.push(...optionsOf(child.props.children, group)); // fragments and wrappers
  });
  return options;
}

export interface ComboboxProps {
  value?: string | number;
  defaultValue?: string | number;
  /** Same shape as a <select>'s onChange, so existing handlers (event.target.value) keep working. */
  onChange?: (event: { target: { value: string } }) => void;
  children: ReactNode;
  disabled?: boolean;
  /** Submitted with a <form>, like a <select name>. */
  name?: string;
  title?: string;
  className?: string;
  style?: CSSProperties;
  'aria-label'?: string;
  placeholder?: string;
}

/**
 * Drop-in replacement for <select>: a text box that opens the options, filters them as you type
 * (after a 1 second pause) and keeps keyboard use: arrows to move, Enter to pick, Escape to close.
 */
export function Combobox({ value, defaultValue, onChange, children, disabled, name, title, className, style, placeholder, ...rest }: ComboboxProps) {
  const options = useMemo(() => optionsOf(children), [children]);
  const isControlled = value !== undefined;
  const [ownValue, setOwnValue] = useState(String(defaultValue ?? options[0]?.value ?? ''));
  const selectedValue = isControlled ? String(value) : ownValue;
  const selectedLabel = options.find(option => option.value === selectedValue)?.label ?? selectedValue;

  const [isOpen, setIsOpen] = useState(false);
  const [typedText, setTypedText] = useState('');
  /** Opening shows the chosen value as real text, selected; the list filters only once the person types over it. */
  const [hasTyped, setHasTyped] = useState(false);
  const [appliedFilter, setAppliedFilter] = useState('');
  const [activeIndex, setActiveIndex] = useState(-1);
  const filterTimer = useRef<number>();
  const wrapperRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const listId = useId();

  const shownOptions = useMemo(() => {
    const needle = appliedFilter.trim().toLowerCase();
    return needle ? options.filter(option => option.label.toLowerCase().includes(needle) || option.group.toLowerCase().includes(needle)) : options;
  }, [options, appliedFilter]);
  const isFilterPending = hasTyped && typedText !== appliedFilter;

  useEffect(() => () => window.clearTimeout(filterTimer.current), []);
  useEffect(() => {
    if (!isOpen) return;
    const closeOnOutsideClick = (event: MouseEvent) => { if (!wrapperRef.current?.contains(event.target as Node)) close(); };
    document.addEventListener('mousedown', closeOnOutsideClick);
    return () => document.removeEventListener('mousedown', closeOnOutsideClick);
  });

  const open = () => {
    if (disabled) return;
    setIsOpen(true); setTypedText(selectedLabel); setHasTyped(false); setAppliedFilter('');
    setActiveIndex(Math.max(0, options.findIndex(option => option.value === selectedValue)));
    // Select the shown value, so typing replaces it at once.
    window.requestAnimationFrame(() => inputRef.current?.select());
  };
  const close = () => { setIsOpen(false); setTypedText(''); setHasTyped(false); setAppliedFilter(''); window.clearTimeout(filterTimer.current); };
  const pick = (option: ComboboxOption) => {
    if (option.disabled) return;
    if (!isControlled) setOwnValue(option.value);
    if (option.value !== selectedValue) onChange?.({ target: { value: option.value } });
    close(); inputRef.current?.blur();
  };
  const onTyping = (text: string) => {
    if (!isOpen) setIsOpen(true);
    setTypedText(text); setHasTyped(true);
    window.clearTimeout(filterTimer.current);
    filterTimer.current = window.setTimeout(() => { setAppliedFilter(text); setActiveIndex(0); }, COMBOBOX_FILTER_DEBOUNCE_MS);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      if (!isOpen) { open(); return; }
      const step = event.key === 'ArrowDown' ? 1 : -1;
      setActiveIndex(index => Math.min(shownOptions.length - 1, Math.max(0, index + step)));
    } else if (event.key === 'Enter') {
      if (!isOpen) return;
      event.preventDefault();
      // Enter right after typing applies the filter at once instead of waiting for the pause.
      const list = isFilterPending ? options.filter(option => option.label.toLowerCase().includes(typedText.trim().toLowerCase())) : shownOptions;
      const chosen = isFilterPending ? list[0] : list[activeIndex];
      if (chosen) pick(chosen);
    } else if (event.key === 'Escape') { if (isOpen) { event.preventDefault(); close(); } }
    else if (event.key === 'Tab') close();
  };

  let lastGroup = '';
  const [wrapperStyle, inputStyle] = splitStyle(style);
  return (
    <div ref={wrapperRef} className={'combobox' + (disabled ? ' is-disabled' : '') + (className ? ` ${className}` : '')} style={wrapperStyle} title={title}>
      <input
        ref={inputRef} type="text" role="combobox" aria-label={rest['aria-label']} aria-expanded={isOpen} aria-controls={listId} aria-autocomplete="list"
        aria-activedescendant={isOpen && shownOptions[activeIndex] ? `${listId}-${activeIndex}` : undefined}
        style={inputStyle} disabled={disabled} placeholder={isOpen ? 'Type to filter' : placeholder}
        value={isOpen ? typedText : selectedLabel}
        onFocus={open} onClick={() => { if (!isOpen) open(); }} onChange={event => onTyping(event.target.value)} onKeyDown={onKeyDown}
      />
      <span className="combobox-caret" aria-hidden="true">▾</span>
      {name ? <input type="hidden" name={name} value={selectedValue} /> : null}
      {isOpen ? (
        <ul id={listId} role="listbox" className="combobox-list">
          {isFilterPending ? <li className="combobox-note" aria-live="polite">Filtering…</li> : null}
          {shownOptions.length ? shownOptions.map((option, index) => {
            const heading = option.group && option.group !== lastGroup ? option.group : '';
            lastGroup = option.group;
            return [
              heading ? <li key={`group-${heading}`} className="combobox-group" role="presentation">{heading}</li> : null,
              <li key={`${option.group}-${option.value}`} id={`${listId}-${index}`} role="option" aria-selected={option.value === selectedValue} aria-disabled={option.disabled}
                className={'combobox-option' + (index === activeIndex ? ' is-active' : '') + (option.value === selectedValue ? ' is-selected' : '') + (option.disabled ? ' is-disabled' : '')}
                onMouseDown={event => event.preventDefault()} onMouseEnter={() => setActiveIndex(index)} onClick={() => pick(option)}>
                {option.label}
              </li>,
            ];
          }) : <li className="combobox-note">No match</li>}
        </ul>
      ) : null}
    </div>
  );
}
