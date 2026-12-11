import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { useKeys } from "./ui/keys";
import { ScenarioProvider, useScenario } from "./scenario/ScenarioContext";
import { LeftPanel } from "./shell/LeftPanel";
import { MapArea } from "./shell/MapArea";
import { FullResults, ResultsPanel } from "./shell/ResultsPanel";
import { useShell } from "./shell/useShell";
import { Rings } from "./style/Rings";
import "./shell/shell.css";

export default function App() {
  return (
    <ScenarioProvider>
      <Shell />
    </ScenarioProvider>
  );
}

function Shell() {
  const { t } = useTranslation();
  const s = useShell();
  const fullResults = s.screen === "results";
  const { setFullScreen } = s;
  const { undo, redo } = useScenario();
  useKeys(useMemo(() => ({ fullScreen: () => setFullScreen((v) => !v), undo, redo }), [setFullScreen, undo, redo]));
  return (
    <>
      <div className={s.fullScreen ? "app full-screen" : "app"}>
        {!s.fullScreen && (
          <LeftPanel collapsed={s.leftCollapsed} onToggle={s.toggleLeft} screen={s.screen} onNavigate={s.setScreen} />
        )}
        {fullResults && !s.fullScreen ? (
          <FullResults onClose={() => s.setScreen("map")} />
        ) : (
          <MapArea fullScreen={s.fullScreen} onFullScreen={s.setFullScreen} actionBarHidden={s.actionBarHidden}
            onToggleActionBar={s.toggleActionBar} />
        )}
        {!s.fullScreen && !fullResults && <ResultsPanel onExpand={() => s.setScreen("results")} />}
      </div>
      <div className="small-screen" role="alert">
        <Rings size={48} />
        <p>{t("app.small_screen")}</p>
      </div>
    </>
  );
}
