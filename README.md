# SceneJump

Watch your local video collection, keep a watchlist and pick up where you
left off in the [browser UI](#watch-your-library). Search by filename or
spoken dialogue, then play a match in your browser or mpv. SceneJump builds
a local SQLite index from video metadata, subtitles and optional
Faster-Whisper transcripts. Searches run offline.

## Install

Use Python 3.11+ with SQLite 3.35+ and FTS5. Install FFmpeg (including
`ffprobe`) and mpv on your PATH. On Debian or Ubuntu, the media packages
are `ffmpeg` and `mpv`. On macOS, use `brew install ffmpeg mpv`.

```sh
git clone https://github.com/abhinavgulisetty/SceneJump.git
cd SceneJump
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
scenejump doctor
```

Run the activation command again in each new shell. The examples use a
POSIX shell. The base install supports subtitle search without machine
learning dependencies. See [Speech recognition](#speech-recognition) for videos
without sidecars.

## Find and play a scene

Place a subtitle file next to its video, for example `Lecture.mp4` and
`Lecture.en.srt`. Use a directory that contains your videos.

```sh
scenejump index ~/Videos
scenejump search "distributed systems"
scenejump search "machine learning" --play 1
scenejump search "hello" --json
scenejump stats
```

Search requires all words in a single cue. Results use FTS5 BM25 relevance,
with the previous and next cues for context. Terms are literal, including
words like `OR`. The Unicode tokenizer folds case and ignores many Latin
accents. Phrase matching uses adjacent tokens in order within one cue.

```sh
scenejump search "distributed systems" --phrase --limit 5 --page 2
scenejump search "machine learning" --interactive
scenejump search "hello" --play 1 --preroll 0
```

Pages and result numbers start at 1. The default page has 10 hits and the
maximum is 100. Pick a result on the current page with `--play N` or enter
a number at the interactive prompt (0 cancels). mpv starts two seconds before
the match by default. The command waits for mpv to exit.

`--json` writes an array to stdout. Each hit has an absolute `path`, a
`source` of `subtitle` or `speech`, `start_ms`, `end_ms`, a formatted
`timestamp`, matched `text`, and nullable `before` and `after` strings.
An empty page returns `[]`. Use `scenejump search --help` for all options.

## Watch your library

After indexing a folder, start the browser interface from the same environment.

```sh
scenejump ui
```

- Choose **Watch later** to add a whole video to **Watchlist**. With two
  or more videos, turn on **Autoplay next** to play them in the order you
  added them. Autoplay starts off and turns off when you leave the watchlist.
- Select **Continue watching** under **Library** to see unfinished videos.
  Browser playback saves your position every five seconds and on pause.
  Opening a video restores that position. **Start over** or finishing the
  video clears it. Browsing search hits while paused preserves your place.
- Press `/` to search filenames and dialogue. Toggle **Exact phrase** to
  require adjacent words. Videos without dialogue are searchable by name.
- Open **Transcript** or press `T` to show the current track and dialogue
  timeline. Click a line or the timeline to seek. Taller bars show more
  dialogue per second. Turn off **Auto-follow** to read ahead during playback.
- Click the bookmark beside a line or press `B` to save it. Open **Saved**
  to revisit it. Bookmarks live in the local catalog and are removed if
  re-indexing deletes the underlying track. Press `?` for more shortcuts.
- Browser codec support varies. If playback fails, SceneJump tries to show
  an FFmpeg still at the selected time. **Open in mpv** uses the current
  position and your configured preroll. Playback in mpv does not update
  browser progress or advance the watchlist.

The local database stores watchlist membership, playback positions and
last-played times by video content. Duplicate copies share this information.
Removing the last copy from the index deletes it.

To pick up changes, run `scenejump index` with the folder path in another
terminal and click the refresh icon. The UI uses the same database as the CLI.
All page assets are bundled. The server listens on `127.0.0.1` and prints a
private URL that changes each run. Keep this URL private since it grants
access to your indexed media and dialogue while the server runs.
Use `scenejump ui --no-open --port 8765` to choose a port and open the URL
yourself. Press Ctrl+C in the terminal to stop the server.

## Indexing behavior

- Scans MP4, MKV, AVI, MOV and WebM recursively, ignoring extension case.
  Directory symlinks are skipped. Metadata comes from FFprobe.
- Reads adjacent SRT and WebVTT files in UTF-8 or BOM-marked UTF-16.
  Multiple tracks such as `Lecture.srt` and `Lecture.es.vtt` are supported.
  Embedded subtitle streams need to be exported as sidecars first.
- Re-run `index` to refresh a directory. Unchanged files skip hashing.
  SHA-256 identifies byte-identical videos and duplicate subtitle tracks.
  Initial indexing reads each video in full. Removed paths are pruned
  within the scanned tree. Keep removable volumes mounted during indexing.
- Invalid cue blocks produce warnings. If a replacement subtitle is entirely
  unreadable, the last good version remains searchable. Failed files give
  the scan exit status 1. Successfully indexed files remain available.
- `stats` reports unique videos, file paths, summed known duration and
  searchable cues. A cataloged video needs a dialogue track to appear in search.

## Speech recognition

From the activated checkout, install the optional dependencies and request
local transcription for videos that lack usable sidecars.

```sh
python -m pip install '.[speech]'
scenejump index ~/Videos --transcribe --model base --device cpu
```

Named models may download weights from Hugging Face on first use. Audio
stays local. For offline setup, supply an absolute directory containing
a complete Faster-Whisper model and tokenizer with `--model`. CPU uses
int8. Use `--device cuda` with a compatible NVIDIA runtime, or `auto` for
backend selection. Passing `--model` or `--device` also enables transcription.

Progress goes to stderr. To resume, run the same command again. Each
completed segment is saved and inference resumes at the last saved end time.
Only complete tracks are searchable. Caches are keyed by video content and
model name or path. Give replacement model weights a distinct path.
Sidecars take priority over speech. Use one indexing process per catalog.

## Configuration and privacy

Defaults work without a config file. Set `SCENEJUMP_HOME` to change the
settings directory (default `~/.scenejump`). An optional `config.toml`
in that directory accepts these defaults.

```toml
database = "index.sqlite3"
preroll = 2.0
model = "base"
device = "cpu"
```

Relative database paths resolve against the settings directory. CLI options
override settings. The database includes absolute paths and plaintext
dialogue. Protect it and review diagnostic logs before sharing. The model
provider uses its own cache. Run `scenejump doctor` to check FTS5 and
locate local dependencies.

## Architecture

```mermaid
flowchart LR
    A[Directory scan] --> B[Fingerprint and FFprobe]
    B --> C[(SQLite catalog)]
    A --> D[SRT and WebVTT]
    B --> E[Optional Faster-Whisper]
    D --> F[Timed cues]
    E --> F
    F --> C
    C --> G[FTS5 ranking and context]
    G --> H[Terminal or JSON]
    H --> I[mpv seek]
    G --> J[Local browser UI]
    J --> I
    J --> K[Video and transcript]
    J -->|Watchlist, playback progress and bookmarks| C
```

## Development

In the activated environment after installing SceneJump, run the tests
with Git available. The tracked-file check requires a Git checkout.

```sh
python3 -m pip install --upgrade "pip>=25.1"
python3 -m pip install --group test
python3 -B -m pytest -v --color=no
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for linting, type checks and the
synthetic benchmark, and [CHANGELOG.md](CHANGELOG.md) for release notes.

## License

[MIT](LICENSE). The copyright notice is pending maintainer confirmation.
