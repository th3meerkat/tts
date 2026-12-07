import { useState } from "react";
import { api } from "../../../api/client";
import { ErrorMessage } from "../../../components/ErrorMessage";
import { es } from "../../../i18n/es";

interface DeleteProfileControlProps {
  name: string;
  onDeleted: () => Promise<void>;
}

/** "Borrar" button with an inline confirmation step. */
export function DeleteProfileControl({ name, onDeleted }: DeleteProfileControlProps) {
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState<unknown>(null);

  /** Deletes the profile after confirmation. */
  const confirm = async () => {
    setDeleting(true);
    setError(null);
    try {
      await api.deleteProfile(name);
      setConfirming(false);
      await onDeleted();
    } catch (caught) {
      setError(caught);
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="delete-control">
      {confirming ? (
        <div className="confirm" role="group" aria-label={es.profiles.confirmDelete(name)}>
          <p>{es.profiles.confirmDelete(name)}</p>
          <div className="actions">
            <button type="button" className="button button--danger" onClick={confirm} disabled={deleting}>
              {es.profiles.confirmYes}
            </button>
            <button type="button" className="button button--secondary" onClick={() => setConfirming(false)}>
              {es.profiles.cancel}
            </button>
          </div>
        </div>
      ) : (
        <button
          type="button"
          className="button button--danger-quiet"
          onClick={() => {
            setError(null);
            setConfirming(true);
          }}
        >
          {es.profiles.delete}
        </button>
      )}
      <ErrorMessage error={error} />
    </div>
  );
}
