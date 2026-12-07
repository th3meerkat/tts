import { describe, expect, it } from "vitest";
import { ApiError, NETWORK_ERROR_CODE } from "../api/apiError";
import { describeError } from "./errors";

/** Codes copied verbatim from the API contract's error table. */
const CONTRACT_CODES = [
  "invalid_profile_name", "profile_exists", "profile_not_found", "profile_incomplete",
  "audio_not_found", "unsupported_audio", "undecodable_audio", "invalid_timestamp",
  "segment_out_of_range", "segment_too_short", "segment_silent", "no_speech", "text_blank",
  "text_too_long", "output_truncated", "synthesis_failed", "unknown_speaker", "no_voice",
  "transform_failed", "invalid_output", "invalid_seed", "busy", "invalid_path",
  "audio_file_not_found", "upload_too_large", "invalid_request", "job_not_found", "not_found",
  "method_not_allowed", "ffmpeg_missing", "internal_error",
];

const DETAIL = "english detail";

/** Builds an ApiError for a code with the given params. */
function apiError(code: string, params: Record<string, unknown> = {}): ApiError {
  return new ApiError({ code, detail: DETAIL, params }, 400);
}

describe("describeError", () => {
  it.each(CONTRACT_CODES)("has a specific Spanish message for %s", (code) => {
    const message = describeError(apiError(code));
    expect(message).not.toContain(DETAIL);
    expect(message).not.toMatch(/[{}]/);
    expect(message).not.toMatch(/undefined|null/);
  });

  it("interpolates text_too_long params", () => {
    expect(describeError(apiError("text_too_long", { length: 512, max: 400 }))).toBe(
      "El texto tiene 512 caracteres; el máximo es 400.",
    );
  });

  it("interpolates names and lists", () => {
    expect(describeError(apiError("profile_exists", { name: "ana" }))).toContain("ana");
    expect(
      describeError(apiError("unsupported_audio", { extension: ".ogg", supported: [".wav", ".mp3"] })),
    ).toContain(".wav, .mp3");
  });

  it("handles optional params", () => {
    expect(describeError(apiError("profile_not_found"))).toContain("perfiles");
    expect(describeError(apiError("busy", { name: "ana" }))).toContain("ana");
    expect(describeError(apiError("busy", { job_id: "1", kind: "generate" }))).toContain("generando");
    expect(describeError(apiError("synthesis_failed", { reason: "silent" }))).toContain("silencio");
  });

  it("falls back to a generic Spanish message plus the English detail", () => {
    const message = describeError(apiError("brand_new_code"));
    expect(message).toContain("Ocurrió un error");
    expect(message).toContain(DETAIL);
  });

  it("describes network errors and non-API errors", () => {
    expect(describeError(new ApiError({ code: NETWORK_ERROR_CODE, detail: "x" }, null))).toContain(
      "servidor",
    );
    expect(describeError(new Error("boom"))).toContain("boom");
  });
});
