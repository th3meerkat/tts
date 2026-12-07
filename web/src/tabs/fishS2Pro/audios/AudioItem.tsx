import { audioDownloadUrl } from "../../../api/client";
import type { Audio, TransformSpeaker } from "../../../api/types";
import { es, speakerLabel } from "../../../i18n/es";
import { formatClock, formatDate } from "../../../lib/format";
import { AudioPlayer } from "./AudioPlayer";
import { TransformControl } from "./TransformControl";

interface AudioItemProps {
  audio: Audio;
  busy: boolean;
  busyNoteId: string;
  error: unknown;
  onTransform: (speaker: TransformSpeaker) => Promise<void>;
}

/** One audio entry: details from its sidecar, player, download link and transform control. */
export function AudioItem({ audio, busy, busyNoteId, error, onTransform }: AudioItemProps) {
  const meta = audio.meta;
  const facts: [string, string][] = [
    [es.audios.duration, audio.duration === null ? es.units.unknown : formatClock(audio.duration)],
    [es.audios.date, formatDate(audio.modified)],
  ];
  if (meta?.profile) facts.push([es.audios.profile, meta.profile]);
  if (meta?.seed !== undefined && meta.seed !== null) facts.push([es.audios.seed, String(meta.seed)]);
  if (meta?.speaker) facts.push([es.audios.speaker, speakerLabel(meta.speaker)]);
  if (meta?.transformed_from) facts.push([es.audios.transformedFrom, meta.transformed_from]);

  return (
    <li className="item">
      <h4 className="item__title break">{audio.name}</h4>
      <dl className="facts">
        {facts.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd className="break">{value}</dd>
          </div>
        ))}
      </dl>
      {meta?.text ? (
        <details className="audio-text">
          <summary title={meta.text}>
            <span className="visually-hidden">{es.audios.text}: </span>
            <span className="audio-text__preview">{meta.text}</span>
          </summary>
          <p className="audio-text__full">{meta.text}</p>
        </details>
      ) : null}
      <AudioPlayer path={audio.path} />
      <a className="button button--secondary button--link" href={audioDownloadUrl(audio.path)} download={audio.name}>
        {es.audios.download}
      </a>
      <TransformControl busy={busy} busyNoteId={busyNoteId} error={error} onTransform={onTransform} />
    </li>
  );
}
