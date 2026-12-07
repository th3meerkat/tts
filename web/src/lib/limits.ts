import type { Status } from "../api/types";

/** Fallbacks matching the API contract, used until /api/status answers. */
export const DEFAULT_MAX_TEXT_CHARS = 400;
export const DEFAULT_UPLOAD_MAX_MB = 200;
export const BYTES_PER_MB = 1024 * 1024;

/** Maximum characters per generate call. */
export function maxTextChars(status: Status | null): number {
  return status?.limits.max_text_chars ?? DEFAULT_MAX_TEXT_CHARS;
}

/** Maximum upload size in MB. */
export function uploadMaxMb(status: Status | null): number {
  return status?.limits.upload_max_mb ?? DEFAULT_UPLOAD_MAX_MB;
}
