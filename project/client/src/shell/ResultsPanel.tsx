import { ChangeFeedback } from "../run/ChangeFeedback";
import { Activity } from "../run/activity";
// core/view/layout rule 7: the results panel and the full Results screen (kpis/logic).
import { useTranslation } from "react-i18next";
import { Glyph, GlyphButton } from "../style/glyphs";
import { Rings } from "../style/Rings";
import { useRun } from "../run/RunContext";
import { useMapView, SERVICES, type Service } from "../map/MapViewContext";
import { useKpis } from "../results/KpiContext";
import { cellOf, districtName, formatDiff, formatKpi, kpiLabel, lowestDistricts, REFERENCES, serviceKeys,
  type Cell, type KpiResult, type Reference } from "../results/kpis";
import { ErrorLine } from "../ui/parts";
import { useRecommend } from "../recommend/RecommendContext";
import { RecommendPanel } from "../recommend/RecommendViews";
import { useCompare } from "../compare/CompareContext";
import { ComparePanel } from "../compare/CompareViews";
import { ExportMenu } from "../export/ExportMenu";
import { LiveBlock } from "../live/LiveBlock";

const SERVICE_GLYPH = { ambulance: "ambulance", fire: "fire" } as const;

function useKpiText() {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const label = (key: string) => { const l = kpiLabel(key); return t(l.key, l.params); };
  return { t, lang, label };
}

function Diff({ k, cell }: { k: string; cell: Cell | undefined }) {
  const { lang } = useKpiText();
  if (!cell || cell.diff === null) return <span className="kpi-diff" />;
  const cls = cell.better === "better" ? "status-ok" : cell.better === "worse" ? "status-error" : "muted";
  return <span className={`kpi-diff ${cls}`} data-better={cell.better ?? ""}>{formatDiff(k, cell.diff, lang)}</span>;
}

function BaselinePicker() {
  const { t } = useTranslation();
  const { baseline, setBaseline } = useKpis();
  return (
    <label className="baseline-picker">
      <span className="muted">{t("results.baseline")}</span>
      <select value={baseline} onChange={(e) => setBaseline(e.target.value as Reference)}>
        {REFERENCES.map((r) => <option key={r} value={r}>{t(`results.reference.${r}`)}</option>)}
      </select>
    </label>
  );
}

