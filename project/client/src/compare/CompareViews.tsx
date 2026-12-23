// Compare on screen (compare/logic): the B picker and A/B/difference KPIs in the results panel, the full
// Compare screen with every district, the white-spot changes on the map and the difference legend.
import { useEffect } from "react";
import type { GeoJSONSource } from "maplibre-gl";
import { useTranslation } from "react-i18next";
import { GlyphButton } from "../style/glyphs";
import { useMap, whenReady } from "../map/MapContext";
import { SERVICES, useMapView, type Service } from "../map/MapViewContext";
import { useKpis } from "../results/KpiContext";
import { cellOf, districtName, formatDiff, formatKpi, kpiLabel, type Cell } from "../results/kpis";
import { ErrorLine } from "../ui/parts";
import { largeNumber, timeDiff } from "../ui/format";
import { useCompare } from "./CompareContext";
import { FASTER, LEGEND_S, REFERENCE_NAMES, SLOWER, diffColour, sideKey, sideOf, type CompareResult } from "./compare";

function useLabel() {
  const { t } = useTranslation();
  return (key: string) => { const l = kpiLabel(key); return t(l.key, l.params); };
}

function DiffCell({ k, c }: { k: string; c: Cell | undefined }) {
  const { i18n } = useTranslation();
  if (!c) return <td />;
  const cls = c.better === "better" ? "status-ok" : c.better === "worse" ? "status-error" : "muted";
  return <td className={cls} data-better={c.better ?? ""}>{formatDiff(k, c.diff, i18n.language)}</td>;
}

/** The picker for B: the unchanged twin, the reference scenarios, the saved scenarios (references first). */
export function SidePicker() {
  const { t } = useTranslation();
  const c = useCompare();
  return (
    <label className="baseline-picker compare-picker">
      <span className="muted">{t("compare.with")}</span>
      <select value={sideKey(c.side)} onChange={(e) => c.setSide(sideOf(e.target.value))} data-testid="compare-side">
        <option value="twin" disabled={!c.twinOk}>{t("compare.twin")}</option>
        <optgroup label={t("compare.references")}>
          {REFERENCE_NAMES.map((n) => <option key={n} value={`ref:${n}`}>{t(`results.reference.${n}`)}</option>)}
        </optgroup>
        {c.saved.length > 0 && (
          <optgroup label={t("compare.saved")}>
            {c.saved.map((s) => <option key={s.id} value={`saved:${s.id}`}>{s.name ?? t("compare.unnamed", { at: s.created_at.slice(0, 16).replace("T", " ") })}{s.is_reference ? ` · ${t("compare.reference_mark")}` : ""}</option>)}
          </optgroup>
        )}
      </select>
    </label>
  );
}

function KpiRows({ r, svc }: { r: CompareResult; svc: Service }) {
  const { i18n } = useTranslation();
  const label = useLabel();
  const lang = i18n.language;
  const keys = Object.keys((r.kpis.city[svc] ?? {}) as object);
  const head = r.headline[svc];
  const ordered = head ? [head, ...keys.filter((k) => k !== head)] : keys;
  const rows = [...ordered.map((k) => [k, cellOf(r.kpis, "city", svc, k)] as const), ["white_spot_people", cellOf(r.kpis, "city", null, "white_spot_people")] as const];
  return (
    <>
      {rows.map(([k, c]) => c && (
        <tr key={k} className={k === head ? "compare-headline" : undefined}>
          <th scope="row">{label(k)}</th>
          <td>{formatKpi(k, c.a, lang)}</td>
          <td>{formatKpi(k, c.b, lang)}</td>
          <DiffCell k={k} c={c} />
        </tr>
      ))}
    </>
  );
}

function WhiteSpotChanges({ r }: { r: CompareResult }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language === "bg" ? "bg" : "en";
  const w = r.white_spots;
  return (
    <ul className="compare-white num" data-testid="compare-white-spots">
      {!w.entered.length && !w.left.length && <li className="muted">{t("compare.no_change")}</li>}
      {w.entered.length > 0 && <li><i className="dot" style={{ background: SLOWER }} /> {t("compare.entered", { people: largeNumber(w.entered_people, lang), count: w.entered.length })}</li>}
      {w.left.length > 0 && <li><i className="dot" style={{ background: FASTER }} /> {t("compare.left", { people: largeNumber(w.left_people, lang), count: w.left.length })}</li>}
    </ul>
  );
}

