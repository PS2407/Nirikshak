// All requests go to /api on the same origin; Next.js forwards them to the backend.

export class ApiError extends Error {
  status: number;
  passwordChangeRequired: boolean;

  constructor(status: number, message: string, passwordChangeRequired = false) {
    super(message);
    this.status = status;
    this.passwordChangeRequired = passwordChangeRequired;
  }
}

type Detail = string | { loc?: (string | number)[]; msg?: string }[] | undefined;

function describe(detail: Detail, fallback: string): string {
  if (!detail) return fallback;
  if (typeof detail === "string") return detail;
  // FastAPI validation errors: a list of {loc, msg}
  return detail
    .map((d) => {
      const field = d.loc?.filter((p) => p !== "body").join(".");
      const msg = (d.msg ?? "").replace(/^Value error, /, "");
      return field ? `${field}: ${msg}` : msg;
    })
    .join("; ");
}

interface Options {
  method?: string;
  body?: unknown;
  form?: FormData;
  query?: Record<string, string | number | boolean | undefined | null>;
}

export async function api<T>(path: string, { method, body, form, query }: Options = {}): Promise<T> {
  let url = `/api${path}`;
  if (query) {
    const params = new URLSearchParams();
    for (const [k, v] of Object.entries(query)) {
      if (v !== undefined && v !== null && v !== "") params.set(k, String(v));
    }
    const qs = params.toString();
    if (qs) url += `?${qs}`;
  }

  const init: RequestInit = {
    method: method ?? (body !== undefined || form ? "POST" : "GET"),
    credentials: "same-origin",
    headers: {},
  };
  if (form) {
    init.body = form;
  } else if (body !== undefined) {
    init.body = JSON.stringify(body);
    (init.headers as Record<string, string>)["Content-Type"] = "application/json";
  }

  let response: Response;
  try {
    response = await fetch(url, init);
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check your connection and try again.");
  }

  if (response.status === 204) return undefined as T;
  const isJson = response.headers.get("content-type")?.includes("application/json");
  const data = isJson ? await response.json().catch(() => undefined) : undefined;

  if (!response.ok) {
    throw new ApiError(
      response.status,
      describe(data?.detail, `Request failed (${response.status})`),
      response.headers.get("X-Password-Change-Required") === "true",
    );
  }
  return data as T;
}

export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof Error) return err.message;
  return "Something went wrong";
}
