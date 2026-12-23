// What the map shows: the view and the service (core/view/layout rule 4).
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

export const VIEWS = ["streets", "areas", "population", "routes"] as const;   // the list can grow
export type MapView = (typeof VIEWS)[number];
export const SERVICES = ["ambulance", "fire"] as const;
export type Service = (typeof SERVICES)[number];

export const tasks = ["explore", "stations", "works", "district", "incident", "recommend"] as const;
export type Task = typeof tasks[number];

type Ctx = {
  /** The task's tool is in hand: a map click uses it (core/view/layout rule 4). Choosing a task takes it up. */
  tool: boolean; setTool: (on: boolean) => void;
  long: boolean; setLong: (long: boolean) => void; task: Task; setTask: (task: Task) => void; view: MapView; setView: (v: MapView) => void; service: Service; setService: (s: Service) => void };
const MapViewCtx = createContext<Ctx | null>(null);

export function MapViewProvider({ children }: { children: ReactNode }) {
  const [long, setLong] = useState(false);
  const [view, setView] = useState<MapView>("streets");
  const [service, setService] = useState<Service>("ambulance");
  const [task, chooseTask] = useState<Task>("explore");
  const [tool, setTool] = useState(true);
  const setTask = useCallback((x: Task) => { chooseTask(x); setTool(true); }, []);
  const ctx = useMemo(() => ({ tool, setTool, long, setLong, task, setTask, view, setView, service, setService }), [tool, view, service, task, setTask, long]);
  return <MapViewCtx.Provider value={ctx}>{children}</MapViewCtx.Provider>;
}

export function useMapView(): Ctx {
  const c = useContext(MapViewCtx);
  if (!c) throw new Error("useMapView outside MapViewProvider");
  return c;
}
