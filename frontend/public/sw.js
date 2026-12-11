// 每次发版修改这里的版本号
const CACHE_VERSION = 'v4.12.4-mirror1';
const STATIC_CACHE_PREFIX = 'nova-pos-static-';
const STATIC_CACHE_NAME = `${STATIC_CACHE_PREFIX}${CACHE_VERSION}`;
const LEGACY_STATIC_CACHE_PREFIX = 'tos-erp-static-';
const LEGACY_API_CACHE_PREFIX = 'tos-erp-api-';

self.addEventListener('install', (e) => {
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.map((cacheName) => {
          // API 缓存不再使用：退出/换账号时不能把上一账号的成本与利润留在设备上。
          if (cacheName.startsWith(LEGACY_API_CACHE_PREFIX)) {
            return caches.delete(cacheName);
          }
          // 清理旧品牌静态缓存和旧版本缓存
          if (cacheName.startsWith(LEGACY_STATIC_CACHE_PREFIX)) {
            return caches.delete(cacheName);
          }
          if (cacheName.startsWith(STATIC_CACHE_PREFIX) && cacheName !== STATIC_CACHE_NAME) {
            return caches.delete(cacheName);
          }
        })
      );
    }).then(() => clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);

  // 非 GET 请求（比如新增、修改、删除）不走缓存
  if (e.request.method !== 'GET') {
    return;
  }

  // API 一律直连网络，不使用 Cache Storage：
  // 共享设备换账号后，离线缓存可能把上一账号的成本/利润/客户数据返回给下一个人。
  if (url.pathname.startsWith('/api/')) {
    return;
  }

  // 页面导航优先走网络，避免旧 index.html 一直引用已删除的旧 assets。
  // 断网时再回退到缓存，保留离线打开能力。
  const acceptsHtml = (e.request.headers.get('accept') || '').includes('text/html');
  if (e.request.mode === 'navigate' || acceptsHtml) {
    e.respondWith(
      fetch(e.request)
        .then((networkResponse) => {
          if (networkResponse.ok) {
            const copy = networkResponse.clone();
            caches.open(STATIC_CACHE_NAME).then((cache) => cache.put(e.request, copy));
          }
          return networkResponse;
        })
        .catch(() => caches.match(e.request).then((cached) => cached || Response.error())),
    );
    return;
  }

  // 🌟 2. 其他静态资源：Stale-While-Revalidate (返回缓存的同时后台更新)
  e.respondWith(
    caches.open(STATIC_CACHE_NAME).then((cache) => {
      return cache.match(e.request).then((cachedResponse) => {
        const fetchPromise = fetch(e.request).then((networkResponse) => {
          if (networkResponse.ok) {
            cache.put(e.request, networkResponse.clone());
          }
          return networkResponse;
        }).catch(() => {
          // 网络失败，静默
        });
        return cachedResponse || fetchPromise;
      });
    })
  );
});
