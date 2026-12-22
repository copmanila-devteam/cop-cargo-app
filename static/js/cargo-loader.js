/* CarGO splash and loading screen. Runs right after the overlay in templates/partials/cargo_loader.html.
   - First page of the browser session, and the login page: full logo intro (splash), shown for at least SPLASH_MINIMUM_MS.
   - Every later page load: plain logo with an indefinite progress bar until the page has loaded.
   - Leaving the page (link click, form submit): the loader comes back while the next page loads.
   Other scripts can call window.CargoLoader.show() and window.CargoLoader.hide(). */
(function () {
  var overlay = document.getElementById('cargo-loader');
  if (!overlay) { return; }

  var SPLASH_SEEN_KEY = 'cargo-splash-seen';
  var SPLASH_MINIMUM_MS = 3200;
  var FADE_OUT_MS = 400;
  var LEAVE_DELAY_MS = 300;
  var LEAVE_GIVE_UP_MS = 8000;

  var shownAt = Date.now();
  var leaveTimer = null;
  var giveUpTimer = null;
  var hideTimer = null;

  function isFirstPageOfSession() {
    if (navigator.webdriver) { return false; } // automated browsers (e2e tests) skip the long intro
    try {
      if (sessionStorage.getItem(SPLASH_SEEN_KEY)) { return false; }
      sessionStorage.setItem(SPLASH_SEEN_KEY, '1');
      return true;
    } catch (error) {
      return false; // storage blocked: use the short loader, never repeat the long intro
    }
  }

  var isFirstPage = isFirstPageOfSession(); // always run it, so the session is marked as seen
  var isLoginPage = overlay.getAttribute('data-splash') === 'always' && !navigator.webdriver;
  var isSplash = isFirstPage || isLoginPage;
  // The reports app draws this overlay inside #root, which React empties: move the splash out so it can finish.
  if (isSplash && overlay.parentElement.id === 'root') { document.body.appendChild(overlay); }
  overlay.classList.add(isSplash ? 'cargo-loader--splash' : 'cargo-loader--loading');

  function hide() {
    clearTimeout(leaveTimer);
    clearTimeout(giveUpTimer);
    overlay.classList.add('is-hiding');
    hideTimer = setTimeout(function () { overlay.hidden = true; }, FADE_OUT_MS);
  }

  function show() {
    clearTimeout(hideTimer);
    overlay.hidden = false;
    overlay.classList.remove('is-hiding');
    overlay.classList.remove('cargo-loader--splash');
    overlay.classList.add('cargo-loader--loading');
    shownAt = Date.now();
  }

  function hideWhenReady() {
    var waitMs = isSplash ? Math.max(0, SPLASH_MINIMUM_MS - (Date.now() - shownAt)) : 0;
    setTimeout(hide, waitMs);
  }

  function showSoonThenGiveUp() {
    clearTimeout(leaveTimer);
    leaveTimer = setTimeout(function () {
      show();
      // A download or a cancelled "leave page?" question never replaces the page: do not stay stuck.
      giveUpTimer = setTimeout(hide, LEAVE_GIVE_UP_MS);
    }, LEAVE_DELAY_MS);
  }

  function isSamePageLink(link) {
    var target = new URL(link.href, location.href);
    return target.origin !== location.origin
      || (target.pathname === location.pathname && target.search === location.search);
  }

  document.addEventListener('click', function (event) {
    var link = event.target.closest && event.target.closest('a[href]');
    if (!link || event.defaultPrevented || event.button !== 0
        || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) { return; }
    if ((link.target && link.target !== '_self') || link.hasAttribute('download')
        || link.hasAttribute('data-no-loader') || !/^https?:$/.test(link.protocol)) { return; }
    if (isSamePageLink(link)) { return; }
    showSoonThenGiveUp();
  });

  document.addEventListener('submit', function (event) {
    var form = event.target;
    if (event.defaultPrevented || (form.target && form.target !== '_self')
        || form.hasAttribute('data-no-loader')) { return; }
    showSoonThenGiveUp();
  });

  // Back and forward buttons can bring a finished page back from memory with the loader still on.
  window.addEventListener('pageshow', function (event) { if (event.persisted) { hide(); } });

  if (document.readyState === 'complete') { hideWhenReady(); }
  else { window.addEventListener('load', hideWhenReady); }

  window.CargoLoader = { show: show, hide: hide };
})();
