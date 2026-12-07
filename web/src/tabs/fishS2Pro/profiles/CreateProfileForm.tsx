import { useId, useState, type ChangeEvent, type FormEvent } from "react";
import { api } from "../../../api/client";
import { BusyNote } from "../../../components/BusyNote";
import { ErrorMessage } from "../../../components/ErrorMessage";
import { es } from "../../../i18n/es";
import { useJobFinished, useJobs } from "../../../jobs/JobsContext";
import { jobError } from "../../../lib/errors";
import { formatBytes } from "../../../lib/format";
import { BYTES_PER_MB, uploadMaxMb } from "../../../lib/limits";

const ACCEPTED_AUDIO = ".wav,.mp3";

/** Form that uploads a reference audio and starts a create_profile job. */
export function CreateProfileForm() {
  const ids = useId();
  const { status, runningJob, startJob } = useJobs();
  const maxMb = uploadMaxMb(status);
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [fileInputKey, setFileInputKey] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const busy = runningJob !== null;
  const busyNoteId = `${ids}-busy`;

  useJobFinished((job) => {
    setError(jobError(job));
  }, "create_profile");

  /** Stores the chosen file, rejecting it when it exceeds the upload limit. */
  const chooseFile = (event: ChangeEvent<HTMLInputElement>) => {
    const chosen = event.target.files?.[0] ?? null;
    if (chosen && chosen.size > maxMb * BYTES_PER_MB) {
      setFile(null);
      setFileError(es.createProfile.fileTooLarge(formatBytes(chosen.size), maxMb));
      return;
    }
    setFileError(null);
    setFile(chosen);
  };

  /** Sends the form and resets it once the job is accepted. */
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!file) {
      setFileError(fileError ?? es.createProfile.fileMissing);
      return;
    }
    const form = new FormData();
    form.append("name", name.trim());
    form.append("file", file);
    if (start.trim()) form.append("start", start.trim());
    if (end.trim()) form.append("end", end.trim());
    setSubmitting(true);
    setError(null);
    try {
      await startJob(() => api.createProfile(form));
      setName("");
      setFile(null);
      setStart("");
      setEnd("");
      setFileInputKey((key) => key + 1);
    } catch (caught) {
      setError(caught);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form className="subpanel" onSubmit={submit} aria-labelledby={`${ids}-heading`}>
      <h3 id={`${ids}-heading`}>{es.createProfile.heading}</h3>
      <div className="field">
        <label htmlFor={`${ids}-name`}>{es.createProfile.name}</label>
        <input
          id={`${ids}-name`}
          value={name}
          onChange={(e) => setName(e.target.value)}
          aria-describedby={`${ids}-name-hint`}
          autoComplete="off"
          spellCheck={false}
          required
        />
        <p id={`${ids}-name-hint`} className="hint">
          {es.createProfile.nameHint}
        </p>
      </div>
      <div className="field">
        <label htmlFor={`${ids}-file`}>{es.createProfile.file}</label>
        <input key={fileInputKey} id={`${ids}-file`} type="file" accept={ACCEPTED_AUDIO} onChange={chooseFile} />
        {file ? <p className="hint">{es.createProfile.fileInfo(file.name, formatBytes(file.size))}</p> : null}
        <ErrorMessage message={fileError} />
      </div>
      <div className="field-row">
        <div className="field">
          <label htmlFor={`${ids}-start`}>{es.createProfile.start}</label>
          <input
            id={`${ids}-start`}
            value={start}
            onChange={(e) => setStart(e.target.value)}
            placeholder={es.createProfile.timePlaceholder}
            inputMode="decimal"
            aria-describedby={`${ids}-time-hint`}
          />
        </div>
        <div className="field">
          <label htmlFor={`${ids}-end`}>{es.createProfile.end}</label>
          <input
            id={`${ids}-end`}
            value={end}
            onChange={(e) => setEnd(e.target.value)}
            placeholder={es.createProfile.timePlaceholder}
            inputMode="decimal"
            aria-describedby={`${ids}-time-hint`}
          />
        </div>
      </div>
      <p id={`${ids}-time-hint`} className="hint">
        {es.createProfile.timeHint}
      </p>
      <p className="hint">{es.createProfile.explanation}</p>
      <div className="actions">
        <button
          type="submit"
          className="button"
          disabled={busy || submitting}
          aria-describedby={busy ? busyNoteId : undefined}
        >
          {es.createProfile.submit}
        </button>
      </div>
      <BusyNote id={busyNoteId} busy={busy} />
      <ErrorMessage error={error} />
    </form>
  );
}
