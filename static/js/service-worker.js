/*
 * CarGO service worker (1.24.38). It makes CarGO installable and shows a friendly page when there is no connection.
 * It never stores pages or data: every page is always fetched fresh from the server, so nobody sees old trips or
 * another person's page. Only the offline page and the logo are kept.
 */
const CACHE_NAME = 'cargo-offline-v1';
const OFFLINE_URL = '/offline/';
const KEPT_FILES = [OFFLINE_URL, '/static/img/cargo_logo.png'];

self.addEventListener('install', event => {
    event.waitUntil(caches.open(CACHE_NAME).then(cache => cache.addAll(KEPT_FILES)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', event => {
    event.waitUntil(
        caches.keys()
            .then(names => Promise.all(names.filter(name => name !== CACHE_NAME).map(name => caches.delete(name))))
            .then(() => self.clients.claim())
    );
});

self.addEventListener('fetch', event => {
    // Only opening a page is handled; everything else (data, files, forms) goes straight to the server as usual.
    if (event.request.mode !== 'navigate') return;
    event.respondWith(fetch(event.request).catch(() => caches.match(OFFLINE_URL)));
});