function Body({ children }: { children: (r: CompareResult) => React.ReactNode }) {
  const { t } = useTranslation();
  const c = useCompare();
  if (c.side.kind === "twin" && !c.twinOk)
    return <p className="status-warning compare-note" data-testid="compare-nothing">{t("compare.nothing")}</p>;
  if (c.error) return <ErrorLine>{t(c.error.body.message_key, { ...c.error.body.params, defaultValue: t("error.server") })}</ErrorLine>;
  if (!c.result) return <p className="muted compare-note" role="status">{t("ui.computing")}</p>;
  return <div aria-busy={c.loading} className={c.loading ? "kpi-stale" : undefined}>{children(c.result)}</div>;
}

/** The results panel in compare mode: the map's service, A against B. */
export function ComparePanel({ onExpand }: { onExpand: () => void }) {
  const { t } = useTranslation();
  const c = useCompare();
  const { service } = useMapView();
  return (
    <div className="compare" data-testid="compare-panel">
      <div className="recommend-head">
        <h3 className="kpi-subtitle">{t("compare.title")} · {t(`service.${service}`)}</h3>
        <span>
          <GlyphButton name="expand" label={t("compare.expand")} onClick={onExpand} />
          <GlyphButton name="close" label={t("compare.close")} onClick={c.close} />
        </span>
      </div>
      <SidePicker />
      <Body>
        {(r) => (
          <>
            <table className="kpi-table num compare-table" data-testid="compare-kpis">
              <thead><tr><th /><th scope="col">{t("compare.a")}</th><th scope="col">{t("compare.b")}</th><th scope="col">{t("compare.diff")}</th></tr></thead>
              <tbody><KpiRows r={r} svc={service} /></tbody>
            </table>
            <WhiteSpotChanges r={r} />
          </>
        )}
      </Body>
    </div>
  );
}

