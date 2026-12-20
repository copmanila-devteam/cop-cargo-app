/** Read state of alerts. An alert is identified by a key; when its day or its numbers change the key changes, so it shows as new again. */
const MAX_KEY_LENGTH = 200;

/** Key of an alert built in the browser from the loaded records (portal alerts bring their own key). */
export const dataAlertKey = (dataDate: string, alert: { id: string; title: string }) => `data:${dataDate}:${alert.id}:${alert.title}`.slice(0, MAX_KEY_LENGTH);

export type AlertVisibility = 'unread' | 'all';

/** Unread first shows only what was not marked; All shows everything. */
export const isAlertShown = (key: string, readKeys: ReadonlySet<string>, visibility: AlertVisibility) => visibility === 'all' || !readKeys.has(key);

export const unreadKeysOf = (keys: readonly string[], readKeys: ReadonlySet<string>) => keys.filter(key => !readKeys.has(key));
