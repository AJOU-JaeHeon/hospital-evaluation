// 화면과 API는 서버에서 받는다. 캐시에는 아래 공개 정적 파일만 담는다.
const cachePrefix = 'hospital-web-static-';
const cacheName = cachePrefix + 'v34';
const assets = [
  '/static/app.css',
  '/static/home.css',
  '/static/vendor/krds/tokens.css', '/static/vendor/krds/components.css',
  '/static/vendor/krds/ico_angle.svg',
  '/static/vendor/krds/PretendardGOV-Regular.subset.woff2',
  '/static/vendor/krds/PretendardGOV-Medium.subset.woff2',
  '/static/vendor/krds/PretendardGOV-Bold.subset.woff2',
  '/static/js/common.js', '/static/js/home.js', '/static/js/find.js', '/static/js/detail.js',
  '/static/js/parents.js', '/static/js/favorites.js', '/static/js/hidden.js', '/static/js/recommend.js', '/static/js/regional.js',
  '/static/js/basemap.js', '/static/js/map.js',
  '/static/vendor/maplibre/maplibre-gl.js', '/static/vendor/maplibre/maplibre-gl.css',
  '/static/icon-192.png', '/static/icon-512.png',
];
const assetUrls = new Set(assets.map(path => self.location.origin + path));

self.addEventListener('install', event => {
  event.waitUntil(caches.open(cacheName).then(cache => cache.addAll(assets)));
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    for (const name of await caches.keys()) {
      if (name.startsWith(cachePrefix) && name !== cacheName) await caches.delete(name);
    }
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET' || !assetUrls.has(request.url)) return;
  event.respondWith(fetch(request).catch(async error => {
    const cache = await caches.open(cacheName);
    const response = await cache.match(request);
    if (response) return response;
    throw error;
  }));
});
