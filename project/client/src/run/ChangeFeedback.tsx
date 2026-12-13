import { useDistrict } from "../scenario/DistrictContext";
// Announce an edit on the map and in Results before the network answers.
import { useLayoutEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useMapView } from "../map/MapViewContext";
import { useScenario } from "../scenario/ScenarioContext";

export function ChangeFeedback() {
  const { t } = useTranslation();
  const { scenario: s } = useScenario();
  const { view, service } = useMapView();
  const { checking } = useDistrict();
  const last = useRef({ s, view, service });
  const [message, show] = useState("");
  useLayoutEffect(() => {
    const { s: prev, view: oldView, service: oldService } = last.current;
    last.current = { s, view, service };
    const station = s.stations.find((c, i) => c !== prev.stations[i]);
    const label = view !== oldView ? t("map.views." + view)
      : service !== oldService ? t("service." + service)
      : s.time !== prev.time ? s.time.replace("T", " ")
      : s.holiday !== prev.holiday ? t("scenario.holiday")
      : s.weather !== prev.weather ? t("weather." + s.weather)
      : s.stations !== prev.stations ? t(station ? "scenario.row.station_" + station.action : "guide.stations")
      : s.works !== prev.works ? t("guide.works")
      : s.incidents !== prev.incidents ? t("guide.incident")
      : s.additions !== prev.additions ? t("guide.district")
      : s.parameters !== prev.parameters ? t("scenario.row.parameter") : "";
    if (!label) return;
    show(label);
    const timer = window.setTimeout(() => show(""), 1800);
    return () => window.clearTimeout(timer);
  }, [s, view, service, t]);
  if (checking) return <div data-testid="change-feedback" className="change-feedback" role="status">
    {t("guide.district")} · {t("work.space")}
  </div>;
  return message ? <div data-testid="change-feedback" className="change-feedback" role="status">
    {t("guide.updated")} · {message}
  </div> : null;
}
