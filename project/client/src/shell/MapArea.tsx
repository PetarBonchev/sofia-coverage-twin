import { MapDetails, Outlines, DistrictLabels } from "../map/MapDetails";
import { useMapView } from "../map/MapViewContext";
import { ChangeFeedback } from "../run/ChangeFeedback";
import { Activity } from "../run/activity";
import { useLayoutEffect, useEffect, useMemo, useState } from "react";
import { api } from "../api/client";
import type { Map as MapLibreMap, MapMouseEvent } from "maplibre-gl";
import { useTranslation } from "react-i18next";
import { BaseMap } from "../map/BaseMap";
import { MapContext } from "../map/MapContext";
import { AreaLayer } from "../map/AreaLayer";
import { PopulationLayer, PopulationProvider } from "../map/PopulationView";
import { StationDraft, StationEditor, StationLayer } from "../map/StationLayer";
import { useStations } from "../scenario/StationsContext";
import { useWorks } from "../scenario/WorksContext";
import { WorksLayer, WorksLegend, WorksOptions } from "../map/WorksLayer";
import { MapFocus } from "../map/FocusContext";
import { DispatchProvider, IncidentEditor, IncidentLayer, RoutesLayer, IncidentDraft } from "../map/RoutesView";
import { useIncidents } from "../scenario/IncidentsContext";
import { useDistrict } from "../scenario/DistrictContext";
import { DistrictEditor, DistrictLayer, DistrictLegend } from "../map/DistrictLayer";
import { useRecommend } from "../recommend/RecommendContext";
import { RecommendForm, RecommendLayer } from "../recommend/RecommendViews";
import { CompareLayer, CompareLegend } from "../compare/CompareViews";
import { LinkOpener } from "../export/LinkOpener";
import { onPinned, pinnedVersion } from "../api/pin";
import { StreetColours } from "../map/StreetColours";
import { TopStrip } from "../map/TopStrip";
import { ViewHint } from "../map/ViewHint";
import { use3d } from "../map/view3d";
import { VIEW_3D } from "../map/style";
import { ScenarioPicker } from "../scenario/ScenarioPicker";
import { useTool } from "./useTool";
import { Glyph, GlyphButton } from "../style/glyphs";

