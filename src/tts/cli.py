"""Command line interface."""

import argparse
import sys
import tempfile
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from tts.audio import get_duration, parse_timestamp
from tts.errors import TtsError
from tts.profiles import (
    DEFAULT_PROFILES_DIR,
    Profile,
    create_profile,
    list_profiles,
    load_profile,
)
from tts.speakers import SPEAKERS, transform
from tts.synth import Synthesizer, validate_text
from tts.transcribe import transcribe
from tts.wavfile import is_wav, validate_output

MIN_RECOMMENDED_SECONDS = 5
MAX_RECOMMENDED_SECONDS = 30
DEFAULT_SEED = 42
ALL_SPEAKERS = "all"
DEFAULT_OUT_DIR = Path("out")


def _print_error(message: object) -> None:
    """Print an error message to stderr."""
    print(f"error: {message}", file=sys.stderr)


def _optional_timestamp(text: str | None) -> float | None:
    """Parse a timestamp option that may be absent."""
    return None if text is None else parse_timestamp(text)


def _run_profile(args: argparse.Namespace) -> None:
    """Handle the `profile` subcommand."""
    profile = create_profile(
        args.name,
        args.audio,
        _optional_timestamp(args.start),
        _optional_timestamp(args.end),
        args.profiles_dir,
        args.force,
        transcribe,
    )
    duration = get_duration(profile.ref_audio)
    if not MIN_RECOMMENDED_SECONDS <= duration <= MAX_RECOMMENDED_SECONDS:
        print(
            f"warning: reference audio lasts {duration:.1f}s; "
            f"{MIN_RECOMMENDED_SECONDS}-{MAX_RECOMMENDED_SECONDS}s is recommended",
            file=sys.stderr,
        )
    print(f"Transcript: {profile.ref_text_path}")
    print(profile.read_ref_text())
    print("Review the transcript and edit the file if it does not match the audio.")


def _parse_seed(text: str) -> int:
    """Parse a seed that fits in an unsigned 64-bit integer."""
    seed = int(text)
    if not 0 <= seed < 2**64:
        raise argparse.ArgumentTypeError("must be between 0 and 2**64 - 1")
    return seed


def _print_output(path: Path, duration: float) -> None:
    """Print the path and duration of a generated file."""
    print(f"Output: {path} ({duration:.1f}s)", flush=True)


def _speak(
    synthesizer: Synthesizer, profile: Profile, args: argparse.Namespace, dest: Path
) -> None:
    """Synthesize the requested text, transforming the speaker if asked to."""
    if args.speaker is None:
        duration = synthesizer.synthesize(profile, args.text, args.seed, dest)
    else:
        with tempfile.TemporaryDirectory(prefix="tts-") as temp:
            raw = Path(temp) / "raw.wav"
            synthesizer.synthesize(profile, args.text, args.seed, raw)
            duration = transform(raw, dest, args.speaker)
    _print_output(dest, duration)


def _run_transform(args: argparse.Namespace) -> None:
    """Handle the `transform` subcommand."""
    if args.speaker != ALL_SPEAKERS:
        if args.out is None:
            raise TtsError(f"--out is required unless --speaker is {ALL_SPEAKERS}")
        _print_output(args.out, transform(args.source, args.out, args.speaker))
        return
    directory = args.source.parent if args.out is None else args.out
    if is_wav(directory) or (directory.exists() and not directory.is_dir()):
        raise TtsError(f"--out must be a directory with --speaker {ALL_SPEAKERS}")
    for speaker in SPEAKERS:
        dest = directory / f"{args.source.stem}-{speaker}.wav"
        _print_output(dest, transform(args.source, dest, speaker))


def _run_say(args: argparse.Namespace) -> None:
    """Handle the `say` subcommand."""
    validate_text(args.text)
    validate_output(args.out)
    profile = load_profile(args.name, args.profiles_dir)
    _speak(Synthesizer(), profile, args, args.out)


def _load_valid_profiles(names: Sequence[str], profiles_dir: Path) -> list[Profile]:
    """Load the usable profiles, reporting the others as errors."""
    profiles = []
    for name in names:
        try:
            profiles.append(load_profile(name, profiles_dir))
        except (TtsError, OSError) as error:
            _print_error(f"{name}: {error}")
    return profiles


