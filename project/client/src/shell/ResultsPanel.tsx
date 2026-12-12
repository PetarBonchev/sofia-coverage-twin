import { useTranslation } from "react-i18next";
import { Glyph, GlyphButton } from "../style/glyphs";
import { Rings } from "../style/Rings";
import { useRun } from "../run/RunContext";
import { ErrorLine } from "../ui/parts";

export function ResultsPanel({ onExpand }: { onExpand: () => void }) {
  const { t } = useTranslation();
  const r = useRun();
  return (
    <aside className="results" aria-labelledby="results-title" data-testid="results-panel">
      <header className="results-header">
        <h2 id="results-title" className="results-title">{t("results.title")}</h2>
        <span>
          <GlyphButton name="download" label={t("results.export")} />
          <GlyphButton name="expand" label={t("results.expand")} onClick={onExpand} />
        </span>
      </header>
      <div className="results-body">
        <div className="empty" data-testid="results-empty">
          <Rings size={64} count={4} />
          <button type="button" className="btn btn-primary" onClick={r.run} disabled={r.computing}>
            {r.computing ? t("ui.computing") : t("results.empty")}
          </button>
          {r.error && <ErrorLine>{t(r.error.body.message_key, { ...r.error.body.params, defaultValue: t("error.server") })}</ErrorLine>}
        </div>
      </div>
      <footer className="results-footer">
        <button type="button" className="btn btn-plain"><Glyph name="collapse" /> {t("results.compare")}</button>
      </footer>
    </aside>
  );
}

export function FullResults({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  return (
    <section className="full-results" aria-labelledby="full-results-title" data-testid="full-results">
      <header className="results-header">
        <h2 id="full-results-title" className="results-title">{t("results.title")}</h2>
        <span>
          <GlyphButton name="download" label={t("results.export")} />
          <GlyphButton name="close" label={t("results.close_full")} onClick={onClose} />
        </span>
      </header>
      <div className="empty"><Rings size={96} count={5} /></div>
    </section>
  );
}
