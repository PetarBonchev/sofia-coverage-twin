// A view with nothing to draw yet says what it needs, over a blurred map (core/view/layout rule 5).
import { useTranslation } from "react-i18next";
import { useRun } from "../run/RunContext";
import { useScenario } from "../scenario/ScenarioContext";
import { useMapView } from "./MapViewContext";

export function ViewHint() {
  const { t } = useTranslation();
  const { view, task } = useMapView();
  const { result, computing } = useRun();
  const { scenario } = useScenario();
  const text =
    view === "areas" && !result ? t(computing ? "map.hint.computing" : "map.hint.areas")
    : view === "routes" && scenario.incidents.length === 0 ? t(task === "incident" ? "map.hint.routes" : "map.hint.routes_task")
    : null;
  if (!text) return null;
  return <div className="view-hint" data-testid="view-hint"><p role="status">{text}</p></div>;
}
