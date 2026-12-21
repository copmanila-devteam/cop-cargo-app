import { useEffect, useRef, useState } from 'react';
import { fetchLiveUpdates, VIEWER, type LiveUpdates } from './api';
import { trackLiveRequest } from './liveActivity';

/** How often the Live Board asks the portal whether anything new arrived. */
export const LIVE_POLL_SECONDS = 30;
const SEEN_KEY = 'cargo-live-seen-trip-id';

const readSeenTripId = () => { try { return Number(window.localStorage.getItem(SEEN_KEY) || 0); } catch { return 0; } };
const rememberSeenTripId = (tripId: number) => { try { window.localStorage.setItem(SEEN_KEY, String(tripId)); } catch { /* light convenience only */ } };

/**
 * Polls /reports/api/updates/. `newTrips` counts trips that arrived since the person last looked at the Live Board
 * (zero until the first answer); `markSeen` clears it. `toastText` is set when something new shows up between two polls.
 * Polling pauses while the tab is hidden.
 */
export function useLiveUpdates(isOnLiveBoard: boolean) {
  const [latest, setLatest] = useState<LiveUpdates | null>(null);
  const [seenTripId, setSeenTripId] = useState(readSeenTripId);
  const [newTrips, setNewTrips] = useState(0);
  const lastKnownId = useRef(0);
  const previousUpdates = useRef<LiveUpdates | null>(null);
  const [toastText, setToastText] = useState('');

  useEffect(() => {
    if (!VIEWER) return;
    let isActive = true;
    const poll = async () => {
      if (document.hidden) return;
      try {
        const updates = await trackLiveRequest(fetchLiveUpdates());
        if (!isActive) return;
        const before = previousUpdates.current;
        if (before) {
          const arrived = updates.trips_today - before.trips_today;
          if (updates.pending_trips > before.pending_trips) setToastText(`${updates.pending_trips - before.pending_trips} new booking(s) waiting for approval`);
          else if (arrived > 0) setToastText(`${arrived} new trip${arrived === 1 ? '' : 's'} arrived`);
        }
        previousUpdates.current = updates;
        setLatest(updates);
        if (isOnLiveBoard) { rememberSeenTripId(updates.latest_trip_id); setSeenTripId(updates.latest_trip_id); }
      } catch { /* the next poll tries again */ }
    };
    poll();
    const timer = window.setInterval(poll, LIVE_POLL_SECONDS * 1000);
    return () => { isActive = false; window.clearInterval(timer); };
  }, [isOnLiveBoard]);

  useEffect(() => {
    if (!latest) return;
    // First answer on a fresh browser: nothing counts as new yet.
    if (!seenTripId && !lastKnownId.current) { rememberSeenTripId(latest.latest_trip_id); setSeenTripId(latest.latest_trip_id); }
    lastKnownId.current = latest.latest_trip_id;
    setNewTrips(latest.latest_trip_id > seenTripId && seenTripId ? latest.latest_trip_id - seenTripId : 0);
  }, [latest, seenTripId]);

  const markSeen = () => { if (latest) { rememberSeenTripId(latest.latest_trip_id); setSeenTripId(latest.latest_trip_id); } };
  return { latest, newTrips, markSeen, toastText, dismissToast: () => setToastText('') };
}
