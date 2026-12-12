// The data version every job runs on when it is pinned (export/logic rule 4: an opened link keeps its data
// version); otherwise the server uses the newest. Kept outside React so the job calls can read it.
type Listener = (v: string | null) => void;
let pinned: string | null = null;
const listeners = new Set<Listener>();

export const pinnedVersion = () => pinned;
export function pinVersion(v: string | null) {
  pinned = v;
  for (const l of listeners) l(v);
}
export function onPinned(l: Listener): () => void {
  listeners.add(l);
  return () => { listeners.delete(l); };
}

/** Job inputs with the pinned version, unless they name one themselves. */
export function withPinned(inputs: Record<string, unknown>): Record<string, unknown> {
  return pinned && !("data_version" in inputs) ? { ...inputs, data_version: pinned } : inputs;
}
