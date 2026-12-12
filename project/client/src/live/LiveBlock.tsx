// live/logic rule 5: for the `now` scenario, the alert sentence (warning colour, with the recommend action)
// and the headline KPI for the past 24 and next 24 hours as a line chart, now marked.
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import { useMapView } from "../map/MapViewContext";
import { kpiLabel, formatKpi } from "../results/kpis";
import { useRecommend } from "../recommend/RecommendContext";
import { useScenario } from "../scenario/ScenarioContext";
import { alertsFor, frame, isNow, lines, yRange, type LiveAlert, type LivePoint, type LiveView } from "./live";

const REFRESH_MS = 5 * 60_000;
const W = 300, H = 132, PAD = { l: 34, r: 8, t: 10, b: 20 };

const loadLive = (svc: string) => api<LiveView>("GET", `/live?service=${svc}`);

export function useLive(enabled: boolean, load: (svc: string) => Promise<LiveView> = loadLive) {
  const { service } = useMapView();
  const [view, setView] = useState<LiveView | null>(null);
  useEffect(() => {
    if (!enabled) return;
    let gone = false;
    const get = () => load(service).then((v) => !gone && setView(v), () => !gone && setView(null));
    void get();
    const id = setInterval(get, REFRESH_MS);
    return () => { gone = true; clearInterval(id); };
  }, [enabled, service, load]);
  return enabled ? view : null;
}

function hhmm(iso: string): string {
  return new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Sofia", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(new Date(iso));
}

function AlertLine({ a }: { a: LiveAlert }) {
  const { t, i18n } = useTranslation();
  const rec = useRecommend();
  const { edit } = useScenario();
  const cause = a.params.cause === "weather" ? t(`weather.${a.params.weather}`).toLowerCase()
    : a.params.cause ? t(`live.cause.${a.params.cause}`) : null;
  const text = t(cause ? "live.alert" : "live.alert_no_cause", {
    service: t(`live.service.${a.service}`), hour: a.params.hour, day: t(`live.day.${a.params.day}`),
    value: formatKpi(a.kpi, a.value, i18n.language), cause });
  return (
    <p className="live-alert status-warning" role="alert" data-testid="live-alert">
      {text}{" "}
      <button type="button" className="btn btn-plain live-alert-action" onClick={() => {
        // rule 4: recommend in move mode for that hour
        const time = a.recommend.scenario.time.slice(0, 16);
        edit({ time });
        rec.runWith({ service: a.recommend.service as "ambulance" | "fire", mode: "move", k: a.recommend.k, new_crews: 1 }, { time });
      }}>{t("live.recommend")}</button>
    </p>
  );
}

