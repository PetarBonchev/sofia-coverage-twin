// Putting the task's tool down and taking it up again (core/view/layout rule 4): right click, Esc and the X in the action bar.
import { useCallback } from "react";
import { useMapView } from "../map/MapViewContext";
import { useRecommend } from "../recommend/RecommendContext";
import { useDistrict } from "../scenario/DistrictContext";
import { useIncidents } from "../scenario/IncidentsContext";
import { useStations } from "../scenario/StationsContext";
import { useWorks } from "../scenario/WorksContext";

export function useTool() {
  const { task, tool, setTool } = useMapView();
  const { mode: station, cancel: cancelStation, select: selectStation } = useStations();
  const { picking, setPicking, select: selectWorks } = useWorks();
  const { mode: incident, cancel: cancelIncident, select: selectIncident } = useIncidents();
  const { mode: district, cancel: cancelDistrict, select: selectDistrict } = useDistrict();
  const { closeForm } = useRecommend();
  const moving = station?.kind === "move" || incident?.kind === "move" || district?.kind === "move";
  const inHand = task === "stations" ? station !== null : task === "works" ? picking
    : task === "incident" ? incident !== null : task === "district" && district !== null;
  const putDown = useCallback(() => {
    cancelStation(); cancelIncident(); cancelDistrict(); closeForm();
    if (moving) return;                      // only the move is cancelled
    setPicking(false);
    selectStation(null); selectWorks(null); selectIncident(null); selectDistrict(null);
    setTool(false);
  }, [moving, cancelStation, cancelIncident, cancelDistrict, closeForm, setPicking, selectStation, selectWorks, selectIncident, selectDistrict, setTool]);
  const takeUp = useCallback(() => setTool(true), [setTool]);
  return { tool, inHand, putDown, takeUp };
}
