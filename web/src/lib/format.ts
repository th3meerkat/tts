const SECONDS_PER_MINUTE = 60;
const SECONDS_PER_HOUR = 3600;
const BYTES_PER_KB = 1024;
const BYTES_PER_MB = 1024 * 1024;
const LOCALE = "es";
const TIMEZONE_SUFFIX = /(Z|[+-]\d{2}:?\d{2})$/;

/** Pads a number to two digits. */
function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

/** Formats a number of seconds as m:ss, or h:mm:ss from one hour on. */
export function formatClock(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds));
  const hours = Math.floor(total / SECONDS_PER_HOUR);
  const minutes = Math.floor((total % SECONDS_PER_HOUR) / SECONDS_PER_MINUTE);
  const secs = total % SECONDS_PER_MINUTE;
  return hours > 0 ? `${hours}:${pad2(minutes)}:${pad2(secs)}` : `${minutes}:${pad2(secs)}`;
}

/** Formats a byte count as B, KB or MB with Spanish decimals. */
export function formatBytes(bytes: number): string {
  if (bytes < BYTES_PER_KB) return `${bytes} B`;
  if (bytes < BYTES_PER_MB) return `${Math.round(bytes / BYTES_PER_KB)} KB`;
  const mb = (bytes / BYTES_PER_MB).toLocaleString(LOCALE, {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
  return `${mb} MB`;
}

/** Parses a server timestamp in milliseconds, treating values without offset as UTC. */
export function parseServerTime(value: string): number {
  return Date.parse(TIMEZONE_SUFFIX.test(value) ? value : `${value}Z`);
}

const dateFormatter = new Intl.DateTimeFormat(LOCALE, { dateStyle: "medium", timeStyle: "short" });

/** Formats an ISO date for display in Spanish. */
export function formatDate(value: string): string {
  const time = Date.parse(value);
  return Number.isNaN(time) ? value : dateFormatter.format(time);
}
