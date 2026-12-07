import { useEffect, useId, useState, type FormEvent } from "react";
import { api } from "../../../api/client";
import type { Profile } from "../../../api/types";
import { ErrorMessage } from "../../../components/ErrorMessage";
import { es } from "../../../i18n/es";

interface TranscriptEditorProps {
  profile: Profile;
  reviewing: boolean;
  onReviewDone: () => void;
  onSaved: () => Promise<void>;
}

/** Shows a profile transcript and lets the user edit and save it. */
export function TranscriptEditor({ profile, reviewing, onReviewDone, onSaved }: TranscriptEditorProps) {
  const fieldId = useId();
  const [editing, setEditing] = useState(reviewing);
  const [draft, setDraft] = useState(profile.ref_text ?? "");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    if (reviewing) {
      setDraft(profile.ref_text ?? "");
      setEditing(true);
    }
  }, [reviewing, profile.ref_text]);

  /** Opens the editor with the current transcript. */
  const open = () => {
    setDraft(profile.ref_text ?? "");
    setSaved(false);
    setError(null);
    setEditing(true);
  };

  /** Closes the editor and ends the review, if any. */
  const close = () => {
    setEditing(false);
    onReviewDone();
  };

  /** Saves the draft through PUT /transcript. */
  const save = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setSaved(false);
    setError(null);
    try {
      await api.updateTranscript(profile.name, draft);
      setSaved(true);
      onReviewDone();
      await onSaved();
    } catch (caught) {
      setError(caught);
    } finally {
      setSaving(false);
    }
  };

  if (!editing) {
    return (
      <div className="transcript">
        <p className="transcript__text">{profile.ref_text ?? es.profiles.noTranscript}</p>
        {saved ? (
          <p className="message message--success" role="status">
            {es.profiles.saved}
          </p>
        ) : null}
        <button type="button" className="button button--secondary" onClick={open}>
          {es.profiles.editTranscript}
        </button>
      </div>
    );
  }

  return (
    <form className="transcript" onSubmit={save}>
      {reviewing ? <p className="message message--info">{es.profiles.review}</p> : null}
      <label htmlFor={fieldId}>{es.profiles.transcriptLabel(profile.name)}</label>
      <textarea id={fieldId} rows={4} value={draft} onChange={(e) => setDraft(e.target.value)} />
      <div className="actions">
        <button type="submit" className="button" disabled={saving}>
          {saving ? es.profiles.saving : es.profiles.save}
        </button>
        <button type="button" className="button button--secondary" onClick={close}>
          {es.profiles.close}
        </button>
      </div>
      {saved ? (
        <p className="message message--success" role="status">
          {es.profiles.saved}
        </p>
      ) : null}
      <ErrorMessage error={error} />
    </form>
  );
}
