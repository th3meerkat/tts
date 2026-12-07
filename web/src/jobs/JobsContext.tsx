import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { hasErrorCode } from "../api/apiError";
import { api } from "../api/client";
import type { Job, JobKind, Status } from "../api/types";

export const STATUS_POLL_MS = 5_000;
export const JOB_POLL_MS = 1_500;

interface JobsState {
  /** Latest /api/status payload, or null before the first answer. */
  status: Status | null;
  /** Epoch ms when `status` was received (to count idle time down locally). */
  statusReceivedAt: number;
  /** Error of the last status poll, or null. */
  statusError: unknown;
  /** The job currently running, or null. */
  runningJob: Job | null;
  /** The last job seen finishing in this session, or null. */
  finishedJob: Job | null;
  /** Starts a job through `start`; refreshes the state when the API answers busy. */
  startJob: (start: () => Promise<Job>) => Promise<Job>;
}

const JobsContext = createContext<JobsState | null>(null);

/** Tells whether a job is still running. */
function isRunning(job: Job | null | undefined): job is Job {
  return job?.status === "running";
}

/** Provides model status and the single running job, polling the API while mounted. */
export function JobsProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status | null>(null);
  const [statusReceivedAt, setStatusReceivedAt] = useState(0);
  const [statusError, setStatusError] = useState<unknown>(null);
  const [runningJob, setRunningJob] = useState<Job | null>(null);
  const [finishedJob, setFinishedJob] = useState<Job | null>(null);

  /** Fetches /api/status and adopts a running job reported there. */
  const refreshStatus = useCallback(async () => {
    try {
      const next = await api.getStatus();
      setStatus(next);
      setStatusReceivedAt(Date.now());
      setStatusError(null);
      if (isRunning(next.job)) {
        const reported = next.job;
        setRunningJob((current) => current ?? reported);
      }
    } catch (error) {
      setStatusError(error);
    }
  }, []);

  /** Fetches the running job (if any) and the status. */
  const refreshAll = useCallback(async () => {
    try {
      const current = await api.getCurrentJob();
      if (isRunning(current)) setRunningJob(current);
    } catch (error) {
      setStatusError(error);
    }
    await refreshStatus();
  }, [refreshStatus]);

  useEffect(() => {
    void refreshAll();
    const timer = setInterval(() => void refreshStatus(), STATUS_POLL_MS);
    return () => clearInterval(timer);
  }, [refreshAll, refreshStatus]);

  const runningId = runningJob?.id;
  useEffect(() => {
    if (!runningId) return undefined;
    let active = true;
    const poll = async () => {
      try {
        const job = await api.getJob(runningId);
        if (!active) return;
        if (isRunning(job)) {
          setRunningJob(job);
          return;
        }
        setRunningJob(null);
        setFinishedJob(job);
        void refreshStatus();
      } catch (error) {
        if (active && hasErrorCode(error, "job_not_found")) setRunningJob(null);
      }
    };
    const timer = setInterval(() => void poll(), JOB_POLL_MS);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [runningId, refreshStatus]);

  const startJob = useCallback(
    async (start: () => Promise<Job>) => {
      try {
        const job = await start();
        setRunningJob(job);
        return job;
      } catch (error) {
        if (hasErrorCode(error, "busy")) void refreshAll();
        throw error;
      }
    },
    [refreshAll],
  );

  return (
    <JobsContext.Provider
      value={{ status, statusReceivedAt, statusError, runningJob, finishedJob, startJob }}
    >
      {children}
    </JobsContext.Provider>
  );
}

/** Returns the jobs state; must be used inside JobsProvider. */
export function useJobs(): JobsState {
  const value = useContext(JobsContext);
  if (!value) throw new Error("useJobs must be used inside JobsProvider");
  return value;
}

/**
 * Calls `onFinished` once for every job that finishes (optionally only of one kind),
 * whoever started it.
 */
export function useJobFinished(onFinished: (job: Job) => void, kind?: JobKind): void {
  const { finishedJob } = useJobs();
  const callback = useRef(onFinished);
  callback.current = onFinished;
  useEffect(() => {
    if (finishedJob && (kind === undefined || finishedJob.kind === kind)) {
      callback.current(finishedJob);
    }
  }, [finishedJob, kind]);
}
