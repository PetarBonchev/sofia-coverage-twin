import { usePanels } from "./shell/panels";
import { useModelSync } from "./screens/model";
import { useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { useKeys } from "./ui/keys";
import { ScenarioProvider, useScenario } from "./scenario/ScenarioContext";
import { MapViewProvider } from "./map/MapViewContext";
import { RunProvider } from "./run/RunContext";
import { KpiProvider } from "./results/KpiContext";
import { EditProviders } from "./scenario/EditProviders";
import { RecommendProvider } from "./recommend/RecommendContext";
import { CompareProvider } from "./compare/CompareContext";
import { FullCompare } from "./compare/CompareViews";
import { LeftPanel } from "./shell/LeftPanel";
import { MapArea } from "./shell/MapArea";
import { FullResults, ResultsPanel } from "./shell/ResultsPanel";
import { useTool } from "./shell/useTool";
import { useShell } from "./shell/useShell";
import { Rings } from "./style/Rings";
import { DataSourcesScreen } from "./screens/DataSourcesScreen";
import { SettingsScreen } from "./screens/SettingsScreen";
import "./shell/shell.css";

export default function App() {
  return (
    <ScenarioProvider>
      <RunProvider>
        <KpiProvider>
          <MapViewProvider>
            <EditProviders>
              <RecommendProvider>
                <CompareProvider>
                  <Shell />
                </CompareProvider>
              </RecommendProvider>
            </EditProviders>
          </MapViewProvider>
        </KpiProvider>
      </RunProvider>
    </ScenarioProvider>
  );
}

function Shell() {
  const { t } = useTranslation();
  useModelSync();
  const s = useShell();
  const fullResults = s.screen === "results" || s.screen === "compare";
  const fullScreenScreen = s.screen === "data_sources" || s.screen === "settings";
  const panels = usePanels(!s.fullScreen && !s.leftCollapsed, !s.fullScreen && !s.rightCollapsed && !fullResults && !fullScreenScreen);
  const { setFullScreen } = s;
  const { undo, redo } = useScenario();
  const { putDown: cancel } = useTool();
  useKeys(useMemo(() => ({ fullScreen: () => setFullScreen((v) => !v), undo, redo, cancel }), [setFullScreen, undo, redo, cancel]));
  return (
    <>
      <div style={panels.style} className={s.fullScreen ? "app full-screen" : "app"}>
        {panels.handles}
        {!s.fullScreen && (
          <LeftPanel collapsed={s.leftCollapsed} onToggle={s.toggleLeft} screen={s.screen} onNavigate={s.setScreen} />
        )}
        {!s.fullScreen && s.screen === "data_sources" ? (
          <DataSourcesScreen />
        ) : !s.fullScreen && s.screen === "settings" ? (
          <SettingsScreen />
        ) : fullResults && !s.fullScreen ? (
          s.screen === "compare" ? <FullCompare onClose={() => s.setScreen("map")} /> : <FullResults onClose={() => s.setScreen("map")} />
        ) : (
          <MapArea fullScreen={s.fullScreen} onFullScreen={s.setFullScreen} buttonsHidden={s.buttonsHidden}
            onToggleButtons={s.toggleButtons} />
        )}
        {!s.fullScreen && !fullResults && !fullScreenScreen && <ResultsPanel onExpand={() => s.setScreen("results")} onCompare={() => s.setScreen("compare")}
          collapsed={s.rightCollapsed} onToggle={s.toggleRight} />}
      </div>
      <div className="small-screen" role="alert">
        <Rings size={48} />
        <p>{t("app.small_screen")}</p>
      </div>
    </>
  );
}
