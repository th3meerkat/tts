import { useCallback, useEffect, useState } from "react";

interface ApiList<T> {
  items: T[] | null;
  error: unknown;
  reload: () => Promise<void>;
}

/** Loads a list from the API on mount and exposes a reload function. */
export function useApiList<T>(load: () => Promise<T[]>): ApiList<T> {
  const [items, setItems] = useState<T[] | null>(null);
  const [error, setError] = useState<unknown>(null);

  const reload = useCallback(async () => {
    try {
      setItems(await load());
      setError(null);
    } catch (caught) {
      setError(caught);
    }
  }, [load]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { items, error, reload };
}
