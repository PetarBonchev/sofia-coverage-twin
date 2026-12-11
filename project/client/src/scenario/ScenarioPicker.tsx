// The scenario picker in the action bar (core/view/layout rule 6).
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError } from "../api/client";
import { scenariosApi } from "../api/scenarios";
import { Glyph } from "../style/glyphs";
import { ErrorLine } from "../ui/parts";
import type { SavedScenario } from "./model";
import { useScenario } from "./ScenarioContext";

export function ScenarioPicker({ api = scenariosApi }: { api?: typeof scenariosApi }) {
  const { t } = useTranslation();
  const s = useScenario();
  const [open, setOpen] = useState(false);
  const [list, setList] = useState<SavedScenario[] | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    api.list().then(setList, (e) => setError(e));
    const close = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open, api]);

  const current = s.name || t("scenario.unnamed");
  return (
    <div className="picker" ref={box}>
      <button type="button" className="btn" aria-haspopup="listbox" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="muted">{t("actions.scenario")}</span> <span className="picker-current">{current}</span> <Glyph name="chevronDown" />
      </button>
      {open && (
        <div className="picker-list box">
          <ul role="listbox" aria-label={t("actions.scenario")}>
            <li role="option" aria-selected={false}>
              <button type="button" onClick={() => { s.newScenario(); setOpen(false); }}>
                <Glyph name="plus" /> {t("scenario.new")}
              </button>
            </li>
            {list?.map((x) => (
              <li key={x.id} role="option" aria-selected={s.saved?.id === x.id}>
                <button type="button" onClick={() => { s.open(x); setOpen(false); }}>
                  <span className="mono muted">{x.id}</span> {x.name ?? t("scenario.unnamed")}
                  {s.saved?.id === x.id && <span className="check-mark">✓</span>}
                </button>
              </li>
            ))}
          </ul>
          {error && <ErrorLine>{t("error.load_failed")}</ErrorLine>}
        </div>
      )}
    </div>
  );
}
