// A click answers at once (usability rule 8): show the new value now; if
// saving fails, go back and keep an error to show where it happened.
import { useCallback, useRef, useState } from "react";

export function useOptimistic<T>(initial: T, save: (v: T) => Promise<void>) {
  const [value, setValue] = useState(initial);
  const [error, setError] = useState<unknown>(null);
  const committed = useRef(initial);
  const choose = useCallback(async (v: T) => {
    setError(null);
    setValue(v);
    try {
      await save(v);
      committed.current = v;
    } catch (e) {
      setValue(committed.current);
      setError(e);
    }
  }, [save]);
  return { value, choose, error };
}
