# tts

Zero-shot voice cloning experiment for Latin American Spanish accents, with a
local web client. Speech is generated with Fish Audio S2-Pro on MLX, reference
transcripts come from Whisper, and speaker transformations use Praat.

## Requirements

- Apple Silicon Mac (M1 or later) with 16 GB of memory or more. The models run
  on MLX, which only works on Apple Silicon.
- About 9 GB of free disk for the models, plus room for your audios.
- [uv](https://docs.astral.sh/uv/) (tested with 0.11.2). It installs the right
  Python (3.12) by itself.
- ffmpeg (tested with 9.0.1): `brew install ffmpeg`.
- Node 24 (tested with 24.14.1), only to build the frontend:
  `brew install node@24`.

## Setup on a new Mac

```sh
git clone https://github.com/th3meerkat/tts.git
cd tts
uv sync
npm --prefix web install
npm --prefix web run build
```

The models are not in the repository: they download automatically the first
time they are needed (see [Models](#models)). To download them in advance, see
[Downloading the models in advance](#downloading-the-models-in-advance).

`profiles/` and `out/` are not in the repository either. To bring your voice
profiles and generated audios from another Mac, copy both folders into the
repository root, for example:

```sh
rsync -a OLD_MAC:projects/tts/profiles OLD_MAC:projects/tts/out .
```

## Run

```sh
uv run tts-web
```

Then open http://127.0.0.1:8000. Use `uv run tts-web --port 9000` to pick
another port.

Run it from the repository root: the server uses `./profiles`, `./out` and
`./web/dist` relative to the current directory. It listens on 127.0.0.1 only.
`profiles/` and everything in `out/` are git-ignored because they hold voice
data.

## Models

Both models come from [Hugging Face](https://huggingface.co), from the
`mlx-community` organization, which converts models to Apple's MLX format. No
account or token is needed: neither repository is gated.

| Role | Hugging Face repository | Converted from | Size | Downloaded | License |
| --- | --- | --- | --- | --- | --- |
| Speech synthesis (voice cloning) | [`mlx-community/fish-audio-s2-pro-8bit`](https://huggingface.co/mlx-community/fish-audio-s2-pro-8bit) | [`fishaudio/s2-pro`](https://huggingface.co/fishaudio/s2-pro), quantized to 8 bits | 6.7 GB | On the first generation | Fish Audio Research License (non-commercial) |
| Transcription of the reference | [`mlx-community/whisper-large-v3-turbo-asr-fp16`](https://huggingface.co/mlx-community/whisper-large-v3-turbo-asr-fp16) | OpenAI Whisper large-v3-turbo | 1.6 GB | On the first profile creation | MIT |

The repository names are set in `src/tts/synth.py` (`TTS_MODEL`) and
`src/tts/transcribe.py` (`WHISPER_MODEL`). They load through
[mlx-audio](https://github.com/Blaizzy/mlx-audio) 0.6.8, pinned in
`pyproject.toml`. This project does not use the official
[fish-speech](https://github.com/fishaudio/fish-speech) code, which needs an
NVIDIA GPU with 24 GB or more for S2-Pro; it uses the same S2-Pro model through
mlx-audio instead.

The code downloads the latest revision of each repository. The revisions
tested with this project are:

| Repository | Revision |
| --- | --- |
| `mlx-community/fish-audio-s2-pro-8bit` | `c8d4481b3f7cbfe64d855c8b7cda7739502fc3ff` |
| `mlx-community/whisper-large-v3-turbo-asr-fp16` | `624c19c9af5603fa73b83bce14d4aeea96156d18` |

Models are cached in `~/.cache/huggingface/hub`, or under `$HF_HOME` if that
variable is set. They stay there as files on disk and use no memory until a
generation or a profile creation loads them.

### Downloading the models in advance

To download both models at the tested revisions before the first use, for
example on a fast connection:

```sh
uv run python -c "
from huggingface_hub import snapshot_download
snapshot_download('mlx-community/fish-audio-s2-pro-8bit', revision='c8d4481b3f7cbfe64d855c8b7cda7739502fc3ff')
snapshot_download('mlx-community/whisper-large-v3-turbo-asr-fp16', revision='624c19c9af5603fa73b83bce14d4aeea96156d18')
"
```

You can also copy the cache from a Mac that already has it:

```sh
rsync -a OLD_MAC:.cache/huggingface/hub/models--mlx-community--fish-audio-s2-pro-8bit OLD_MAC:.cache/huggingface/hub/models--mlx-community--whisper-large-v3-turbo-asr-fp16 ~/.cache/huggingface/hub/
```

## Workflows

### 1. Create a profile and review its transcript

Upload a WAV or MP3 of the speaker, give the profile a name (lowercase letters,
digits, `-` and `_`) and optionally pick a segment with start and end times
(`SS`, `MM:SS` or `HH:MM:SS`). The server cuts the segment, transcribes it with
Whisper and stores `profiles/<name>/`.

Review the transcript and fix it where it does not match the audio: S2-Pro uses
it to align the reference, so regional forms must survive ("vos sabés", not "tú
sabes"). Edits take effect on the next generation.

### 2. Generate speech

Pick a profile, write a text and, optionally, a speaker transformation. Each
generation uses a seed (42 by default); "Otra variante" generates again with a
random seed to get a different take. Outputs go to
`out/<profile>-<YYYYMMDD-HHMMSS>[-<speaker>].wav`, never overwriting anything,
with a `.json` sidecar holding the profile, text, seed and speaker.

Only one job (profile creation, generation or transformation) runs at a time.

### 3. Browse audios and transform them

The audio list shows every WAV under `out/`, newest first, to play or download.
Any of them can be transformed to one speaker or to all of them; generating is
slow and transforming takes seconds, so generate once and then transform.
Variants are written next to the source as `<name>-<speaker>.wav` and replace
earlier variants with the same name.

## Development

Run the Vite dev server and the API side by side:

```sh
npm --prefix web run dev
uv run tts-web
```

See [web/README.md](web/README.md) for frontend details. Run the backend tests
with `uv run pytest -q`.

## Speakers

| Speaker | Pitch | Formants |
| --- | --- | --- |
| `deep` | -3 semitones | x0.93 |
| `bright` | +3 semitones | x1.07 |
| `masculine` | down to 110 Hz, at most -9 semitones | down to x0.87 |
| `feminine` | up to 195 Hz, at most +9 semitones | up to x1.13 |

`masculine` never raises the pitch and `feminine` never lowers it; their
formants move less when the shift is under 6 semitones. A speaker of the voice's
own sex changes it little or not at all, and `deep` is barely noticeable on very
low voices. Transformations are reproducible: the same source and speaker give
identical audio.

## Limits

- Reference audio: 5-30 s recommended, 1 s minimum, not silent.
- Text: 400 characters per generation; split longer texts.
- Uploads: 200 MB.

## Performance

Measured on an M1 with 16 GB:

- Peak memory: 9.4 GB (22 characters) to 12.8 GB (264 characters).
- Total time per generation, with about 13 GB of swap in use: 56-105 s for 22
  characters, 67-85 s for 110 characters and 175 s for 264 characters.
- Through the web client, with the model already loaded: about 40 s for a short
  sentence.

The model loads on the first generation and unloads after 2 minutes without
use, so the next generation pays the load time again. It is also unloaded
before Whisper runs, so both are never in memory together.

## Testing accents

1. Record every speaker the same way: 10-30 s of spontaneous speech, one
   speaker, no music or noise.
2. Review each transcript so regional forms survive.
3. Judge the accent with one neutral sentence shared by every profile.
4. Separately, try sentences with local vocabulary.
5. Try several seeds before judging.

Cloning is zero-shot, so the accent may be diluted.

## Licenses and consent

- S2-Pro weights: [Fish Audio Research License](https://huggingface.co/fishaudio/s2-pro/blob/main/LICENSE);
  this is a non-commercial experiment.
- Whisper: MIT.
- parselmouth: GPLv3, which matters if the project is distributed.

Only clone voices with the speaker's consent.
