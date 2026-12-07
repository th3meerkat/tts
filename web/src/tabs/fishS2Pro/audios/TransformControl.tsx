import { useId, useState, type FormEvent } from "react";
import { ALL_SPEAKERS, SPEAKERS, type TransformSpeaker } from "../../../api/types";
import { ErrorMessage } from "../../../components/ErrorMessage";
import { es, speakerOption } from "../../../i18n/es";

interface TransformControlProps {
  busy: boolean;
  busyNoteId: string;
  error: unknown;
  onTransform: (speaker: TransformSpeaker) => Promise<void>;
}

/** Speaker select plus "Transformar" button for one audio. */
export function TransformControl({ busy, busyNoteId, error, onTransform }: TransformControlProps) {
  const ids = useId();
  const [speaker, setSpeaker] = useState<TransformSpeaker>(ALL_SPEAKERS);
  const [submitting, setSubmitting] = useState(false);

  /** Starts the transform with the selected speaker. */
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSubmitting(true);
    try {
      await onTransform(speaker);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form className="transform" onSubmit={submit}>
      <label htmlFor={`${ids}-speaker`}>{es.audios.transformLabel}</label>
      <div className="transform__row">
        <select
          id={`${ids}-speaker`}
          value={speaker}
          onChange={(e) => setSpeaker(e.target.value as TransformSpeaker)}
        >
          <option value={ALL_SPEAKERS}>{es.audios.transformAll}</option>
          {SPEAKERS.map((name) => (
            <option key={name} value={name}>
              {speakerOption(name)}
            </option>
          ))}
        </select>
        <button
          type="submit"
          className="button"
          disabled={busy || submitting}
          aria-describedby={busy ? busyNoteId : `${ids}-note`}
        >
          {es.audios.transform}
        </button>
      </div>
      <p id={`${ids}-note`} className="hint">
        {es.audios.transformNote}
      </p>
      <ErrorMessage error={error} />
    </form>
  );
}
