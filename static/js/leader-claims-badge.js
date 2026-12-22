/**
 * New sign-ups from the invite link, shown to the Leader on every page without reloading:
 * a count on "CarGO Members" in the menu and a notice on the Trip page.
 * A toast (1.24.74) tells the leader once when a member invite has been sent.
 * The CarGO Members page announces changes with the "cargo:claims-changed" event, so the count drops as soon as one is decided.
 */
(function () {
    'use strict';

    const CHECK_EVERY_MS = 20000;
    const badge = document.querySelector('[data-claims-url]');
    if (!badge) return;

    const TOAST_STAYS_MS = 8000;
    const SEEN_COUNT_KEY = 'cargo:claims-seen';
    const menuLink = badge.closest('a');
    let checkTimer = null;
    let seenCount = readSeenCount();

    // Remembered for the tab, so the same invite is not announced again on the next page.
    function readSeenCount() {
        try { return Number(sessionStorage.getItem(SEEN_COUNT_KEY)) || 0; } catch (error) { return 0; }
    }

    function rememberSeenCount(waitingCount) {
        seenCount = waitingCount;
        try { sessionStorage.setItem(SEEN_COUNT_KEY, String(waitingCount)); } catch (error) { /* private browsing */ }
    }

    function showInviteToast(sentence) {
        let toastBox = document.getElementById('claims-toast-box');
        if (!toastBox) {
            toastBox = document.createElement('div');
            toastBox.id = 'claims-toast-box';
            toastBox.className = 'toast-container-custom';
            document.body.appendChild(toastBox);
        }
        const toast = document.createElement('div');
        toast.className = 'toast-item alert bg-success-subtle border-start border-4 border-success shadow-sm mb-3';
        toast.setAttribute('role', 'status');
        const row = document.createElement('div');
        row.className = 'd-flex align-items-start gap-3';
        const words = document.createElement('div');
        words.className = 'flex-grow-1';
        const title = document.createElement('p');
        title.className = 'fw-semibold mb-1 text-dark';
        title.textContent = 'Member invite sent';
        const message = document.createElement('p');
        message.className = 'mb-0 small text-secondary';
        message.textContent = sentence + '. Review on CarGO Members.';
        const closeButton = document.createElement('button');
        closeButton.type = 'button';
        closeButton.className = 'btn-close';
        closeButton.setAttribute('aria-label', 'Close');
        closeButton.addEventListener('click', function () { toast.remove(); });
        words.append(title, message);
        row.append(words, closeButton);
        toast.appendChild(row);
        toastBox.replaceChildren(toast);
        requestAnimationFrame(function () { toast.classList.add('toast-visible'); });
        setTimeout(function () { toast.remove(); }, TOAST_STAYS_MS);
    }

    function showWaitingCount(waitingCount) {
        const sentence = waitingCount === 1 ? '1 new sign-up is waiting' : waitingCount + ' new sign-ups are waiting';
        if (waitingCount > seenCount) showInviteToast(sentence);
        rememberSeenCount(waitingCount);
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
