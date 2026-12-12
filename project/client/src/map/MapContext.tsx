import { createContext, useContext } from "react";
import type { Map as MapLibreMap } from "maplibre-gl";

export const MapContext = createContext<{ map: MapLibreMap | null; setMap: (m: MapLibreMap | null) => void }>({
  map: null, setMap: () => {},
});

export const useMap = () => useContext(MapContext).map;
