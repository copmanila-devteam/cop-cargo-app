import { useSyncExternalStore } from 'react';

/**
 * Whether the app is asking the portal for new trips right now, for the loading bar on the Live board.
 * The 30-second check and the one-minute download of the records both pass through trackLiveRequest.
 */
export interface LiveActivity { isChecking: boolean; lastCheckedAt: number | null }

/** A check often answers in a blink. The bar stays at least this long so it can be seen, never longer than the request plus this. */
export const SHORTEST_BAR_MS = 700;

let activity: LiveActivity = { isChecking: false, lastCheckedAt: null };
let requestsInFlight = 0;
let barShownAt = 0;
let hideTimer: ReturnType<typeof setTimeout> | undefined;
const listeners = new Set<() => void>();

const publish = (changes: Partial<LiveActivity>) => {
  activity = { ...activity, ...changes };
  listeners.forEach(notifyListener => notifyListener());
};

function requestStarted(now: number) {
  requestsInFlight += 1;
  clearTimeout(hideTimer);
  if (!activity.isChecking) { barShownAt = now; publish({ isChecking: true }); }
}

function requestEnded(now: number, succeeded: boolean) {
  requestsInFlight = Math.max(0, requestsInFlight - 1);
  if (succeeded) publish({ lastCheckedAt: now });
  if (requestsInFlight > 0) return;
  const stillToShow = Math.max(0, SHORTEST_BAR_MS - (now - barShownAt));
  hideTimer = setTimeout(() => publish({ isChecking: false }), stillToShow);
}

/** Wrap a request for new trips in this. It gives back the same promise, so callers handle answers and errors as before. */
export function trackLiveRequest<Answer>(request: Promise<Answer>): Promise<Answer> {
  requestStarted(Date.now());
  request.then(() => requestEnded(Date.now(), true), () => requestEnded(Date.now(), false));
  return request;
}

const subscribe = (listener: () => void) => { listeners.add(listener); return () => { listeners.delete(listener); }; };
export const readLiveActivity = () => activity;
export function useLiveActivity(): LiveActivity { return useSyncExternalStore(subscribe, readLiveActivity); }

/** For tests: back to "nothing happening". */
export function resetLiveActivity() {
  clearTimeout(hideTimer);
  requestsInFlight = 0;
  activity = { isChecking: false, lastCheckedAt: null };
}
