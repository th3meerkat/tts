import { useId, useState, type FormEvent } from "react";
import { api } from "../../../api/client";
import { SPEAKERS, type Audio, type Profile, type Speaker } from "../../../api/types";
import { BusyNote } from "../../../components/BusyNote";
import { ErrorMessage } from "../../../components/ErrorMessage";
import { es, speakerOption } from "../../../i18n/es";
import { useJobFinished, useJobs } from "../../../jobs/JobsContext";
import { jobError } from "../../../lib/errors";
import { maxTextChars } from "../../../lib/limits";
import { DEFAULT_SEED, parseSeed, randomSeed } from "../../../lib/seed";
import { AudioPlayer } from "../audios/AudioPlayer";

const HEADING_ID = "generate-heading";
const NO_SPEAKER = "";
const TEXT_ROWS = 5;

/** Counts characters the way the server does (Unicode code points). */
function countChars(text: string): number {
  return Array.from(text).length;
}

/** Form that starts generate jobs and shows the latest generated audio. */
export function GenerateSection({ profiles }: { profiles: Profile[] }) {
  const ids = useId();
  const { status, runningJob, startJob } = useJobs();
  const maxChars = maxTextChars(status);
  const [chosenProfile, setChosenProfile] = useState("");
  const [text, setText] = useState("");
  const [speaker, setSpeaker] = useState<Speaker | typeof NO_SPEAKER>(NO_SPEAKER);
  const [seedField, setSeedField] = useState(DEFAULT_SEED.toString());
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [seedError, setSeedError] = useState<string | null>(null);
  const [latest, setLatest] = useState<Audio | null>(null);

  const profile = profiles.some((p) => p.name === chosenProfile) ? chosenProfile : (profiles[0]?.name ?? "");
  const count = countChars(text);
  const tooLong = count > maxChars;
  const busy = runningJob !== null;
  const canSubmit = profile !== "" && text.trim() !== "" && !tooLong && !busy && !submitting;
  const busyNoteId = `${ids}-busy`;

  useJobFinished((job) => {
    const failure = jobError(job);
    setError(failure);
    if (!failure) setLatest(job.result as Audio);
  }, "generate");

  /** Starts a generate job with the given seed. */
  const generate = async (seed: bigint) => {
    setSubmitting(true);
    setError(null);
    try {
      await startJob(() =>
        api.generate({ profile, text, speaker: speaker === NO_SPEAKER ? null : speaker, seed }),
      );
    } catch (caught) {
      setError(caught);
    } finally {
      setSubmitting(false);
    }
  };

  /** "Generar": uses the seed field. */
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!canSubmit) return;
    const seed = parseSeed(seedField);
    if (seed === null) {
      setSeedError(es.generate.invalidSeed);
      return;
    }
    setSeedError(null);
    void generate(seed);
  };

  /** "Otra variante": picks a new random seed, writes it back and generates. */
  const variant = () => {
    if (!canSubmit) return;
    const seed = randomSeed(parseSeed(seedField));
    setSeedField(seed.toString());
    setSeedError(null);
    void generate(seed);
  };

  return (
    <section className="panel" aria-labelledby={HEADING_ID}>
      <h2 id={HEADING_ID}>{es.generate.heading}</h2>
      {latest ? (
        <div className="latest" aria-live="polite">
          <h3>{es.generate.latest}</h3>
          <p className="break">{latest.name}</p>
          <AudioPlayer path={latest.path} />
        </div>
      ) : null}
      <form onSubmit={submit} className="stack">
        <div className="field">
          <label htmlFor={`${ids}-profile`}>{es.generate.profile}</label>
          <select
            id={`${ids}-profile`}
            value={profile}
            onChange={(e) => setChosenProfile(e.target.value)}
            disabled={profiles.length === 0}
          >
            {profiles.map((p) => (
              <option key={p.name} value={p.name}>
                {p.name}
              </option>
            ))}
          </select>
          {profiles.length === 0 ? <p className="hint">{es.generate.noProfiles}</p> : null}
        </div>
        <div className="field">
          <div className="field__label-row">
            <label htmlFor={`${ids}-text`}>{es.generate.text}</label>
            <span
              id={`${ids}-counter`}
              className={tooLong ? "counter counter--over" : "counter"}
              aria-live="polite"
            >
              {es.generate.counter(count, maxChars)}
            </span>
          </div>
          <textarea
            id={`${ids}-text`}
            rows={TEXT_ROWS}
            value={text}
            onChange={(e) => setText(e.target.value)}
            aria-describedby={`${ids}-counter`}
            aria-invalid={tooLong}
          />
          <ErrorMessage message={tooLong ? es.generate.tooLong(maxChars) : null} />
        </div>
        <div className="field">
          <label htmlFor={`${ids}-speaker`}>{es.generate.speaker}</label>
          <select
            id={`${ids}-speaker`}
            value={speaker}
            onChange={(e) => setSpeaker(e.target.value as Speaker | typeof NO_SPEAKER)}
          >
            <option value={NO_SPEAKER}>{es.generate.noSpeaker}</option>
            {SPEAKERS.map((name) => (
              <option key={name} value={name}>
                {speakerOption(name)}
              </option>
            ))}
          </select>
        </div>
        <details className="advanced">
          <summary>{es.generate.advanced}</summary>
          <div className="field">
            <label htmlFor={`${ids}-seed`}>{es.generate.seed}</label>
            <input
              id={`${ids}-seed`}
              inputMode="numeric"
              value={seedField}
              onChange={(e) => setSeedField(e.target.value)}
              aria-describedby={`${ids}-seed-hint`}
              aria-invalid={seedError !== null}
            />
            <p id={`${ids}-seed-hint`} className="hint">
              {es.generate.seedHint}
            </p>
            <ErrorMessage message={seedError} />
          </div>
        </details>
        <p className="hint">{es.generate.explanation}</p>
        <div className="actions">
          <button
            type="submit"
            className="button"
            disabled={!canSubmit}
            aria-describedby={busy ? busyNoteId : undefined}
          >
            {es.generate.submit}
          </button>
          <button
            type="button"
            className="button button--secondary"
            onClick={variant}
            disabled={!canSubmit}
            aria-describedby={busy ? busyNoteId : undefined}
          >
            {es.generate.variant}
          </button>
        </div>
        <BusyNote id={busyNoteId} busy={busy} />
        <ErrorMessage error={error} />
      </form>
    </section>
  );
}
