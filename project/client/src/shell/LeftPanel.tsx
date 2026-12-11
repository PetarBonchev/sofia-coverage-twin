import { useTranslation } from "react-i18next";
import { Glyph, GlyphButton, type GlyphName } from "../style/glyphs";
import { Rings } from "../style/Rings";
import type { Screen } from "./useShell";

const NAV: { id: Screen; glyph: GlyphName }[] = [
  { id: "map", glyph: "layers" },
  { id: "results", glyph: "district" },
  { id: "scenarios", glyph: "station" },
  { id: "compare", glyph: "collapse" },
  { id: "data_sources", glyph: "download" },
  { id: "settings", glyph: "settings" },
];

export function LeftPanel({ collapsed, onToggle, screen, onNavigate }: {
  collapsed: boolean; onToggle: () => void; screen: Screen; onNavigate: (s: Screen) => void;
}) {
  const { t } = useTranslation();
  return (
    <aside className={collapsed ? "left left-collapsed" : "left"} data-testid="left-panel">
      <div className="brand">
        <Rings size={28} />
        {!collapsed && (
          <div>
            <div className="brand-name">{t("app.name")}</div>
            <div className="brand-tagline">{t("app.tagline")}</div>
          </div>
        )}
        <span className="left-toggle">
          <GlyphButton name={collapsed ? "chevronRight" : "chevronLeft"} label={t(collapsed ? "nav.expand" : "nav.collapse")}
            onClick={onToggle} />
        </span>
      </div>
      <nav aria-label={t("nav.label")} className="nav">
        {NAV.map((n) => (
          <button key={n.id} type="button" className={screen === n.id ? "nav-item selected" : "nav-item"}
            aria-current={screen === n.id ? "page" : undefined} onClick={() => onNavigate(n.id)}
            aria-label={collapsed ? t(`nav.${n.id}`) : undefined} title={collapsed ? t(`nav.${n.id}`) : undefined}>
            <Glyph name={n.glyph} />
            {!collapsed && <span>{t(`nav.${n.id}`)}</span>}
          </button>
        ))}
      </nav>
      {!collapsed && (
        <section className="left-section" aria-labelledby="this-scenario">
          <div className="row-between">
            <h2 id="this-scenario" className="section-title">{t("scenario.title")}</h2>
            <span className="muted">{t("scenario.changes", { count: 0 })}</span>
          </div>
          <div className="scenario-name">{t("scenario.unnamed")}</div>
          <ul className="list" data-testid="scenario-list" />
          <div className="row-between scenario-actions">
            <span>
              <button type="button" className="link">{t("scenario.undo")}</button>
              <button type="button" className="link">{t("scenario.redo")}</button>
            </span>
            <button type="button" className="link">{t("scenario.save")}</button>
          </div>
        </section>
      )}
      {!collapsed && (
        <section className="left-section left-data" aria-labelledby="data-title">
          <h2 id="data-title" className="section-title">{t("data.title")}</h2>
          <ul className="data-ages" data-testid="data-ages" />
        </section>
      )}
    </aside>
  );
}
