// Left panel "This scenario" (core/view/layout rule 2).
import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { TFunction } from "i18next";
import { Glyph, type GlyphName } from "../style/glyphs";
import type { Lang } from "../ui/format";
import { ErrorLine, Status } from "../ui/parts";
import { changeCount, dayKind, rows, timeText, WEATHER, type Row, type ScenarioBody, type Weather } from "./model";
import { useScenario } from "./ScenarioContext";
import { useStations } from "./StationsContext";
import { useFocus } from "../map/FocusContext";
import { useWorks } from "./WorksContext";
import { useIncidents } from "./IncidentsContext";
import { useDistrict } from "./DistrictContext";
import { midpoint } from "./works";
import { loadSegment } from "../map/WorksLayer";

const GLYPH: Record<Row["kind"], GlyphName> = {
  time: "clock", weather: "weather", works: "works", station: "station", incident: "incident",
  addition: "district", parameter: "settings",
};

function rowText(r: Row, s: ScenarioBody, t: TFunction, lang: Lang, nameOf: (id: string) => string | null): [string, string?] {
  switch (r.kind) {
    case "time": return [timeText(s, lang), t(`scenario.day.${dayKind(s)}`)];
    case "weather": return [t(`weather.${s.weather}`)];
    case "works": {
      const w = s.works[r.index];
      return [t("scenario.row.works"), t("scenario.row.works_detail", { segment: w.segment, state: t(`scenario.works_state.${w.state}`) })];
    }
    case "station": {
      const c = s.stations[r.index];
      const title = t(`scenario.row.station_${c.action}`) + (c.origin === "recommend" ? ` · ${t("scenario.row.from_recommend")}` : "");
      if (c.action === "add") return [title, t("stations.add_detail", { service: t(`service.${c.service}`), crews: c.crews })];
      const name = nameOf(c.id) ?? t("stations.new_name", { id: c.id.replace("new", "") });
      if (c.action === "set_crews") return [title, t("stations.crews_detail", { name, crews: c.crews, busy: c.busy })];
      return [title, name];
    }
    case "incident": {
      const i = s.incidents[r.index];
      return [t("scenario.row.incident"), t("scenario.row.incident_detail", { ambulance: i.ambulance, fire: i.fire })];
    }
    case "addition": {
      const a = s.additions[r.index];
      return [t("scenario.row.addition"), a.kind === "preset" ? t(`district.types.${a.type}`) : undefined];
    }
    case "parameter": return [t("scenario.row.parameter"), r.name === "limit_s" ? t("map.limit") : r.name];
  }
}

function TimeEditor() {
  const { t } = useTranslation();
  const { scenario, edit } = useScenario();
  return (
    <div className="row-editor" data-testid="time-editor">
      <label>{t("scenario.date")}
        <input type="date" value={scenario.time.slice(0, 10)} required
          onChange={(e) => e.target.value && edit({ time: `${e.target.value}T${scenario.time.slice(11)}` })} />
      </label>
      <label>{t("scenario.hour")}
        <select value={scenario.time.slice(11, 13)}
          onChange={(e) => edit({ time: `${scenario.time.slice(0, 10)}T${e.target.value}:00` })}>
          {Array.from({ length: 24 }, (_, h) => String(h).padStart(2, "0")).map((h) => (
            <option key={h} value={h}>{h}:00</option>
          ))}
        </select>
      </label>
      <label className="check">
        <input type="checkbox" checked={scenario.holiday} onChange={(e) => edit({ holiday: e.target.checked })} />
        {t("scenario.holiday")}
      </label>
    </div>
  );
}

function WeatherEditor() {
  const { t } = useTranslation();
  const { scenario, edit } = useScenario();
  return (
    <div className="row-editor" role="radiogroup" aria-label={t("scenario.weather")} data-testid="weather-editor">
      {WEATHER.map((w) => (
        <label key={w} className="check">
          <input type="radio" name="weather" value={w} checked={scenario.weather === w}
            onChange={() => edit({ weather: w as Weather })} />
          {t(`weather.${w}`)}
        </label>
      ))}
    </div>
  );
}

