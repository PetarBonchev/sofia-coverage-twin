// Recommend on screen (recommend/logic): the request form above the action bar, the chosen points and their
// real spots on the map, and the answer with its explanation in the results panel.
import { useEffect } from "react";
import { createPortal } from "react-dom";
import type { GeoJSONSource } from "maplibre-gl";
import { colors } from "../style/tokens";
import { useTranslation } from "react-i18next";
import { Glyph, GlyphButton } from "../style/glyphs";
import { useMap, whenReady } from "../map/MapContext";
import { useMarkers } from "../map/markers";
import { useFocus } from "../map/FocusContext";
import { SERVICES, type Service } from "../map/MapViewContext";
import { cellOf, formatDiff, formatKpi, kpiLabel } from "../results/kpis";
import { useStations } from "../scenario/StationsContext";
import { ErrorLine } from "../ui/parts";
import { largeNumber, percent } from "../ui/format";
import { useRecommend } from "./RecommendContext";
import { CREWS_MAX, K_MAX, MODES, clampCrews, clampK, spotLabel, stationLabel, textParams, type RecResult } from "./recommend";

function Stepper({ label, value, min, max, onChange }: { label: string; value: number; min: number; max: number; onChange: (n: number) => void }) {
  const { t } = useTranslation();
  return (
    <div className="stepper" role="group" aria-label={label}>
      <span className="muted">{label}</span>
      <button type="button" className="btn" aria-label={t("recommend.less", { what: label })} disabled={value <= min} onClick={() => onChange(value - 1)}>−</button>
      <output className="num">{value}</output>
      <button type="button" className="btn" aria-label={t("recommend.more", { what: label })} disabled={value >= max} onClick={() => onChange(value + 1)}>+</button>
    </div>
  );
}

/** The request: service, mode, how many, crews; then the progress while it computes. */
export function RecommendForm() {
  const { t } = useTranslation();
  const r = useRecommend();
  if (!r.formOpen) return null;
  const busy = r.status === "queued" || r.status === "running";
  const f = r.form;
  return (
    <div className="station-editor box recommend-form" role="dialog" aria-label={t("recommend.title")} data-testid="recommend-form">
      <div className="segmented" role="group" aria-label={t("recommend.service")}>
        {SERVICES.map((s: Service) => (
          <button key={s} type="button" className={f.service === s ? "on" : ""} aria-pressed={f.service === s} disabled={busy}
            onClick={() => r.setForm({ service: s })}><Glyph name={s} size={12} /> {t(`service.${s}`)}</button>
        ))}
      </div>
      <label className="baseline-picker">
        <span className="muted">{t("recommend.mode")}</span>
        <select value={f.mode} disabled={busy} onChange={(e) => r.setForm({ mode: e.target.value as typeof f.mode })}>
          {MODES.map((m) => <option key={m} value={m}>{t(`recommend.modes.${m}`)}</option>)}
        </select>
      </label>
      {f.mode !== "redesign" && (
        <Stepper label={t(f.mode === "add" ? "recommend.k_add" : "recommend.k_move")} value={f.k} min={1} max={K_MAX}
          onChange={(n) => r.setForm({ k: clampK(n) })} />
      )}
      {f.mode === "add" && (
        <Stepper label={t("recommend.crews")} value={f.new_crews} min={1} max={CREWS_MAX} onChange={(n) => r.setForm({ new_crews: clampCrews(n) })} />
      )}
      {busy ? (
        <>
          <span className="muted num" role="status" data-testid="recommend-progress">{t("recommend.computing", { percent: Math.round(r.progress * 100) })}</span>
          <button type="button" className="btn" onClick={r.stop}>{t("ui.cancel")}</button>
        </>
      ) : (
        <>
          <button type="button" className="btn btn-primary" onClick={r.run}>{t("recommend.run")}</button>
          <button type="button" className="btn" onClick={r.closeForm}>{t("ui.cancel")}</button>
        </>
      )}
      <p className="muted recommend-hint">{t(`recommend.hints.${f.mode}`)}</p>
      {r.error && <ErrorLine>{t(r.error.body.message_key, { ...r.error.body.params, defaultValue: t("error.server") })}</ErrorLine>}
    </div>
  );
}

type FC = { type: "FeatureCollection"; features: { type: "Feature"; properties: Record<string, unknown>; geometry: { type: "LineString"; coordinates: [number, number][] } }[] };

