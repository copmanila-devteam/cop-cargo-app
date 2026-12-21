import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { SHORTEST_BAR_MS, readLiveActivity, resetLiveActivity, trackLiveRequest } from './liveActivity';

beforeEach(() => { vi.useFakeTimers(); resetLiveActivity(); });
afterEach(() => { vi.useRealTimers(); });

/** A request the test finishes by hand. */
function pendingRequest() {
  let finish: (value: string) => void = () => undefined;
  let fail: (reason: Error) => void = () => undefined;
  const request = new Promise<string>((resolve, reject) => { finish = resolve; fail = reject; });
  return { request, finish, fail };
}

describe('live activity', () => {
  it('shows the bar while a request runs and keeps it long enough to be seen', async () => {
    const { request, finish } = pendingRequest();
    trackLiveRequest(request);
    expect(readLiveActivity().isChecking).toBe(true);
    finish('done');
    await vi.advanceTimersByTimeAsync(SHORTEST_BAR_MS - 100);
    expect(readLiveActivity().isChecking).toBe(true);
    await vi.advanceTimersByTimeAsync(150);
    expect(readLiveActivity().isChecking).toBe(false);
    expect(readLiveActivity().lastCheckedAt).not.toBeNull();
  });
  it('stays on until the last of two overlapping requests ends', async () => {
    const first = pendingRequest();
    const second = pendingRequest();
    trackLiveRequest(first.request);
    trackLiveRequest(second.request);
    first.finish('done');
    await vi.advanceTimersByTimeAsync(SHORTEST_BAR_MS + 100);
    expect(readLiveActivity().isChecking).toBe(true);
    second.finish('done');
    await vi.advanceTimersByTimeAsync(SHORTEST_BAR_MS + 100);
    expect(readLiveActivity().isChecking).toBe(false);
  });
  it('hides after a failed request without claiming a new check time, and hands the error back', async () => {
    const { request, fail } = pendingRequest();
    const tracked = trackLiveRequest(request);
    const caught = tracked.catch(error => (error as Error).message);
    fail(new Error('offline'));
    await vi.advanceTimersByTimeAsync(SHORTEST_BAR_MS + 100);
    expect(readLiveActivity()).toEqual({ isChecking: false, lastCheckedAt: null });
    expect(await caught).toBe('offline');
  });
});
