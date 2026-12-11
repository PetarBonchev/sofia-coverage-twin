// Calls to the server API; errors come in the core/api/conventions format.
export type ApiErrorBody = { code: string; message_key: string; params: Record<string, unknown> };

export class ApiError extends Error {
  constructor(public status: number, public body: ApiErrorBody) {
    super(body.code);
  }
}

export async function api<T>(method: string, path: string, body?: unknown): Promise<T> {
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
