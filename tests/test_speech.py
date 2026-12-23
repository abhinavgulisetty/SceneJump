from types import SimpleNamespace

import pytest

from scenejump import speech
from scenejump.subtitles import Cue


@pytest.mark.parametrize(("device", "compute"), [("cpu", "int8"), ("cuda", "auto")])
def test_whisper_adapter(tmp_path, monkeypatch, device, compute):
    loads = []

    class Engine:
        def __init__(self, *args, **kwargs):
            loads.append((args, kwargs))

        def transcribe(self, path, *, clip_timestamps):
            assert path == str(tmp_path)
            assert clip_timestamps == [1.2]
            return iter([SimpleNamespace(text=" hi ", start=1.19, end=1.502)]), None

    monkeypatch.setattr(
        speech, "import_module", lambda name: SimpleNamespace(WhisperModel=Engine)
    )
    engine = speech.Transcriber("tiny", device)
    assert not loads
    for _ in range(2):
        assert list(engine.segments(tmp_path, 1200)) == [Cue(1200, 1502, "hi")]
    assert loads == [(("tiny",), {"device": device, "compute_type": compute})]


def test_dependency_error(tmp_path, monkeypatch):
    def missing(name):
        raise ImportError

    monkeypatch.setattr(speech, "import_module", missing)
    with pytest.raises(RuntimeError, match="pip install"):
        list(speech.Transcriber("tiny", "cpu").segments(tmp_path, 0))


def test_real_audio_decoder(video):
    pytest.importorskip("faster_whisper")
    from faster_whisper.audio import decode_audio

    samples = decode_audio(str(video))
    assert 79000 <= len(samples) <= 82000
    assert samples.max() > 0
