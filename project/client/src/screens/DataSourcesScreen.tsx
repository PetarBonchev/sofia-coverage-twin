// Data sources: sync status and age per source (data-sync/data rules 6-7),
// kept versions (rules 3-4) and the station check (core/data/stations rule 4).
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import { Rings } from "../style/Rings";
import { ErrorLine, Status } from "../ui/parts";
import { ageText } from "../shell/DataSection";
import type { StationsInfo } from "./SettingsScreen";

export type SourceRow = {
  source: string; how: string; interval_s: number | null; fetched_at: string | null; age_s: number | null;
  stale: boolean; status: "ok" | "failed" | "never" | "in_repo"; last_failure: string | null; error: string | null;
};
type Sources = { sources: SourceRow[]; versions: { id: string; saved_scenarios: number }[]; keep_weeks: number };

export function DataSourcesScreen({ loadSources = defaultSources, loadStations = defaultStations }: {
  loadSources?: () => Promise<Sources>; loadStations?: () => Promise<StationsInfo>;
}) {
  const { t } = useTranslation();
  const [src, setSrc] = useState<Sources | null>(null);
  const [st, setSt] = useState<StationsInfo | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    loadSources().then(setSrc, () => setFailed(true));
    loadStations().then(setSt, () => setFailed(true));
  }, [loadSources, loadStations]);

  const interval = (r: SourceRow) =>
    r.interval_s === null ? t("sources.once") : r.interval_s >= 86400
      ? t("sources.every_days", { count: r.interval_s / 86400 }) : t("sources.every_hours", { count: r.interval_s / 3600 });

  return (
    <section className="screen" aria-labelledby="sources-title" data-testid="data-sources">
      <header className="screen-header"><h2 id="sources-title">{t("nav.data_sources")}</h2></header>
      <div className="screen-body">
        {failed && <ErrorLine>{t("sources.load_failed")}</ErrorLine>}
        {!src && !failed && <Rings size={48} />}
        {src && (
          <table className="table" data-testid="sources-table">
            <thead><tr>
              <th>{t("sources.source")}</th><th>{t("sources.how")}</th><th>{t("sources.how_often")}</th>
              <th>{t("sources.age")}</th><th>{t("sources.status")}</th>
            </tr></thead>
            <tbody>
              {src.sources.map((r) => (
                <tr key={r.source}>
                  <td>{t(`sources.name.${r.source}`)}</td>
                  <td className="muted">{t(`sources.via.${r.how}`)}</td>
                  <td className="muted">{interval(r)}</td>
                  <td className={r.stale ? "status-warning" : undefined}>
                    {r.age_s === null ? "—" : ageText({ group: "", source: r.source, fetched_at: r.fetched_at, age_s: r.age_s,
                      interval_s: r.interval_s ?? 1, stale: r.stale, last_failure: r.last_failure }, t)}
                  </td>
                  <td>
                    {r.status === "ok" && <Status kind="ok">{t("sources.ok")}</Status>}
                    {r.status === "failed" && <Status kind="error">{t("sources.failed", { error: r.error ?? "" })}</Status>}
                    {r.status === "never" && <Status kind="plain">{t("sources.never")}</Status>}
                    {r.status === "in_repo" && <Status kind="plain">{t("sources.in_repo")}</Status>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {src && (
          <>
            <h3 className="section-title">{t("sources.versions", { count: src.keep_weeks })}</h3>
            <ul className="plain-list" data-testid="versions">
              {src.versions.map((v) => (
                <li key={v.id}><span className="mono">{v.id}</span>
                  {v.saved_scenarios > 0 && <span className="muted"> · {t("sources.kept_for", { count: v.saved_scenarios })}</span>}
                </li>
              ))}
            </ul>
          </>
        )}
        {st && (
          <>
            <h3 className="section-title">{t("sources.station_check")}</h3>
            {st.differences.length === 0
              ? <p><Status kind="ok">{t("sources.no_differences")}</Status></p>
              : <ul className="plain-list" data-testid="station-differences">
                  {st.differences.map((d, i) => (
                    <li key={i}>
                      <Status kind="warning">{t(`sources.diff.${d.kind}`)}</Status>{" "}
                      {t(`service.${d.service}`)} · {d.osm_name ?? st.stations.find((s) => s.id === d.station_id)?.name ?? d.station_id}
                    </li>
                  ))}
                </ul>}
          </>
        )}
      </div>
    </section>
  );
}

const defaultSources = () => api<Sources>("GET", "/data-sources");
const defaultStations = () => api<StationsInfo>("GET", "/stations");
