import { inTelegram } from "./telegram";

/** Service worker хранит файлы приложения (sw.js), чтобы оно открывалось без сервера. */
export function startAppShell(): void {
  if (!import.meta.env.PROD || inTelegram || !("serviceWorker" in navigator)) return;
  // новую версию подставляем, когда приложение свернули: недописанный текст на глазах не пропадёт
  let updated = false;
  if (navigator.serviceWorker.controller)
    navigator.serviceWorker.addEventListener("controllerchange", () => {
      updated = true;
    });
  navigator.serviceWorker
    .register("/sw.js")
    .then((registration) =>
      document.addEventListener("visibilitychange", () => {
        if (document.visibilityState === "hidden") {
          if (updated) location.reload();
        } else registration.update().catch(() => undefined); // сервер выключен — проверим в другой раз
      }),
    )
    .catch(() => undefined);
}
