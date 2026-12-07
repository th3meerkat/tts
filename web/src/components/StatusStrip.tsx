import { useJobs } from "../jobs/JobsContext";
import { useNow } from "../hooks/useNow";
import { es, runningJobLabels } from "../i18n/es";
import { describeError } from "../lib/errors";
import { formatClock, parseServerTime } from "../lib/format";

const TICK_MS = 1_000;
const MS_PER_SECOND = 1_000;

/** Shows the model memory state and the running job with its elapsed time. */
export function StatusStrip() {
  const { status, statusReceivedAt, statusError, runningJob } = useJobs();
  const now = useNow(TICK_MS);

  let model: string = es.status.unknown;
  if (statusError) {
    model = describeError(statusError);
  } else if (status?.model_loaded) {
    const left = status.idle_seconds_left;
    model =
      left === null
        ? es.status.modelLoaded
        : es.status.releasesIn(formatClock(left - (now - statusReceivedAt) / MS_PER_SECOND));
  } else if (status) {
    model = es.status.modelFree;
  }

  const job = runningJob
    ? `${runningJobLabels[runningJob.kind]} ${formatClock(
        (now - parseServerTime(runningJob.started_at)) / MS_PER_SECOND,
      )}`
    : es.status.noJob;

  return (
    <section className="status-strip" aria-label={es.status.label}>
      <p className={statusError ? "status-strip__item status-strip__item--error" : "status-strip__item"}>
        {model}
      </p>
      <p className={runningJob ? "status-strip__item status-strip__item--busy" : "status-strip__item"} aria-live="polite">
        {runningJob ? <span className="spinner" aria-hidden="true" /> : null}
        {job}
      </p>
    </section>
  );
}
