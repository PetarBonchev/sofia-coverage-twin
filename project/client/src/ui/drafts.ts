// Typed text is kept when the user leaves a screen or closes a panel, until
// it is saved or the app is closed (usability rule 9): an in-memory store.
import { useCallback, useSyncExternalStore } from "react";

const drafts = new Map<string, string>();
const listeners = new Set<() => void>();

export const draftStore = {
  get: (key: string) => drafts.get(key),
  set(key: string, value: string) { drafts.set(key, value); listeners.forEach((l) => l()); },
  clear(key: string) { drafts.delete(key); listeners.forEach((l) => l()); },
  subscribe(l: () => void) { listeners.add(l); return () => { listeners.delete(l); }; },
};

/** Like useState for typed text, but it outlives the component. Call `saved()` once it is stored. */
export function useDraft(key: string, initial = ""): [string, (v: string) => void, () => void] {
  const value = useSyncExternalStore(draftStore.subscribe, () => draftStore.get(key) ?? initial);
  const set = useCallback((v: string) => draftStore.set(key, v), [key]);
  const saved = useCallback(() => draftStore.clear(key), [key]);
  return [value, set, saved];
}
