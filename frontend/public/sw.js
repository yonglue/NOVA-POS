// 每次发版修改这里的版本号
const CACHE_VERSION = 'v4.12.8-r4';
const STATIC_CACHE_PREFIX = 'nova-pos-static-';
const STATIC_CACHE_NAME = `${STATIC_CACHE_PREFIX}${CACHE_VERSION}`;
const LEGACY_STATIC_CACHE_PREFIX = 'tos-erp-static-';
const LEGACY_API_CACHE_PREFIX = 'tos-erp-api-';
const NAVIGATION_TIMEOUT_MS = 3500;
const PRECACHE_URLS = [
  '/',
  '/index.html',
  '/manifest.json',
  '/pwa-192x192.png',
  '/pwa-512x512.png',
  '/apple-touch-icon.png',
  '/favicon.ico',
];

// 构建时由 vite.config.js 生成，列出 dist/assets 下所有带 hash 的 JS/CSS/字体/图片。
// 首次访问时这些资源在 SW 接管页面前就已加载完，运行期缓存抓不到，必须安装时预缓存。
const BUILD_ASSETS_URL = '/sw-assets.json';

async function precacheUrls(cache, urls) {
  await Promise.allSettled(urls.map((url) => cache.add(url)));
}

async function precacheBuildAssets(cache) {
  try {
    const response = await fetch(BUILD_ASSETS_URL, { cache: 'no-store' });
    if (!response.ok) return;
    const assets = await response.json();
    if (!Array.isArray(assets)) return;
    const extraUrls = assets.filter((url) => (
      typeof url === 'string'
      && url.startsWith('/')
      && url !== '/sw.js'
      && !PRECACHE_URLS.includes(url)
    ));
    await precacheUrls(cache, extraUrls);
  } catch {
    // 资源清单不可用时仍保留首页壳缓存，不影响 SW 安装。
  }
}

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(STATIC_CACHE_NAME)
      .then(async (cache) => {
        await precacheUrls(cache, PRECACHE_URLS);
        await precacheBuildAssets(cache);
      })
      .catch(() => {})
      .then(() => self.skipWaiting()),
  );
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
  // 弱网超过 3.5 秒直接回退到已缓存页面；完全断网时同样保留离线打开能力。
  const acceptsHtml = (e.request.headers.get('accept') || '').includes('text/html');
  if (e.request.mode === 'navigate' || acceptsHtml) {
    e.respondWith((async () => {
      const cache = await caches.open(STATIC_CACHE_NAME);
      // Vite 预览/部署响应带 Vary: Origin，预缓存请求与页面实际请求的 Origin 头不同，
      // 不忽略 Vary 会导致缓存明明存在却匹配失败。
      const cached = (await cache.match(e.request, { ignoreSearch: true, ignoreVary: true }))
        || (await cache.match('/', { ignoreVary: true }))
        || (await cache.match('/index.html', { ignoreVary: true }));
      const networkPromise = fetch(e.request)
        .then((networkResponse) => {
          if (networkResponse.ok) {
            cache.put(e.request, networkResponse.clone()).catch(() => {});
          }
          return networkResponse;
        })
        .catch(() => null);
      if (!cached) {
        const response = await networkPromise;
        return response || Response.error();
      }
      const timeoutPromise = new Promise((resolve) => {
        setTimeout(() => resolve(cached), NAVIGATION_TIMEOUT_MS);
      });
      const winner = await Promise.race([networkPromise, timeoutPromise]);
      return winner || cached;
    })());
    return;
  }

  // 🌟 2. 其他静态资源：Stale-While-Revalidate (返回缓存的同时后台更新)
  e.respondWith(
    caches.open(STATIC_CACHE_NAME).then((cache) => {
      return cache.match(e.request, { ignoreVary: true }).then((cachedResponse) => {
        const fetchPromise = fetch(e.request).then((networkResponse) => {
          if (networkResponse.ok) {
            cache.put(e.request, networkResponse.clone()).catch(() => {});
          }
          return networkResponse;
        }).catch(() => null);
        return cachedResponse || fetchPromise.then((response) => response || Response.error());
      });
    })
  );
});
