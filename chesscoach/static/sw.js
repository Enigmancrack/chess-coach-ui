/* Chess Coach service worker: offline app shell, never caches game state. */
const VERSION = 'coach-1.7.0';
const TTS_CACHE = 'coach-tts-v1';
const SHELL = [
  './',
  './index.html',
  './style.css',
  './motion.js',
  './annotations.js',
  './app.js',
  './manifest.webmanifest',
  './tts/manifest.json',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './vendor/chesscom/boards/brown.png',
  './vendor/chesscom/pieces/classic/wn.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(VERSION)
      .then((cache) => cache.addAll(SHELL))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys
          .filter((key) => key.startsWith('coach-') && key !== VERSION && key !== TTS_CACHE)
          .map((key) => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) return; // live data must stay fresh

  if (url.pathname.includes('/tts/')) {
    event.respondWith(
      caches.open(TTS_CACHE).then((cache) =>
        cache.match(request).then((cached) => {
          if (cached) return cached;
          return fetch(request).then((response) => {
            if (response.ok) cache.put(request, response.clone());
            return response;
          });
        })
      )
    );
    return;
  }

  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((response) => {
          const copy = response.clone();
          caches.open(VERSION).then((cache) => cache.put('./index.html', copy));
          return response;
        })
        .catch(() => caches.match('./index.html'))
    );
    return;
  }

  // App shell: network-first so a new release shows up on the first reload
  // instead of being masked by the previous cache; cached copy is the offline
  // fallback (and is refreshed on every successful fetch).
  event.respondWith(
    fetch(request)
      .then((response) => {
        if (response.ok) {
          const copy = response.clone();
          caches.open(VERSION).then((cache) => cache.put(request, copy));
        }
        return response;
      })
      .catch(() => caches.match(request).then((cached) => cached || Response.error()))
  );
});
