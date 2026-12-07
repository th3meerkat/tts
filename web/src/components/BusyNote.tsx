import { es } from "../i18n/es";

/** Explains why job actions are disabled; renders nothing when no job runs. */
export function BusyNote({ id, busy }: { id: string; busy: boolean }) {
  if (!busy) return null;
  return (
    <p id={id} className="message message--note">
      {es.busy.reason}
    </p>
  );
}
