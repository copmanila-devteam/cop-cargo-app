import type { NotificationPreferences } from './api';

const listOf = <Item,>(value: Item[] | undefined): Item[] => (Array.isArray(value) ? value : []);

/** The portal's answer with every list present, so the "Notify me" panel can draw even when the answer is incomplete. */
export const completePreferences = (answer: Partial<NotificationPreferences> | null | undefined): NotificationPreferences => ({
  email: answer?.email ?? '',
  email_enabled: Boolean(answer?.email_enabled),
  categories: listOf(answer?.categories),
  campuses: listOf(answer?.campuses),
  minimum_level: answer?.minimum_level ?? 'warn',
  available_categories: listOf(answer?.available_categories),
  available_campuses: listOf(answer?.available_campuses),
  levels: listOf(answer?.levels),
  teams_channel_on: Boolean(answer?.teams_channel_on),
});
