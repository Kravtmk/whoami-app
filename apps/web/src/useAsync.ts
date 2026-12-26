import { useCallback, useEffect, useState } from "react";
import { ApiError, isOffline } from "./api";
import { useI18n, type Dict } from "./i18n";

/** Загрузка данных с повтором по reload() и при смене языка. Ошибка — текстом, без исключений. */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]) {
  const { t, lang } = useI18n();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  // deps передаёт вызывающий: fn пересоздаётся каждый рендер
  const run = useCallback(fn, [...deps, lang]);

  const reload = useCallback(async () => {
    setLoading(true);
    try {
      setData(await run());
      setError(null);
    } catch (e) {
      setError(e);
    } finally {
      setLoading(false);
    }
  }, [run]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { data, setData, error: error ? errorText(t, error) : "", loading, reload };
}

export function errorText(t: Dict, e: unknown): string {
  if (!(e instanceof ApiError) || isOffline(e)) return t.noConnection;
  if (!e.message) return t.errorStatus(e.status);
  return e.field ? `${t.fields[e.field] ?? e.field}: ${e.message}` : e.message;
}
