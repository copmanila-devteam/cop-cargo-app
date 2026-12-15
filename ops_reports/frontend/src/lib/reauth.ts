/**
 * Password re-confirmation for critical pages. The API answers 403 with `reauth_required` when the
 * person has not confirmed their password in the last 15 minutes; `sendPortalJson` then calls
 * `requestPasswordConfirmation()`, the ReauthHost modal asks for the password, and the call is retried.
 */
export const REAUTH_EVENT = 'cargo-reauth-request';

export interface ReauthRequest { resolve: (confirmed: boolean) => void }

let pendingRequest: Promise<boolean> | null = null;

/** Resolves true once the password is confirmed, false when the person cancels. Parallel calls share one prompt. */
export function requestPasswordConfirmation(): Promise<boolean> {
  if (!pendingRequest) {
    pendingRequest = new Promise<boolean>(resolve => {
      const detail: ReauthRequest = { resolve: confirmed => { pendingRequest = null; resolve(confirmed); } };
      window.dispatchEvent(new CustomEvent<ReauthRequest>(REAUTH_EVENT, { detail }));
    });
  }
  return pendingRequest;
}
