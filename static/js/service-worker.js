/*
 * CarGO service worker (1.24.41). It makes CarGO installable and lets it open with no connection.
 *
 * - Files of the site (/static/): kept on the device, refreshed in the background.
 * - Pages: always asked from the server first. A page that loaded is kept, and shown again only when the
 *   server cannot be reached. A page never seen before shows the "No internet connection" page instead.
 * - Signing out or opening the sign-in page erases every kept page, so the next person on the same
 *   phone never sees them.
 * - Saving, approving and other changes always need a connection. Nothing is queued.
 */
// v3 (1.24.62): drops the old user guide files (every role, steps.json) that v2 kept on devices.
const STATIC_CACHE = 'cargo-static-v3';
const PAGE_CACHE = 'cargo-pages-v3';
const GUIDE_CACHE = 'cargo-guide-v2';
const OFFLINE_URL = '/offline/';
const ALWAYS_KEPT = [OFFLINE_URL, '/static/img/cargo_logo.png'];
const PATHS_THAT_END_A_SESSION = ['/login', '/logout'];
// Pages that carry a one-time link or belong to people without an account are never kept.
const PATHS_NEVER_KEPT = ['/reset', '/password', '/invite', '/admin'];
// Bootstrap, jQuery, DataTables and the fonts come from these sites; without them a kept page has no layout.
const LIBRARY_HOSTS = ['cdn.jsdelivr.net', 'cdn.datatables.net', 'code.jquery.com', 'unpkg.com', 'cdnjs.cloudflare.com', 'fonts.googleapis.com', 'fonts.gstatic.com'];

self.addEventListener('install', event => {
    event.waitUntil(caches.open(STATIC_CACHE).then(cache => cache.addAll(ALWAYS_KEPT)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', event => {
    const currentCaches = [STATIC_CACHE, PAGE_CACHE, GUIDE_CACHE];
    event.waitUntil(
        caches.keys()
            .then(names => Promise.all(names.filter(name => !currentCaches.includes(name)).map(name => caches.delete(name))))
            .then(() => self.clients.claim())
    );
});

function pathIsUnder(url, paths) {
    return paths.some(path => url.pathname === path || url.pathname.startsWith(path + '/') || url.pathname.startsWith(path + '-') || url.pathname.startsWith(path + '_'));
}

function endsASession(url) {
    return pathIsUnder(url, PATHS_THAT_END_A_SESSION);
}

/** A page: server first. Keep a copy of what loaded; without a connection show the kept copy, else the offline page. */
async function pageFromServerFirst(request) {
    const url = new URL(request.url);
    try {
        const response = await fetch(request);
        if (endsASession(url) || endsASession(new URL(response.url))) {
            await caches.delete(PAGE_CACHE);
            // The saved guide holds the signed-in person's role steps: the next person must not see them.
            await caches.delete(GUIDE_CACHE);
        } else if (request.method === 'GET' && response.ok && response.type === 'basic' && !pathIsUnder(url, PATHS_NEVER_KEPT)) {
            const pages = await caches.open(PAGE_CACHE);
            await pages.put(request, response.clone());
        }
        return response;
    } catch (connectionError) {
        const keptPage = request.method === 'GET' ? (await caches.match(request, {cacheName: PAGE_CACHE}) || await caches.match(request, {cacheName: GUIDE_CACHE})) : undefined;
        return keptPage || caches.match(OFFLINE_URL, {cacheName: STATIC_CACHE});
    }
}

/** A file of the site: the kept copy at once when there is one, and a fresh copy fetched for next time. */
async function staticFileKeptFirst(request) {
    const files = await caches.open(STATIC_CACHE);
    const keptFile = await files.match(request);
    const freshFile = fetch(request).then(response => {
        if (response.ok || response.type === 'opaque') files.put(request, response.clone());
        return response;
    });
    if (keptFile) { freshFile.catch(() => {}); return keptFile; }
    return freshFile;
}

/** The user guide: server first; without a connection, the copy saved with "Save guide for offline use". */
async function guideFileServerFirst(request) {
    try {
        return await fetch(request);
    } catch (connectionError) {
        const savedFile = await caches.match(request, {cacheName: GUIDE_CACHE});
        if (savedFile) return savedFile;
        throw connectionError;
    }
}

self.addEventListener('fetch', event => {
    const request = event.request;
    const url = new URL(request.url);
    const isGuideFile = url.origin === self.location.origin && pathIsUnder(url, ['/user-guide']);
    if (request.method === 'GET' && isGuideFile && request.mode !== 'navigate') { event.respondWith(guideFileServerFirst(request)); return; }
    if (request.mode === 'navigate') { event.respondWith(pageFromServerFirst(request)); return; }
    const isSiteFile = url.origin === self.location.origin && url.pathname.startsWith('/static/');
    if (request.method === 'GET' && (isSiteFile || LIBRARY_HOSTS.includes(url.hostname))) {
        event.respondWith(staticFileKeptFirst(request));
    }
    // Everything else (data, forms, uploads) goes straight to the server as usual.
});
