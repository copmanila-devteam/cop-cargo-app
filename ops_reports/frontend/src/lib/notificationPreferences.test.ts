import { describe, expect, it } from 'vitest';
import { completePreferences } from './notificationPreferences';

describe('notification settings answer', () => {
  it('fills every list when the answer is incomplete or missing', () => {
    for (const answer of [{ email: 'ops@example.org' }, {}, null, undefined]) {
      const preferences = completePreferences(answer);
      expect(preferences.available_categories).toEqual([]);
      expect(preferences.available_campuses).toEqual([]);
      expect(preferences.levels).toEqual([]);
      expect(preferences.categories).toEqual([]);
      expect(preferences.campuses).toEqual([]);
      expect(preferences.minimum_level).toBe('warn');
      expect(preferences.email_enabled).toBe(false);
    }
  });
  it('keeps a complete answer as it is', () => {
    const answer = {
      email: 'ops@example.org', email_enabled: true, categories: ['issues'], campuses: ['Main'], minimum_level: 'bad' as const,
      available_categories: [{ code: 'issues', label: 'Reported issues' }], available_campuses: ['Main', 'North'],
      levels: [{ code: 'bad' as const, label: 'Urgent' }], teams_channel_on: true,
    };
    expect(completePreferences(answer)).toEqual(answer);
  });
});
