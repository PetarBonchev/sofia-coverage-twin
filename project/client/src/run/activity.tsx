import { useSyncExternalStore } from "react";
import { useTranslation } from "react-i18next";
import type { JobStatus } from "./runs";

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

export function Activity() {
  const { t } = useTranslation();
  const work = useSyncExternalStore(subscribe, () => latest);
  if (!work.length) return null;
  return <div className="activity" role="status" data-testid="activity">
    {work.map(({ process, progress: p, status }) => {
      const stage = status === "queued" ? "waiting" : status === "done" ? "loading" :
        p >= .95 ? "saving" : process === "recommend" && p >= .41 ? "optimizing"
        : p >= .79 ? "finishing" : p >= .35 ? "routing" : "preparing";
      return <div key={process}>{t("work." + process, {defaultValue:t("ui.computing")})} · {t("work." + stage)}
        {status !== "queued" && <strong> {Math.round(100*p)}%</strong>}</div>;
    })}
  </div>;
}
