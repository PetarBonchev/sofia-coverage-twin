import { useCallback, useState } from "react";

export type Screen = "map" | "results" | "scenarios" | "compare" | "data_sources" | "settings";

export function useShell() {
  const [leftCollapsed, setLeftCollapsed] = useState(false);
  const [rightCollapsed, setRightCollapsed] = useState(false);
  const [fullScreen, setFullScreen] = useState(false);
  const [buttonsHidden, setButtonsHidden] = useState(false);
  const [screen, setScreen] = useState<Screen>("map");
  return {
    leftCollapsed, toggleLeft: useCallback(() => setLeftCollapsed((v) => !v), []),
    rightCollapsed, toggleRight: useCallback(() => setRightCollapsed((v) => !v), []),
    fullScreen, setFullScreen,
    buttonsHidden, toggleButtons: useCallback(() => setButtonsHidden((v) => !v), []),
    screen, setScreen,
  };
}
