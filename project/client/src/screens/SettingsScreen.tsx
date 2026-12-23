import { themes, readTheme, setTheme, type Theme } from "../style/tokens";
import { useModel, refreshModel } from "./model";
import { ModelSettings } from "./ModelSettings";
// Settings: language (core/view/layout rule 2) and base crews per station
// (core/data/stations rule 3).
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../api/client";
import { LANGS, setLanguage, type AppLang } from "../i18n";
import { ErrorLine } from "../ui/parts";

export type StationRow = {
  id: string; service: "ambulance" | "fire"; name: string; crews_list: number; crews_total: number;
  location: [number, number]; check: string | null;
};
export type StationsInfo = {
  data_version: string | null; stations: StationRow[];
  differences: { kind: string; service: string; station_id: string | null; osm_id: string | null; osm_name: string | null }[];
};

const loadStations = () => api<StationsInfo>("GET", "/stations");
const saveCrews = (id: string, crews: number | null) =>
  api<StationRow>("PUT", `/settings/crews/${encodeURIComponent(id)}`, { crews_total: crews });

/** Starting value: long enough to type a second digit. */
export const SAVE_AFTER_MS = 600;

function CrewsInput({ row, save }: { row: StationRow; save: typeof saveCrews }) {
  const { t } = useTranslation();
  const [text, setText] = useState(String(row.crews_total));      // answers at once (usability rule 8)
  const [error, setError] = useState(false);
  const saved = useRef(row.crews_total);
  const typing = useRef(false);
  const timer = useRef(0);
  const seq = useRef(0);
  useEffect(() => {
    if (typing.current) return;
    saved.current = row.crews_total;
    setText(String(row.crews_total));
  }, [row.crews_total]);
  const commit = async (typed: string) => {
    clearTimeout(timer.current);
    if (!typing.current) return;
    const n = Number(typed);
    if (typed === "" || !Number.isInteger(n) || n < 0 || n > 50 || n === saved.current) {
      typing.current = false;
      setText(String(saved.current));
      return;
    }
    typing.current = false;
    const mine = ++seq.current;
    try {
      const r = await save(row.id, n === row.crews_list ? null : n);
      if (mine !== seq.current) return;
      saved.current = r.crews_total;
      void refreshModel();
    } catch {
      if (mine !== seq.current) return;
      setText(String(saved.current));
      setError(true);
    }
  };
  const type = (typed: string) => {
    typing.current = true;
    setText(typed);
    setError(false);
    clearTimeout(timer.current);
    if (typed !== "") timer.current = window.setTimeout(() => void commit(typed), SAVE_AFTER_MS);
  };
  return (
    <>
      <input type="number" min={0} max={50} value={text} aria-label={t("settings.crews_of", { name: row.name })}
        onChange={(e) => type(e.target.value)} onBlur={() => void commit(text)}
        onKeyDown={(e) => { if (e.key === "Enter") void commit(text); }} />
      {text !== "" && Number(text) !== row.crews_list && <span className="muted"> {t("settings.list_value", { count: row.crews_list })}</span>}
      {error && <ErrorLine>{t("settings.crews_not_saved", { name: row.name })}</ErrorLine>}
    </>
  );
}

export function SettingsScreen({ load = loadStations, save = saveCrews }: {
  load?: () => Promise<StationsInfo>; save?: typeof saveCrews;
}) {
  const { t, i18n } = useTranslation();
  const revision = useModel()?.revision;
  const [info, setInfo] = useState<StationsInfo | null>(null);
  const [failed, setFailed] = useState<ApiError | null>(null);
  useEffect(() => { load().then(setInfo, (e) => setFailed(e)); }, [load, revision]);

  return (
    <section className="screen" aria-labelledby="settings-title" data-testid="settings">
      <header className="screen-header"><h2 id="settings-title">{t("nav.settings")}</h2></header>
      <div className="screen-body">
        <h3 className="section-title" id="lang-title">{t("settings.language")}</h3>
        <div role="radiogroup" aria-labelledby="lang-title" className="choice-row">
          {LANGS.map((l) => (
            <label key={l} className="check">
              <input type="radio" name="lang" value={l} checked={i18n.language === l}
                onChange={() => void setLanguage(l as AppLang)} />
              {t(`settings.lang.${l}`)}
            </label>
          ))}
        </div>

        <label className="theme-picker">{t("model.theme")}
          <select defaultValue={readTheme()} onChange={e => setTheme(e.target.value as Theme)}>
            {Object.keys(themes).map(key => <option key={key} value={key}>{t("model." + key)}</option>)}
          </select>
        </label>
        <ModelSettings />
        <h3 className="section-title">{t("settings.base_crews")}</h3>
        {failed && <ErrorLine>{t("settings.stations_failed")}</ErrorLine>}
        {info && (["ambulance", "fire"] as const).map((svc) => (
          <table key={svc} className="table" data-testid={`crews-${svc}`}>
            <thead><tr><th>{t(`service.${svc}`)}</th><th>{t("settings.crews")}</th></tr></thead>
            <tbody>
              {info.stations.filter((s) => s.service === svc).map((s) => (
                <tr key={s.id}>
                  <td><span className="mono muted">{s.id}</span> {s.name}</td>
                  <td><CrewsInput row={s} save={save} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        ))}
      </div>
    </section>
  );
}
