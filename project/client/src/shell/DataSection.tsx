// Left panel "Data": one row per data group with its age (layout rule 2,
// data-sync/data rule 6). Past the sync interval → warning colour; no badges.
import { useEffect, useState } from "react";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";

export type DataGroup = {
  group: string; source: string; fetched_at: string | null; age_s: number | null;
  interval_s: number | null; stale: boolean; last_failure: string | null;
};

const SHOWN = ["roads", "weather", "population"];

export function ageText(g: DataGroup, t: TFunction): string {
  if (g.age_s === null) return t("data.none");
  if (g.interval_s === null) return t(`data.once.${g.group}`, { defaultValue: t("data.loaded") });
  const h = Math.floor(g.age_s / 3600);
  if (h < 1) return t("data.age_fresh");
  if (h < 48) return t("data.age_hours", { count: h });
  return t("data.age_days", { count: Math.floor(g.age_s / 86400) });
}

const loadStatus = () => api<{ groups: DataGroup[] }>("GET", "/data-status");

export function DataSection({ load = loadStatus }: {
  load?: () => Promise<{ groups: DataGroup[] }>;
}) {
  const { t } = useTranslation();
  const [groups, setGroups] = useState<DataGroup[] | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let live = true;
    const get = () => load().then((r) => live && (setGroups(r.groups), setFailed(false)), () => live && setFailed(true));
    get();
    const id = setInterval(get, 5 * 60_000);
    return () => { live = false; clearInterval(id); };
  }, [load]);
  return (
    <section className="left-section left-data" aria-labelledby="data-title">
      <h2 id="data-title" className="section-title">{t("data.title")}</h2>
      <ul className="data-ages" data-testid="data-ages">
        {groups?.filter((g) => SHOWN.includes(g.group)).map((g) => (
          <li key={g.group} className="row-between">
            <span>{t(`data.group.${g.group}`)}</span>
            <span className={g.stale ? "status-warning" : "muted"}>{ageText(g, t)}</span>
          </li>
        ))}
      </ul>
      {failed && <p className="status-warning data-failed">{t("data.status_failed")}</p>}
    </section>
  );
}
