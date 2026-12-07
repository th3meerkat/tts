/** Every error code defined by the API contract. */
export const ERROR_CODES = [
  "invalid_profile_name",
  "profile_exists",
  "profile_not_found",
  "profile_incomplete",
  "audio_not_found",
  "unsupported_audio",
  "undecodable_audio",
  "invalid_timestamp",
  "segment_out_of_range",
  "segment_too_short",
  "segment_silent",
  "no_speech",
  "text_blank",
  "text_too_long",
  "output_truncated",
  "synthesis_failed",
  "unknown_speaker",
  "no_voice",
  "transform_failed",
  "invalid_output",
  "invalid_seed",
  "busy",
  "invalid_path",
  "audio_file_not_found",
  "upload_too_large",
  "invalid_request",
  "job_not_found",
  "not_found",
  "method_not_allowed",
  "ffmpeg_missing",
  "internal_error",
] as const;

export type ErrorCode = (typeof ERROR_CODES)[number];

/** Tells whether a string is one of the known API error codes. */
export function isErrorCode(code: string): code is ErrorCode {
  return (ERROR_CODES as readonly string[]).includes(code);
}
