import { Children, useRef, type ReactNode } from 'react';

/**
 * Rule of thirds: three items at a time, scrolling sideways when there are more.
 * Arrow buttons appear only when something is hidden; the row also scrolls by touch, wheel and keyboard.
 */
export function Carousel({ children, label }: { children: ReactNode; label: string }) {
  const itemCount = Children.toArray(children).length;
  const ref = useRef<HTMLDivElement>(null);
  const move = (dir: 1 | -1) => { const element = ref.current; if (element) element.scrollBy({ left: dir * element.clientWidth, behavior: 'smooth' }); };
  return (
    <div className="carousel-wrap">
      <div ref={ref} className="carousel" role="region" aria-label={label} tabIndex={itemCount > 3 ? 0 : undefined}>{children}</div>
      {itemCount > 3 ? (
        <div className="car-nav">
          <button type="button" aria-label={`${label}: previous`} onClick={() => move(-1)}>‹</button>
          <button type="button" aria-label={`${label}: next`} onClick={() => move(1)}>›</button>
        </div>
      ) : null}
    </div>
  );
}
