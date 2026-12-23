# Contributing to SceneJump

Use Git, Python 3.11+, FFmpeg (including FFprobe) and mpv. From the checkout
root in a POSIX shell, set up a local environment and run the same checks as CI.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade "pip>=25.1"
python -m pip install -e . --group dev
ruff check .
ruff format --check .
mypy src benchmarks
python -m pytest -ra
```

Keep changes focused. Include a regression test for a fix and update the
README for CLI changes. Use Conventional Commits and describe verification
in your pull request.

## Media tests

Use temporary directories and synthetic fixtures. The suite generates small
clips using FFmpeg. Tests requiring unavailable tools are skipped. The mpv
test plays one frame with null outputs when the player is installed.
Speech tests simulate inference and interruption. Installing
`python -m pip install -e '.[speech]'` also enables real audio decoding.
The suite never downloads model weights.

Keep personal filenames, transcripts, models and databases out of commits,
logs posted to issues and screenshots.

## Performance

Run `python benchmarks/library.py --cues 20000` for a temporary catalog with
one video and generated subtitle text. Compare runs on the same machine.
The script measures ingestion with allocation tracing, a warm rescan and
median search time across ten runs for common and selective terms. Peak
memory covers traced Python allocations during ingestion. It excludes
native SQLite allocations, FFmpeg subprocesses and transcription models.
