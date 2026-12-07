import { ApiError, NETWORK_ERROR_CODE } from "../api/apiError";
import { isErrorCode } from "../api/errorCodes";
import type { ApiErrorBody, Job } from "../api/types";
import { errorMessages, NETWORK_ERROR_MESSAGE, unknownErrorMessage } from "../i18n/es";

/** Translates a contract error body ({code, detail, params}) into a Spanish message. */
export function describeErrorBody(body: ApiErrorBody): string {
  if (body.code === NETWORK_ERROR_CODE) return NETWORK_ERROR_MESSAGE;
  if (isErrorCode(body.code)) return errorMessages[body.code](body.params ?? {});
  return unknownErrorMessage(body.code, body.detail);
}

/** Translates any thrown value into a Spanish message for the user. */
export function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    return describeErrorBody({ code: error.code, detail: error.detail, params: error.params });
  }
  const detail = error instanceof Error ? error.message : String(error);
  return unknownErrorMessage("cliente", detail);
}

/** Returns the error of a finished job as an ApiError, or null when it succeeded. */
export function jobError(job: Job): ApiError | null {
  return job.error ? new ApiError(job.error, null) : null;
}
