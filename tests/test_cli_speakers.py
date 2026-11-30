"""Tests for the speaker options of the command line interface."""

import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from conftest import voiced_samples, write_wav

from tts import cli
from tts.errors import TtsError
from tts.speakers import SPEAKERS


class VoiceSynthesizer:
    """Synthesizer that writes a synthetic voice."""

    def __init__(self):
        """Start without calls."""
        self.loads = 0
        self.dests = []

    def load(self):
        """Stand in for the Synthesizer constructor."""
        self.loads += 1
        return self

    def synthesize(self, profile, text, seed, dest):
        """Write a voiced WAV."""
        self.dests.append(dest)
        write_wav(dest, voiced_samples(110))
        return 9.9


@pytest.fixture
def synthesizer(monkeypatch):
    """Replace the Synthesizer class in the CLI."""
    fake = VoiceSynthesizer()
    monkeypatch.setattr(cli, "Synthesizer", fake.load)
    return fake


@pytest.fixture
def scratch(tmp_path, monkeypatch):
    """Redirect temporary files to an inspectable directory."""
    directory = tmp_path / "scratch"
    directory.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(directory))
    return directory


@pytest.fixture
def run(tmp_path, scratch):
    """Return a CLI runner with usable profiles a and b."""
    for name in ("a", "b"):
        directory = tmp_path / "profiles" / name
        directory.mkdir(parents=True)
        (directory / "ref.wav").touch()
        (directory / "ref.txt").write_text("hola", encoding="utf-8")

    def _run(*args):
        """Run the CLI against the temporary profiles."""
        root = str(tmp_path / "profiles")
        return cli.main(["--profiles-dir", root, *map(str, args)])

    return _run


def test_transform(run, synthesizer, tmp_path, capsys):
    """The command writes the output without loading the model."""
    source = write_wav(tmp_path / "v.wav", voiced_samples(110))
    out = tmp_path / "x" / "o.wav"
    assert run("transform", source, "--speaker", "deep", "--out", out) == 0
    assert out.is_file()
    assert synthesizer.loads == 0
    assert capsys.readouterr().out == f"Output: {out} (1.5s)\n"


def test_transform_error(run, tmp_path, capsys):
    """Errors go to stderr with exit code 1."""
    missing, out = tmp_path / "no.wav", tmp_path / "o.wav"
    assert run("transform", missing, "--speaker", "deep", "--out", out) == 1
    assert capsys.readouterr().err.startswith("error: ")


@pytest.mark.parametrize("directory", [None, "new/dir"])
def test_transform_all(run, synthesizer, tmp_path, directory):
    """Every speaker is written next to the source or in the given directory."""
    source = write_wav(tmp_path / "v.wav", voiced_samples(150))
    before = source.read_bytes()
    target = tmp_path / (directory or ".")
    args = [] if directory is None else ["--out", target]
    assert run("transform", source, "--speaker", "all", *args) == 0
    names = {path.name for path in target.glob("*.wav")} - {"v.wav"}
    assert names == {f"v-{speaker}.wav" for speaker in SPEAKERS}
    assert source.read_bytes() == before
    assert synthesizer.loads == 0


def test_transform_all_matches_single(run, tmp_path):
    """A speaker sounds the same alone or as part of all."""
    source = write_wav(tmp_path / "v.wav", voiced_samples(150))
    assert run("transform", source, "--speaker", "all") == 0
    for speaker in SPEAKERS:
        single = tmp_path / "single.wav"
        assert run("transform", source, "--speaker", speaker, "--out", single) == 0
        assert single.read_bytes() == (tmp_path / f"v-{speaker}.wav").read_bytes()


def test_transform_all_rejects_file_output(run, tmp_path, capsys):
    """With all, the output must be a directory."""
    source = write_wav(tmp_path / "v.wav", voiced_samples(150))
    plain = tmp_path / "plain"
    plain.touch()
    for out in (tmp_path / "o.wav", plain):
        assert run("transform", source, "--speaker", "all", "--out", out) == 1
        assert "must be a directory" in capsys.readouterr().err
    assert not (tmp_path / "v-deep.wav").exists()


def test_transform_single_requires_out(run, tmp_path, capsys):
    """Without all, the output file is mandatory."""
    source = write_wav(tmp_path / "v.wav", voiced_samples(150))
    assert run("transform", source, "--speaker", "deep") == 1
    assert "--out is required" in capsys.readouterr().err


def test_transform_does_not_import_mlx(tmp_path):
    """A real transform loads parselmouth but neither mlx nor Whisper."""
    source = write_wav(tmp_path / "v.wav", voiced_samples(110))
    code = (
        "import sys; from tts.cli import main;"
        "assert main(sys.argv[1:]) == 0; assert 'parselmouth' in sys.modules;"
        "assert not [m for m in sys.modules if m.startswith('mlx')]"
    )
    args = ["transform", str(source), "--speaker", "bright"]
    args += ["--out", str(tmp_path / "o.wav")]
    subprocess.run([sys.executable, "-c", code, *args], check=True, cwd=tmp_path)


