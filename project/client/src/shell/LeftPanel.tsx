import { useTranslation } from "react-i18next";
import { Glyph, GlyphButton, type GlyphName } from "../style/glyphs";
import { Rings } from "../style/Rings";
import { DataSection } from "./DataSection";
import { ScenarioSection } from "../scenario/ScenarioSection";
import { tasks, useMapView, type Task } from "../map/MapViewContext";
import type { Screen } from "./useShell";

// The tasks are always listed, so every way of changing the scenario is in sight (layout rule 2).
const TASK_GLYPH: Record<Task, GlyphName> = {
  explore: "search", stations: "station", works: "works", district: "district", incident: "incident", recommend: "layers",
};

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
  const { task, setTask } = useMapView();
  // collapsed, the panel leaves only a small tab on the screen edge (layout rule 2)
  if (collapsed) return (
    <aside className="left left-collapsed" data-testid="left-panel">
      <button type="button" className="edge-tab edge-tab-left" aria-label={t("nav.expand")} title={t("nav.expand")} onClick={onToggle}>
        <Glyph name="chevronRight" size={14} />
      </button>
    </aside>
  );
  return (
    <aside className="left" data-testid="left-panel">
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
      {!collapsed && screen === "map" && <section className="left-section task-choice" aria-labelledby="task-title">
        <h2 id="task-title" className="section-title">{t("guide.task")}</h2>
        <div role="radiogroup" aria-labelledby="task-title" className="task-list" data-testid="task-mode">
          {tasks.map(x => (
            <button key={x} type="button" role="radio" aria-checked={x === task} data-testid={`task-${x}`}
              className={x === task ? "task-item selected" : "task-item"} onClick={() => setTask(x)}>
              <Glyph name={TASK_GLYPH[x]} /> <span>{t("guide." + x)}</span>
            </button>
          ))}
        </div>
        <div className="task-hint" data-testid="guide">{t("guide.hint_" + task)}</div>
      </section>}
      {!collapsed && <ScenarioSection />}
      {!collapsed && (task === "explore" || screen !== "map") && <DataSection />}
    </aside>
  );
}
