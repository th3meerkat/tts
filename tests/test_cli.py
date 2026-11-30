"""Tests for the command line interface."""

from datetime import datetime
from pathlib import Path

import pytest

from tts import cli
from tts.errors import TtsError
from tts.synth import MAX_TEXT_CHARS


@pytest.fixture
def run(tmp_path, transcriber, monkeypatch):
    """Return a runner for `tts profile` with a fake transcriber."""
    monkeypatch.setattr(cli, "transcribe", transcriber)

    def _run(*args):
        """Run the CLI against a temporary profiles directory."""
        root = str(tmp_path / "profiles")
        return cli.main(["--profiles-dir", root, "profile", *map(str, args)])

    return _run


def test_profile_success(run, make_audio, tmp_path, capsys):
    """A valid run prints the transcript path, text and review hint."""
    audio = make_audio()
    assert run("ar", "--audio", audio, "--start", "00:01", "--end", "7.5") == 0
    captured = capsys.readouterr()
    assert str(tmp_path / "profiles" / "ar" / "ref.txt") in captured.out
    assert "Hola, ¿cómo estás?" in captured.out
    assert "review" in captured.out.lower()
    assert captured.err == ""


@pytest.mark.parametrize(
    ("seconds", "warns"), [(4, True), (5, False), (30, False), (31, True)]
)
def test_duration_warning(run, make_audio, capsys, seconds, warns):
    """Durations outside 5-30 seconds warn but succeed."""
    assert run("ar", "--audio", make_audio(seconds=seconds)) == 0
    assert ("warning:" in capsys.readouterr().err) is warns


def test_force(run, make_audio, capsys):
    """An existing profile needs --force."""
    audio = make_audio()
    assert run("ar", "--audio", audio) == 0
    assert run("ar", "--audio", audio) == 1
    assert capsys.readouterr().err.startswith("error: ")
    assert run("ar", "--audio", audio, "--force") == 0


@pytest.mark.parametrize(
    "extra", [["--start", "x"], ["--start", "-1"], ["--end", "99"]]
)
def test_user_errors(run, make_audio, capsys, extra):
    """User errors go to stderr with exit code 1."""
    assert run("ar", "--audio", make_audio(), *extra) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("error: ")
    assert captured.out == ""


def test_default_profiles_dir(make_audio, tmp_path, transcriber, monkeypatch):
    """Profiles go to ./profiles by default."""
    monkeypatch.setattr(cli, "transcribe", transcriber)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["profile", "ar", "--audio", str(make_audio())]) == 0
    assert Path("profiles/ar/ref.wav").is_file()


def test_os_error(tmp_path, make_audio, run, capsys):
    """Filesystem errors are reported without a traceback."""
    audio = make_audio()
    (tmp_path / "profiles").touch()
    assert run("ar", "--audio", audio) == 1
    assert capsys.readouterr().err.startswith("error: ")


class FakeSynthesizer:
    """Synthesizer that records its constructions and calls."""

    def __init__(self):
        """Start without calls."""
        self.loads = 0
        self.calls = []
        self.error = None
        self.errors = {}

    def load(self):
        """Stand in for the Synthesizer constructor."""
        self.loads += 1
        return self

    def synthesize(self, profile, text, seed, dest):
        """Record the call; fail if configured to."""
        self.calls.append((profile.name, text, seed, dest))
        error = self.error or self.errors.get(profile.name)
        if error:
            raise error
        return 2.5


@pytest.fixture
def synthesizer(monkeypatch):
    """Replace the Synthesizer class in the CLI with a fake."""
    fake = FakeSynthesizer()
    monkeypatch.setattr(cli, "Synthesizer", fake.load)
    return fake


@pytest.fixture
def say(run, make_audio, tmp_path, synthesizer, capsys):
    """Return a runner for `tts say`, with profile `ar` already created."""
    assert run("ar", "--audio", make_audio()) == 0
    capsys.readouterr()

    def _say(name="ar", text="hola", out="out.wav", extra=()):
        """Run `tts say` with overridable arguments."""
        args = ["--profiles-dir", str(tmp_path / "profiles"), "say", name]
        args += ["--text", text, "--out", str(tmp_path / out), *extra]
        return cli.main(args)

    return _say


