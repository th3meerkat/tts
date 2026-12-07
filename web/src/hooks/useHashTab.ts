import { useCallback, useEffect, useState } from "react";

/** Reads the tab id from location.hash. */
function readHash(): string {
  return decodeURIComponent(window.location.hash.replace(/^#/, ""));
}

/** Keeps the selected tab id in location.hash, falling back to `fallbackId` for unknown ids. */
export function useHashTab(ids: readonly string[], fallbackId: string): [string, (id: string) => void] {
  const [hash, setHash] = useState(readHash);

  useEffect(() => {
    const onChange = () => setHash(readHash());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  const select = useCallback((id: string) => {
    window.location.hash = encodeURIComponent(id);
    setHash(id);
  }, []);

  return [ids.includes(hash) ? hash : fallbackId, select];
}
