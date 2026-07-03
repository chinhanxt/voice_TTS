from dataclasses import dataclass
import os
from pathlib import Path

from video_models import VideoSegment


@dataclass
class AsrResult:
    language: str
    language_probability: float | None
    segments: list[VideoSegment]


class FasterWhisperAsrProvider:
    def __init__(
        self,
        model_size: str = "tiny",
        device: str = "auto",
        compute_type: str = "auto",
        beam_size: int = 1,
        model=None,
    ):
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.beam_size = beam_size
        self._model = model
        self._resolved_device: str | None = None

    def _cuda_available(self) -> bool:
        try:
            import torch

            return bool(torch.cuda.is_available())
        except Exception:
            return False

    def _resolve_device(self) -> str:
        requested = (self.device or "auto").strip().lower()
        if requested != "auto":
            return requested
        return "cuda" if self._cuda_available() else "cpu"

    def _resolve_compute_type(self, device: str) -> str:
        requested = (self.compute_type or "auto").strip().lower()
        if requested != "auto":
            return requested
        return "int8_float16" if device == "cuda" else "int8"

    @property
    def model(self):
        if self._model is None:
            from faster_whisper import WhisperModel

            device = self._resolve_device()
            compute_type = self._resolve_compute_type(device)
            try:
                self._model = WhisperModel(self.model_size, device=device, compute_type=compute_type)
                self._resolved_device = device
            except Exception:
                if device != "cuda" or os.getenv("VIENEU_ASR_DEVICE", "auto").lower() != "auto":
                    raise
                self._model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
                self._resolved_device = "cpu"
        return self._model

    def transcribe(self, audio_path: Path) -> AsrResult:
        segments_iter, info = self.model.transcribe(
            str(audio_path),
            beam_size=max(1, self.beam_size),
            best_of=1,
            condition_on_previous_text=False,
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