/** The chosen ideal points (1, 2, …) and their real spots (1a, 1b, … best first), joined by a dashed line. */
export function RecommendLayer() {
  const map = useMap();
  const { t, i18n } = useTranslation();
  const r = useRecommend();
  const res = r.result;
  const items = res ? res.stations.flatMap((s, i) => [{ key: `p${i}`, at: s.location },
    ...(s.spots ?? []).map((q, j) => ({ key: `s${i}-${j}`, at: q.location }))]) : [];
  const markers = useMarkers(map, items, "recommend-marker-host");
  useEffect(() => {
    if (!map) return;
    whenReady(map, () => {
      if (!map.getSource("recommend-links")) {
        map.addSource("recommend-links", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
        map.addLayer({ id: "recommend-links", type: "line", source: "recommend-links",
          paint: { "line-color": colors.accent, "line-width": 1.5, "line-dasharray": [2, 2] } });
      }
      const data: FC = { type: "FeatureCollection", features: res ? res.stations.flatMap((s) => (s.spots ?? []).map((q) => ({
        type: "Feature" as const, properties: {}, geometry: { type: "LineString" as const, coordinates: [s.location, q.location] } }))) : [] };
      (map.getSource("recommend-links") as GeoJSONSource).setData(data as never);
    });
  }, [map, res]);
  if (!res) return null;
  const lang = i18n.language;
  return (
    <>
      {res.stations.map((s, i) => {
        const el = markers.get(`p${i}`)?.el;
        return el ? createPortal(
          <button type="button" className={r.selected === i ? "recommend-point selected" : "recommend-point"} data-recommend={i} title={t("recommend.point", { n: stationLabel(i) })}
            aria-label={t("recommend.point", { n: stationLabel(i) })} aria-pressed={r.selected === i}
            onClick={(e) => { e.stopPropagation(); r.select(r.selected === i ? null : i); }}>{stationLabel(i)}</button>, el, `p${i}`) : null;
      })}
      {res.stations.flatMap((s, i) => (s.spots ?? []).map((q, j) => {
        const el = markers.get(`s${i}-${j}`)?.el;
        return el ? createPortal(
          <span className={j === 0 ? "recommend-spot best" : "recommend-spot"} data-spot={spotLabel(i, j)}
            title={`${t(`recommend.spot_kind.${q.kind}`)} · ${t("recommend.away", { m: largeNumber(q.distance_m, lang === "bg" ? "bg" : "en") })}`}>{spotLabel(i, j)}</span>, el, `s${i}-${j}`) : null;
      }))}
    </>
  );
}

function useLabel() {
  const { t } = useTranslation();
  return (key: string) => { const l = kpiLabel(key); return t(l.key, l.params); };
}

function BeforeAfter({ r }: { r: RecResult }) {
  const { t, i18n } = useTranslation();
  const label = useLabel();
  const lang = i18n.language;
  const keys = [r.headline, "white_spot_people"];
  return (
    <table className="kpi-table num recommend-before-after" data-testid="recommend-before-after">
      <thead>
        <tr><th />{[t("recommend.now"), t("recommend.at_ideal"), ...(r.after_spots ? [t("recommend.at_spots")] : [])].map((h) => <th key={h} scope="col">{h}</th>)}</tr>
      </thead>
      <tbody>
        {keys.map((k) => (
          <tr key={k}>
            <th scope="row">{label(k)}</th>
            <td>{formatKpi(k, r.before[k], lang)}</td>
            <td>{formatKpi(k, r.after[k], lang)}</td>
            {r.after_spots && <td>{formatKpi(k, r.after_spots[k], lang)}</td>}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Rule 9: every KPI of the service before, after and the difference, for the city. */
function AllKpis({ r }: { r: RecResult }) {
  const { t, i18n } = useTranslation();
  const label = useLabel();
  const lang = i18n.language;
  const svc = r.kpis.city[r.service] as Record<string, unknown> | undefined;
  const keys = svc ? Object.keys(svc) : [];
  return (
    <details className="recommend-all">
      <summary>{t("recommend.all_kpis")}</summary>
      <table className="kpi-table num">
        <tbody>
          {[...keys.map((k) => [k, cellOf(r.kpis, "city", r.service, k)] as const),
            ["white_spot_people", cellOf(r.kpis, "city", null, "white_spot_people")] as const].map(([k, c]) => c && (
            <tr key={k}>
              <th scope="row">{label(k)}</th>
              <td>{formatKpi(k, c.a, lang)}</td>
              <td className={c.better === "better" ? "status-ok" : c.better === "worse" ? "status-error" : "muted"}>{formatDiff(k, c.diff, lang)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}

/** The answer in the results panel: summary, before and after, one card per station, runner-ups. */
export function RecommendPanel() {
  const { t, i18n } = useTranslation();
  const r = useRecommend();
  const { focusOn } = useFocus();
  const { stations } = useStations();
  const lang = i18n.language === "bg" ? "bg" : "en";
  const res = r.result;
  if (!res) return null;
  const params = (m: RecResult["text"]["summary"]) => textParams(m, (k) => t(`recommend.spot_kind.${k}`),
    (id) => (id === null ? t("recommend.somewhere") : t("results.district", { id })));
  const summary = res.text.summary;
  const sp = summary.params;
  const gains = new Map(res.gain_order.map((g) => [g.station, g]));
  const stationOf = (ideal: number | string) => res.stations.findIndex((s) => s.ideal_point === ideal);
  const pp = (v: number | null) => (v === null ? "" : formatDiff(res.headline, v, lang));
  return (
    <div className="recommend" data-testid="recommend-panel">
      <div className="recommend-head">
        <h3 className="kpi-subtitle">{t("recommend.title")} · {t(`service.${res.service}`)} · {t(`recommend.modes.${res.mode}`)}</h3>
        <GlyphButton name="close" label={t("recommend.close")} onClick={r.clear} />
      </div>
      {r.outOfDate && <p className="status-warning recommend-note" data-testid="recommend-out-of-date">{t("recommend.out_of_date")}</p>}
      <p className="recommend-summary" data-testid="recommend-summary">
        {t(summary.message_key, { ...params(summary), people: largeNumber(Number(sp.people ?? 0), lang),
          white_spot_removed: largeNumber(Number(sp.white_spot_removed ?? 0), lang),
          white_spot_cut_share: sp.white_spot_cut_share === null ? "–" : percent(Number(sp.white_spot_cut_share), lang),
          count: Number(sp.stations ?? 0) })}
        {sp.t1_met !== null && sp.t1_met !== undefined && <> <strong className={sp.t1_met ? "status-ok" : "muted"}>{t(sp.t1_met ? "recommend.t1_met" : "recommend.t1_not_met")}</strong></>}
      </p>
      <BeforeAfter r={res} />
      {!res.optimal && <p className="muted recommend-note">{res.objective === "expected_people" ? t("model.shortlist", { n: res.shortlist_size }) : t("recommend.not_optimal")}</p>}
      <ol className="recommend-stations" data-testid="recommend-stations">
        {res.stations.map((s, i) => {
          const g = gains.get(i);
          const text = res.text.stations[i];
          const moving = s.moves ? stations.find((x) => x.id === s.moves) : null;
          return (
            <li key={i} className={r.selected === i ? "recommend-card selected" : "recommend-card"} data-testid={`recommend-station-${i}`}>
              <button type="button" className="recommend-card-head" onClick={() => { r.select(i); focusOn(s.location); }}>
                <span className="recommend-point static">{stationLabel(i)}</span>
                <span className="num">{g ? t("recommend.people", { people: largeNumber(g.people, lang) }) : ""} <span className="status-ok">{pp(s.gain)}</span></span>
              </button>
              {s.moves && <p className="muted">{t("recommend.moves", { station: moving?.name ?? s.moves })}</p>}
              {text && <p>{t(text.message_key, { ...params(text), people: largeNumber(Number(text.params.people ?? 0), lang),
                white_spot_removed: largeNumber(Number(text.params.white_spot_removed ?? 0), lang),
                spot_distance_m: largeNumber(Number(text.params.spot_distance_m ?? 0), lang) })}</p>}
              {s.spots && s.spots.length > 0 ? (
                <ul className="recommend-spots num">
                  {s.spots.map((q, j) => (
                    <li key={q.id}>
                      <button type="button" onClick={() => focusOn(q.location)}>
                        <span className="recommend-spot static">{spotLabel(i, j)}</span>
                        <span>{t(`recommend.spot_kind.${q.kind}`)}</span>
                        <span className="muted">{t("recommend.away", { m: largeNumber(q.distance_m, lang) })}</span>
                        <span className="status-ok">{pp(q.gain)}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              ) : s.spots && !text && <p className="status-warning">{t("recommend.no_spot")}</p>}
            </li>
          );
        })}
      </ol>
      {res.runner_ups.length > 0 && (
        <section>
          <h4 className="kpi-note">{t("recommend.runner_ups")}</h4>
          <ul className="recommend-runner-ups num" data-testid="recommend-runner-ups">
            {res.runner_ups.map((u) => (
              <li key={String(u.ideal_point)}>
                <button type="button" onClick={() => focusOn(u.location)}>
                  {t("recommend.runner_up", { people: largeNumber(u.people, lang), station: stationLabel(Math.max(0, stationOf(u.instead_of))),
                    instead: largeNumber(u.instead_of_people, lang) })}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      <AllKpis r={res} />
      <div className="recommend-use">
        <button type="button" className="btn" onClick={() => r.use("ideal")}>{t("recommend.use_ideal")}</button>
        <button type="button" className="btn btn-primary" disabled={!res.scenario_after_spots || res.stations.every((s) => !s.spots?.length)}
          onClick={() => r.use("spots")}>{t("recommend.use_spots")}</button>
      </div>
    </div>
  );
}
