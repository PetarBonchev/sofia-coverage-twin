// The scenario being edited: every edit is undoable (usability rule 10).
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { ApiError } from "../api/client";
import { scenariosApi } from "../api/scenarios";
import { useHistory } from "../ui/history";
import { pinVersion } from "../api/pin";
import { emptyScenario, fromSaved, type SavedScenario, type ScenarioBody } from "./model";

type Patch = Partial<ScenarioBody>;
type Ctx = {
  scenario: ScenarioBody;
  /** A patch, or a function of the scenario as it is when the edit is applied (for edits that waited on the server). */
  edit: (patch: Patch | ((s: ScenarioBody) => Patch)) => void;
  undo: () => void; redo: () => void; canUndo: boolean; canRedo: boolean;
  name: string; setName: (n: string) => void;
  saved: SavedScenario | null; dirty: boolean;
  saving: boolean; error: ApiError | null;
  save: () => Promise<void>;
  open: (s: SavedScenario) => void;
  load: (body: ScenarioBody) => void;
  newScenario: () => void;
  /** Changes when another scenario takes the editor's place: results of the previous one no longer apply. */
  session: Session;
};

export type Session = { n: number; kind: "start" | "new" | "open" | "load" };

const ScenarioCtx = createContext<Ctx | null>(null);

export function ScenarioProvider({ children, api = scenariosApi }: { children: ReactNode; api?: typeof scenariosApi }) {
  const h = useHistory<ScenarioBody>(emptyScenario());
  const [name, setName] = useState("");
  const [saved, setSaved] = useState<SavedScenario | null>(null);
  const [savedBody, setSavedBody] = useState<ScenarioBody | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [session, setSession] = useState<Session>({ n: 0, kind: "start" });
  const next = useCallback((kind: Session["kind"]) => setSession((s) => ({ n: s.n + 1, kind })), []);
  const { update, value, reset } = h;

  const edit = useCallback<Ctx["edit"]>((patch) => update((s) => ({ ...s, ...(typeof patch === "function" ? patch(s) : patch) })), [update]);

  const save = useCallback(async () => {
    setSaving(true);
    setError(null);
    try {
      const s = await api.save(name.trim() || null, value);
      setSaved(s);
      setSavedBody(value);
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(0, { code: "server", message_key: "error.server", params: {} }));
    } finally {
      setSaving(false);
    }
  }, [api, name, value]);

  const open = useCallback((s: SavedScenario) => {
    const body = fromSaved(s.scenario);
    reset(body);
    setName(s.name ?? "");
    setSaved(s);
    setSavedBody(body);
    setError(null);
    next("open");
  }, [reset, next]);

  // a scenario from a link (export/logic rule 4): shown as it is, not saved yet
  const load = useCallback((body: ScenarioBody) => {
    reset(fromSaved(body));
    setName("");
    setSaved(null);
    setSavedBody(null);
    setError(null);
    next("load");
  }, [reset, next]);

  const newScenario = useCallback(() => {
    pinVersion(null);
    reset(emptyScenario());
    setName("");
    setSaved(null);
    setSavedBody(null);
    setError(null);
    next("new");
  }, [reset, next]);

  const ctx = useMemo<Ctx>(() => ({
    scenario: value, edit, undo: h.undo, redo: h.redo, canUndo: h.canUndo, canRedo: h.canRedo,
    name, setName, saved, dirty: savedBody !== value || (saved?.name ?? "") !== name,
    saving, error, save, open, load, newScenario, session,
  }), [value, edit, h.undo, h.redo, h.canUndo, h.canRedo, name, saved, savedBody, saving, error, save, open, load, newScenario, session]);

  return <ScenarioCtx.Provider value={ctx}>{children}</ScenarioCtx.Provider>;
}

export function useScenario(): Ctx {
  const c = useContext(ScenarioCtx);
  if (!c) throw new Error("useScenario outside ScenarioProvider");
  return c;
}
