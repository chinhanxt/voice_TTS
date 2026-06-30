import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from video_models import VideoSegment


SAFE_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".avi"}


def safe_suffix(filename: str) -> str:
    suffix = Path(filename or "").suffix.lower()
    return suffix if suffix in SAFE_SUFFIXES else ".mp4"


def safe_stem(filename: str) -> str:
    stem = Path(filename or "video").stem
    stem = re.sub(r"[^a-zA-Z0-9_-]+", "-", stem).strip("-").lower()
    return stem[:48] or "video"


@dataclass(frozen=True)
class VideoJob:
    job_id: str
    dir: Path

    @property
    def transcript_path(self) -> Path:
        return self.dir / "transcript.json"

    @property
    def source_audio_path(self) -> Path:
        return self.dir / "source.wav"

    @property
    def dubbed_audio_path(self) -> Path:
        return self.dir / "dubbed.wav"

    @property
    def output_video_path(self) -> Path:
        return self.dir / "dubbed.mp4"

    def upload_path(self, filename: str) -> Path:
        return self.dir / f"source-{safe_stem(filename)}{safe_suffix(filename)}"

    def write_transcript(self, *, language: str, segments: list[VideoSegment]) -> None:
        payload = {
            "job_id": self.job_id,
            "language": language,
            "segments": [segment.model_dump() for segment in segments],
        }
        self.transcript_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def read_transcript(self) -> dict:
        return json.loads(self.transcript_path.read_text(encoding="utf-8"))


class JobStore:
    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def create_job(self) -> VideoJob:
        job_id = uuid.uuid4().hex[:16]
        job_dir = self.root / job_id
        job_dir.mkdir(parents=True, exist_ok=False)
        return VideoJob(job_id=job_id, dir=job_dir)

    def get_job(self, job_id: str) -> VideoJob:
        if not re.fullmatch(r"[a-f0-9]{16}", job_id or ""):
            raise ValueError("invalid job_id")
        job_dir = self.root / job_id
        if not job_dir.exists():
            raise FileNotFoundError(f"job not found: {job_id}")
        return VideoJob(job_id=job_id, dir=job_dir)
