/**
 * Leader side menu: one arrow button collapses it to icons or expands it with names.
 * A computer remembers the choice under the same key as the Operations Intelligence sidebar, so both open the same way.
 * A phone always starts on icons; expanding lays the menu over the page with a dark backdrop, and it closes on a tap outside or on Escape.
 * The class sits on <html> so the small script in the <head> of base.html can set it before the page is drawn.
 */
(function () {
    'use strict';

    const STORAGE_KEY = 'cargo-sidebar';
    const PHONE_MEDIA_QUERY = '(max-width:780px)';
    const COLLAPSED_CLASS = 'leader-side-collapsed';

    const pageRoot = document.documentElement;
    const toggleButton = document.getElementById('leader-side-toggle');
    const backdrop = document.getElementById('leader-side-backdrop');
    if (!toggleButton || !backdrop) return;

    const isPhoneScreen = function () { return window.matchMedia(PHONE_MEDIA_QUERY).matches; };
    const isExpanded = function () { return !pageRoot.classList.contains(COLLAPSED_CLASS); };

    function saveChoice(expanded) {
        try { window.localStorage.setItem(STORAGE_KEY, expanded ? 'expanded' : 'collapsed'); } catch (error) { /* private mode: the choice lasts for this page only */ }
    }

    /** Keeps the button's name, the tooltip and the phone backdrop in step with the menu. */
    function showState() {
        const expanded = isExpanded();
        const buttonName = expanded ? 'Collapse the menu' : 'Expand the menu';
        toggleButton.setAttribute('aria-expanded', String(expanded));
        toggleButton.setAttribute('aria-label', buttonName);
        toggleButton.title = buttonName;
        backdrop.hidden = !(expanded && isPhoneScreen());
    }

    function setExpanded(expanded) {
        pageRoot.classList.toggle(COLLAPSED_CLASS, !expanded);
        // A phone always opens on the icon column, so only a wider screen remembers the choice
        if (!isPhoneScreen()) saveChoice(expanded);
        showState();
    }

    toggleButton.addEventListener('click', function () { setExpanded(!isExpanded()); });
    backdrop.addEventListener('click', function () { setExpanded(false); });
    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape' && isPhoneScreen() && isExpanded()) { setExpanded(false); toggleButton.focus(); }
    });
    showState();
})();
