import { useMemo, useState } from "react";
import { api } from "../../../api/client";
import type { TransformSpeaker } from "../../../api/types";
import { ErrorMessage } from "../../../components/ErrorMessage";
import { BusyNote } from "../../../components/BusyNote";
import { useApiList } from "../../../hooks/useApiList";
import { es } from "../../../i18n/es";
import { useJobFinished, useJobs } from "../../../jobs/JobsContext";
import { groupAudios, ROOT_FOLDER } from "../../../lib/audios";
import { jobError } from "../../../lib/errors";
import { AudioItem } from "./AudioItem";

const HEADING_ID = "audios-heading";
const BUSY_NOTE_ID = "audios-busy";

interface TransformFailure {
  path: string | null;
  error: unknown;
}

/** The audio library under out/, grouped by folder, with transform actions. */
export function AudiosSection() {
  const audios = useApiList(api.listAudios);
  const { runningJob, startJob } = useJobs();
  const [pendingPath, setPendingPath] = useState<string | null>(null);
  const [failure, setFailure] = useState<TransformFailure | null>(null);
  const groups = useMemo(() => groupAudios(audios.items ?? []), [audios.items]);
  const busy = runningJob !== null;

  useJobFinished((job) => {
    void audios.reload();
    if (job.kind !== "transform") return;
    const error = jobError(job);
    setFailure(error ? { path: pendingPath, error } : null);
    setPendingPath(null);
  });

  /** Starts a transform job for one audio. */
  const transform = async (path: string, speaker: TransformSpeaker) => {
    setFailure(null);
    try {
      await startJob(() => api.transform(path, speaker));
      setPendingPath(path);
    } catch (error) {
      setFailure({ path, error });
    }
  };

  const orphanFailure = failure && failure.path === null ? failure.error : null;

  return (
    <section className="panel panel--wide" aria-labelledby={HEADING_ID}>
      <h2 id={HEADING_ID}>{es.audios.heading}</h2>
      <ErrorMessage error={audios.error} />
      <ErrorMessage error={orphanFailure} />
      <BusyNote id={BUSY_NOTE_ID} busy={busy && groups.length > 0} />
      {audios.items === null ? (
        <p className="muted">{es.audios.loading}</p>
      ) : groups.length === 0 ? (
        <p className="muted">{es.audios.empty}</p>
      ) : (
        groups.map((group) => (
          <div key={group.folder} className="audio-group">
            <h3 className="audio-group__title break">
              {group.folder === ROOT_FOLDER ? es.audios.rootFolder : es.audios.folder(group.folder)}
            </h3>
            <ul className="item-list item-list--grid">
              {group.audios.map((audio) => (
                <AudioItem
                  key={audio.path}
                  audio={audio}
                  busy={busy}
                  busyNoteId={BUSY_NOTE_ID}
                  error={failure?.path === audio.path ? failure.error : null}
                  onTransform={(speaker) => transform(audio.path, speaker)}
                />
              ))}
            </ul>
          </div>
        ))
      )}
    </section>
  );
}
