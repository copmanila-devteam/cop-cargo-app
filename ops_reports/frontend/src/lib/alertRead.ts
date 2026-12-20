import type { AlertLevel, ServerAlert } from './api';
import type { Alert } from './alerts';
import type { DateRange, Period, RecordFilter, View } from './types';

/** Read state of alerts. An alert is identified by a key; when its day or its numbers change the key changes, so it shows as new again. */
const MAX_KEY_LENGTH = 200;

/** Key of an alert built in the browser from the loaded records (portal alerts bring their own key). */
export const dataAlertKey = (dataDate: string, alert: { id: string; title: string }) => `data:${dataDate}:${alert.id}:${alert.title}`.slice(0, MAX_KEY_LENGTH);

export type AlertVisibility = 'unread' | 'all';

/** Unread first shows only what was not marked; All shows everything. */
export const isAlertShown = (key: string, readKeys: ReadonlySet<string>, visibility: AlertVisibility) => visibility === 'all' || !readKeys.has(key);

export const unreadKeysOf = (keys: readonly string[], readKeys: ReadonlySet<string>) => keys.filter(key => !readKeys.has(key));

/** One alert as the Alerts page and the menu badge see it: built in the browser from the records, or sent by the portal. */
export interface ShownAlert { id: string; key: string; category: string; campus: string; level: AlertLevel; title: string; detail: string; when: string; view: View; filter?: RecordFilter; range?: DateRange; period?: Period }

const LEVEL_ORDER: Record<AlertLevel, number> = { bad: 0, warn: 1, info: 2 };

/** Portal alerts count everything still waiting, whatever its date, at one campus: open them the same way. */
const fromPortal = (alert: ServerAlert): ShownAlert => ({
  id: alert.id, key: alert.key, category: alert.category, campus: alert.campus, level: alert.level, title: alert.title, detail: alert.detail, when: alert.when ?? '', view: alert.view,
  filter: alert.campus ? { campus: alert.campus } : undefined, period: 'all',
});

/**
 * `checkedLabel` is the date and time shown on alerts worked out in this browser; portal alerts bring their own.
 */
/** Every alert for this person, most urgent first. The portal's per-campus approval alerts replace the single one built in the browser. */
export function mergeAlerts(dataAlerts: readonly Alert[], portalAlerts: readonly ServerAlert[] | null, dataDate: string, checkedLabel = ''): ShownAlert[] {
  const fromBrowser = dataAlerts.filter(alert => !(portalAlerts && alert.id === 'pending'))
    .map(alert => ({ ...alert, campus: '', when: checkedLabel, key: dataAlertKey(dataDate, alert) }));
  return [...(portalAlerts ?? []).map(fromPortal), ...fromBrowser].sort((first, second) => LEVEL_ORDER[first.level] - LEVEL_ORDER[second.level]);
}
