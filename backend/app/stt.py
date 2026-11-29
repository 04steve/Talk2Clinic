"""Speech-to-text.

Uses faster-whisper locally (works offline, multilingual incl. Kiswahili) if
installed. Transcription happens AFTER recording stops; it is not real-time.
"""

import os
from functools import lru_cache

WHISPER_MODEL = os.getenv("T2C_WHISPER_MODEL", "small")
LOW_CONF_LOGPROB = -1.0  # segments below this average log-prob are flagged for review


class STTUnavailable(Exception):
    pass


def stt_engine() -> str | None:
    try:
        import faster_whisper  # noqa: F401
        return f"faster-whisper ({WHISPER_MODEL}, local)"
    except ImportError:
        return None


@lru_cache(maxsize=1)
def _model():
    from faster_whisper import WhisperModel
    return WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")


def warm_up() -> None:
    """Load the model in a background thread at startup so the first transcription isn't slow."""
    if stt_engine() is None:
        return
    import threading

    threading.Thread(target=_model, daemon=True).start()


def transcribe(path: str, language: str) -> dict:
    if stt_engine() is None:
        raise STTUnavailable(
            "No speech-to-text engine is installed on the server. "
            "Type or paste the transcript instead, or install faster-whisper."
        )
    lang = {"en": "en", "sw": "sw"}.get(language)  # 'mixed' -> auto-detect
    segments, info = _model().transcribe(path, language=lang, vad_filter=True)
    out = []
    for seg in segments:
        out.append({
            "start": round(seg.start, 1),
            "end": round(seg.end, 1),
            "text": seg.text.strip(),
            "low_confidence": seg.avg_logprob < LOW_CONF_LOGPROB,
        })
    return {
        "text": "\n".join(s["text"] for s in out),
        "segments": out,
        "detected_language": info.language,
    }
