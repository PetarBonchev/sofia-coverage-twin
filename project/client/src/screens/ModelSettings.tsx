import { useState } from "react";
import { useTranslation } from "react-i18next";
import { saveModel, useModel, type Parameter, type Value } from "./model";

const groups = ["ambulance", "limits", "travel", "routing", "weather", "population", "recommend", "districts", "live", "data"];
const research = "https://github.com/PetarBonchev/sofia-coverage-twin/blob/main/project/research/";

export function mapNumbers(value: Value, fn: (n: number, path: string) => number, path = ""): Value {
  if (typeof value === "number") return fn(value, path);
  const visit = (item: Value, key: string) => mapNumbers(item, fn, path ? path + "." + key : key);
  if (Array.isArray(value)) return value.map((v, i) => visit(v, String(i)));
  return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, visit(v, k)]));
}

function Row({ id, spec, value }: { id: string; spec: Parameter; value: Value }) {
  const { t } = useTranslation();
  const [draft, set] = useState<Record<string, string>>({});
  const [error, fail] = useState(false);
  const [pending, wait] = useState(false);
  const factor = spec.group === "limits" ? 60 : 1;
  const unit = factor === 60 ? "min" : spec.unit.replace(/[,:]$/, "");
  const [min, max] = spec.bounds.map(n => n / factor);
  const label = t("model.names." + id + ".name");
  const fields: Record<string, number> = {};
  const defaults: Record<string, number> = {};
  if (!spec.readonly) {
    mapNumbers(value, (n, k) => fields[k] = n / factor);
    mapNumbers(spec.default, (n, k) => defaults[k] = n / factor);
  }
  const invalid = Object.values(draft).some(s => !s || !Number.isFinite(+s) || +s < min || +s > max ||
    (spec.integer && !Number.isInteger(+s)));
  const commit = async (reset: boolean) => {
    wait(true);
    try {
      await saveModel({ [id]: reset ? null : mapNumbers(value, (n, k) => k in draft ? +draft[k] * factor : n) });
      set({}); fail(false);
    } catch { fail(true); } finally { wait(false); }
  };
  return <section className="model-row" data-testid={"model-" + id}>
    <div><strong>{label}</strong><p>{t("model.names." + id + ".meaning")}</p>
      <a href={research + (spec.group === "ambulance" ? "ambulance-model" : "parameters") + ".md"}
        target="_blank" rel="noreferrer">{t("model.starting")}</a> · <small>{spec.spec}</small>
    </div>
    {spec.readonly ? <details><summary>{t("model.table")}</summary><pre>{JSON.stringify(value, null, 2)}</pre></details> :
      <form onSubmit={e => { e.preventDefault(); if (!invalid) void commit(false); }} noValidate>
        <div className="model-fields">{Object.entries(fields).map(([key, n]) => (
          <label key={key}>{key && <span>{key.split(".").map(x => t("model.fields." + x, { defaultValue: x })).join(" · ")}</span>}
            <input type="number" aria-label={label + " " + key} min={min} max={max} step={spec.integer ? 1 : "any"}
              value={draft[key] ?? +n.toFixed(7)} onChange={e => { set({ ...draft, [key]: e.target.value }); fail(false); }} />
            {t("model.units." + unit, { defaultValue: unit })}
            {n !== defaults[key] && <small>{t("model.default", { value: +defaults[key].toFixed(7) })}</small>}
          </label>))}</div>
        <small className={invalid ? "status-error" : "muted"} role={invalid ? "alert" : undefined}>
          {t(spec.integer ? "model.whole" : "model.range", { min, max })} {t("model.units." + unit, { defaultValue: unit })}</small>
        {error && <div role="alert" className="status-error">{t(spec.group === "limits" ? "model.order" : "model.failed")}</div>}
        <div className="model-actions"><button className="btn btn-primary" disabled={pending || invalid || !Object.keys(draft).length}>{t("ui.apply")}</button>
          <button type="button" className="btn" disabled={pending} onClick={() => void commit(true)}>{t("model.reset")}</button></div>
      </form>}
  </section>;
}

export function ModelSettings() {
  const { t } = useTranslation();
  const model = useModel();
  const [error, fail] = useState("");
  return <div className="model-settings">
    <h3 className="section-title">{t("model.title")}</h3>
    <p>{t("model.shared")}</p>
    {!model && <p>{t("model.unavailable")}</p>}
    {model && groups.map(group => {
      const rows = Object.entries(model.schema).filter(([, p]) => p.group === group);
      const reset = () => saveModel(Object.fromEntries(rows.filter(([, p]) => !p.readonly).map(([k]) => [k, null])))
        .then(() => fail(""), () => fail(group));
      return <details key={group} data-testid={"group-" + group}>
        <summary>{t("model.groups." + group)} <small>({rows.length})</small></summary>
        <button className="btn" onClick={reset}>{t("model.resetGroup")}</button>
        {error === group && <p role="alert">{t("model.failed")}</p>}
        {rows.map(([key, spec]) => <Row key={key + JSON.stringify(model.values[key])} id={key} spec={spec} value={model.values[key]} />)}
      </details>;
    })}
  </div>;
}
