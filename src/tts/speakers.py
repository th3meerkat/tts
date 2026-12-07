"""Speaker transformations of WAV files through Praat."""

import math
from pathlib import Path
from typing import TYPE_CHECKING

from tts.errors import TtsError
from tts.files import atomic_path
from tts.wavfile import MIN_PEAK, is_wav, validate_output

if TYPE_CHECKING:
    from parselmouth import Sound

SPEAKERS = {
    "deep": "slightly lower voice with a larger timbre",
    "bright": "slightly higher voice with a smaller timbre",
    "masculine": "lower the voice towards a typical male pitch",
    "feminine": "raise the voice towards a typical female pitch",
}
PITCH_FLOOR = 60
PITCH_CEILING = 400
FEMALE_TARGET_HZ = 195
MALE_TARGET_HZ = 110
MAX_SEMITONES = 9
FULL_FORMANT_SEMITONES = 6  # smaller shifts move the formants less
RANDOM_SEED = 42  # "Change gender" draws random numbers
DURATION_TOLERANCE = 0.05
SCALED_PEAK = 0.99


def plan_shift(median: float, speaker: str) -> tuple[float, float]:
    """Return the semitones and formant ratio for a voice's median pitch."""
    if speaker == "deep":
        return -3.0, 0.93
    if speaker == "bright":
        return 3.0, 1.07
    if speaker == "masculine":
        semitones = 12 * math.log2(MALE_TARGET_HZ / median)
        semitones, formant = min(0.0, max(semitones, -MAX_SEMITONES)), 0.87
    else:
        semitones = 12 * math.log2(FEMALE_TARGET_HZ / median)
        semitones, formant = max(0.0, min(semitones, MAX_SEMITONES)), 1.13
    return semitones, formant ** min(1, abs(semitones) / FULL_FORMANT_SEMITONES)


def _validate(source: Path, dest: Path, speaker: str) -> None:
    """Check the arguments of a transformation without writing anything."""
    if speaker not in SPEAKERS:
        raise TtsError(
            f"unknown speaker: {speaker} (use {', '.join(SPEAKERS)})",
            "unknown_speaker",
            {"speaker": speaker},
        )
    if not source.is_file():
        raise TtsError(
            f"audio file not found: {source}", "audio_not_found", {"file": source.name}
        )
    if not is_wav(source):
        raise TtsError(
            f"source must be a .wav file: {source}",
            "unsupported_audio",
            {"extension": source.suffix, "supported": [".wav"]},
        )
    validate_output(dest)
    if dest.exists() and dest.samefile(source):
        raise TtsError(
            f"source and output are the same file: {source}", "invalid_output"
        )


def _get_peak(sound: "Sound", label: str, code: str) -> float:
    """Return the peak of a sound, rejecting non-finite or silent samples."""
    peak = abs(sound.values).max()  # NaN and infinity propagate to the peak
    if not math.isfinite(peak):
        raise TtsError(f"{label} has invalid samples", code)
    if peak < MIN_PEAK:
        raise TtsError(f"{label} is silent", code)
    return peak


def _shift(source: Path, speaker: str) -> "Sound":
    """Load a file and return it with its pitch and formants shifted."""
    from parselmouth import Sound
    from parselmouth.praat import call, run

    sound = Sound(str(source.resolve())).convert_to_mono()
    _get_peak(sound, str(source), "no_voice")
    pitch = call(sound, "To Pitch", 0, PITCH_FLOOR, PITCH_CEILING)
    median = call(pitch, "Get quantile", 0, 0, 0.5, "Hertz")
    if not median > 0:  # also true for NaN
        raise TtsError(f"no voice found in {source}", "no_voice")
    semitones, formant = plan_shift(median, speaker)
    target = median * 2 ** (semitones / 12)
    args = (PITCH_FLOOR, PITCH_CEILING, formant, target, 1.0, 1.0)
    run(f"random_initializeWithSeedUnsafelyButPredictably ({RANDOM_SEED})")
    result = call(sound, "Change gender", *args)

    # Resampling can overshoot, so it goes before scaling the peak.
    if result.sampling_frequency != sound.sampling_frequency:
        result = result.resample(sound.sampling_frequency)
    peak = _get_peak(result, "the transformed audio", "transform_failed")
    if peak > 1:
        result = Sound(result.values * (SCALED_PEAK / peak), result.sampling_frequency)
    if abs(result.duration - sound.duration) > DURATION_TOLERANCE:
        raise TtsError(
            "the transformed audio has a different duration", "transform_failed"
        )
    return result


def transform(source: Path, dest: Path, speaker: str) -> float:
    """Write source to dest with another speaker's voice; return its duration."""
    from parselmouth import PraatError

    _validate(source, dest, speaker)
    try:
        result = _shift(source, speaker)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with atomic_path(dest) as temp:
            result.save(str(temp.absolute()), "WAV")
    except PraatError as error:
        detail = " ".join(str(error).split())  # Praat messages span several lines
        raise TtsError(
            f"could not transform {source}: {detail}", "transform_failed"
        ) from error
    return result.duration
