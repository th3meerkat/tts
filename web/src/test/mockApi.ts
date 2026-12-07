import { vi } from "vitest";
import type { Job, Profile, Status } from "../api/types";

/** A canned HTTP reply. */
export interface Reply {
  status: number;
  body?: unknown;
}

/** Returns a route reply, either fixed or computed from the request. */
type Route = Reply | ((init: RequestInit | undefined) => Reply);

/** A JSON reply with the given status. */
export function reply(status: number, body?: unknown): Reply {
  return { status, body };
}

/** A contract error reply. */
export function errorReply(status: number, code: string, params: Record<string, unknown> = {}): Reply {
  return reply(status, { error: { code, detail: `${code} detail`, params } });
}

export const idleStatus: Status = {
  model_loaded: false,
  idle_seconds_left: null,
  job: null,
  limits: {
    max_text_chars: 400,
    upload_max_mb: 200,
    speakers: [
      { name: "deep", description: "deeper" },
      { name: "bright", description: "brighter" },
      { name: "masculine", description: "masc" },
      { name: "feminine", description: "fem" },
    ],
  },
};

/** Builds a Job fixture. */
export function job(overrides: Partial<Job> = {}): Job {
  return {
    id: "job-1",
    kind: "generate",
    status: "running",
    started_at: new Date().toISOString(),
    finished_at: null,
    result: null,
    error: null,
    ...overrides,
  };
}

/** Builds a Profile fixture. */
export function profile(name: string, overrides: Partial<Profile> = {}): Profile {
  return {
    name,
    ref_text: `Texto de ${name}`,
    duration: 12.5,
    source_name: `${name}.wav`,
    created_at: "2026-01-01T00:00:00Z",
    ...overrides,
  };
}

const DEFAULT_ROUTES: Record<string, Route> = {
  "GET /api/status": reply(200, idleStatus),
  "GET /api/jobs/current": reply(200, null),
  "GET /api/profiles": reply(200, []),
  "GET /api/audios": reply(200, []),
};

/**
 * Replaces global fetch with a router keyed by "METHOD /path" (query string ignored).
 * A route may be an array of replies consumed in order (the last one repeats).
 */
export function mockApi(routes: Record<string, Route | Route[]> = {}) {
  const table: Record<string, Route | Route[]> = { ...DEFAULT_ROUTES, ...routes };
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), "http://localhost");
    const key = `${init?.method ?? "GET"} ${url.pathname}`;
    let route = table[key];
    if (Array.isArray(route)) {
      route = route.length > 1 ? route.shift() : route[0];
    }
    const resolved: Reply = !route
      ? errorReply(404, "not_found")
      : typeof route === "function"
        ? route(init)
        : route;
    const body = resolved.body === undefined ? null : JSON.stringify(resolved.body);
    return new Response(body, { status: resolved.status });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** Returns the request bodies sent to a "METHOD /path" key. */
export function callsTo(fetchMock: ReturnType<typeof mockApi>, method: string, path: string) {
  return fetchMock.mock.calls
    .filter(([input, init]) => {
      const url = new URL(String(input), "http://localhost");
      return (init?.method ?? "GET") === method && url.pathname === path;
    })
    .map(([, init]) => init?.body);
}