/** The full Compare screen: both services, then every district's headline KPIs. */
export function FullCompare({ onClose }: { onClose: () => void }) {
  const { t, i18n } = useTranslation();
  const label = useLabel();
  const c = useCompare();
  const { result: kr } = useKpis();
  const lang = i18n.language;
  const { open } = c;
  useEffect(() => { if (!c.active) open(); }, [c.active, open]);
  const name = (id: string) => (kr ? districtName(kr, id, lang, t("results.district", { id })) : t("results.district", { id }));
  return (
    <section className="full-results" aria-labelledby="full-compare-title" data-testid="full-compare">
      <header className="results-header">
        <h2 id="full-compare-title" className="results-title">{t("compare.title")}</h2>
        <GlyphButton name="close" label={t("results.close_full")} onClick={onClose} />
      </header>
      <div className="full-results-body">
        <SidePicker />
        <Body>
          {(r) => {
            const ids = Object.keys(r.kpis.districts).sort((a, b) => name(a).localeCompare(name(b), lang));
            const cols = SERVICES.map((svc) => [svc, r.headline[svc]] as const);
            return (
              <>
                <div className="full-results-top">
                  {SERVICES.map((svc) => (
                    <table key={svc} className="kpi-table num compare-table" data-testid={`compare-kpis-${svc}`}>
                      <caption className="kpi-service">{t(`service.${svc}`)}</caption>
                      <thead><tr><th /><th scope="col">{t("compare.a")}</th><th scope="col">{t("compare.b")}</th><th scope="col">{t("compare.diff")}</th></tr></thead>
                      <tbody><KpiRows r={r} svc={svc} /></tbody>
                    </table>
                  ))}
                  <WhiteSpotChanges r={r} />
                </div>
                <h3 className="kpi-subtitle">{t("results.districts")}</h3>
                <table className="district-table num" data-testid="compare-district-table">
                  <thead>
                    <tr>
                      <th scope="col">{t("results.district_col")}</th>
                      {cols.map(([svc, k]) => <th scope="col" key={svc} colSpan={3}>{t(`service.${svc}`)} · {label(k)}</th>)}
                      <th scope="col" colSpan={3}>{label("white_spot_people")}</th>
                    </tr>
                    <tr>
                      <th />
                      {[...cols, ["w", ""]].map(([svc]) => [t("compare.a"), t("compare.b"), t("compare.diff")].map((h) => <th key={`${svc}${h}`} scope="col">{h}</th>))}
                    </tr>
                  </thead>
                  <tbody>
                    {ids.map((id) => (
                      <tr key={id}>
                        <th scope="row">{name(id)}</th>
                        {cols.map(([svc, k]) => {
                          const cell = cellOf(r.kpis, id, svc, k);
                          return [<td key={`${svc}a`}>{formatKpi(k, cell?.a, lang)}</td>, <td key={`${svc}b`}>{formatKpi(k, cell?.b, lang)}</td>,
                            <DiffCell key={`${svc}d`} k={k} c={cell} />];
                        })}
                        {(() => { const cell = cellOf(r.kpis, id, null, "white_spot_people"); const k = "white_spot_people";
                          return [<td key="wa">{formatKpi(k, cell?.a, lang)}</td>, <td key="wb">{formatKpi(k, cell?.b, lang)}</td>, <DiffCell key="wd" k={k} c={cell} />]; })()}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </>
            );
          }}
        </Body>
      </div>
    </section>
  );
}

/** Points that entered (orange) or left (purple) the white spots, sized by people. */
export function CompareLayer() {
  const map = useMap();
  const c = useCompare();
  const r = c.onMap ? c.result : null;
  useEffect(() => {
    if (!map) return;
    whenReady(map, () => {
      if (!map.getSource("compare-white")) {
        map.addSource("compare-white", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
        map.addLayer({ id: "compare-white", type: "circle", source: "compare-white", paint: {
          "circle-color": ["case", ["get", "entered"], SLOWER, FASTER] as never,
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 11, ["interpolate", ["linear"], ["get", "people"], 0, 1.5, 200, 4],
            15, ["interpolate", ["linear"], ["get", "people"], 0, 4, 200, 11]] as never,
          "circle-opacity": 0.55 } });
      }
      const f = (list: CompareResult["white_spots"]["entered"], entered: boolean) => list.map((p) => ({ type: "Feature" as const,
        properties: { entered, people: p.people }, geometry: { type: "Point" as const, coordinates: p.location } }));
      const data = { type: "FeatureCollection", features: r ? [...f(r.white_spots.entered, true), ...f(r.white_spots.left, false)] : [] };
      (map.getSource("compare-white") as GeoJSONSource).setData(data as never);
    });
  }, [map, r]);
  return null;
}

/** What the comparison colours mean (usability rule 14) and the way out, while it is on the map. */
export function CompareLegend() {
  const { t } = useTranslation();
  const c = useCompare();
  if (!c.onMap) return null;
  const other = c.side.kind === "twin" ? t("compare.twin") : c.side.kind === "reference" ? t(`results.reference.${c.side.name}`)
    : c.saved.find((s) => c.side.kind === "saved" && s.id === c.side.id)?.name ?? t("compare.saved");
  return (
    <div className="legend-group" data-testid="compare-legend">
      <div className="legend-row legend-head"><strong>{t("compare.with")}: {other}</strong>
        <GlyphButton name="close" label={t("compare.close")} onClick={c.close} /></div>
      <div className="legend-row">
      <span className="muted">{t("compare.faster")}</span>
      <span className="compare-scale">
        {LEGEND_S.map((s) => <i key={s} style={{ background: diffColour(s)! }} title={s === 0 ? "0" : timeDiff(s)} />)}
      </span>
      <span className="muted">{t("compare.slower")}</span>
      </div>
      {c.result && (c.result.white_spots.entered.length > 0 || c.result.white_spots.left.length > 0) && <div className="legend-row">
        {c.result.white_spots.entered.length > 0 && <span><i className="dot" style={{ background: SLOWER }} /> {t("compare.spots_new")}</span>}
        {c.result.white_spots.left.length > 0 && <span><i className="dot" style={{ background: FASTER }} /> {t("compare.spots_gone")}</span>}
      </div>}
    </div>
  );
}