/** Every change of the scenario, whichever action is chosen. */
export function ScenarioSection() {
  const { t, i18n } = useTranslation();
  const lang: Lang = i18n.language === "bg" ? "bg" : "en";
  const s = useScenario();
  const st = useStations();
  const { focusOn } = useFocus();
  const wk = useWorks();
  const inc = useIncidents();
  const dis = useDistrict();
  const showAddition = (index: number) => {
    st.select(null); wk.select(null); inc.select(null);
    dis.select(index);
    const a = s.scenario.additions[index];
    focusOn(a.kind === "road" ? a.line[0] : a.location);
  };
  const showIncident = (index: number) => {
    st.select(null);
    wk.select(null);
    inc.select(index);
    focusOn(s.scenario.incidents[index].location);
  };
  const showWorks = (index: number) => {
    st.select(null);
    st.cancel();
    wk.select(index);
    const id = s.scenario.works[index].segment;
    const known = wk.segments[id];
    if (known) focusOn(midpoint(known.coords));
    else loadSegment(id).then(([seg, rev]) => { wk.remember(rev ? [seg, rev] : [seg]); focusOn(midpoint(seg.coords)); }).catch(() => {});
  };
  const [open, setOpen] = useState<"time" | "weather" | null>(null);
  // clicking a station change selects that station and shows it on the map
  const showStation = (index: number) => {
    const c = s.scenario.stations[index];
    const id = c.action === "add" ? `new${s.scenario.stations.slice(0, index + 1).filter((x) => x.action === "add").length}` : c.id;
    const found = st.stations.find((x) => x.id === id) ?? (c.action === "remove" ? st.base?.find((x) => x.id === id) : undefined);
    if (found) focusOn(found.location);
    wk.select(null);
    st.select(c.action === "remove" ? null : id);
  };
  const n = changeCount(s.scenario);
  return (
    <section className="left-section" aria-labelledby="this-scenario">
      <div className="row-between">
        <h2 id="this-scenario" className="section-title">{t("scenario.title")}</h2>
        <span className="muted" data-testid="change-count">{t("scenario.changes", { count: n })}</span>
      </div>
      {/* the pencil says the name can be typed over; clicking it puts the cursor in the field */}
      <label className="scenario-name-field">
        <input className="scenario-name" aria-label={t("scenario.name")} placeholder={t("scenario.unnamed")}
          value={s.name} onChange={(e) => s.setName(e.target.value)} />
        <Glyph name="pencil" size={14} />
      </label>
      <ul className="list scenario-rows" data-testid="scenario-list">
        {rows(s.scenario).map((r, i) => {
          const [title, detail] = rowText(r, s.scenario, t, lang, st.nameOf);
          const editable = r.kind === "time" || r.kind === "weather";
          return (
            <li key={i}>
              <button type="button" className="scenario-row" aria-expanded={editable ? open === r.kind : undefined}
                onClick={() => editable ? setOpen(open === r.kind ? null : (r.kind as "time" | "weather"))
                  : r.kind === "station" ? showStation(r.index) : r.kind === "works" ? showWorks(r.index)
                  : r.kind === "incident" ? showIncident(r.index) : r.kind === "addition" && showAddition(r.index)}>
                <Glyph name={GLYPH[r.kind]} />
                <span>
                  <span className="row-title">{title}</span>
                  {detail && <span className="row-detail">{detail}</span>}
                </span>
              </button>
              {open === "time" && r.kind === "time" && <TimeEditor />}
              {open === "weather" && r.kind === "weather" && <WeatherEditor />}
            </li>
          );
        })}
      </ul>
      <div className="row-between scenario-actions">
        <span>
          <button type="button" className="link" onClick={s.undo} disabled={!s.canUndo}>
            <Glyph name="undo" size={12} /> {t("scenario.undo")}
          </button>
          <button type="button" className="link" onClick={s.redo} disabled={!s.canRedo}>
            <Glyph name="redo" size={12} /> {t("scenario.redo")}
          </button>
        </span>
        {s.saved && !s.dirty
          ? <Status kind="ok">{t("scenario.saved")}</Status>
          : <button type="button" className="link" onClick={s.save} disabled={s.saving}>
              {s.saving ? t("scenario.saving") : t("scenario.save")}
            </button>}
      </div>
      {s.error && <ErrorLine>{t(s.error.body.message_key, { ...s.error.body.params, defaultValue: t("error.save_failed") })}</ErrorLine>}
    </section>
  );
}
