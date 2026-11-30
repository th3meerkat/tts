# tts

Zero-shot voice cloning experiment for Latin American Spanish accents.

## Requirements

- Apple Silicon Mac
- [uv](https://docs.astral.sh/uv/)
- ffmpeg (`brew install ffmpeg`)

## Setup

```sh
uv sync
```

Models are downloaded on first use.

## Usage

1. Create a profile from a WAV or MP3 segment:

   ```sh
   uv run tts profile ar --audio interview.mp3 --start 00:42 --end 00:57
   ```

2. Review `profiles/ar/ref.txt` and fix it if it does not match the audio. It is
   read again on every run.

3. Speak a text:

   ```sh
   uv run tts say ar --text "Hola, ¿cómo estás?" --out out/hola.wav --seed 42
   ```

Use `--force` to replace a profile, and `uv run tts --profiles-dir DIR ...` to
store profiles somewhere other than `./profiles`.

`profiles/` and `out/` are git-ignored because they hold voice data.

### Compare profiles

Speak the same text with the same seed using every profile, or only some:

```sh
uv run tts compare --text "Mañana vamos a almorzar con mi familia."
uv run tts compare --text "Mañana vamos a almorzar." --profiles ar co --seed 7
```

Each run writes `<profile>.wav` files to a new `out/<YYYYMMDD-HHMMSS>/`
directory (change the parent with `--out-dir`). A failing profile does not stop
the others; the exit code is 1 if any failed.

### Change the speaker

| Speaker | Pitch | Formants |
| --- | --- | --- |
| `deep` | -3 semitones | x0.93 |
| `bright` | +3 semitones | x1.07 |
| `masculine` | down to 110 Hz, at most -9 semitones | down to x0.87 |
| `feminine` | up to 195 Hz, at most +9 semitones | up to x1.13 |

`masculine` never raises the pitch and `feminine` never lowers it. Their formants
move less when the shift is under 6 semitones.

```sh
uv run tts transform out/hola.wav --speaker deep --out out/hola-deep.wav
uv run tts transform out/hola.wav --speaker all  # out/hola-<speaker>.wav for each one
uv run tts say ar --text "Hola" --out out/hola-bright.wav --speaker bright
uv run tts compare --text "Hola" --speaker feminine
```

Tip: generating is slow and transforming is not, so generate once with `say` and
then run `transform`. With `--speaker all`, `--out` is an optional directory (by
default, the one of the source) and existing alternatives are replaced. `compare --speaker` names its files
`<profile>-<speaker>.wav`.

Output with `--speaker` is reproducible: the same source and speaker give
identical audio (with the same seed for `say` and `compare`).

A speaker of the voice's own sex changes it little or not at all, `masculine` and
`feminine` are capped at 9 semitones, and `deep` is barely noticeable on very low
voices.

## Testing accents

1. Record every speaker the same way: 10-30 s of spontaneous speech, one
   speaker, no music or noise.
2. Review each `ref.txt` so regional forms survive: "vos sabés", not "tú sabes".
3. Judge the accent with one neutral sentence shared by every profile.
4. Separately, try sentences with local vocabulary.
5. Try several seeds before judging.

Cloning is zero-shot, so the accent may be diluted.

## Limits

- Reference audio: 5-30 s recommended, 1 s minimum, not silent.
- Text: 400 characters per call; split longer texts.

## Performance

Measured on an M1 with 16 GB, with heavy swap already in use:

| Reference | Generated audio | Generation time |
| --- | --- | --- |
| 10 s | 2.6 s | ~38 s |
| 29 s | 2.5 s | ~48 s |

Peak MLX memory was 10.0 GB. Loading the model took 5-41 s.

## Licenses and consent

The S2-Pro weights are under the Fish Audio Research License; this is a
non-commercial experiment. Only clone voices with the speaker's consent.

Speaker transformations use parselmouth, which is GPLv3; this matters if the
project is distributed.
