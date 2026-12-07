/** Data shapes returned by the tts web API (see the API contract). */

export const SPEAKERS = ["deep", "bright", "masculine", "feminine"] as const;
export type Speaker = (typeof SPEAKERS)[number];
export const ALL_SPEAKERS = "all";
export type TransformSpeaker = Speaker | typeof ALL_SPEAKERS;

export type JobKind = "create_profile" | "generate" | "transform";
export type JobStatus = "running" | "done" | "error";

export type ErrorParams = Record<string, unknown>;

export interface ApiErrorBody {
  code: string;
  detail: string;
  params?: ErrorParams;
}

export interface Profile {
  name: string;
  ref_text: string | null;
  duration: number | null;
  source_name: string | null;
  created_at: string | null;
}

export interface AudioMeta {
  profile?: string;
  text?: string;
  seed?: number | string;
  speaker?: string | null;
  created_at?: string;
  duration?: number;
  transformed_from?: string;
}

export interface Audio {
  path: string;
  folder: string;
  name: string;
  size: number;
  duration: number | null;
  modified: string;
  meta: AudioMeta | null;
}

export interface Job {
  id: string;
  kind: JobKind;
  status: JobStatus;
  started_at: string;
  finished_at: string | null;
  result: unknown;
  error: ApiErrorBody | null;
}

export interface Limits {
  max_text_chars: number;
  speakers: { name: string; description: string }[];
  upload_max_mb: number;
}

export interface Status {
  model_loaded: boolean;
  idle_seconds_left: number | null;
  job: Job | null;
  limits: Limits;
}

export interface GenerateRequest {
  profile: string;
  text: string;
  speaker: Speaker | null;
  seed: bigint;
}
