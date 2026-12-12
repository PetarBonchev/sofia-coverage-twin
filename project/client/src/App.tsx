import { useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { useKeys } from "./ui/keys";
import { ScenarioProvider, useScenario } from "./scenario/ScenarioContext";
import { MapViewProvider } from "./map/MapViewContext";
import { RunProvider } from "./run/RunContext";
import { KpiProvider } from "./results/KpiContext";
import { StationsProvider, useStations } from "./scenario/StationsContext";
import { FocusProvider } from "./map/FocusContext";
import { WorksProvider, useWorks } from "./scenario/WorksContext";
import { IncidentsProvider, useIncidents } from "./scenario/IncidentsContext";
import { LeftPanel } from "./shell/LeftPanel";
import { MapArea } from "./shell/MapArea";
import { FullResults, ResultsPanel } from "./shell/ResultsPanel";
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
            <FocusProvider>
              <StationsProvider>
                <WorksProvider>
                  <IncidentsProvider>
                    <Shell />
                  </IncidentsProvider>
                </WorksProvider>
              </StationsProvider>
            </FocusProvider>
          </MapViewProvider>
        </KpiProvider>
      </RunProvider>
    </ScenarioProvider>
  );
}

function Shell() {
  const { t } = useTranslation();
  const s = useShell();
  const fullResults = s.screen === "results";
  const fullScreenScreen = s.screen === "data_sources" || s.screen === "settings";
  const { setFullScreen } = s;
  const { undo, redo } = useScenario();
  const { cancel: cancelStation } = useStations();
  const { setPicking } = useWorks();
  const { cancel: cancelIncident } = useIncidents();
  const cancel = useCallback(() => { cancelStation(); setPicking(false); cancelIncident(); }, [cancelStation, setPicking, cancelIncident]);
  useKeys(useMemo(() => ({ fullScreen: () => setFullScreen((v) => !v), undo, redo, cancel }), [setFullScreen, undo, redo, cancel]));
  return (
    <>
      <div className={s.fullScreen ? "app full-screen" : "app"}>
        {!s.fullScreen && (
          <LeftPanel collapsed={s.leftCollapsed} onToggle={s.toggleLeft} screen={s.screen} onNavigate={s.setScreen} />
        )}
        {!s.fullScreen && s.screen === "data_sources" ? (
          <DataSourcesScreen />
        ) : !s.fullScreen && s.screen === "settings" ? (
          <SettingsScreen />
        ) : fullResults && !s.fullScreen ? (
          <FullResults onClose={() => s.setScreen("map")} />
        ) : (
          <MapArea fullScreen={s.fullScreen} onFullScreen={s.setFullScreen} actionBarHidden={s.actionBarHidden}
            onToggleActionBar={s.toggleActionBar} />
        )}
        {!s.fullScreen && !fullResults && !fullScreenScreen && <ResultsPanel onExpand={() => s.setScreen("results")} />}
      </div>
      <div className="small-screen" role="alert">
        <Rings size={48} />
        <p>{t("app.small_screen")}</p>
      </div>
    </>
  );
}
