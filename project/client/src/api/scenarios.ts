import type { SavedScenario, ScenarioBody } from "../scenario/model";
import { api } from "./client";

export const scenariosApi = {
  list: () => api<{ scenarios: SavedScenario[] }>("GET", "/scenarios").then((r) => r.scenarios),
  get: (id: string) => api<SavedScenario>("GET", `/scenarios/${encodeURIComponent(id)}`),
  save: (name: string | null, scenario: ScenarioBody) => api<SavedScenario>("POST", "/scenarios", { name, scenario }),
  remove: (id: string) => api<void>("DELETE", `/scenarios/${encodeURIComponent(id)}`),
};
