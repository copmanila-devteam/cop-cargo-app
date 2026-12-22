import { useEffect, useRef, useState } from 'react';
import type { ServerAlert } from './api';
import { refreshAlertFeed, useAlertFeed } from './useAlertFeed';
import { LIVE_POLL_SECONDS } from './useLiveUpdates';

/** A pop-up for something that is new on the Alerts page: a new alert, or more waiting than before. */
export interface AlertPopup { text: string; view: ServerAlert['view'] }

export function popupForNewAlerts(previousCounts: ReadonlyMap<string, number>, alerts: readonly ServerAlert[]): AlertPopup | null {
  const grown = alerts.filter(alert => alert.count > (previousCounts.get(alert.id) ?? 0));
  if (!grown.length) return null;
  const others = grown.length - 1;
  return { text: others ? `${grown[0].title}, and ${others} more alert${others === 1 ? '' : 's'}` : grown[0].title, view: grown[0].view };
}

/** Asks for the alerts as often as the Live Board asks for trips. The first answer is the starting point and shows nothing. */
export function useAlertPopups(isOn: boolean) {
  const { portalAlerts } = useAlertFeed();
  const previousCounts = useRef<Map<string, number> | null>(null);
  const [popup, setPopup] = useState<AlertPopup | null>(null);
  useEffect(() => {
    if (!isOn) return undefined;
    const timer = window.setInterval(() => { if (!document.hidden) refreshAlertFeed(); }, LIVE_POLL_SECONDS * 1000);
    return () => window.clearInterval(timer);
  }, [isOn]);
  useEffect(() => {
    if (!isOn || !portalAlerts) return;
    if (previousCounts.current) {
      const next = popupForNewAlerts(previousCounts.current, portalAlerts);
      if (next) setPopup(next);
    }
    previousCounts.current = new Map(portalAlerts.map(alert => [alert.id, alert.count]));
  }, [isOn, portalAlerts]);
  return { popup, dismissPopup: () => setPopup(null) };
}
