/** The sidebar is always a sidebar. Expanded shows icons with labels; collapsed shows icons only. */
export const SIDEBAR_STORAGE_KEY = 'cargo-sidebar';
export const PHONE_MEDIA_QUERY = '(max-width:780px)';
export type SavedSidebarChoice = 'expanded' | 'collapsed' | null;

/** A phone always starts on the icon rail, so the report gets the width. A wider screen starts as the person last left it. */
export const startsExpanded = (isPhone: boolean, savedChoice: SavedSidebarChoice) => !isPhone && savedChoice !== 'collapsed';

export const isPhoneScreen = () => typeof window !== 'undefined' && !!window.matchMedia?.(PHONE_MEDIA_QUERY).matches;

/** The choice kept in this browser. Storage can be switched off or full, so reading and writing never throw. */
export function readSavedSidebarChoice(): SavedSidebarChoice {
  try {
    const saved = window.localStorage.getItem(SIDEBAR_STORAGE_KEY);
    return saved === 'expanded' || saved === 'collapsed' ? saved : null;
  } catch { return null; }
}
export function saveSidebarChoice(isExpanded: boolean) {
  try { window.localStorage.setItem(SIDEBAR_STORAGE_KEY, isExpanded ? 'expanded' : 'collapsed'); } catch { /* the menu still works without it */ }
}
