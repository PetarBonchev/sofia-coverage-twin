import { useCallback, useState } from "react";

export type Screen = "map" | "results" | "scenarios" | "compare" | "data_sources" | "settings";

export function useShell() {
  const [leftCollapsed, setLeftCollapsed] = useState(false);
  const [fullScreen, setFullScreen] = useState(false);
  const [actionBarHidden, setActionBarHidden] = useState(false);
  const [screen, setScreen] = useState<Screen>("map");
  return {
    leftCollapsed, toggleLeft: useCallback(() => setLeftCollapsed((v) => !v), []),
    fullScreen, setFullScreen,
    actionBarHidden, toggleActionBar: useCallback(() => setActionBarHidden((v) => !v), []),
    screen, setScreen,
  };
}
