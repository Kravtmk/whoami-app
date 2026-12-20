import { useCallback, useEffect, useState } from "react";
import { ApiError } from "./api";

/** Загрузка данных с повтором по reload(). Ошибка — текстом, без исключений. */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  // deps передаёт вызывающий: fn пересоздаётся каждый рендер
  const run = useCallback(fn, deps);

  const reload = useCallback(async () => {
    setLoading(true);
    try {
      setData(await run());
      setError("");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
  }, [run]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { data, setData, error, loading, reload };
}

export function errorText(e: unknown): string {
  return e instanceof ApiError ? e.message : "Нет связи с сервером";
}