def _create_run_dir(out_dir: Path) -> Path:
    """Create a new timestamped directory, never reusing an existing one."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = out_dir / stamp
    suffix = 2
    while True:
        try:
            run_dir.mkdir(parents=True)
            return run_dir
        except FileExistsError:
            # A non-directory out_dir is an error, not a collision.
            if not out_dir.is_dir():
                raise
            run_dir = out_dir / f"{stamp}-{suffix}"
            suffix += 1


def _run_compare(args: argparse.Namespace) -> int:
    """Handle the `compare` subcommand."""
    validate_text(args.text)
    names = list(dict.fromkeys(args.profiles or list_profiles(args.profiles_dir)))
    if not names:
        raise TtsError("no profiles found; create one with the profile command")
    profiles = _load_valid_profiles(names, args.profiles_dir)
    succeeded = 0
    if profiles:
        run_dir = _create_run_dir(args.out_dir)
        synthesizer = Synthesizer()
        suffix = f"-{args.speaker}" if args.speaker else ""
        for profile in profiles:
            dest = run_dir / f"{profile.name}{suffix}.wav"
            try:
                _speak(synthesizer, profile, args, dest)
                succeeded += 1
            except (TtsError, OSError) as error:
                _print_error(f"{profile.name}: {error}")
    failed = len(names) - succeeded
    print(f"{succeeded} ok, {failed} failed")
    return 1 if failed else 0


def _add_profile_command(subparsers: argparse._SubParsersAction) -> None:
    """Register the `profile` subcommand."""
    parser = subparsers.add_parser("profile", help="create a voice profile")
    parser.add_argument("name", metavar="NAME")
    parser.add_argument("--audio", type=Path, required=True, metavar="PATH")
    parser.add_argument("--start", metavar="T", help="SS, MM:SS or HH:MM:SS")
    parser.add_argument("--end", metavar="T", help="SS, MM:SS or HH:MM:SS")
    parser.add_argument(
        "--force", action="store_true", help="replace an existing profile"
    )
    parser.set_defaults(handler=_run_profile)


def _add_speakers_help(parser: argparse.ArgumentParser) -> None:
    """List every speaker with its description at the end of the help."""
    width = max(map(len, SPEAKERS))
    lines = [f"  {name:<{width}}  {text}" for name, text in SPEAKERS.items()]
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.epilog = "\n".join(["speakers:", *lines])


def _add_speaker_argument(parser: argparse.ArgumentParser) -> None:
    """Add the option that selects a speaker transformation."""
    parser.add_argument(
        "--speaker",
        choices=SPEAKERS,
        help="voice transformation (see the list below)",
    )
    _add_speakers_help(parser)


def _add_synthesis_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the arguments shared by the commands that speak a text."""
    parser.add_argument("--text", required=True, metavar="T")
    parser.add_argument("--seed", type=_parse_seed, default=DEFAULT_SEED, metavar="N")
    _add_speaker_argument(parser)


def _add_say_command(subparsers: argparse._SubParsersAction) -> None:
    """Register the `say` subcommand."""
    parser = subparsers.add_parser("say", help="speak a text with a profile")
    parser.add_argument("name", metavar="NAME")
    _add_synthesis_arguments(parser)
    parser.add_argument("--out", type=Path, required=True, metavar="PATH.wav")
    parser.set_defaults(handler=_run_say)


def _add_compare_command(subparsers: argparse._SubParsersAction) -> None:
    """Register the `compare` subcommand."""
    parser = subparsers.add_parser(
        "compare", help="speak the same text with several profiles"
    )
    _add_synthesis_arguments(parser)
    parser.add_argument(
        "--profiles", nargs="+", metavar="NAME", help="default: all profiles"
    )
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, metavar="DIR")
    parser.set_defaults(handler=_run_compare)


def _add_transform_command(subparsers: argparse._SubParsersAction) -> None:
    """Register the `transform` subcommand."""
    parser = subparsers.add_parser(
        "transform", help="change the speaker of an existing WAV file"
    )
    parser.add_argument("source", type=Path, metavar="SOURCE")
    parser.add_argument(
        "--speaker",
        choices=[*SPEAKERS, ALL_SPEAKERS],
        required=True,
        help=f"voice transformation (see the list below), or {ALL_SPEAKERS} of them",
    )
    _add_speakers_help(parser)
    parser.add_argument(
        "--out",
        type=Path,
        metavar="PATH",
        help=f"output .wav file; with {ALL_SPEAKERS}, an optional output directory "
        "(default: next to SOURCE), with files named SOURCE-<speaker>.wav",
    )
    parser.set_defaults(handler=_run_transform)


def _build_parser() -> argparse.ArgumentParser:
    """Build the parser; each subcommand sets its own `handler`."""
    parser = argparse.ArgumentParser(prog="tts")
    _add_speakers_help(parser)
    parser.add_argument(
        "--profiles-dir", type=Path, default=DEFAULT_PROFILES_DIR, metavar="DIR"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    _add_profile_command(subparsers)
    _add_say_command(subparsers)
    _add_compare_command(subparsers)
    _add_transform_command(subparsers)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return the process exit code."""
    args = _build_parser().parse_args(argv)
    try:
        return args.handler(args) or 0
    except (TtsError, OSError) as error:
        _print_error(error)
        return 1
