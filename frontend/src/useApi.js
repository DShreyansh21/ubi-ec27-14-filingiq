import { useCallback, useEffect, useState } from "react";
import { get } from "./api";

// Load one GET endpoint. Pass null as the path to skip loading.
export function useApi(path) {
  const [state, setState] = useState({ path: null, data: null, error: null });
  const [version, setVersion] = useState(0);

  useEffect(() => {
    if (!path) return undefined;
    const controller = new AbortController();
    get(path, controller.signal)
      .then((data) => setState({ path, data, error: null }))
      .catch((error) => {
        if (error.name !== "AbortError") setState({ path, data: null, error });
      });
    return () => controller.abort();
  }, [path, version]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  const current = state.path === path;
  return {
    data: current ? state.data : null,
    error: current ? state.error : null,
    loading: Boolean(path) && !current,
    reload,
  };
}
