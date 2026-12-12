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
import { StreetColours } from "../map/StreetColours";
import { TopStrip } from "../map/TopStrip";
import { ScenarioPicker } from "../scenario/ScenarioPicker";
import { Glyph, GlyphButton } from "../style/glyphs";

export function MapArea({ fullScreen, onFullScreen, actionBarHidden, onToggleActionBar }: {
  fullScreen: boolean; onFullScreen: (v: boolean) => void; actionBarHidden: boolean; onToggleActionBar: () => void;
}) {
  const { t } = useTranslation();
  const st = useStations();
  const wk = useWorks();
  const [map, setMap] = useState<MapLibreMap | null>(null);
  // Tiles always name their data version, so a cached tile of an older version is never shown.
  const [version, setVersion] = useState<string | null | undefined>(undefined);
  useEffect(() => {
    let gone = false;
    api<{ versions: { id: string }[] }>("GET", "/data-sources")
      .then((d) => !gone && setVersion(d.versions[0]?.id ?? null))
      .catch(() => !gone && setVersion(null));
    return () => { gone = true; };
  }, []);
  const ctx = useMemo(() => ({ map, setMap }), [map]);
  const locate = () => navigator.geolocation?.getCurrentPosition(
    (p) => map?.flyTo({ center: [p.coords.longitude, p.coords.latitude], zoom: 15 }),
    () => {},
  );
  return (
    <MapContext.Provider value={ctx}>
    <PopulationProvider>
    <StreetColours />
    <AreaLayer />
    <PopulationLayer />
    <WorksLayer />
    <StationLayer />
    <MapFocus />
    <main className="map-area" aria-label={t("map.label")}>
      {version !== undefined ? <BaseMap dataVersion={version} /> : <div className="map-canvas" data-testid="map-canvas" />}
      {!fullScreen && <TopStrip />}
      {!fullScreen && <StationEditor />}
      {!fullScreen && !st.selected && st.mode === null && <WorksEditor />}
      {!fullScreen && <WorksLegend />}
      <div className="map-controls box" role="group" aria-label={t("map.label")} data-testid="map-controls">
        <GlyphButton name="plus" label={t("map.zoom_in")} onClick={() => map?.zoomIn()} />
        <GlyphButton name="minus" label={t("map.zoom_out")} onClick={() => map?.zoomOut()} />
        <GlyphButton name="compass" label={t("map.north")} onClick={() => map?.resetNorthPitch()} />
        <GlyphButton name="locate" label={t("map.locate")} onClick={locate} />
        {!fullScreen && <GlyphButton name="expand" label={t("map.full_screen")} onClick={() => onFullScreen(true)} />}
      </div>
      {fullScreen && (
        <div className="restore">
          <button type="button" className="btn" onClick={() => onFullScreen(false)}>
            <Glyph name="collapse" /> {t("map.restore")}
          </button>
        </div>
      )}
      {!fullScreen && !actionBarHidden && (
        <div className="action-bar" role="toolbar" aria-label={t("actions.label")} data-testid="action-bar">
          <button type="button" className={st.mode?.kind === "add" ? "btn on" : "btn"} aria-label={t("actions.station")}
            title={t("actions.station")} aria-pressed={st.mode?.kind === "add"} disabled={!st.base}
            onClick={() => { st.select(null); wk.setPicking(false); wk.select(null);
              st.setMode(st.mode?.kind === "add" ? null : { kind: "add", service: "ambulance", crews: 1 }); }}>
            <Glyph name="station" /> <span className="btn-label">{t("actions.station")}</span></button>
          <button type="button" className={st.mode?.kind === "pick" ? "btn on" : "btn"} aria-label={t("actions.crews")}
            title={t("actions.crews")} aria-pressed={st.mode?.kind === "pick"} disabled={!st.base}
            onClick={() => { wk.setPicking(false); wk.select(null); st.setMode(st.mode?.kind === "pick" ? null : { kind: "pick" }); }}>
            <Glyph name="station" /> <span className="btn-label">{t("actions.crews")}</span></button>
          <button type="button" className={wk.picking ? "btn on" : "btn"} aria-label={t("actions.works")} title={t("actions.works")}
            aria-pressed={wk.picking} onClick={() => { st.setMode(null); st.select(null); wk.setPicking(!wk.picking); }}>
            <Glyph name="works" /> <span className="btn-label">{t("actions.works")}</span></button>
          <button type="button" className="btn" aria-label={t("actions.district")} title={t("actions.district")}><Glyph name="district" /> <span className="btn-label">{t("actions.district")}</span></button>
          <button type="button" className="btn" aria-label={t("actions.incident")} title={t("actions.incident")}><Glyph name="incident" /> <span className="btn-label">{t("actions.incident")}</span></button>
          <button type="button" className="btn btn-primary">{t("actions.recommend")}</button>
          <ScenarioPicker />
          <GlyphButton name="chevronDown" label={t("actions.hide_bar")} onClick={onToggleActionBar} />
        </div>
      )}
      {!fullScreen && actionBarHidden && (
        <div className="action-bar">
          <GlyphButton name="chevronRight" label={t("actions.show_bar")} onClick={onToggleActionBar} />
        </div>
      )}
    </main>
    </PopulationProvider>
    </MapContext.Provider>
  );
}
