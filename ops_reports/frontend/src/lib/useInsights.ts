import { useEffect, useState } from 'react';
import { fetchInsights, VIEWER } from './api';
import type { InsightsResponse } from './types';

/** Loads the model-based recommendations once. `live` is false for uploaded exports (no server to ask). */
export function useInsights() {
  const [data, setData] = useState<InsightsResponse | null>(null);
  const [err, setErr] = useState('');
  const live = !!VIEWER;
  useEffect(() => {
    if (!live) return;
    const abortController = new AbortController();
    fetchInsights(abortController.signal).then(setData).catch(error => { if (!abortController.signal.aborted) setErr(String(error.message ?? error)); });
    return () => abortController.abort();
  }, [live]);
  return { data, err, live };
}
