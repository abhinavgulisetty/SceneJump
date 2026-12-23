"""Lazy optional Faster-Whisper adapter. Model loading is deferred until a cache miss."""

from collections.abc import Iterator
from importlib import import_module
from pathlib import Path
from typing import Any

from .subtitles import Cue


class Transcriber:
    def __init__(self, model: str, device: str) -> None:
        self.model = model
        self.device = device
        self._engine: Any = None

    def segments(self, path: Path, start_ms: int) -> Iterator[Cue]:
        try:
            if self._engine is None:
                backend = import_module("faster_whisper")
                self._engine = backend.WhisperModel(
                    self.model,
                    device=self.device,
                    compute_type="int8" if self.device == "cpu" else "auto",
                )
            segments, _ = self._engine.transcribe(
                str(path),
                clip_timestamps=[start_ms / 1000],
            )
            for segment in segments:
                text = segment.text.strip()
                start = max(start_ms, round(segment.start * 1000))
                end = round(segment.end * 1000)
                if text and end > start:
                    yield Cue(start, end, text)
        except ImportError as exc:
            raise RuntimeError(
                "Speech support unavailable. Install with pip install '.[speech]'"
            ) from exc
        except Exception as exc:
            # PyAV, model downloads and CTranslate2 raise different exception types.
            raise RuntimeError(
                f"Transcription failed ({self.model}, {self.device}): {exc}"
            ) from exc
