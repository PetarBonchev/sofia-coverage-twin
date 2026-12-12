// export/logic rule 4: opening a link shows the same scenario, with the same data version and the same view.
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { pinVersion } from "../api/pin";
import { useMap, whenReady } from "../map/MapContext";
import { SERVICES, VIEWS, useMapView, type MapView, type Service } from "../map/MapViewContext";
import { useScenario } from "../scenario/ScenarioContext";
import { GlyphButton } from "../style/glyphs";
import { linkToken, readLink, type LinkPayload } from "./link";

export function LinkOpener() {
  const { t } = useTranslation();
  const map = useMap();
  const { load } = useScenario();
  const { setView, setService } = useMapView();
  const [payload, setPayload] = useState<LinkPayload | null>(null);
  const [failed, setFailed] = useState(false);

  // read it once; the link leaves the address bar so a reload does not open it again over later edits
  useEffect(() => {
    const token = linkToken(window.location.search);
    if (!token) return;
    const url = new URL(window.location.href);
    url.searchParams.delete("link");
    window.history.replaceState(null, "", url.toString());
    readLink(token).then((p) => {
      pinVersion(p.data_version);
      load(p.scenario);
      if ((VIEWS as readonly string[]).includes(p.view.layer ?? "")) setView(p.view.layer as MapView);
      if ((SERVICES as readonly string[]).includes(p.view.service ?? "")) setService(p.view.service as Service);
      setPayload(p);
    }, () => setFailed(true));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!map || !payload?.view.center) return;
    const v = payload.view;
    whenReady(map, () => map.jumpTo({ center: v.center!, zoom: v.zoom ?? map.getZoom(), bearing: v.bearing ?? 0, pitch: v.pitch ?? 0 }));
  }, [map, payload]);

  if (!failed) return null;
  return (
    <div className="link-error box" role="alert" data-testid="link-error">
      <span className="status-error">{t("export.invalid_link")}</span>
      <GlyphButton name="close" label={t("ui.close")} onClick={() => setFailed(false)} />
    </div>
  );
}
