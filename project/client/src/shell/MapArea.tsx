import { MapDetails, Outlines, DistrictLabels } from "../map/MapDetails";
import { useMapView } from "../map/MapViewContext";
import { ChangeFeedback } from "../run/ChangeFeedback";
import { Activity } from "../run/activity";
import { useEffect, useMemo, useState } from "react";
import { api } from "../api/client";
import type { Map as MapLibreMap } from "maplibre-gl";
import { useTranslation } from "react-i18next";
import { BaseMap } from "../map/BaseMap";
import { MapContext } from "../map/MapContext";
import { AreaLayer } from "../map/AreaLayer";
import { PopulationLayer, PopulationProvider } from "../map/PopulationView";
import { StationEditor, StationLayer } from "../map/StationLayer";
import { useStations } from "../scenario/StationsContext";
import { useWorks } from "../scenario/WorksContext";
import { WorksEditor, WorksLayer, WorksLegend } from "../map/WorksLayer";
import { MapFocus } from "../map/FocusContext";
import { DispatchProvider, IncidentEditor, IncidentLayer, RoutesLayer } from "../map/RoutesView";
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
  useEffect(() => {
    stopAll();
    st.select(null); inc.select(null); wk.select(null); dis.select(null);
    if (task === "works" || task === "incident" || task === "recommend" || (task !== "explore" && view === "routes")) setView("streets");
  }, [task]);
  const [map, setMap] = useState<MapLibreMap | null>(null);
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
    <main className="map-area" aria-label={t("map.label")}>
      {version !== undefined ? <BaseMap dataVersion={version} /> : <div className="map-canvas" data-testid="map-canvas" />}
      <ViewHint />
      {shown && (task === "explore" || task === "incident") && <TopStrip />}
      {shown && <StationEditor />}
      {shown && <RecommendForm />}
      {shown && !rec.formOpen && !st.selected && st.mode === null && <IncidentEditor />}
      {shown && !st.selected && st.mode === null && inc.selected === null && inc.mode === null && <DistrictEditor />}
      {shown && !st.selected && st.mode === null && inc.selected === null && inc.mode === null
        && dis.selected === null && dis.mode === null && <WorksEditor />}
      {shown && <div className="map-legends">
        <CompareLegend /><WorksLegend /><DistrictLegend />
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
          {task === "stations" && <button type="button" className={st.mode?.kind === "add" ? "btn on" : "btn"} aria-label={t("actions.station")}
            title={t("actions.station")} aria-pressed={st.mode?.kind === "add"} disabled={!st.base}
            onClick={() => { const was = st.mode?.kind === "add"; stopAll(); st.select(null); wk.select(null); inc.select(null);
              st.setMode(was ? null : { kind: "add", service: "ambulance", crews: 1 }); }}>
            <Glyph name="station" /> <span className="btn-label">{t("actions.station")}</span></button>}
          {task === "stations" && <button type="button" className={st.mode?.kind === "pick" ? "btn on" : "btn"} aria-label={t("actions.crews")}
            title={t("actions.crews")} aria-pressed={st.mode?.kind === "pick"} disabled={!st.base}
            onClick={() => { const was = st.mode?.kind === "pick"; stopAll(); wk.select(null); inc.select(null); st.setMode(was ? null : { kind: "pick" }); }}>
            <Glyph name="station" /> <span className="btn-label">{t("actions.crews")}</span></button>}
          {task === "works" && <button type="button" className={wk.picking ? "btn on" : "btn"} aria-label={t("actions.works")} title={t("actions.works")}
            aria-pressed={wk.picking} onClick={() => { const was = wk.picking; stopAll(); st.select(null); inc.select(null); wk.setPicking(!was); }}>
            <Glyph name="works" /> <span className="btn-label">{t("actions.works")}</span></button>}
          {task === "district" && <button type="button" className={dis.mode ? "btn on" : "btn"} aria-label={t("actions.district")} title={t("actions.district")}
            aria-pressed={dis.mode !== null} disabled={!dis.presets?.length}
            onClick={() => { const was = dis.mode !== null; stopAll(); st.select(null); wk.select(null); inc.select(null); dis.select(null);
              dis.setMode(was ? null : { kind: "choose" }); }}>
            <Glyph name="district" /> <span className="btn-label">{t("actions.district")}</span></button>}
          {task === "incident" && <button type="button" className={inc.mode?.kind === "add" ? "btn on" : "btn"} aria-label={t("actions.incident")}
            title={t("actions.incident")} aria-pressed={inc.mode?.kind === "add"}
            onClick={() => { const was = inc.mode?.kind === "add"; stopAll(); st.select(null); wk.select(null); inc.select(null);
              inc.setMode(was ? null : { kind: "add", ambulance: 1, fire: 0 }); }}>
            <Glyph name="incident" /> <span className="btn-label">{t("actions.incident")}</span></button>}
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
