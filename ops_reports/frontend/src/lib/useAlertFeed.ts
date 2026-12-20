import { useSyncExternalStore } from 'react';
import { fetchAlertFeed, markAlertsRead, type ServerAlert } from './api';

/** Portal alerts and this person's read marks, shared by the Alerts page and the menu badge so both show the same count. */
interface AlertFeedState { portalAlerts: ServerAlert[] | null; readKeys: ReadonlySet<string>; markError: string }

let feedState: AlertFeedState = { portalAlerts: null, readKeys: new Set(), markError: '' };
let isLoading = false;
let hasLoadedOnce = false;
const listeners = new Set<() => void>();

const publish = (changes: Partial<AlertFeedState>) => {
  feedState = { ...feedState, ...changes };
  listeners.forEach(notifyListener => notifyListener());
};
const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
};

/** Asks the portal again. The Alerts page calls this when it opens; one request runs at a time. */
export function refreshAlertFeed() {
  if (isLoading) return;
  isLoading = true;
  hasLoadedOnce = true;
  fetchAlertFeed()
    .then(feed => publish({ portalAlerts: feed.alerts ?? [], readKeys: new Set(feed.read_keys ?? []) }))
    .catch(() => publish({ portalAlerts: null }))
    .finally(() => { isLoading = false; });
}

/** Read marks are kept on the portal for this person, so they follow them to another device. */
export function markAlertsAsRead(keys: string[]) {
  if (!keys.length) return;
  publish({ readKeys: new Set([...feedState.readKeys, ...keys]) });
  markAlertsRead(keys)
    .then(result => publish({ readKeys: new Set(result.read_keys ?? []), markError: '' }))
    .catch(() => publish({ markError: 'Could not save the read mark. It will show as unread again after a reload.' }));
}

export function useAlertFeed(): AlertFeedState {
  if (!hasLoadedOnce) refreshAlertFeed();
  return useSyncExternalStore(subscribe, () => feedState);
}
