# SceneJump

SceneJump is a local-first video search project. The goal is to let you search
your video library for spoken dialogue and start playback at the timestamp
where a matching line is spoken.

[SceneJump on GitHub](https://github.com/abhinavgulisetty/SceneJump)

## Development status

The [discovery module](src/scenejump/discovery.py) provides
`discover_videos(root)`. Pass a directory as a `pathlib.Path` to get a sorted
list of video paths from that directory and its subdirectories. It recognizes
MP4, MKV, AVI, MOV, and WebM by extension, regardless of case.

Indexing, speech transcription, dialogue search, timestamp playback, and the
command-line interface are planned. See the [project roadmap](SPEC.md).

## Run the tests

Use Python 3.11+ with `venv` and Git. The ignore-rule tests use the Git
executable. Run the suite in a Git checkout for full coverage. Without
`.git` at the project root, pytest skips the tracked-file inventory check.

From the repository root in a POSIX shell, create a virtual
environment and install the `test` dependency group from
[pyproject.toml](pyproject.toml). The `--group` option requires pip 25.1 or newer.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install --upgrade "pip>=25.1"
python3 -m pip install --group test
python3 -B -m pytest -v --color=no
```

Pytest loads the package from `src/`. The discovery tests use temporary
files, so you can run them without a video library.