export function MapArea({ fullScreen, onFullScreen, buttonsHidden, onToggleButtons }: {
  fullScreen: boolean; onFullScreen: (v: boolean) => void; buttonsHidden: boolean; onToggleButtons: () => void;
}) {
  const shown = !buttonsHidden;   // the map buttons: top strip, editors, legends and the action bar
  const { t } = useTranslation();
  const st = useStations();
  const wk = useWorks();
  const inc = useIncidents();
  const dis = useDistrict();
  const rec = useRecommend();
  // one thing is chosen at a time: choosing a station, an incident or works lets go of the others
  useEffect(() => { if (st.selected) { inc.select(null); wk.select(null); dis.select(null); } }, [st.selected?.id]);          // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (inc.selected !== null) { st.select(null); wk.select(null); dis.select(null); } }, [inc.selected]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (wk.selected !== null) { st.select(null); inc.select(null); dis.select(null); } }, [wk.selected]);    // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (dis.selected !== null) { st.select(null); inc.select(null); wk.select(null); } }, [dis.selected]);   // eslint-disable-line react-hooks/exhaustive-deps
  const stopAll = () => { st.setMode(null); wk.setPicking(false); inc.setMode(null); dis.setMode(null); rec.closeForm(); };
  const { task, setView, view } = useMapView();
  const { tool, inHand, putDown, takeUp } = useTool();
  useLayoutEffect(() => {
    stopAll();
    st.select(null); inc.select(null); wk.select(null); dis.select(null);
    if (task === "works" || task === "incident" || task === "recommend" || (task !== "explore" && view === "routes")) setView("streets");
  }, [task]);
  // with the tool in hand the Stations task is always adding (a moved station hands back to adding); the Works task always picks
  useLayoutEffect(() => {
    if (tool && task === "stations" && st.mode === null && st.base) st.setMode({ kind: "add", ...st.draft });
  }, [tool, task, st.mode, st.base]);   // eslint-disable-line react-hooks/exhaustive-deps
  useLayoutEffect(() => { if (tool && task === "works" && !wk.picking) wk.setPicking(true); }, [tool, task, wk.picking]);
  useLayoutEffect(() => { if (tool && task === "incident" && inc.mode === null) inc.setMode({ kind: "add" }); }, [tool, task, inc.mode]);   // eslint-disable-line react-hooks/exhaustive-deps
  // once a layout is chosen, the District task keeps placing it
  useLayoutEffect(() => { if (tool && task === "district" && dis.mode === null && dis.last) dis.choose(dis.last); }, [tool, task, dis.mode, dis.last]);   // eslint-disable-line react-hooks/exhaustive-deps
  const [map, setMap] = useState<MapLibreMap | null>(null);
  // a right click puts the tool down; a right drag still turns the map (MapLibre reports no context menu then)
  useEffect(() => {
    if (!map || !inHand) return;
    const down = (e: MapMouseEvent) => { e.originalEvent.preventDefault(); putDown(); };
    map.on("contextmenu", down);
    return () => { map.off("contextmenu", down); };
  }, [map, inHand, putDown]);
  // a choice in the action bar is for the next click, so it takes the tool up again; with works open it edits those
  const choosing = () => { if (!tool && !(task === "works" && wk.selected !== null)) takeUp(); };
  // without the top strip, the notes, legends and map buttons move up into its place
  const strip = shown && (task === "explore" || task === "incident");
  // Tiles always name their data version, so a cached tile of an older version is never shown.
  // A pinned version (an opened link) is used when it is still here; otherwise the newest.
  const [versions, setVersions] = useState<string[] | null | undefined>(undefined);
  const [pinned, setPinned] = useState<string | null>(pinnedVersion());
  useEffect(() => onPinned(setPinned), []);
  useEffect(() => {
    let gone = false;
    api<{ versions: { id: string }[] }>("GET", "/data-sources")
      .then((d) => !gone && setVersions(d.versions.map((v) => v.id)))
      .catch(() => !gone && setVersions(null));
    return () => { gone = true; };
  }, []);
  const version = versions === undefined ? undefined
    : versions === null ? null : pinned && versions.includes(pinned) ? pinned : versions[0] ?? null;
  const ctx = useMemo(() => ({ map, setMap }), [map]);
  // the 3D switch appears where 3D begins, and stays there to turn it back on
  const [on3d, set3d] = use3d();
  const [close, setClose] = useState(false);
  useEffect(() => {
    if (!map) return;
    const z = () => setClose(map.getZoom() >= VIEW_3D.zoom);
    z();
    map.on("zoomend", z);
    return () => { map.off("zoomend", z); };
  }, [map]);
  const locate = () => navigator.geolocation?.getCurrentPosition(
    (p) => map?.flyTo({ center: [p.coords.longitude, p.coords.latitude], zoom: 15 }),
    () => {},
  );
  return (
    <MapContext.Provider value={ctx}>
    <PopulationProvider>
    <DispatchProvider>
    <StreetColours />
    <AreaLayer />
    <PopulationLayer />
    <DistrictLayer />
    <RecommendLayer />
    <CompareLayer />
    <LinkOpener />
    <WorksLayer />
    <RoutesLayer />
    <IncidentLayer />
    <StationLayer />
    <MapFocus />
    <DistrictLabels version={version} />
    <MapDetails />
    <main className={strip ? "map-area" : "map-area no-strip"} aria-label={t("map.label")}>
      {version !== undefined ? <BaseMap dataVersion={version} /> : <div className="map-canvas" data-testid="map-canvas" />}
      <ViewHint />
      {strip && <TopStrip />}
      {shown && <StationEditor />}
      {shown && <RecommendForm />}
      {shown && !rec.formOpen && !st.selected && st.mode === null && <IncidentEditor />}
      {shown && !st.selected && st.mode === null && inc.selected === null && inc.mode === null && <DistrictEditor />}
      {shown && <div className="map-legends">
        <div className="legends box"><CompareLegend /><WorksLegend /><DistrictLegend /></div>
        <div className="feedback"><ChangeFeedback /><Activity /></div>
      </div>}
      <Outlines />
      <div className="map-controls box" role="group" aria-label={t("map.label")} data-testid="map-controls">
        <GlyphButton name="plus" label={t("map.zoom_in")} onClick={() => map?.zoomIn()} />
        <GlyphButton name="minus" label={t("map.zoom_out")} onClick={() => map?.zoomOut()} />
        <GlyphButton name="compass" label={t("map.north")} onClick={() => map?.resetNorthPitch()} />
        <GlyphButton name="locate" label={t("map.locate")} onClick={locate} />
        {/* one control in one place: it enters full screen and, there, brings the panels back */}
        <GlyphButton name={fullScreen ? "collapse" : "expand"} label={t(fullScreen ? "map.restore" : "map.full_screen")}
          onClick={() => onFullScreen(!fullScreen)} />
        <GlyphButton name={buttonsHidden ? "eyeOff" : "eye"} label={t(buttonsHidden ? "map.show_buttons" : "map.hide_buttons")}
          onClick={onToggleButtons} />
      </div>
      {/* zoomed in, the 3D switch pops up in the corner left of the controls; it goes when zooming out */}
      {close && (
        <button type="button" className="btn box view-3d" aria-pressed={on3d} title={t("map.view_3d")} data-testid="view-3d"
          onClick={() => set3d(!on3d)}>
          <Glyph name="cube" size={18} /> <span>{t("map.view_3d_short")}</span>
        </button>
      )}
      {shown && (
        <div className="action-bar" role="toolbar" aria-label={t("actions.label")} data-testid="action-bar">
          <div className="tool-options" onClick={choosing}>
          {task === "stations" && <StationDraft />}
          {task === "works" && <WorksOptions />}
          {task === "district" && <button type="button" className={dis.mode ? "btn on" : "btn"} aria-label={t("actions.district")} title={t("actions.district")}
            aria-pressed={dis.mode !== null} disabled={!dis.presets?.length}
            onClick={() => { const was = dis.mode?.kind === "choose"; stopAll(); st.select(null); wk.select(null); inc.select(null); dis.select(null);
              if (was) { if (dis.last) dis.choose(dis.last); } else dis.setMode({ kind: "choose" }); }}>
            <Glyph name="district" /> <span className="btn-label">{dis.last ? t(`district.types.${dis.last.type}`) : t("actions.district")}</span></button>}
          {task === "incident" && <IncidentDraft />}
          </div>
          {inHand && <GlyphButton name="close" label={t("actions.put_down")} onClick={putDown} />}
          {!tool && (task === "stations" || task === "works" || task === "incident" || (task === "district" && dis.last)) &&
            <GlyphButton name="plus" label={t("actions.take_up")} onClick={takeUp} />}
          {task === "recommend" && <button type="button" className={rec.formOpen ? "btn btn-primary on" : "btn btn-primary"} aria-pressed={rec.formOpen}
            onClick={() => { if (rec.formOpen) { rec.closeForm(); return; } stopAll(); st.select(null); wk.select(null); inc.select(null); dis.select(null); rec.openForm(); }}>
            {t("actions.recommend")}</button>}
          {task === "explore" && <ScenarioPicker />}
        </div>
      )}
    </main>
    </DispatchProvider>
    </PopulationProvider>
    </MapContext.Provider>
  );
}