function ServiceKpis({ r, svc, stale }: { r: KpiResult; svc: Service; stale: boolean }) {
  const { t, lang, label } = useKpiText();
  const k = r.kpis;
  const [head, ...rest] = serviceKeys(k, svc);
  const base = r.baseline?.kpis;
  return (
    <section className={stale ? "kpi-block kpi-stale" : "kpi-block"} data-testid={`kpis-${svc}`}>
      <div className="kpi-service"><Glyph name={SERVICE_GLYPH[svc]} /> {t(`service.${svc}`)}</div>
      <div className="kpi-headline" data-testid={`headline-${svc}`}>
        <span className="kpi-headline-label">{label(head)}</span>
        <span className="kpi-headline-value num">{formatKpi(head, k.city[svc][head], lang)}</span>
        <Diff k={head} cell={cellOf(base, "city", svc, head)} />
      </div>
      <table className="kpi-table num">
        <tbody>
          {rest.map((key) => (
            <tr key={key}>
              <th scope="row">{label(key)}</th>
              <td>{formatKpi(key, k.city[svc][key], lang)}</td>
              <td><Diff k={key} cell={cellOf(base, "city", svc, key)} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function Lowest({ r, svc }: { r: KpiResult; svc: Service }) {
  const { t, lang, label } = useKpiText();
  const head = r.kpis.headline[svc];
  const rows = lowestDistricts(r.kpis, svc);
  return (
    <section className="kpi-block">
      <h3 className="kpi-subtitle">{t("results.lowest")}</h3>
      <p className="muted kpi-note">{label(head)}</p>
      <ol className="lowest num" data-testid="lowest-districts">
        {rows.map((d) => (
          <li key={d.id}>
            <span>{districtName(r, d.id, lang, t("results.district", { id: d.id }))}</span>
            <span>{formatKpi(head, d.value, lang)}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}

function WhiteSpots({ r }: { r: KpiResult }) {
  const { lang, label } = useKpiText();
  const key = "white_spot_people";
  return (
    <section className="kpi-block">
      <table className="kpi-table num">
        <tbody>
          <tr>
            <th scope="row">{label(key)}</th>
            <td>{formatKpi(key, r.kpis.city.white_spot_people, lang)}</td>
            <td><Diff k={key} cell={cellOf(r.baseline?.kpis, "city", null, key)} /></td>
          </tr>
        </tbody>
      </table>
    </section>
  );
}

export function ResultsPanel({ onExpand, onCompare, collapsed, onToggle }: {
  onExpand: () => void; onCompare?: () => void; collapsed?: boolean; onToggle?: () => void;
}) {
  const { t } = useTranslation();
  const r = useRun();
  const { result, loading, failed } = useKpis();
  const { service } = useMapView();
  const rec = useRecommend();
  const cmp = useCompare();
  if (collapsed) return (   // layout rule 7: like the left panel, it leaves only a small tab on the screen edge
    <aside className="results results-collapsed" aria-label={t("results.title")} data-testid="results-panel">
      <button type="button" className="edge-tab edge-tab-right" aria-label={t("results.show")} title={t("results.show")} onClick={onToggle}>
        <Glyph name="chevronLeft" size={14} />
      </button>
    </aside>
  );
  return (
    <aside className="results" aria-labelledby="results-title" data-testid="results-panel">
      <header className="results-header">
        {onToggle && <GlyphButton name="chevronRight" label={t("results.hide")} onClick={onToggle} />}
        <h2 id="results-title" className="results-title">{t("results.title")}</h2>
        <span>
          <ExportMenu />
          <GlyphButton name="expand" label={t("results.expand")} onClick={onExpand} />
        </span>
      </header>
      <div className="results-body">
        <div className="feedback"><ChangeFeedback /><Activity /></div>
        {!cmp.active && !rec.result && <LiveBlock />}
        {cmp.active ? <ComparePanel onExpand={onCompare ?? onExpand} /> : rec.result ? <RecommendPanel /> : result ? (
          <div className="kpis" aria-busy={loading}>
            <ServiceKpis r={result} svc={service} stale={loading} />
            <WhiteSpots r={result} />
            <BaselinePicker />
            <Lowest r={result} svc={service} />
            {failed && <ErrorLine>{t("error.server")}</ErrorLine>}
          </div>
        ) : (
          <div className="empty" data-testid="results-empty">
            <Rings size={64} count={4} />
            <span className="muted">{t("guide.run")}</span>
            <button type="button" className="btn btn-primary" onClick={r.run} disabled={r.computing || loading}>
              {r.computing || loading ? t("ui.computing") : t("results.empty")}
            </button>
            {r.error && <ErrorLine>{t(r.error.body.message_key, { ...r.error.body.params, defaultValue: t("error.server") })}</ErrorLine>}
            {failed && <ErrorLine>{t("error.server")}</ErrorLine>}
          </div>
        )}
      </div>
      <footer className="results-footer">
        <button type="button" className={cmp.active ? "btn btn-plain on" : "btn btn-plain"} aria-pressed={cmp.active}
          onClick={() => (cmp.active ? cmp.close() : cmp.open())}><Glyph name="collapse" /> {t("results.compare")}</button>
      </footer>
    </aside>
  );
}

/** The full Results screen: both services side by side, then every district. */
export function FullResults({ onClose }: { onClose: () => void }) {
  const { t, lang, label } = useKpiText();
  const r = useRun();
  const { result, loading } = useKpis();
  const districts = result
    ? Object.keys(result.kpis.districts).sort((a, b) =>
      districtName(result, a, lang, a).localeCompare(districtName(result, b, lang, b), lang))
    : [];
  const cols = result ? SERVICES.map((svc) => [svc, result.kpis.headline[svc]] as const) : [];
  return (
    <section className="full-results" aria-labelledby="full-results-title" data-testid="full-results">
      <header className="results-header">
        <h2 id="full-results-title" className="results-title">{t("results.title")}</h2>
        <span>
          <ExportMenu />
          <GlyphButton name="close" label={t("results.close_full")} onClick={onClose} />
        </span>
      </header>
      {result ? (
        <div className="full-results-body" aria-busy={loading}>
          <div className="full-results-top">
            {SERVICES.map((svc) => <ServiceKpis key={svc} r={result} svc={svc} stale={loading} />)}
            <div>
              <WhiteSpots r={result} />
              <BaselinePicker />
            </div>
          </div>
          <h3 className="kpi-subtitle">{t("results.districts")}</h3>
          <table className={loading ? "district-table num kpi-stale" : "district-table num"} data-testid="district-table">
            <thead>
              <tr>
                <th scope="col">{t("results.district_col")}</th>
                <th scope="col">{label("people_present")}</th>
                {cols.map(([svc, key]) => <th scope="col" key={svc}>{t(`service.${svc}`)} · {label(key)}</th>)}
                {SERVICES.map((svc) => <th scope="col" key={svc}>{t(`service.${svc}`)} · {label("avg_time_s")}</th>)}
                <th scope="col">{label("white_spot_people")}</th>
              </tr>
            </thead>
            <tbody>
              {districts.map((id) => {
                const d = result.kpis.districts[id];
                const base = result.baseline?.kpis;
                return (
                  <tr key={id}>
                    <th scope="row">{districtName(result, id, lang, t("results.district", { id }))}</th>
                    <td>{formatKpi("people_present", d.people_present, lang)}</td>
                    {cols.map(([svc, key]) => (
                      <td key={svc}>{formatKpi(key, d[svc][key], lang)} <Diff k={key} cell={cellOf(base, id, svc, key)} /></td>
                    ))}
                    {SERVICES.map((svc) => <td key={svc}>{formatKpi("avg_time_s", d[svc].avg_time_s, lang)}</td>)}
                    <td>{formatKpi("white_spot_people", d.white_spot_people, lang)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="empty">
          <Rings size={96} count={5} />
          <button type="button" className="btn btn-primary" onClick={r.run} disabled={r.computing || loading}>
            {r.computing || loading ? t("ui.computing") : t("results.empty")}
          </button>
        </div>
      )}
    </section>
  );
}
