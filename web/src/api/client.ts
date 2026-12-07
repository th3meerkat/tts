import { stringifyWithBigInt } from "../lib/json";
import { ApiError, NETWORK_ERROR_CODE } from "./apiError";
import type { Audio, GenerateRequest, Job, Profile, Status, TransformSpeaker } from "./types";

const API_PREFIX = "/api";
const HTTP_NO_CONTENT = 204;
const JSON_HEADERS = { "Content-Type": "application/json" };

/** Reads the contract error body from a failed response, tolerating non-JSON bodies. */
async function readError(response: Response): Promise<ApiError> {
  try {
    const body = (await response.json()) as { error?: ApiError };
    if (body.error && typeof body.error.code === "string") {
      return new ApiError(body.error, response.status);
    }
  } catch {
    // Fall through to the generic error below.
  }
  return new ApiError({ code: "unknown", detail: `HTTP ${response.status}` }, response.status);
}

/** Performs an API call and returns the parsed JSON body, throwing ApiError on failure. */
async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_PREFIX}${path}`, init);
  } catch (cause) {
    throw new ApiError({ code: NETWORK_ERROR_CODE, detail: String(cause) }, null);
  }
  if (!response.ok) {
    throw await readError(response);
  }
  if (response.status === HTTP_NO_CONTENT) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

/** Builds request options for a JSON body. */
function jsonBody(method: string, body: unknown): RequestInit {
  return { method, headers: JSON_HEADERS, body: stringifyWithBigInt(body) };
}

/** URL-encodes each segment of a relative POSIX path, keeping the slashes. */
export function encodePath(path: string): string {
  return path.split("/").map(encodeURIComponent).join("/");
}

/** URL that streams an audio file under out/. */
export function audioFileUrl(path: string): string {
  return `${API_PREFIX}/audio-files/${encodePath(path)}`;
}

/** URL that downloads an audio file under out/ as an attachment. */
export function audioDownloadUrl(path: string): string {
  return `${audioFileUrl(path)}?download=1`;
}

export const api = {
  /** Fetches model state, the current job and limits. */
  getStatus: () => request<Status>("/status"),
  /** Fetches the running job, or null. */
  getCurrentJob: () => request<Job | null>("/jobs/current"),
  /** Fetches a job by id. */
  getJob: (id: string) => request<Job>(`/jobs/${encodeURIComponent(id)}`),
  /** Lists voice profiles sorted by name. */
  listProfiles: () => request<Profile[]>("/profiles"),
  /** Starts a create_profile job from a multipart form (name, file, start?, end?). */
  createProfile: (form: FormData) => request<Job>("/profiles", { method: "POST", body: form }),
  /** Replaces a profile transcript. */
  updateTranscript: (name: string, text: string) =>
    request<Profile>(`/profiles/${encodeURIComponent(name)}/transcript`, jsonBody("PUT", { text })),
  /** Deletes a profile (generated audios are kept). */
  deleteProfile: (name: string) =>
    request<void>(`/profiles/${encodeURIComponent(name)}`, { method: "DELETE" }),
  /** Starts a generate job. */
  generate: (body: GenerateRequest) => request<Job>("/generate", jsonBody("POST", body)),
  /** Starts a transform job for an existing audio. */
  transform: (path: string, speaker: TransformSpeaker) =>
    request<Job>("/transform", jsonBody("POST", { path, speaker })),
  /** Lists every audio under out/, newest first. */
  listAudios: () => request<Audio[]>("/audios"),
};
