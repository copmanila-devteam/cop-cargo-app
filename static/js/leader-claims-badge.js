/**
 * New sign-ups from the invite link, shown to the Leader on every page without reloading:
 * a count on "CarGO Members" in the menu and a notice on the Trip page.
 * The CarGO Members page announces changes with the "cargo:claims-changed" event, so the count drops as soon as one is decided.
 */
(function () {
    'use strict';

    const CHECK_EVERY_MS = 20000;
    const badge = document.querySelector('[data-claims-url]');
    if (!badge) return;

    const menuLink = badge.closest('a');
    let checkTimer = null;

    function showWaitingCount(waitingCount) {
        const sentence = waitingCount === 1 ? '1 new sign-up is waiting' : waitingCount + ' new sign-ups are waiting';
        badge.textContent = waitingCount > 99 ? '99+' : String(waitingCount);
        badge.hidden = waitingCount === 0;
        menuLink.setAttribute('aria-label', waitingCount ? 'CarGO Members, ' + sentence : 'CarGO Members');
        document.querySelectorAll('[data-claims-notice]').forEach(function (notice) {
            notice.textContent = sentence + '. Review on CarGO Members.';
            notice.classList.toggle('d-none', waitingCount === 0);
        });
    }

    async function checkWaitingClaims() {
        if (document.hidden) return;
        try {
            const response = await fetch(badge.dataset.claimsUrl, { headers: { 'Accept': 'application/json' }, credentials: 'same-origin' });
            if (response.status === 403) { clearInterval(checkTimer); return; }
            const answer = await response.json();
            showWaitingCount(answer.data_entries.length);
        } catch (error) {
            // Offline or signed out: keep what is shown and try again at the next check.
        }
    }

    window.addEventListener('cargo:claims-changed', function (event) { showWaitingCount(event.detail.waitingCount); });
    document.addEventListener('visibilitychange', checkWaitingClaims);
    checkTimer = setInterval(checkWaitingClaims, CHECK_EVERY_MS);
    // After the whole page is read, so the notice further down the Trip page exists.
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', checkWaitingClaims);
    else checkWaitingClaims();
})();
