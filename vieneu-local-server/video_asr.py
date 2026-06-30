from dataclasses import dataclass
from pathlib import Path

from video_models import VideoSegment


@dataclass
class AsrResult:
    language: str
    language_probability: float | None
    segments: list[VideoSegment]


class FasterWhisperAsrProvider:
    def __init__(self, model_size: str = "small", device: str = "auto", model=None):
        self.model_size = model_size
        self.device = device
        self._model = model

    @property
    def model(self):
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(self.model_size, device=self.device, compute_type="auto")
        return self._model

    def transcribe(self, audio_path: Path) -> AsrResult:
        segments_iter, info = self.model.transcribe(
            str(audio_path),
            beam_size=5,
            vad_filter=True,
        )
        segments = []
        for index, segment in enumerate(segments_iter, start=1):
            text = (segment.text or "").strip()
            if not text:
                continue
            segments.append(
                VideoSegment(
                    id=f"seg_{index:04d}",
                    start=float(segment.start),
                    end=float(segment.end),
                    source_text=text,
                    vi_text="",
                )
            )
        return AsrResult(
            language=str(getattr(info, "language", "") or ""),
            language_probability=getattr(info, "language_probability", None),
            segments=segments,
        )
