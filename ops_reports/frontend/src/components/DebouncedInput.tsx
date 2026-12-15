import { useEffect, useId, useRef, useState, type InputHTMLAttributes } from 'react';

/** Shortest pause that still saves a re-filter on every keystroke: about two frames. */
export const FILTER_DEBOUNCE_MS = 30;

interface DebouncedInputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'value' | 'onChange' | 'list'> {
  value: string;
  onValue: (typedText: string) => void;
  /** When given, the input becomes a combo box: type any text, or pick one of these. */
  suggestions?: string[];
  delayMs?: number;
}

/** A text input that reports its value shortly after typing stops; with `suggestions` it is a combo box. */
export function DebouncedInput({ value, onValue, suggestions, delayMs = FILTER_DEBOUNCE_MS, ...inputProps }: DebouncedInputProps) {
  const [typedText, setTypedText] = useState(value);
  const pendingTimer = useRef<number>();
  const suggestionListId = useId();
  useEffect(() => setTypedText(value), [value]);
  useEffect(() => () => window.clearTimeout(pendingTimer.current), []);
  const onTyping = (nextText: string) => {
    setTypedText(nextText);
    window.clearTimeout(pendingTimer.current);
    pendingTimer.current = window.setTimeout(() => onValue(nextText), delayMs);
  };
  return (
    <>
      <input {...inputProps} list={suggestions ? suggestionListId : undefined} value={typedText} onChange={event => onTyping(event.target.value)} />
      {suggestions ? <datalist id={suggestionListId}>{suggestions.map(suggestion => <option key={suggestion} value={suggestion} />)}</datalist> : null}
    </>
  );
}
