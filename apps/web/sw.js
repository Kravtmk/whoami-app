// Service worker: приложение открывается без сервера. vite.config.ts подставляет список файлов
// и версию при сборке и кладёт результат в dist/sw.js.
//
// Здесь лежат только файлы самого приложения. Ответы /api/ сюда не попадают никогда:
// личные данные хранит src/store.ts и стирает при выходе.

const CACHE = "whoami-__VERSION__";
const FILES = __FILES__;

self.addEventListener("install", (event) => {
  // addAll — всё или ничего: если сервер пропал на середине, остаётся прежняя версия
  event.waitUntil(
    caches
      .open(CACHE)
      .then((cache) => cache.addAll(FILES.map((url) => new Request(url, { cache: "reload" }))))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith("whoami-") && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;
  // сначала кэш: выключенный сервер за Cloudflare отвечает страницей ошибки, а не обрывом связи
  const wanted = request.mode === "navigate" ? "/" : url.pathname;
  event.respondWith(caches.open(CACHE).then(async (cache) => (await cache.match(wanted)) ?? fetch(request)));
});
