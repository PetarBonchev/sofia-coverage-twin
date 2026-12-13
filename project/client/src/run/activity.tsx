import { useSyncExternalStore } from "react";
import { useTranslation } from "react-i18next";
import type { JobStatus } from "./runs";

// What is loading, on the map (core/view/usability rule 2): every server job with its step and progress, and
// every other request or map load that takes longer than a moment, by name.

type Work = { process: string; progress: number; status: JobStatus["status"] };
const active = new Map<string, Work>();
const listeners = new Set<() => void>();
let latest: Work[] = [];
function publish() {
  latest = Array.from(active.values()).reverse();
  listeners.forEach(fn => fn());
}
function subscribe(fn: () => void) {
  listeners.add(fn);
  return () => { listeners.delete(fn); };
}

export function begin(process: string) {
  const work: Work = { process, status: "queued", progress: 0 };
  active.delete(process);
  active.set(process, work);
  publish();
  return (job?: JobStatus) => {
    if (active.get(process) !== work) return;
    if (!job) active.delete(process);
    else Object.assign(work, job);
    publish();
  };
}

/** Work with no progress of its own (a request, the map's tiles): shown only once it takes longer than `after` ms. */
export function track<T>(process: string, p: Promise<T>, after = 300): Promise<T> {
  let end: ((job?: JobStatus) => void) | null = null;
  let done = false;
  const timer = window.setTimeout(() => {
    if (done) return;
    end = begin(process);
    end({ status: "running", progress: -1 } as JobStatus);
  }, after);
  p.finally(() => { done = true; window.clearTimeout(timer); end?.(); }).catch(() => {});
  return p;
}

/** Start and end work by hand (the map's tile loading); `start` while running does nothing. */
export function busy(process: string, after = 300) {
  let finish: (() => void) | null = null;
  return {
    start() {
      if (finish) return;
      let resolve!: () => void;
      track(process, new Promise<void>((r) => { resolve = r; }), after);
      finish = resolve;
    },
    stop() { finish?.(); finish = null; },
  };
}

export function Activity() {
  const { t } = useTranslation();
  const work = useSyncExternalStore(subscribe, () => latest);
  if (!work.length) return null;
  const known = work.filter(w => w.progress >= 0);
  const progress = known.reduce((sum, w) => sum + w.progress, 0) / (known.length || 1);
  return <div className="activity" role="status" data-testid="activity">
    <div className="progress-line" role="progressbar" aria-label={t("ui.computing")} data-testid="progress-line"
      aria-valuenow={known.length ? Math.round(100 * progress) : undefined}>
      <div style={{ width: known.length ? Math.max(2, 100 * progress) + "%" : "100%" }} />
    </div>
    {work.map(({ process, progress: p, status }) => {
      if (p < 0) return <div key={process}>{t("work." + process)}…</div>;   // no progress: just its name
      const stage = status === "queued" ? "waiting" : status === "done" ? "loading" :
        p >= .95 ? "saving" : process === "recommend" && p >= .41 ? "optimizing"
        : p >= .79 ? "finishing" : p >= .35 ? "routing" : "preparing";
      return <div key={process}>{t("work." + process, {defaultValue:t("ui.computing")})} · {t("work." + stage)}
        {status !== "queued" && <strong> {Math.round(100*p)}%</strong>}</div>;
    })}
  </div>;
}
