// 每次发版修改这里的版本号
const CACHE_VERSION = 'v1.1.1';
const STATIC_CACHE_NAME = `tos-erp-static-${CACHE_VERSION}`;
const API_CACHE_NAME = `tos-erp-api-${CACHE_VERSION}`;

self.addEventListener('install', (e) => {
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.map((cacheName) => {
          // 清理旧版本的缓存
          if (cacheName !== STATIC_CACHE_NAME && cacheName !== API_CACHE_NAME) {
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

  // License 状态/机器码/激活必须实时请求，绝不使用缓存，
  // 否则试用到期后可能读到旧的“有效”状态。
  if (url.pathname.startsWith('/api/license/')) {
    return;
  }

  // 🌟 1. API 数据请求：网络优先，断网降级缓存
  if (url.pathname.startsWith('/api/')) {
    e.respondWith(
      fetch(e.request)
        .then((response) => {
          // 请求成功，将最新数据存入缓存
          if (response.ok) {
            const responseClone = response.clone();
            caches.open(API_CACHE_NAME).then((cache) => {
              cache.put(e.request, responseClone);
            });
          }
          return response;
        })
        .catch(async () => {
          // 网络断开，尝试从缓存找
          const cachedResponse = await caches.match(e.request);
          if (cachedResponse) {
            return cachedResponse;
          }
          // 没缓存就返回 503
          return new Response(JSON.stringify({ detail: "Offline: Data not cached" }), {
            status: 503,
            headers: { 'Content-Type': 'application/json' }
          });
        })
    );
    return;
  }

  // 🌟 2. 静态资源：Stale-While-Revalidate (返回缓存的同时后台更新)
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
