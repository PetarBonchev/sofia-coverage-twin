// Calls to the server API; errors come in the core/api/conventions format.
export type ApiErrorBody = { code: string; message_key: string; params: Record<string, unknown> };

export class ApiError extends Error {
  constructor(public status: number, public body: ApiErrorBody) {
    super(body.code);
  }
}

import { track } from "../run/activity";

/** The name a slow request is shown under while it loads; jobs report their own progress and polls stay quiet. */
function workOf(method: string, path: string): string | null {
  if (/^\/(processes|jobs|live)/.test(path)) return null;
  if (path.startsWith("/scenarios")) return method === "GET" ? (path === "/scenarios" ? "scenarios" : "scenario_open")
    : method === "DELETE" ? "scenario_delete" : "scenario_save";
  if (path.startsWith("/stations")) return "stations";
  if (path.startsWith("/settings/crews")) return "crews";
  if (path.startsWith("/collections/presets")) return "presets";
  if (path.startsWith("/collections/districts")) return "districts";
  if (path.startsWith("/collections/streets")) return "street";
  if (path.startsWith("/district-space")) return "space";
  if (path.startsWith("/data-")) return "data";
  return null;
}

export function api<T>(method: string, path: string, body?: unknown): Promise<T> {
  const p = request<T>(method, path, body);
  const work = workOf(method, path);
  return work ? track(work, p) : p;
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api/v1${path}`, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, { code: "network", message_key: "error.network", params: {} });
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new ApiError(res.status, data?.code ? data : { code: "server", message_key: "error.server", params: {} });
  }
  return data as T;
}