@pytest.mark.parametrize(
    ("extra", "seed"), [((), 42), (("--seed", "7"), 7), (("--seed", "0"), 0)]
)
def test_say(say, synthesizer, tmp_path, capsys, transcriber, extra, seed):
    """Arguments reach the synthesizer; path and duration are printed."""
    transcriptions = len(transcriber.calls)
    assert say(extra=extra) == 0
    out = tmp_path / "out.wav"
    assert synthesizer.calls == [("ar", "hola", seed, out)]
    assert synthesizer.loads == 1
    assert len(transcriber.calls) == transcriptions
    captured = capsys.readouterr()
    assert str(out) in captured.out
    assert "2.5" in captured.out


@pytest.mark.parametrize(
    "overrides",
    [
        {"text": " "},
        {"text": "x" * (MAX_TEXT_CHARS + 1)},
        {"out": "out.mp3"},
        {"out": "dir.wav"},
        {"name": "unknown"},
        {"name": "../ar"},
    ],
)
def test_say_validates_before_loading(say, synthesizer, tmp_path, capsys, overrides):
    """Invalid input fails without loading the model."""
    (tmp_path / "dir.wav").mkdir()
    assert say(**overrides) == 1
    assert capsys.readouterr().err.startswith("error: ")
    assert synthesizer.loads == 0


@pytest.mark.parametrize("seed", ["-1", "x", str(2**64)])
def test_say_invalid_seed(say, synthesizer, seed):
    """Seeds must fit in an unsigned 64-bit integer."""
    with pytest.raises(SystemExit) as info:
        say(extra=("--seed", seed))
    assert info.value.code == 2
    assert synthesizer.loads == 0


def test_say_synthesis_error(say, synthesizer, capsys):
    """Synthesis errors go to stderr with exit code 1."""
    synthesizer.error = TtsError("output was truncated")
    assert say() == 1
    assert capsys.readouterr().err == "error: output was truncated\n"


class FakeDatetime(datetime):
    """Clock stopped at a fixed local time."""

    @classmethod
    def now(cls, tz=None):
        """Return the fixed time."""
        return cls(2026, 1, 2, 3, 4, 5, tzinfo=tz)


@pytest.fixture
def compare(tmp_path, synthesizer, monkeypatch):
    """Return a runner for `tts compare` at a fixed time."""
    monkeypatch.setattr(cli, "datetime", FakeDatetime)

    def _compare(*args, text="hola"):
        """Run `tts compare` against temporary directories."""
        root, out = str(tmp_path / "profiles"), str(tmp_path / "out")
        command = ["--profiles-dir", root, "compare", "--text", text]
        return cli.main([*command, "--out-dir", out, *args])

    return _compare


@pytest.fixture
def three_profiles(tmp_path):
    """Create usable profiles c, a and b without running ffmpeg."""
    for name in ("c", "a", "b"):
        directory = tmp_path / "profiles" / name
        directory.mkdir(parents=True)
        (directory / "ref.wav").touch()
        (directory / "ref.txt").write_text("hola", encoding="utf-8")


@pytest.fixture
def run_dir(tmp_path):
    """Return the directory of the first run at the fixed time."""
    return tmp_path / "out" / "20260102-030405"


def test_compare_all(compare, three_profiles, synthesizer, run_dir, capsys):
    """Every profile is spoken with one model and the same seed."""
    assert compare("--seed", "7") == 0
    assert synthesizer.loads == 1
    assert synthesizer.calls == [
        (name, "hola", 7, run_dir / f"{name}.wav") for name in "abc"
    ]
    captured = capsys.readouterr()
    lines = captured.out.splitlines()
    for name, line in zip("abc", lines):
        assert str(run_dir / f"{name}.wav") in line and "2.5s" in line
    assert lines[3:] == ["3 ok, 0 failed"]
    assert captured.err == ""


