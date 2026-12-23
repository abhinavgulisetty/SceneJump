"""Run with python benchmarks/library.py [--cues N] after installing SceneJump."""

import argparse
import json
import statistics
import subprocess
import tempfile
import time
import tracemalloc
from pathlib import Path

from scenejump.catalog import scan
from scenejump.database import connect
from scenejump.search import search
from scenejump.subtitles import format_time


def measure(count: int) -> dict[str, float]:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=s=64x64",
                "-frames:v",
                "1",
                "-c:v",
                "mpeg4",
                str(root / "sample.mp4"),
            ],
            check=True,
        )
        with (root / "sample.srt").open("w", encoding="utf-8") as file:
            for i in range(count):
                term = "selective" if i % 100 == 0 else "ordinary"
                file.write(
                    f"{i + 1}\n{format_time(i * 1000)} --> {format_time(i * 1000 + 900)}\ncommon {term} line {i}\n\n"
                )
        with connect(root / "index.sqlite") as db:
            tracemalloc.start()
            begin = time.perf_counter()
            report = scan(db, root)
            elapsed = time.perf_counter() - begin
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            if report.cues != count:
                raise RuntimeError(f"Unexpected cue count: {report.cues}")
            begin = time.perf_counter()
            rescan = scan(db, root)
            if rescan.unchanged != 1 or rescan.cues:
                raise RuntimeError("Unexpected reindex")
            metrics = {
                "cues": count,
                "index_seconds_with_tracing": elapsed,
                "peak_python_mib": peak / 2**20,
                "rescan_ms": (time.perf_counter() - begin) * 1000,
            }
            for query in ("selective", "common"):
                timings = []
                for _ in range(10):
                    begin = time.perf_counter()
                    hits = search(db, query)
                    timings.append((time.perf_counter() - begin) * 1000)
                    if not hits:
                        raise RuntimeError("Expected matches")
                metrics[f"{query}_median_ms"] = statistics.median(timings)
            return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cues", type=int, default=10000)
    args = parser.parse_args()
    if args.cues < 1:
        parser.error("--cues must be positive")
    print(json.dumps(measure(args.cues), indent=2))
