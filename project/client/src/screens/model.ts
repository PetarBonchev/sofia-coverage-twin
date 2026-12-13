import { useEffect, useSyncExternalStore } from "react";
import { api } from "../api/client";
import { limitsOf } from "../map/timeScale";
import type { Service } from "../map/MapViewContext";

export type Value = number | { [key: string]: Value } | Value[];
export type Parameter = { group: string; spec: string; default: Value; unit: string;
  bounds: [number, number]; integer: boolean; readonly: boolean };
export type Model = { values: Record<string, Value>; schema: Record<string, Parameter>; revision: number };
const listeners = new Set<() => void>();
let current: Model | null = null;
let request = 0;
const subscribe = (fn: () => void) => {
  listeners.add(fn);
  return () => { listeners.delete(fn); };
};
export const useModel = () => useSyncExternalStore(subscribe, () => current);

async function sync(patch?: Record<string, Value | null>) {
  const id = ++request;
  const data = await api<Model>(patch ? "PUT" : "GET", "/settings/model", patch);
  if (!data?.schema || !data.values) throw Error("model");
  if (id < request && current && current.revision >= data.revision) return;
  current = data;
  listeners.forEach(fn => fn());
}
export const refreshModel = () => sync().catch(() => {});
export const saveModel = (patch: Record<string, Value | null>) => sync(patch);
export function useModelSync() {
  useEffect(() => {
    const refresh = refreshModel;
    refresh();
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, []);
}
export function useLimits(params: Record<string, unknown>, service: Service, long: boolean) {
  const model = useModel();
  const values = model?.values;
  const limits = { ...(values?.limit_s as Record<string, number>), ...(params.limit_s as Record<string, number>) };
  const effective = limitsOf({ ...values, ...params, limit_s: limits }, service);
  const extended = service === "ambulance" && long;
  return { ...effective, alternate: extended ? effective.limit : limits.ambulance_long ?? 900, limit: extended ? limits.ambulance_long ?? 900 : effective.limit,
    metric: extended ? "ambulance_long" as const : "ambulance" as const, revision: model?.revision ?? 0 };
}
