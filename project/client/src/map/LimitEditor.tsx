import { useState } from "react";
import { useTranslation } from "react-i18next";
import { saveModel, useModel } from "../screens/model";
import type { Service } from "./MapViewContext";

export function LimitEditor({ service, close }: { service: Service; close: () => void }) {
  const { t } = useTranslation();
  const model = useModel();
  const keys = service === "fire" ? ["fire"] : ["ambulance", "ambulance_long"];
  const [values, set] = useState<Record<string, string>>({});
  const [failed, fail] = useState(false);
  const [pending, wait] = useState(false);
  if (!model) return <div className="limit-editor box">{t("model.unavailable")}</div>;
  const base = { ...model.values.limit_s as Record<string, number>, cutoff: Number(model.values.cutoff) } as Record<string, number>;
  const defaults = model.schema.limit_s.default as Record<string, number>;
  const save = async (reset: boolean) => {
    const seconds = (k: string) => k in values ? Math.round(Number(values[k]) * 60) : base[k];
    const cutoff = reset ? Number(model.schema.cutoff.default) : seconds("cutoff");
    const limit_s = Object.fromEntries(keys.map(k => [k, reset ? defaults[k] : seconds(k)]));
    if (Object.values(limit_s).some(s => s < 30 || s >= cutoff) ||
      limit_s.ambulance >= limit_s.ambulance_long || cutoff > 10800) { fail(true); return; }
    wait(true);
    try { await saveModel({ limit_s, cutoff }); close(); }
    catch { fail(true); } finally { wait(false); }
  };
  return <form className="limit-editor base-editor box" onSubmit={e => { e.preventDefault(); void save(false); }}>
    <strong>{t("model.edit")}</strong>
    {[...keys, "cutoff"].map((k, i) => <label key={k}>{t("model.fields." + k)}
      <input type="number" step="any" autoFocus={!i} required value={values[k] ?? base[k] / 60}
        onChange={e => { set({ ...values, [k]: e.target.value }); fail(false); }} />
    </label>)}
    {failed && <small role="alert" className="status-error">{t("model.order")}</small>}
    <div className="model-actions"><button disabled={pending} className="btn btn-primary">{t("ui.apply")}</button>
      <button disabled={pending} type="button" className="btn" onClick={() => void save(true)}>{t("model.reset")}</button></div>
  </form>;
}
