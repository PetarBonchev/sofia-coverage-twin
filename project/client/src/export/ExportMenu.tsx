// export/logic: what is on screen (a comparison, a recommendation or the scenario) as a PDF report, a link,
// a CSV or a GeoPackage. Files download when their job is done; a link is shown to copy.
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { GlyphButton } from "../style/glyphs";
import { useMapView } from "../map/MapViewContext";
import { runJob, runsApi } from "../run/runs";
import { useScenario } from "../scenario/ScenarioContext";
import { useCompare } from "../compare/CompareContext";
import { compareInputs } from "../compare/compare";
import { useRecommend } from "../recommend/RecommendContext";
import { ErrorLine } from "../ui/parts";
import { viewOf } from "./link";

export const FORMATS = ["pdf", "link", "csv", "gpkg"] as const;
export type Format = (typeof FORMATS)[number];
type Content = "scenario" | "compare" | "recommend";
type ExportResult = { format: Format; filename?: string; file?: string; url?: string };
type MapLike = Parameters<typeof viewOf>[0] & { getCanvas(): HTMLCanvasElement; once(e: string, f: () => void): unknown; triggerRepaint(): void };

const currentMap = () => ((window as unknown as { __sctMap?: MapLike }).__sctMap ?? null);

/** The map as on screen (rule 1.3), read right after a frame is drawn; null when it cannot be read. */
export function captureMap(map: MapLike | null, timeoutMs = 2000): Promise<string | null> {
  if (!map) return Promise.resolve(null);
  return new Promise((resolve) => {
    let done = false;
    const finish = (v: string | null) => { if (!done) { done = true; resolve(v); } };
    map.once("render", () => {
      try { finish(map.getCanvas().toDataURL("image/png").split(",")[1] ?? null); } catch { finish(null); }
    });
    map.triggerRepaint();
    setTimeout(() => finish(null), timeoutMs);
  });
}

function download(file: string, filename: string) {
  const a = document.createElement("a");
  a.href = file;
  a.download = filename;
  document.body.append(a);
  a.click();
  a.remove();
}

export function ExportMenu({ api = runsApi, pollMs = 400 }: { api?: typeof runsApi; pollMs?: number }) {
  const { t, i18n } = useTranslation();
  const { scenario } = useScenario();
  const cmp = useCompare();
  const rec = useRecommend();
  const { view, service } = useMapView();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState<Format | null>(null);
  const [link, setLink] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const content: Content = cmp.active && cmp.result ? "compare" : rec.result && rec.jobId ? "recommend" : "scenario";

  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", away);
    return () => document.removeEventListener("mousedown", away);
  }, [open]);

  const run = async (format: Format) => {
    setBusy(format); setError(null); setLink(null); setCopied(false);
    const map = currentMap();
    const inputs: Record<string, unknown> = {
      format, content, lang: i18n.language === "bg" ? "bg" : "en",
      app_url: window.location.origin + window.location.pathname,
      view: map ? viewOf(map, view, service) : { layer: view, service },
    };
    if (content === "compare") Object.assign(inputs, compareInputs(scenario, cmp.side));
    else if (content === "recommend") inputs.from_job = rec.jobId;
    else inputs.scenario = scenario;
    if (format === "pdf") {
      const png = await captureMap(map);
      if (png) inputs.map_png = png;
    }
    try {
      const r = await runJob<ExportResult>(api, "export", inputs, () => {}, () => false, pollMs);
      if (!r) return;
      if (r.format === "link" && r.url) setLink(r.url);
      else if (r.file && r.filename) { download(r.file, r.filename); setOpen(false); }
    } catch (e) {
      const m = (e as { message_key?: string })?.message_key;
      setError(m ?? "error.server");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="export" ref={box}>
      <GlyphButton name="download" label={t("results.export")} onClick={() => setOpen((o) => !o)} />
      {open && (
        <div className="export-menu box" role="menu" aria-label={t("export.title")} data-testid="export-menu">
          <p className="muted export-what">{t(`export.content.${content}`)}</p>
          {FORMATS.map((f) => (
            <button key={f} type="button" role="menuitem" className="export-item" disabled={busy !== null} onClick={() => void run(f)}>
              <strong>{t(`export.formats.${f}`)}</strong>
              <span className="muted">{busy === f ? t("ui.computing") : t(`export.hints.${f}`)}</span>
            </button>
          ))}
          {link && (
            <div className="export-link" data-testid="export-link">
              <input readOnly value={link} aria-label={t("export.formats.link")} onFocus={(e) => e.currentTarget.select()} />
              <button type="button" className="btn" onClick={() => { void navigator.clipboard?.writeText(link).then(() => setCopied(true), () => {}); }}>
                {copied ? t("export.copied") : t("export.copy")}</button>
            </div>
          )}
          {error && <ErrorLine>{t(error, { defaultValue: t("error.server") })}</ErrorLine>}
        </div>
      )}
    </div>
  );
}
