// Top strip on the map (core/view/layout rule 4): the View dropdown (with the service inside) on
// the left; the limit with the time scale (core/view/time-scale) on the right.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useCompare } from "../compare/CompareContext";
import { useRun } from "../run/RunContext";
import { useScenario } from "../scenario/ScenarioContext";
import { Glyph, type GlyphName } from "../style/glyphs";
import { SERVICES, useMapView, VIEWS, type MapView, type Service } from "./MapViewContext";
import { PopulationBox, usePopulation, type PopMode } from "./PopulationView";
import { RoutesBox } from "./RoutesView";
import { LimitEditor } from "./LimitEditor";
import { useLimits } from "../screens/model";
import { legend } from "./timeScale";
import { OutlinesToggle } from "./MapDetails";

const VIEW_GLYPH: Record<MapView, GlyphName> = { streets: "streets", areas: "areas", population: "people", routes: "routes" };
const SERVICE_GLYPH: Record<Service, GlyphName> = { ambulance: "ambulance", fire: "fire" };

function useOutside(open: boolean, close: () => void) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const down = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) close(); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    document.addEventListener("mousedown", down);
    document.addEventListener("keydown", key);
    return () => { document.removeEventListener("mousedown", down); document.removeEventListener("keydown", key); };
  }, [open, close]);
  return ref;
}

/** A second choice inside a dropdown, under its own small heading (the service of the Streets view, say). */
export type DropdownSection = { label: string; value: string; items: readonly string[]; glyph: (v: string) => GlyphName;
  name: (v: string) => string; onChange: (v: string) => void };

function Options<T extends string>({ label, value, items, glyph, name, onChange }: {
  label: string; value: T; items: readonly T[]; glyph: (v: T) => GlyphName; name: (v: T) => string; onChange: (v: T) => void }) {
  return (
    <ul role="listbox" aria-label={label}>
      {items.map((v) => (
        <li key={v} role="option" aria-selected={v === value}>
          <button type="button" onClick={() => onChange(v)}>
            <Glyph name={glyph(v)} /> <span>{name(v)}</span>
            {v === value && <span className="check-mark" aria-hidden="true">✓</span>}
          </button>
        </li>
      ))}
    </ul>
  );
}

export function Dropdown<T extends string>({ label, value, items, glyph, name, onChange, testId, footer, section }: {
  label: string; value: T; items: readonly T[]; glyph: (v: T) => GlyphName; name: (v: T) => string;
  onChange: (v: T) => void; testId: string; footer?: ReactNode; section?: DropdownSection;
}) {
  const [open, setOpen] = useState(false);
  const ref = useOutside(open, () => setOpen(false));
  const shown = section ? `${name(value)} · ${section.name(section.value)}` : name(value);
  return (
    <div className="dropdown" ref={ref} data-testid={testId}>
      <button type="button" className="btn box dropdown-button" aria-haspopup="listbox" aria-expanded={open}
        aria-label={`${label}: ${shown}`} onClick={() => setOpen(!open)}>
        <span className="muted">{label}</span> <span className="dropdown-value">{shown}</span> <Glyph name="chevronDown" />
      </button>
      {open && (
        <div className="dropdown-list box">
          <Options label={label} value={value} items={items} glyph={glyph} name={name} onChange={(v) => { onChange(v); setOpen(false); }} />
          {section && (
            <div className="dropdown-section" data-testid={`${testId}-section`}>
              <div className="dropdown-heading">{section.label}</div>
              <Options label={section.label} value={section.value} items={section.items} glyph={section.glyph} name={section.name}
                onChange={(v) => { section.onChange(v); setOpen(false); }} />
            </div>
          )}
          {footer}
        </div>
      )}
    </div>
  );
}

const minutes = (s: number) => Math.round((s / 60) * 10) / 10;

