import { Children, useEffect, useRef, useState, type MouseEvent, type ReactNode } from 'react';

/** How many cards a phone shows in place before "View all" opens the rest full screen. */
export const PHONE_PREVIEW_COUNT = 2;
const PHONE_QUERY = '(max-width:780px)';

function useIsPhone() {
  const [isPhone, setIsPhone] = useState(() => window.matchMedia?.(PHONE_QUERY).matches ?? false);
  useEffect(() => {
    const query = window.matchMedia?.(PHONE_QUERY);
    if (!query) return undefined;
    const handleChange = () => setIsPhone(query.matches);
    query.addEventListener?.('change', handleChange);
    return () => query.removeEventListener?.('change', handleChange);
  }, []);
  return isPhone;
}

/** Every card of a carousel in a full-screen window, for phones. Choosing something on a card closes the window. */
function FullScreenCards({ label, children, onClose }: { label: string; children: ReactNode; onClose: () => void }) {
  const closeButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const handleKey = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose(); };
    const previousOverflow = document.body.style.overflow;
    const opener = document.activeElement as HTMLElement | null;
    document.body.style.overflow = 'hidden';
    document.addEventListener('keydown', handleKey);
    closeButton.current?.focus();
    return () => { document.body.style.overflow = previousOverflow; document.removeEventListener('keydown', handleKey); opener?.focus?.(); };
  }, []);
  const handleChoice = (event: MouseEvent<HTMLDivElement>) => { if ((event.target as Element).closest('button,a,[role=button]')) onClose(); };
  return (
    <div className="car-full" role="dialog" aria-modal="true" aria-label={label}>
      <header><h3>{label}</h3><button ref={closeButton} type="button" className="btn ghost" onClick={onClose}>Close</button></header>
      <div className="car-full-body" onClick={handleChoice}>{children}</div>
    </div>
  );
}

/**
 * Rule of thirds: three items at a time, scrolling sideways when there are more.
 * Arrow buttons appear only when something is hidden; the row also scrolls by touch, wheel and keyboard.
 * A phone shows the first two cards and opens all of them full screen.
 */
export function Carousel({ children, label }: { children: ReactNode; label: string }) {
  const items = Children.toArray(children);
  const itemCount = items.length;
  const ref = useRef<HTMLDivElement>(null);
  const isPhone = useIsPhone();
  const [isFullScreen, setIsFullScreen] = useState(false);
  const isShortened = isPhone && itemCount > PHONE_PREVIEW_COUNT;
  const move = (dir: 1 | -1) => { const element = ref.current; if (element) element.scrollBy({ left: dir * element.clientWidth, behavior: 'smooth' }); };
  return (
    <div className="carousel-wrap">
      <div ref={ref} className="carousel" role="region" aria-label={label} tabIndex={itemCount > 3 ? 0 : undefined}>{isShortened ? items.slice(0, PHONE_PREVIEW_COUNT) : items}</div>
      {isShortened ? <button type="button" className="btn ghost car-all" onClick={() => setIsFullScreen(true)}>View all {itemCount}</button> : null}
      {itemCount > 3 && !isPhone ? (
        <div className="car-nav">
          <button type="button" aria-label={`${label}: previous`} onClick={() => move(-1)}>‹</button>
          <button type="button" aria-label={`${label}: next`} onClick={() => move(1)}>›</button>
        </div>
      ) : null}
      {isShortened && isFullScreen ? <FullScreenCards label={label} onClose={() => setIsFullScreen(false)}>{items}</FullScreenCards> : null}
    </div>
  );
}
