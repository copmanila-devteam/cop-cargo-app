import type { ApiResponse } from './types';

/**
 * Remembers the last records response for this browser tab so a page opens at once while fresh data loads.
 * Each view of the app is a separate page load, so without this every click would wait for the full download.
 *
 * Privacy: the server marks all JSON "no-store", so this copy is kept deliberately small and short-lived.
 * It lives in sessionStorage (gone when the tab closes), is tied to the current sign-in (the csrftoken cookie
 * changes at login), leaves out photos, passengers and role remarks, and is cleared on sign-out.
 * Set RECORDS_CACHE_ENABLED to false to switch the whole feature off.
 */
export const RECORDS_CACHE_ENABLED = true;
export const RECORDS_CACHE_MAX_AGE_MS = 5 * 60 * 1000;
const STORAGE_KEY_PREFIX = 'cargo-records-cache:';

interface StoredRecords { savedAt: number; response: ApiResponse }

export function currentSignInToken(): string {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  return match ? match[1] : '';
}

function storageKeyFor(start: string, end: string): string | null {
  const signInToken = currentSignInToken();
  return signInToken ? `${STORAGE_KEY_PREFIX}${signInToken}:${start}:${end}` : null;
}

/** The same response without the heavy and most personal fields. */
export function stripForStorage(response: ApiResponse): ApiResponse {
  const records = response.records.map(({ images: _images, passengers: _passengers, role_remarks: _roleRemarks, ...kept }) => kept);
  const { csrf: _csrf, ...viewerWithoutToken } = response.viewer ?? ({} as NonNullable<ApiResponse['viewer']>);
  return { ...response, records, viewer: response.viewer ? viewerWithoutToken : undefined };
}

/** The remembered response for this range if it is recent enough, otherwise null. */
export function readCachedRecords(start: string, end: string, now: number = Date.now()): ApiResponse | null {
  if (!RECORDS_CACHE_ENABLED) return null;
  try {
    const key = storageKeyFor(start, end);
    const stored = key ? sessionStorage.getItem(key) : null;
    if (!stored) return null;
    const { savedAt, response } = JSON.parse(stored) as StoredRecords;
    return now - savedAt <= RECORDS_CACHE_MAX_AGE_MS && Array.isArray(response?.records) ? response : null;
  } catch {
    return null;
  }
}

export function saveCachedRecords(start: string, end: string, response: ApiResponse, now: number = Date.now()): void {
  if (!RECORDS_CACHE_ENABLED) return;
  try {
    const key = storageKeyFor(start, end);
    if (key) sessionStorage.setItem(key, JSON.stringify({ savedAt: now, response: stripForStorage(response) } satisfies StoredRecords));
  } catch {
    // Storage full or blocked: the app works the same, just without the faster start.
  }
}

/** Forgets every remembered response, e.g. when the person signs out. */
export function clearCachedRecords(): void {
  try {
    Object.keys(sessionStorage).filter(key => key.startsWith(STORAGE_KEY_PREFIX)).forEach(key => sessionStorage.removeItem(key));
  } catch {
    // Nothing to clear.
  }
}
