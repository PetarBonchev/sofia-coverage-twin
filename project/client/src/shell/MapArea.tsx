import { useTranslation } from "react-i18next";
import { Glyph, GlyphButton } from "../style/glyphs";

export function MapArea({ fullScreen, onFullScreen, actionBarHidden, onToggleActionBar }: {
  fullScreen: boolean; onFullScreen: (v: boolean) => void; actionBarHidden: boolean; onToggleActionBar: () => void;
}) {
  const { t } = useTranslation();
  return (
    <main className="map-area" aria-label={t("map.label")}>
      <div className="map-canvas" data-testid="map-canvas" />
      {!fullScreen && (
        <div className="top-strip" data-testid="top-strip">
          <div className="top-left" data-testid="top-strip-left" />
          <div className="top-right" data-testid="top-strip-right" />
        </div>
      )}
      <div className="map-controls box" role="group" aria-label={t("map.label")} data-testid="map-controls">
        <GlyphButton name="plus" label={t("map.zoom_in")} />
        <GlyphButton name="minus" label={t("map.zoom_out")} />
        <GlyphButton name="compass" label={t("map.north")} />
        <GlyphButton name="locate" label={t("map.locate")} />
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
          <button type="button" className="btn"><Glyph name="station" /> {t("actions.station")}</button>
          <button type="button" className="btn"><Glyph name="station" /> {t("actions.crews")}</button>
          <button type="button" className="btn"><Glyph name="works" /> {t("actions.works")}</button>
          <button type="button" className="btn"><Glyph name="district" /> {t("actions.district")}</button>
          <button type="button" className="btn"><Glyph name="incident" /> {t("actions.incident")}</button>
          <button type="button" className="btn btn-primary">{t("actions.recommend")}</button>
          <button type="button" className="btn">{t("actions.scenario")} <Glyph name="chevronDown" /></button>
          <GlyphButton name="chevronDown" label={t("actions.hide_bar")} onClick={onToggleActionBar} />
        </div>
      )}
      {!fullScreen && actionBarHidden && (
        <div className="action-bar">
          <GlyphButton name="chevronRight" label={t("actions.show_bar")} onClick={onToggleActionBar} />
        </div>
      )}
    </main>
  );
}
