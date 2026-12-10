/* NOVA CINEMA — app shell + bounded stale-while-revalidate cache for public catalogue JSON */
const VERSION = "nova-v1.2.2";
const API_CACHE = "nova-api-v1";
const API_RULES = {
  home: [180, 900], categories: [21600, 86400], posts: [90, 900], search: [90, 900],
  detail: [600, 21600], episodes: [600, 21600], "myseed-categories": [21600, 86400],
  "myseed-list": [120, 1800], "myseed-search": [90, 900], "myseed-series": [600, 21600],
};
const API_MAX_ENTRIES = 120;
const SHELL = [
  "/",
  "/assets/css/main.css?v=nova-player-controls-20261208",
  "/assets/js/main.js?v=nova-player-controls-20261208",
  "/assets/img/logo.svg",
  "/assets/img/favicon.svg",
  "/assets/img/hero-cover.svg",
  "/assets/img/no-poster.svg",
  "/assets/img/brand-poster.svg",
  "/assets/img/og-cover.jpg",
  "/manifest.webmanifest",
];

function cacheAge(response) {
  const stamped = Number(response.headers.get("x-nova-cached-at"));
  return stamped > 0 ? Math.max(0, (Date.now() - stamped) / 1000) : Infinity;
}

async function trimApiCache(cache) {
  const keys = await cache.keys();
  const now = Date.now();
  const entries = [];
  for (const request of keys) {
    const response = await cache.match(request);
    const stamped = Number(response && response.headers.get("x-nova-cached-at"));
    if (!stamped || now - stamped > 7 * 86400000) await cache.delete(request);
    else entries.push([request, stamped]);
  }
  entries.sort((a, b) => a[1] - b[1]);
  for (const [request] of entries.slice(0, Math.max(0, entries.length - API_MAX_ENTRIES))) {
    await cache.delete(request);
  }
}

async function fetchAndCacheApi(request, cache) {
  const response = await fetch(request);
  const type = response.headers.get("content-type") || "";
  if (response.ok && type.includes("application/json")) {
    const headers = new Headers(response.headers);
    headers.set("x-nova-cached-at", String(Date.now()));
    const stamped = new Response(await response.clone().arrayBuffer(), {
      status: response.status, statusText: response.statusText, headers,
    });
    await cache.put(request, stamped);
    await trimApiCache(cache);
  }
  return response;
}

async function staleWhileRevalidateApi(request, route) {
  const [freshFor, staleFor] = API_RULES[route];
  const cache = await caches.open(API_CACHE);
  const cached = await cache.match(request);
  const age = cached ? cacheAge(cached) : Infinity;
  if (cached && age <= staleFor) {
    if (age > freshFor) fetchAndCacheApi(request, cache).catch(() => {});
    return cached;
  }
  try {
    return await fetchAndCacheApi(request, cache);
  } catch (error) {
    if (cached && age <= staleFor * 4) return cached;
    throw error;
  }
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(VERSION).then((cache) => cache.addAll(SHELL)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys
      .filter((key) => key.startsWith("nova-v") || key.startsWith("nova-api-")
        ? key !== VERSION && key !== API_CACHE : false)
      .map((key) => caches.delete(key))))
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== location.origin) return;
  if (url.pathname.startsWith("/api/") || url.searchParams.has("route")) {
    const route = url.searchParams.get("route") || "home";
    if (API_RULES[route] && !["stream", "proxy", "image", "myseed-proxy", "myseed-resolve"].includes(route)) {
      event.respondWith(staleWhileRevalidateApi(request, route));
    }
    return;
  }

  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request)
        .then((res) => {
          const copy = res.clone();
          caches.open(VERSION).then((cache) => cache.put("/", copy)).catch(() => {});
          return res;
        })
        .catch(() => caches.match("/"))
    );
    return;
  }

  event.respondWith(
    caches.match(request).then((cached) => {
      const network = fetch(request)
        .then((res) => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(VERSION).then((cache) => cache.put(request, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() => cached);
      return cached || network;
    })
  );
});
