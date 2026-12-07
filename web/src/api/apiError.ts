import type { ApiErrorBody, ErrorParams } from "./types";

/** Code used when the server could not be reached at all. */
export const NETWORK_ERROR_CODE = "network_error";

/** Error raised for any failed API call, carrying the contract's {code, detail, params}. */
export class ApiError extends Error {
  readonly code: string;
  readonly detail: string;
  readonly params: ErrorParams;
  readonly httpStatus: number | null;

  /** Builds an ApiError from the contract error body and the HTTP status (null for network errors). */
  constructor(body: ApiErrorBody, httpStatus: number | null) {
    super(body.detail);
    this.name = "ApiError";
    this.code = body.code;
    this.detail = body.detail;
    this.params = body.params ?? {};
    this.httpStatus = httpStatus;
  }
}

/** Tells whether a value is an ApiError with the given code. */
export function hasErrorCode(error: unknown, code: string): boolean {
  return error instanceof ApiError && error.code === code;
}