@pytest.mark.parametrize(
    "args",
    [
        ["transform", "v.wav", "--out", "o.wav", "--speaker", "robot"],
        ["transform", "v.wav", "--out", "o.wav"],
        ["say", "a", "--text", "hola", "--out", "o.wav", "--speaker", "robot"],
        ["compare", "--text", "hola", "--speaker", "robot"],
        ["transform", "v.wav", "--out", "o.wav", "--speaker", "opposite"],
        ["say", "a", "--text", "hola", "--out", "o.wav", "--speaker", "opposite"],
        ["compare", "--text", "hola", "--speaker", "opposite"],
        ["say", "a", "--text", "hola", "--out", "o.wav", "--speaker", "all"],
        ["compare", "--text", "hola", "--speaker", "all"],
    ],
)
def test_usage_errors(run, synthesizer, args):
    """Unknown or missing speakers are usage errors."""
    with pytest.raises(SystemExit) as info:
        run(*args)
    assert info.value.code == 2
    assert synthesizer.loads == 0


def test_say_with_speaker(run, synthesizer, scratch, tmp_path, capsys):
    """Only the transformed audio is kept."""
    out = tmp_path / "o" / "o.wav"
    assert run("say", "a", "--text", "hola", "--out", out, "--speaker", "deep") == 0
    assert list(out.parent.iterdir()) == [out]
    assert synthesizer.dests[0] != out
    assert list(scratch.iterdir()) == []
    assert capsys.readouterr().out == f"Output: {out} (1.5s)\n"


def test_say_without_speaker(run, synthesizer, tmp_path, monkeypatch):
    """Without a speaker, the model writes directly to the output."""
    monkeypatch.setattr(cli, "transform", lambda *a: pytest.fail("must not run"))
    out = tmp_path / "o.wav"
    assert run("say", "a", "--text", "hola", "--out", out) == 0
    assert synthesizer.dests == [out]


def test_say_transform_failure(run, scratch, synthesizer, tmp_path, monkeypatch):
    """A failed transform leaves no files."""

    def fail(*args):
        """Simulate an unvoiced output."""
        raise TtsError("no voice")

    monkeypatch.setattr(cli, "transform", fail)
    out = tmp_path / "o" / "o.wav"
    assert run("say", "a", "--text", "hola", "--out", out, "--speaker", "deep") == 1
    assert not out.exists()
    assert list(scratch.iterdir()) == []


def run_compare(run, tmp_path):
    """Run `compare --speaker feminine`; return the exit code and file names."""
    out = tmp_path / "out"
    code = run("compare", "--text", "hola", "--speaker", "feminine", "--out-dir", out)
    (directory,) = out.iterdir()
    return code, sorted(path.name for path in directory.iterdir())


def test_compare_with_speaker(run, synthesizer, scratch, tmp_path):
    """Files carry the speaker name and the model loads once."""
    assert run_compare(run, tmp_path) == (0, ["a-feminine.wav", "b-feminine.wav"])
    assert synthesizer.loads == 1
    assert list(scratch.iterdir()) == []


def test_compare_transform_failure(
    run, synthesizer, scratch, tmp_path, monkeypatch, capsys
):
    """A transform failure only affects its profile."""
    real_transform = cli.transform

    def fail_for_a(source: Path, dest: Path, speaker: str) -> float:
        """Fail for profile a only."""
        if dest.name.startswith("a-"):
            raise TtsError("no voice")
        return real_transform(source, dest, speaker)

    monkeypatch.setattr(cli, "transform", fail_for_a)
    assert run_compare(run, tmp_path) == (1, ["b-feminine.wav"])
    captured = capsys.readouterr()
    assert captured.err == "error: a: no voice\n"
    assert captured.out.splitlines()[-1] == "1 ok, 1 failed"
    assert list(scratch.iterdir()) == []


@pytest.mark.parametrize("command", [[], ["say"], ["compare"], ["transform"]])
@pytest.mark.parametrize("columns", ["40", "80"])
def test_help_lists_speakers(command, columns, monkeypatch, capsys):
    """Every speaker is on its own line with its description."""
    monkeypatch.setenv("COLUMNS", columns)
    with pytest.raises(SystemExit) as info:
        cli.main([*command, "--help"])
    assert info.value.code == 0
    lines = [line.split() for line in capsys.readouterr().out.splitlines()]
    for name, description in SPEAKERS.items():
        assert [name, *description.split()] in lines