export function LimitBox() {
  const { t } = useTranslation();
  const { service, long, setLong } = useMapView();
  const { result } = useRun();
  const chance = service === "ambulance" && !!result?.street_chance;
  const [base, setBase] = useState(false);
  const { scenario, edit } = useScenario();
  const { limit, max, alternate } = useLimits(scenario.parameters, service, long);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const ref = useOutside(editing || base, () => { setEditing(false); setBase(false); });
  const steps = legend(limit, max);
  const maxMin = minutes(max);

  const apply = () => {
    const v = Number(draft.replace(",", "."));
    if (!Number.isFinite(v) || v <= 0 || v * 60 >= max) return;
    const ls = { ...((scenario.parameters.limit_s ?? {}) as Record<string, number>), [chance && long ? "ambulance_long" : service]: Math.round(v * 60) };
    edit({ parameters: { ...scenario.parameters, limit_s: ls } });
    setEditing(false);
  };

  return (
    <div className="limit-box box" ref={ref} data-testid="limit-box">
      <button type="button" className="btn-plain limit-button" aria-label={t("map.limit_edit")}
        onClick={() => { setBase(false); setDraft(String(minutes(limit))); setEditing(!editing); }}>
        <span className="muted">{t("map.limit")}</span> <strong>{t("map.minutes", { n: minutes(limit) })}</strong>
      </button>
      {chance && <button className="btn-plain horizon" title={t("model.switch")} aria-label={t("model.switch")}
        onClick={() => setLong(!long)}>{t("map.minutes", { n: minutes(alternate) })}</button>}
      <button type="button" className="btn-plain legend-button" aria-label={t("model.edit")} aria-expanded={base}
        onClick={() => { setEditing(false); setBase(!base); }}>
      <span className="scale-key"><span className="scale" role="img" aria-label={chance ? t("model.chance") : t("map.scale", { limit: minutes(limit), max: maxMin })}>
        {steps.map((s, i) => (
          <span key={i} className={`scale-step${i === 9 ? " at-limit" : ""}`} style={{ background: s.colour }}
            title={chance ? (100 - i * 5) + "–" + (95 - i * 5) + "%" : t("map.up_to", { n: minutes(s.upTo) })} data-testid="scale-step" />
        ))}
      </span>
      <span className="scale-labels">{chance ? <><span>100%</span><span>{t("model.chance")}</span><span>0%</span></> :
        <><span>{t("guide.within")}</span><span>{t("guide.near")}</span><span>{t("guide.beyond")}</span></>}</span></span>
      {!chance && <span className="scale-max mono">{maxMin}</span>}</button>
      {base && <LimitEditor service={service} close={() => setBase(false)} />}
      {editing && (
        <form className="limit-editor box" onSubmit={(e) => { e.preventDefault(); apply(); }}>
          <label>
            {t("map.limit_for", { service: t(`service.${service}`) })}
            <input type="number" inputMode="decimal" min={0.5} max={maxMin - 0.5} step={0.5} value={draft} autoFocus
              onChange={(e) => setDraft(e.target.value)} aria-label={t("map.limit_minutes")} />
          </label>
          <button type="submit" className="btn btn-primary">{t("ui.apply")}</button>
        </form>
      )}
    </div>
  );
}


export function TopStrip() {
  const { t } = useTranslation();
  const v = useMapView();
  const cmp = useCompare();   // its colours are not times: the time scale would say the wrong thing
  const pop = usePopulation();
  // the second choice of the view sits in the same dropdown: the service, or people present or residents
  // (population/view rule 2); the Routes view shows both services and has none
  const section: DropdownSection | undefined = v.view === "routes" ? undefined : v.view === "population"
    ? { label: t("population.mode"), value: pop.mode, items: ["present", "residents"] as PopMode[],
        glyph: (x) => (x === "present" ? "people" : "station"), name: (x) => t(`population.${x}`), onChange: (x) => pop.setMode(x as PopMode) }
    : { label: t("map.service"), value: v.service, items: SERVICES, glyph: (x) => SERVICE_GLYPH[x as Service],
        name: (x) => t(`service.${x}`), onChange: (x) => v.setService(x as Service) };
  return (
    <div className="top-strip" data-testid="top-strip">
      <div className="top-left" data-testid="top-strip-left">
        <Dropdown testId="view-dropdown" label={t("map.view")} value={v.view} items={v.task === "incident" ? ["streets", "routes"] : VIEWS} glyph={(x) => VIEW_GLYPH[x]}
          name={(x) => t(`map.views.${x}`)} onChange={v.setView} footer={<OutlinesToggle />} section={section} />
      </div>
      <div className="top-right" data-testid="top-strip-right">
        {v.view === "population" ? <PopulationBox /> : v.view === "routes" ? <RoutesBox /> : cmp.onMap && cmp.result ? null : <LimitBox key={v.service} />}
      </div>
    </div>
  );
}
