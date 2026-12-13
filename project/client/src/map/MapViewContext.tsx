// What the map shows: the view and the service (core/view/layout rule 4).
import { createContext, useContext, useMemo, useState, type ReactNode } from "react";

export const VIEWS = ["streets", "areas", "population", "routes"] as const;   // the list can grow
export type MapView = (typeof VIEWS)[number];
export const SERVICES = ["ambulance", "fire"] as const;
export type Service = (typeof SERVICES)[number];

export const tasks = ["explore", "stations", "works", "district", "incident", "recommend"] as const;
export type Task = typeof tasks[number];

type Ctx = { task: Task; setTask: (task: Task) => void; view: MapView; setView: (v: MapView) => void; service: Service; setService: (s: Service) => void };
const MapViewCtx = createContext<Ctx | null>(null);

export function MapViewProvider({ children }: { children: ReactNode }) {
  const [view, setView] = useState<MapView>("streets");
  const [service, setService] = useState<Service>("ambulance");
  const [task, setTask] = useState<Task>("explore");
  const ctx = useMemo(() => ({ task, setTask, view, setView, service, setService }), [view, service, task]);
  return <MapViewCtx.Provider value={ctx}>{children}</MapViewCtx.Provider>;
}

export function useMapView(): Ctx {
  const c = useContext(MapViewCtx);
  if (!c) throw new Error("useMapView outside MapViewProvider");
  return c;
}
