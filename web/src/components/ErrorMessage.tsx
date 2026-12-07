import { describeError } from "../lib/errors";

/** Shows an error in Spanish as an inline alert; renders nothing without an error. */
export function ErrorMessage({ error, message }: { error?: unknown; message?: string | null }) {
  const text = message ?? (error ? describeError(error) : null);
  if (!text) return null;
  return (
    <p role="alert" className="message message--error">
      {text}
    </p>
  );
}
