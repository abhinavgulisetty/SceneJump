# SceneJump

## Vision

Build a fast, local-first video search engine that lets users
search their entire video library by spoken dialogue and jump
directly to matching timestamps.

GitHub repository:
https://github.com/abhinavgulisetty/SceneJump

## Technology stack

- Python 3.11+
- SQLite FTS5
- Faster-Whisper
- FFmpeg
- Typer
- Rich
- mpv
- Pytest
- Ruff
- GitHub Actions

## Core user experience

scenejump index ~/Videos
scenejump search "distributed systems"
scenejump search "machine learning" --play 1
scenejump search "hello" --json
scenejump stats
scenejump doctor

## Milestone 1 - Project foundation

- Modern Python packaging with pyproject.toml
- src directory layout
- CLI entry point
- Configuration management
- Structured logging
- MIT license
- Python gitignore
- Initial README
- Automated testing infrastructure

## Milestone 2 - Video discovery

- Recursive directory scanning
- MP4, MKV, AVI, MOV, WebM support
- Video metadata extraction
- Duplicate detection
- Incremental indexing
- Graceful handling of corrupted media

## Milestone 3 - Subtitle processing

- SRT parser
- WebVTT parser
- Unicode support
- Timestamp normalization
- Multiline subtitle handling
- Automatic subtitle discovery

## Milestone 4 - Search engine

- SQLite database
- FTS5 full-text search
- Relevance ranking
- Phrase matching
- Contextual search results
- Timestamp formatting
- JSON output
- Pagination

## Milestone 5 - Playback

- mpv integration
- Precise timestamp seeking
- Configurable playback preroll
- Interactive result selection
- Missing dependency handling

## Milestone 6 - Speech transcription

- Faster-Whisper integration
- CPU inference
- Optional GPU acceleration
- Configurable model selection
- Transcription caching
- Interrupted job recovery
- Progress reporting
- Optional installation dependencies

## Milestone 7 - Quality and performance

- Unit tests
- Integration tests
- End-to-end CLI tests
- Performance benchmarks
- Memory usage evaluation
- Ruff linting
- Type checking
- Graceful error handling

## Milestone 8 - GitHub readiness

- GitHub Actions CI
- Python version compatibility matrix
- Automated linting and tests
- Professional README
- Architecture diagram
- Installation documentation
- Usage examples
- CONTRIBUTING.md
- CHANGELOG.md
- Issue templates
- Pull request template

## Git development requirements

Work through independent milestones.

Create meaningful, atomic Git commits as functionality
is implemented and verified.

Use Conventional Commits.

Examples:

chore: initialize Python project structure
feat: implement recursive video discovery
feat: add SRT and WebVTT subtitle parsing
feat: implement SQLite full-text indexing
feat: add timestamp-based video playback
feat: integrate local speech transcription
test: cover incremental indexing behavior
perf: optimize subtitle ingestion
ci: configure GitHub Actions
docs: document installation and usage

Never generate artificial commits.
Never backdate commits.
Never fabricate contributions.
Never commit credentials, personal videos, transcripts,
model weights, virtual environments or generated databases.

## Development requirements

Use the existing Builder and Auditor workflow.

Builder implements each milestone.
Auditor independently verifies committed changes.

Run appropriate tests before completing milestones.
Fix confirmed issues before proceeding.

Maintain TASKS.md as the progress tracker.

Keep dependencies minimal.
Avoid unnecessary abstractions.
Avoid placeholder implementations.
Do not fabricate benchmark results.
Do not claim untested features are complete.

Preserve existing Git remotes.

Prepare the repository for public release.

Do not create additional GitHub repositories.
Do not force push.
Do not automatically publish to PyPI.

## Definition of done

A user can clone the repository, install SceneJump,
index a video directory, search dialogue and play
a selected result.

All core functionality must work locally.

Documentation should allow a new user to get started
without reading the source code.