function Chart({ points, nowIso, alertAts, kpi }: { points: LivePoint[]; nowIso: string; alertAts: string[]; kpi: string }) {
  const { t, i18n } = useTranslation();
  const [hover, setHover] = useState<LivePoint | null>(null);
  const [x0, x1] = frame(nowIso);
  const vals = points.flatMap((p) => (p.value === null ? [] : [p.value]));
  const [y0, y1] = yRange(vals);
  const x = (iso: string) => PAD.l + ((Date.parse(iso) - x0) / (x1 - x0)) * (W - PAD.l - PAD.r);
  const y = (v: number) => PAD.t + (1 - (v - y0) / (y1 - y0)) * (H - PAD.t - PAD.b);
  const { past, ahead } = lines(points);
  const path = (ps: LivePoint[]) => ps.map((p, i) => `${i ? "L" : "M"}${x(p.at).toFixed(1)},${y(p.value!).toFixed(1)}`).join("");
  const ticks = [y0, (y0 + y1) / 2, y1];
  const nowX = x(nowIso);
  const usable = points.filter((p) => p.value !== null);
  const label = (() => { const l = kpiLabel(kpi); return t(l.key, l.params); })();
  const onMove = (e: React.MouseEvent<SVGRectElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * (W - PAD.l - PAD.r) + PAD.l;
    let best: LivePoint | null = null;
    for (const p of usable) if (!best || Math.abs(x(p.at) - px) < Math.abs(x(best.at) - px)) best = p;
    setHover(best);
  };
  const lang = i18n.language;
  return (
    <figure className="live-chart" data-testid="live-chart">
      <figcaption className="kpi-note">{label} · {t("live.window")}</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t("live.chart_label", { kpi: label })}>
        {ticks.map((v) => (
          <g key={v}>
            <line x1={PAD.l} x2={W - PAD.r} y1={y(v)} y2={y(v)} className="live-grid" />
            <text x={PAD.l - 4} y={y(v) + 3} className="live-axis" textAnchor="end">{formatKpi(kpi, v, lang).replace(".0", "")}</text>
          </g>
        ))}
        <line x1={nowX} x2={nowX} y1={PAD.t - 4} y2={H - PAD.b} className="live-now" data-testid="live-now" />
        <text x={nowX} y={H - 6} className="live-axis live-now-label" textAnchor="middle">{t("live.now")}</text>
        <text x={PAD.l} y={H - 6} className="live-axis" textAnchor="start">{t("live.hours", { n: "−24" })}</text>
        <text x={W - PAD.r} y={H - 6} className="live-axis" textAnchor="end">{t("live.hours", { n: "+24" })}</text>
        {past.length > 1 && <path d={path(past)} className="live-line" data-testid="live-past" />}
        {ahead.length > 1 && <path d={path(ahead)} className="live-line live-forecast" data-testid="live-forecast" />}
        {usable.filter((p) => alertAts.includes(p.at)).map((p) => (
          <circle key={p.at} cx={x(p.at)} cy={y(p.value!)} r={4.5} className="live-alert-mark" data-testid="live-alert-mark" />
        ))}
        {hover && (
          <g pointerEvents="none">
            <line x1={x(hover.at)} x2={x(hover.at)} y1={PAD.t} y2={H - PAD.b} className="live-cross" />
            <circle cx={x(hover.at)} cy={y(hover.value!)} r={4} className="live-dot" />
          </g>
        )}
        <rect x={PAD.l} y={0} width={W - PAD.l - PAD.r} height={H - PAD.b} fill="transparent"
          onMouseMove={onMove} onMouseLeave={() => setHover(null)} data-testid="live-hit" />
      </svg>
      {hover && (
        <div className="live-tip box num" role="status" data-testid="live-tip"
          style={{ left: `${(x(hover.at) / W) * 100}%` }}>
          <strong>{hhmm(hover.at)}</strong> {formatKpi(kpi, hover.value, lang)} <span className="muted">{t(`live.kind.${hover.kind}`)}</span>
        </div>
      )}
      <details className="live-table">
        <summary>{t("live.table")}</summary>
        <table className="kpi-table num">
          <tbody>
            {usable.map((p) => (
              <tr key={p.at}><th scope="row">{hhmm(p.at)} · {t(`live.kind.${p.kind}`)}</th><td>{formatKpi(kpi, p.value, lang)}</td></tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}

/** The live block at the top of the results panel, for the `now` scenario only. */
export function LiveBlock({ load }: { load?: (svc: string) => Promise<LiveView> }) {
  const { scenario } = useScenario();
  const { service } = useMapView();
  const now = isNow(scenario);
  const view = useLive(now, load);
  if (!now || !view) return null;
  const points = view.series[service] ?? [];
  const alerts = alertsFor(view, service);
  if (!points.length && !alerts.length) return null;
  return (
    <section className="kpi-block live" data-testid="live-block">
      {alerts.slice(0, 1).map((a) => <AlertLine key={a.at} a={a} />)}
      {points.length > 0 && <Chart points={points} nowIso={view.now} alertAts={alerts.map((a) => a.at)} kpi={points[0].kpi} />}
    </section>
  );
}