def test_compare_default_seed(compare, three_profiles, synthesizer):
    """The default seed is shared with `say`."""
    assert compare() == 0
    assert {call[2] for call in synthesizer.calls} == {42}


def test_compare_default_out_dir(
    compare, three_profiles, synthesizer, tmp_path, monkeypatch
):
    """Runs go to ./out by default."""
    monkeypatch.chdir(tmp_path)
    assert cli.main(["compare", "--text", "hola"]) == 0
    assert synthesizer.calls[0][3] == Path("out/20260102-030405/a.wav")


def test_compare_deduplicates_in_order(compare, three_profiles, synthesizer):
    """Repeated names are spoken once, in the requested order."""
    assert compare("--profiles", "c", "a", "c", "a") == 0
    assert [call[0] for call in synthesizer.calls] == ["c", "a"]


@pytest.mark.parametrize("error", [TtsError("boom"), OSError("boom")])
def test_compare_partial_failure(compare, three_profiles, synthesizer, capsys, error):
    """A failing profile is reported and the others continue."""
    synthesizer.errors["b"] = error
    assert compare() == 1
    assert [call[0] for call in synthesizer.calls] == ["a", "b", "c"]
    captured = capsys.readouterr()
    assert captured.err == "error: b: boom\n"
    assert captured.out.splitlines()[-1] == "2 ok, 1 failed"
    assert len(captured.out.splitlines()) == 3


def test_compare_unknown_and_invalid_names(
    compare, three_profiles, synthesizer, capsys
):
    """Unusable names are failures and the rest continue."""
    assert compare("--profiles", "nope", "a", "../b") == 1
    assert [call[0] for call in synthesizer.calls] == ["a"]
    captured = capsys.readouterr()
    errors = captured.err.splitlines()
    assert errors[0].startswith("error: nope: ")
    assert errors[1].startswith("error: ../b: ")
    assert captured.out.splitlines()[-1] == "1 ok, 2 failed"


def test_compare_all_invalid(compare, synthesizer, tmp_path, capsys):
    """Without valid profiles the model is not loaded."""
    (tmp_path / "profiles" / "a").mkdir(parents=True)
    assert compare() == 1
    assert synthesizer.loads == 0
    assert not (tmp_path / "out").exists()
    assert capsys.readouterr().out == "0 ok, 1 failed\n"


def test_compare_without_profiles(compare, synthesizer, capsys):
    """With no profiles at all, the user is told to create one."""
    assert compare() == 1
    assert synthesizer.loads == 0
    captured = capsys.readouterr()
    assert captured.err.startswith("error: ") and "create" in captured.err
    assert captured.out == ""


def test_compare_validates_text_first(compare, synthesizer, capsys):
    """Text is checked before looking for profiles."""
    assert compare(text=" ") == 1
    assert capsys.readouterr().err == "error: text is blank\n"
    assert synthesizer.loads == 0


def test_compare_never_reuses_a_directory(
    compare, three_profiles, synthesizer, run_dir
):
    """Existing run directories get a numeric suffix."""
    for _ in range(3):
        assert compare("--profiles", "a") == 0
    assert [call[3].parent.name for call in synthesizer.calls] == [
        run_dir.name,
        f"{run_dir.name}-2",
        f"{run_dir.name}-3",
    ]


def test_compare_load_profile_os_error(
    compare, three_profiles, synthesizer, monkeypatch, capsys
):
    """A filesystem error while loading one profile does not stop the rest."""
    real_load = cli.load_profile

    def fake_load(name, profiles_dir):
        """Fail for one profile only."""
        if name == "a":
            raise PermissionError("denied")
        return real_load(name, profiles_dir)

    monkeypatch.setattr(cli, "load_profile", fake_load)
    assert compare() == 1
    assert [call[0] for call in synthesizer.calls] == ["b", "c"]
    assert capsys.readouterr().err == "error: a: denied\n"
