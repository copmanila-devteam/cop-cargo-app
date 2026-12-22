import { useEffect, useRef, type ReactNode } from 'react';

const normalised = (heading: Element) => (heading.textContent ?? '').trim().toLowerCase();

/** Marks every section heading that says the same as the page title, so the title is not shown twice. */
export function markTitleEchoes(container: HTMLElement) {
  const pageTitle = container.querySelector('h1');
  container.querySelectorAll('h2').forEach(heading => {
    heading.classList.toggle('title-echo', !!pageTitle && normalised(heading) === normalised(pageTitle));
  });
}

/** Wrap the page in this. Pages load their sections late, so headings are checked again when the page changes. */
export function TitleEcho({ children }: { children: ReactNode }) {
  const containerRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return undefined;
    markTitleEchoes(container);
    const pageObserver = new MutationObserver(() => markTitleEchoes(container));
    pageObserver.observe(container, { childList: true, subtree: true, characterData: true });
    return () => pageObserver.disconnect();
  }, []);
  return <div ref={containerRef} style={{ display: 'contents' }}>{children}</div>;
}
