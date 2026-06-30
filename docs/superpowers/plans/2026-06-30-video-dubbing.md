# Video Dubbing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local video dubbing workflow in `vieneu-local-server` that exports a new MP4 with the original audio replaced by Vietnamese speech from VieNeu-TTS.

**Architecture:** Add focused helper modules under `vieneu-local-server/` for job storage, media commands, ASR, translation, and audio timeline rendering. Keep FastAPI route glue in `server.py`, reuse existing TTS helpers and settings, and extend the existing static UI with a third tab. Heavy model dependencies are lazy-imported so existing story/conversation flows and unit tests do not load Whisper or NLLB.

**Tech Stack:** FastAPI, ffmpeg/ffprobe, faster-whisper, Hugging Face Transformers NLLB-200 distilled 600M, soundfile, numpy, existing VieNeu-TTS wrapper, vanilla HTML/CSS/JS.

---

## File Structure

- Create `vieneu-local-server/video_jobs.py`: safe job IDs, per-job directories, upload paths, transcript JSON persistence, generated media filenames.
- Create `vieneu-local-server/video_models.py`: Pydantic models for transcript segments, analyze responses, render requests, and render responses.
- Create `vieneu-local-server/video_language.py`: maps faster-whisper language codes to NLLB source language codes.
- Create `vieneu-local-server/video_media.py`: wraps `ffmpeg`/`ffprobe` command construction and execution.
- Create `vieneu-local-server/video_asr.py`: lazy `faster-whisper` adapter.
- Create `vieneu-local-server/video_translate.py`: lazy NLLB-200 distilled 600M translator.
- Create `vieneu-local-server/video_audio.py`: turns generated TTS segment WAV arrays into a single timeline WAV.
- Modify `vieneu-local-server/server.py`: add `/video/analyze`, `/video/render`, `/video/{filename}`, and connect helper modules to existing `get_tts()` and `_generate_chunks()`.
- Modify `vieneu-local-server/static/index.html`: add the "Dich video" tab, upload UI, editable segment list, and video preview.
- Modify `vieneu-local-server/static/app.js`: add analyze/render state and API calls; make busy state disable video buttons too.
- Modify `vieneu-local-server/static/style.css`: add compact video workflow styles using existing panel/control patterns.
- Create `vieneu-local-server/requirements-video.txt`: optional local video dubbing dependencies.
- Add tests in `vieneu-local-server/tests/` for helper behavior and route-level validation with fakes.

---

### Task 1: Job Store, Segment Models, And Language Mapping

**Files:**
- Create: `vieneu-local-server/video_jobs.py`
- Create: `vieneu-local-server/video_models.py`
- Create: `vieneu-local-server/video_language.py`
- Test: `vieneu-local-server/tests/test_video_helpers.py`

- [ ] **Step 1: Write failing helper tests**

Add `vieneu-local-server/tests/test_video_helpers.py`:

```python
import json
import pathlib
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class VideoHelperTests(unittest.TestCase):
    def test_language_mapping_supports_common_whisper_codes(self):
        from video_language import nllb_source_code_for

        self.assertEqual(nllb_source_code_for("en"), "eng_Latn")
        self.assertEqual(nllb_source_code_for("ja"), "jpn_Jpan")
        self.assertEqual(nllb_source_code_for("ko"), "kor_Hang")
        self.assertEqual(nllb_source_code_for("zh"), "zho_Hans")
        self.assertEqual(nllb_source_code_for("fr"), "fra_Latn")
        self.assertEqual(nllb_source_code_for("de"), "deu_Latn")
        self.assertEqual(nllb_source_code_for("es"), "spa_Latn")
        self.assertEqual(nllb_source_code_for("th"), "tha_Thai")
        self.assertIsNone(nllb_source_code_for("xx"))

    def test_job_store_creates_safe_paths_and_persists_transcript(self):
        from video_jobs import JobStore
        from video_models import VideoSegment

        with tempfile.TemporaryDirectory() as tmp:
            store = JobStore(pathlib.Path(tmp))
            job = store.create_job()

            self.assertRegex(job.job_id, r"^[a-f0-9]{16}$")
            self.assertTrue(job.dir.exists())
            self.assertEqual(job.upload_path("clip.MP4").suffix, ".mp4")
            self.assertNotIn("..", str(job.upload_path("../clip.MP4")))

            segments = [
                VideoSegment(id="seg_0001", start=0.0, end=1.5, source_text="Hello", vi_text="Xin chao"),
                VideoSegment(id="seg_0002", start=1.5, end=3.0, source_text="World", vi_text="The gioi"),
            ]
            job.write_transcript(language="en", segments=segments)

            payload = json.loads(job.transcript_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["language"], "en")
            self.assertEqual(payload["segments"][0]["id"], "seg_0001")
            self.assertEqual(job.read_transcript()["segments"][1]["vi_text"], "The gioi")

    def test_video_segment_rejects_invalid_time_order(self):
        from pydantic import ValidationError
        from video_models import VideoSegment

        with self.assertRaises(ValidationError):
            VideoSegment(id="seg_0001", start=5.0, end=4.0, source_text="bad", vi_text="bad")
```

- [ ] **Step 2: Run tests and verify they fail**

Run:

```bash
cd vieneu-local-server
python3 -m unittest tests.test_video_helpers -v
```

Expected: FAIL with `ModuleNotFoundError` for `video_language`, `video_jobs`, or `video_models`.

- [ ] **Step 3: Create segment models**

Create `vieneu-local-server/video_models.py`:

```python
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class VideoSegment(BaseModel):
    id: str = Field(pattern=r"^seg_[0-9]{4}$")
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    source_text: str = Field(default="")
    vi_text: str = Field(default="")

    @model_validator(mode="after")
    def validate_time_order(self):
        if self.end <= self.start:
            raise ValueError("segment end must be greater than start")
        return self


class VideoAnalyzeResponse(BaseModel):
    job_id: str
    language: str
    language_name: Optional[str] = None
    duration_seconds: Optional[float] = None
    segments: list[VideoSegment]


class VideoRenderRequest(BaseModel):
    job_id: str = Field(min_length=1)
    segments: list[VideoSegment] = Field(min_length=1)
    voice_id: Optional[str] = None
    device: str = "auto"
    batch_size: int = Field(default=32, ge=1, le=32)
    max_chars_per_chunk: int = Field(default=256, ge=64, le=1000)
    temperature: float = Field(default=0.8, ge=0.1, le=2.0)
    top_k: int = Field(default=25, ge=1, le=200)
    top_p: float = Field(default=0.95, ge=0.05, le=1.0)
    repetition_penalty: float = Field(default=1.2, ge=0.5, le=3.0)

    @field_validator("segments")
    @classmethod
    def require_non_empty_vietnamese_text(cls, segments):
        if not any(item.vi_text.strip() for item in segments):
            raise ValueError("at least one segment must contain Vietnamese text")
        return segments


class VideoRenderResponse(BaseModel):
    video_url: str
    filename: str
    duration_seconds: Optional[float] = None
    elapsed_seconds: float
    segments_count: int
```

- [ ] **Step 4: Create language mapping**

Create `vieneu-local-server/video_language.py`:

```python
WHISPER_TO_NLLB = {
    "af": "afr_Latn",
    "ar": "arb_Arab",
    "de": "deu_Latn",
    "en": "eng_Latn",
    "es": "spa_Latn",
    "fr": "fra_Latn",
    "hi": "hin_Deva",
    "id": "ind_Latn",
    "it": "ita_Latn",
    "ja": "jpn_Jpan",
    "ko": "kor_Hang",
    "nl": "nld_Latn",
    "pl": "pol_Latn",
    "pt": "por_Latn",
    "ru": "rus_Cyrl",
    "th": "tha_Thai",
    "tr": "tur_Latn",
    "uk": "ukr_Cyrl",
    "vi": "vie_Latn",
    "zh": "zho_Hans",
}

LANGUAGE_NAMES = {
    "af": "Afrikaans",
    "ar": "Arabic",
    "de": "German",
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "hi": "Hindi",
    "id": "Indonesian",
    "it": "Italian",
    "ja": "Japanese",
    "ko": "Korean",
    "nl": "Dutch",
    "pl": "Polish",
    "pt": "Portuguese",
    "ru": "Russian",
    "th": "Thai",
    "tr": "Turkish",
    "uk": "Ukrainian",
    "vi": "Vietnamese",
    "zh": "Chinese",
}


def normalize_language_code(language: str | None) -> str:
    value = (language or "").strip().lower()
    if value in {"zh-cn", "zh-hans", "chinese"}:
        return "zh"
    if value in {"en-us", "en-gb", "english"}:
        return "en"
    return value.split("-", 1)[0]


def nllb_source_code_for(language: str | None) -> str | None:
    return WHISPER_TO_NLLB.get(normalize_language_code(language))


def display_name_for(language: str | None) -> str | None:
    return LANGUAGE_NAMES.get(normalize_language_code(language))
```

- [ ] **Step 5: Create job store**

Create `vieneu-local-server/video_jobs.py`:

```python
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
```

- [ ] **Step 6: Run tests and commit**

Run:

```bash
cd vieneu-local-server
python3 -m unittest tests.test_video_helpers -v
```

Expected: PASS.

Commit:

```bash
git add vieneu-local-server/video_jobs.py vieneu-local-server/video_models.py vieneu-local-server/video_language.py vieneu-local-server/tests/test_video_helpers.py
git commit -m "feat: add video dubbing job helpers"
```

---

### Task 2: Media Command Helpers

**Files:**
- Create: `vieneu-local-server/video_media.py`
- Test: `vieneu-local-server/tests/test_video_media.py`

- [ ] **Step 1: Write failing media tests**

Add `vieneu-local-server/tests/test_video_media.py`:

```python
import pathlib
import tempfile
import unittest


class VideoMediaTests(unittest.TestCase):
    def test_extract_audio_command_uses_mono_wav_16k(self):
        from video_media import build_extract_audio_command

        cmd = build_extract_audio_command(
            pathlib.Path("/tmp/input.mp4"),
            pathlib.Path("/tmp/source.wav"),
        )

        self.assertEqual(cmd[:2], ["ffmpeg", "-y"])
        self.assertIn("-vn", cmd)
        self.assertIn("-ac", cmd)
        self.assertIn("1", cmd)
        self.assertIn("-ar", cmd)
        self.assertIn("16000", cmd)
        self.assertEqual(cmd[-1], "/tmp/source.wav")

    def test_mux_command_copies_video_and_replaces_audio(self):
        from video_media import build_mux_video_command

        cmd = build_mux_video_command(
            pathlib.Path("/tmp/input.mp4"),
            pathlib.Path("/tmp/dubbed.wav"),
            pathlib.Path("/tmp/dubbed.mp4"),
        )

        self.assertEqual(cmd[:2], ["ffmpeg", "-y"])
        self.assertIn("-map", cmd)
        self.assertIn("0:v:0", cmd)
        self.assertIn("1:a:0", cmd)
        self.assertIn("-c:v", cmd)
        self.assertIn("copy", cmd)
        self.assertIn("-c:a", cmd)
        self.assertIn("aac", cmd)
        self.assertEqual(cmd[-1], "/tmp/dubbed.mp4")

    def test_require_binary_reports_missing_binary(self):
        from video_media import MissingMediaToolError, require_binary

        with self.assertRaises(MissingMediaToolError):
            require_binary("definitely-not-a-real-ffmpeg-binary")
```

- [ ] **Step 2: Run tests and verify they fail**

Run:

```bash
cd vieneu-local-server
python3 -m unittest tests.test_video_media -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'video_media'`.

- [ ] **Step 3: Implement media helpers**

Create `vieneu-local-server/video_media.py`:

```python
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


class MissingMediaToolError(RuntimeError):
    pass


class MediaCommandError(RuntimeError):
    pass


def require_binary(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise MissingMediaToolError(f"Missing required media tool: {name}")
    return path


def run_command(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(cmd, check=True, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise MissingMediaToolError(f"Missing required media tool: {cmd[0]}") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or str(exc)).strip()
        raise MediaCommandError(detail) from exc


def build_extract_audio_command(video_path: Path, audio_path: Path) -> list[str]:
    return [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-f",
        "wav",
        str(audio_path),
    ]


def extract_audio(video_path: Path, audio_path: Path) -> None:
    require_binary("ffmpeg")
    run_command(build_extract_audio_command(video_path, audio_path))


def build_mux_video_command(video_path: Path, audio_path: Path, output_path: Path) -> list[str]:
    return [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-shortest",
        str(output_path),
    ]


def mux_video(video_path: Path, audio_path: Path, output_path: Path) -> None:
    require_binary("ffmpeg")
    run_command(build_mux_video_command(video_path, audio_path, output_path))


def probe_duration_seconds(path: Path) -> float | None:
    require_binary("ffprobe")
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(path),
    ]
    result = run_command(cmd)
    payload: dict[str, Any] = json.loads(result.stdout or "{}")
    duration = payload.get("format", {}).get("duration")
    return float(duration) if duration is not None else None
```

- [ ] **Step 4: Run media tests and full helper tests**

Run:

```bash
cd vieneu-local-server
python3 -m unittest tests.test_video_media tests.test_video_helpers -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add vieneu-local-server/video_media.py vieneu-local-server/tests/test_video_media.py
git commit -m "feat: add video media helpers"
```

---

### Task 3: ASR And NLLB Translation Adapters

**Files:**
- Create: `vieneu-local-server/video_asr.py`
- Create: `vieneu-local-server/video_translate.py`
- Create: `vieneu-local-server/requirements-video.txt`
- Test: `vieneu-local-server/tests/test_video_model_adapters.py`

- [ ] **Step 1: Write adapter tests using fakes**

Add `vieneu-local-server/tests/test_video_model_adapters.py`:

```python
import pathlib
import unittest


class VideoModelAdapterTests(unittest.TestCase):
    def test_asr_provider_normalizes_segments_from_model(self):
        from video_asr import FasterWhisperAsrProvider

        class FakeSegment:
            start = 0.2
            end = 1.7
            text = " Hello world "

        class FakeInfo:
            language = "en"
            language_probability = 0.99

        class FakeModel:
            def transcribe(self, path, beam_size, vad_filter):
                self.last_args = (path, beam_size, vad_filter)
                return [FakeSegment()], FakeInfo()

        provider = FasterWhisperAsrProvider(model=FakeModel())
        result = provider.transcribe(pathlib.Path("/tmp/source.wav"))

        self.assertEqual(result.language, "en")
        self.assertEqual(result.segments[0].id, "seg_0001")
        self.assertEqual(result.segments[0].source_text, "Hello world")
        self.assertEqual(result.segments[0].start, 0.2)
        self.assertEqual(result.segments[0].end, 1.7)

    def test_translator_uses_nllb_source_and_target_codes(self):
        from video_translate import NllbTranslator

        class FakeTokenizer:
            src_lang = None

            def __call__(self, texts, return_tensors, padding, truncation):
                self.last_texts = texts
                return {"input_ids": [[1, 2, 3]]}

            def convert_tokens_to_ids(self, token):
                self.last_forced_token = token
                return 42

            def batch_decode(self, outputs, skip_special_tokens):
                return ["Xin chao", "Tam biet"]

        class FakeModel:
            def generate(self, **kwargs):
                self.last_kwargs = kwargs
                return [[10, 20], [30, 40]]

        tokenizer = FakeTokenizer()
        model = FakeModel()
        translator = NllbTranslator(tokenizer=tokenizer, model=model)

        translated = translator.translate(["Hello", "Goodbye"], source_language="en")

        self.assertEqual(translated, ["Xin chao", "Tam biet"])
        self.assertEqual(tokenizer.src_lang, "eng_Latn")
        self.assertEqual(tokenizer.last_forced_token, "vie_Latn")
        self.assertEqual(model.last_kwargs["forced_bos_token_id"], 42)

    def test_translator_rejects_unmapped_language(self):
        from video_translate import UnsupportedLanguageError, NllbTranslator

        translator = NllbTranslator(tokenizer=object(), model=object())

        with self.assertRaises(UnsupportedLanguageError):
            translator.translate(["Hello"], source_language="xx")
```

- [ ] **Step 2: Run tests and verify they fail**

Run:

```bash
cd vieneu-local-server
python3 -m unittest tests.test_video_model_adapters -v
```

Expected: FAIL with missing `video_asr` and `video_translate`.

- [ ] **Step 3: Implement ASR adapter**

Create `vieneu-local-server/video_asr.py`:

```python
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
```

- [ ] **Step 4: Implement NLLB translator**

Create `vieneu-local-server/video_translate.py`:

```python
from video_language import nllb_source_code_for


NLLB_MODEL_ID = "facebook/nllb-200-distilled-600M"
TARGET_LANGUAGE = "vie_Latn"


class UnsupportedLanguageError(RuntimeError):
    pass


class NllbTranslator:
    def __init__(self, model_id: str = NLLB_MODEL_ID, tokenizer=None, model=None):
        self.model_id = model_id
        self._tokenizer = tokenizer
        self._model = model

    @property
    def tokenizer(self):
        if self._tokenizer is None:
            from transformers import AutoTokenizer

            self._tokenizer = AutoTokenizer.from_pretrained(self.model_id)
        return self._tokenizer

    @property
    def model(self):
        if self._model is None:
            from transformers import AutoModelForSeq2SeqLM

            self._model = AutoModelForSeq2SeqLM.from_pretrained(self.model_id)
        return self._model

    def translate(self, texts: list[str], *, source_language: str) -> list[str]:
        source_code = nllb_source_code_for(source_language)
        if not source_code:
            raise UnsupportedLanguageError(
                f"Detected language '{source_language}' is not supported by the current NLLB mapping"
            )
        clean_texts = [text.strip() for text in texts]
        if not clean_texts:
            return []

        tokenizer = self.tokenizer
        tokenizer.src_lang = source_code
        inputs = tokenizer(clean_texts, return_tensors="pt", padding=True, truncation=True)
        forced_bos_token_id = tokenizer.convert_tokens_to_ids(TARGET_LANGUAGE)
        outputs = self.model.generate(**inputs, forced_bos_token_id=forced_bos_token_id)
        return [
            text.strip()
            for text in tokenizer.batch_decode(outputs, skip_special_tokens=True)
        ]
```

- [ ] **Step 5: Add optional dependency file**

Create `vieneu-local-server/requirements-video.txt`:

```text
faster-whisper>=1.0.0
transformers>=4.40.0
sentencepiece>=0.2.0
```

- [ ] **Step 6: Run adapter tests and commit**

Run:

```bash
cd vieneu-local-server
python3 -m unittest tests.test_video_model_adapters -v
```

Expected: PASS without downloading models because tests inject fakes.

Commit:

```bash
git add vieneu-local-server/video_asr.py vieneu-local-server/video_translate.py vieneu-local-server/requirements-video.txt vieneu-local-server/tests/test_video_model_adapters.py
git commit -m "feat: add local ASR and translation adapters"
```

---

### Task 4: Audio Timeline Rendering

**Files:**
- Create: `vieneu-local-server/video_audio.py`
- Test: `vieneu-local-server/tests/test_video_audio.py`

- [ ] **Step 1: Write failing audio timeline tests**

Add `vieneu-local-server/tests/test_video_audio.py`:

```python
import unittest

import numpy as np


class VideoAudioTests(unittest.TestCase):
    def test_build_timeline_inserts_leading_silence(self):
        from video_audio import build_timeline_audio
        from video_models import VideoSegment

        segments = [
            VideoSegment(id="seg_0001", start=0.5, end=1.0, source_text="A", vi_text="Xin chao"),
        ]
        audio_by_segment = {"seg_0001": np.ones(5, dtype=np.float32)}

        timeline = build_timeline_audio(segments, audio_by_segment, sample_rate=10)

        self.assertEqual(len(timeline), 10)
        self.assertTrue(np.allclose(timeline[:5], 0.0))
        self.assertTrue(np.allclose(timeline[5:], 1.0))

    def test_build_timeline_allows_overrun_without_overlap_cutting(self):
        from video_audio import build_timeline_audio
        from video_models import VideoSegment

        segments = [
            VideoSegment(id="seg_0001", start=0.0, end=0.5, source_text="A", vi_text="Mot"),
            VideoSegment(id="seg_0002", start=0.5, end=1.0, source_text="B", vi_text="Hai"),
        ]
        audio_by_segment = {
            "seg_0001": np.ones(8, dtype=np.float32),
            "seg_0002": np.ones(3, dtype=np.float32) * 2,
        }

        timeline = build_timeline_audio(segments, audio_by_segment, sample_rate=10)

        self.assertEqual(len(timeline), 11)
        self.assertTrue(np.allclose(timeline[:8], 1.0))
        self.assertTrue(np.allclose(timeline[8:], 2.0))
```

- [ ] **Step 2: Run tests and verify they fail**

Run:

```bash
cd vieneu-local-server
python3 -m unittest tests.test_video_audio -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'video_audio'`.

- [ ] **Step 3: Implement timeline helper**

Create `vieneu-local-server/video_audio.py`:

```python
import numpy as np
import soundfile as sf

from video_models import VideoSegment


def as_mono_float32(audio) -> np.ndarray:
    array = np.asarray(audio, dtype=np.float32)
    if array.ndim == 2:
        array = array.mean(axis=1)
    return array


def build_timeline_audio(
    segments: list[VideoSegment],
    audio_by_segment: dict[str, np.ndarray],
    *,
    sample_rate: int,
) -> np.ndarray:
    pieces: list[np.ndarray] = []
    cursor_samples = 0

    for segment in segments:
        audio = as_mono_float32(audio_by_segment.get(segment.id, np.zeros(0, dtype=np.float32)))
        desired_start = int(round(segment.start * sample_rate))
        if desired_start > cursor_samples:
            pieces.append(np.zeros(desired_start - cursor_samples, dtype=np.float32))
            cursor_samples = desired_start
        pieces.append(audio)
        cursor_samples += len(audio)

    if not pieces:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(pieces).astype(np.float32)


def write_wav(path, audio: np.ndarray, *, sample_rate: int) -> None:
    sf.write(str(path), as_mono_float32(audio), sample_rate)
```

- [ ] **Step 4: Run tests and commit**

Run:

```bash
cd vieneu-local-server
python3 -m unittest tests.test_video_audio -v
```

Expected: PASS.

Commit:

```bash
git add vieneu-local-server/video_audio.py vieneu-local-server/tests/test_video_audio.py
git commit -m "feat: add video dubbing audio timeline"
```

---

### Task 5: Video Analyze API

**Files:**
- Modify: `vieneu-local-server/server.py`
- Test: `vieneu-local-server/tests/test_video_routes.py`

- [ ] **Step 1: Write route tests with monkeypatch fakes**

Add `vieneu-local-server/tests/test_video_routes.py`:

```python
import pathlib
import tempfile
import unittest
from unittest import mock

from fastapi.testclient import TestClient


class VideoRouteTests(unittest.TestCase):
    def test_video_analyze_returns_translated_segments(self):
        import server
        from video_asr import AsrResult
        from video_models import VideoSegment

        class FakeAsr:
            def transcribe(self, audio_path):
                return AsrResult(
                    language="en",
                    language_probability=0.99,
                    segments=[
                        VideoSegment(id="seg_0001", start=0.0, end=1.0, source_text="Hello", vi_text=""),
                        VideoSegment(id="seg_0002", start=1.0, end=2.0, source_text="World", vi_text=""),
                    ],
                )

        class FakeTranslator:
            def translate(self, texts, *, source_language):
                self.last_source_language = source_language
                return ["Xin chao", "The gioi"]

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(server, "VIDEO_JOB_STORE", server.JobStore(pathlib.Path(tmp))):
                with mock.patch.object(server, "extract_audio", lambda video, audio: audio.write_bytes(b"wav")):
                    with mock.patch.object(server, "probe_duration_seconds", lambda path: 2.0):
                        with mock.patch.object(server, "ASR_PROVIDER", FakeAsr()):
                            with mock.patch.object(server, "TRANSLATOR", FakeTranslator()):
                                client = TestClient(server.app)
                                response = client.post(
                                    "/video/analyze",
                                    files={"video": ("sample.mp4", b"fake video", "video/mp4")},
                                )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["language"], "en")
        self.assertEqual(payload["language_name"], "English")
        self.assertEqual(payload["duration_seconds"], 2.0)
        self.assertEqual(payload["segments"][0]["vi_text"], "Xin chao")
        self.assertEqual(payload["segments"][1]["vi_text"], "The gioi")
```

- [ ] **Step 2: Run route test and verify it fails**

Run:

```bash
cd vieneu-local-server
python3 -m unittest tests.test_video_routes.VideoRouteTests.test_video_analyze_returns_translated_segments -v
```

Expected: FAIL because `/video/analyze` and server globals do not exist yet.

- [ ] **Step 3: Wire video globals and imports in `server.py`**

Modify `vieneu-local-server/server.py` near the existing imports and constants:

```python
from video_asr import FasterWhisperAsrProvider
from video_jobs import JobStore
from video_language import display_name_for, normalize_language_code
from video_media import extract_audio, mux_video, probe_duration_seconds
from video_models import VideoAnalyzeResponse, VideoRenderRequest, VideoRenderResponse
from video_translate import NllbTranslator
```

Add after `OUTPUT_DIR.mkdir(exist_ok=True)`:

```python
VIDEO_JOB_STORE = JobStore(OUTPUT_DIR / "jobs")
ASR_PROVIDER = FasterWhisperAsrProvider(model_size=os.getenv("VIENEU_ASR_MODEL", "small"))
TRANSLATOR = NllbTranslator()
```

- [ ] **Step 4: Add `/video/analyze` route before static mount**

Add this route above `@app.get("/audio/{filename}")`:

```python
@app.post("/video/analyze", response_model=VideoAnalyzeResponse)
def analyze_video(video: UploadFile = File(...)):
    started_at = time.time()
    job = VIDEO_JOB_STORE.create_job()
    upload_path = job.upload_path(video.filename or "video.mp4")
    try:
        with upload_path.open("wb") as f:
            shutil.copyfileobj(video.file, f)

        extract_audio(upload_path, job.source_audio_path)
        asr_result = ASR_PROVIDER.transcribe(job.source_audio_path)
        language = normalize_language_code(asr_result.language)
        if not asr_result.segments:
            raise HTTPException(status_code=400, detail="Không nhận diện được lời thoại trong video.")

        translated = TRANSLATOR.translate(
            [segment.source_text for segment in asr_result.segments],
            source_language=language,
        )
        segments = [
            segment.model_copy(update={"vi_text": vi_text})
            for segment, vi_text in zip(asr_result.segments, translated)
        ]
        job.write_transcript(language=language, segments=segments)
        return VideoAnalyzeResponse(
            job_id=job.job_id,
            language=language,
            language_name=display_name_for(language),
            duration_seconds=probe_duration_seconds(upload_path),
            segments=segments,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
```

- [ ] **Step 5: Run route test and full backend tests**

Run:

```bash
cd vieneu-local-server
python3 -m unittest tests.test_video_routes.VideoRouteTests.test_video_analyze_returns_translated_segments -v
python3 -m unittest discover -s tests -v
```

Expected: PASS. Existing TTS helper tests must still pass without loading faster-whisper or NLLB models beyond lazy wrapper construction.

- [ ] **Step 6: Commit**

```bash
git add vieneu-local-server/server.py vieneu-local-server/tests/test_video_routes.py
git commit -m "feat: add video analyze API"
```

---

### Task 6: Video Render API

**Files:**
- Modify: `vieneu-local-server/server.py`
- Modify: `vieneu-local-server/tests/test_video_routes.py`

- [ ] **Step 1: Add failing render route test**

Append to `VideoRouteTests` in `vieneu-local-server/tests/test_video_routes.py`:

```python
    def test_video_render_synthesizes_and_muxes_video(self):
        import server
        from video_models import VideoSegment

        class FakeEngine:
            sample_rate = 10

            def infer(self, text, **kwargs):
                import numpy as np

                if "Mot" in text:
                    return np.ones(5, dtype=np.float32)
                return np.ones(5, dtype=np.float32) * 2

            def save(self, audio, path):
                pass

        with tempfile.TemporaryDirectory() as tmp:
            store = server.JobStore(pathlib.Path(tmp))
            job = store.create_job()
            source_video = job.upload_path("source.mp4")
            source_video.write_bytes(b"video")
            job.write_transcript(
                language="en",
                segments=[
                    VideoSegment(id="seg_0001", start=0.0, end=1.0, source_text="One", vi_text="Mot"),
                    VideoSegment(id="seg_0002", start=1.0, end=2.0, source_text="Two", vi_text="Hai"),
                ],
            )

            def fake_mux(video_path, audio_path, output_path):
                self.assertEqual(video_path, source_video)
                self.assertTrue(audio_path.exists())
                output_path.write_bytes(b"mp4")

            with mock.patch.object(server, "VIDEO_JOB_STORE", store):
                with mock.patch.object(server, "get_tts", lambda device="auto": FakeEngine()):
                    with mock.patch.object(server, "mux_video", fake_mux):
                        with mock.patch.object(server, "probe_duration_seconds", lambda path: 2.0):
                            client = TestClient(server.app)
                            response = client.post(
                                "/video/render",
                                json={
                                    "job_id": job.job_id,
                                    "voice_id": "Ngọc Lan",
                                    "segments": [
                                        {"id": "seg_0001", "start": 0.0, "end": 1.0, "source_text": "One", "vi_text": "Mot"},
                                        {"id": "seg_0002", "start": 1.0, "end": 2.0, "source_text": "Two", "vi_text": "Hai"},
                                    ],
                                },
                            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["filename"], "dubbed.mp4")
        self.assertEqual(payload["video_url"], f"/video/{job.job_id}/dubbed.mp4")
        self.assertEqual(payload["segments_count"], 2)
```

- [ ] **Step 2: Run render test and verify it fails**

Run:

```bash
cd vieneu-local-server
python3 -m unittest tests.test_video_routes.VideoRouteTests.test_video_render_synthesizes_and_muxes_video -v
```

Expected: FAIL because `/video/render` does not exist.

- [ ] **Step 3: Add helper to find source video**

In `vieneu-local-server/server.py`, add near other helper functions:

```python
def _find_job_source_video(job) -> Path:
    matches = sorted(job.dir.glob("source-*"))
    if not matches:
        raise FileNotFoundError("Source video for job was not found")
    return matches[0]
```

- [ ] **Step 4: Add `/video/render` and `/video/{job_id}/{filename}` routes**

Add below `/video/analyze`:

```python
@app.post("/video/render", response_model=VideoRenderResponse)
def render_video(req: VideoRenderRequest):
    started_at = time.time()
    try:
        job = VIDEO_JOB_STORE.get_job(req.job_id)
        source_video_path = _find_job_source_video(job)
        engine = get_tts(req.device)
        params = _params(req)
        sample_rate = getattr(engine, "sample_rate", 48000)
        audio_by_segment = {}

        with inference_lock:
            for segment in req.segments:
                text = segment.vi_text.strip()
                if not text:
                    continue
                audio, _chunks_count = _generate_chunks(
                    engine,
                    text,
                    voice_id=req.voice_id,
                    ref_audio=None,
                    params=params,
                    max_chars_per_chunk=req.max_chars_per_chunk,
                    batch_size=req.batch_size,
                )
                audio_by_segment[segment.id] = audio

        from video_audio import build_timeline_audio, write_wav

        timeline = build_timeline_audio(req.segments, audio_by_segment, sample_rate=sample_rate)
        if len(timeline) == 0:
            raise HTTPException(status_code=400, detail="Không có nội dung tiếng Việt để xuất video.")

        write_wav(job.dubbed_audio_path, timeline, sample_rate=sample_rate)
        mux_video(source_video_path, job.dubbed_audio_path, job.output_video_path)
        elapsed = time.time() - started_at
        return VideoRenderResponse(
            video_url=f"/video/{job.job_id}/{job.output_video_path.name}",
            filename=job.output_video_path.name,
            duration_seconds=probe_duration_seconds(job.output_video_path),
            elapsed_seconds=round(elapsed, 3),
            segments_count=len(req.segments),
        )
    except HTTPException:
        raise
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/video/{job_id}/{filename}")
def video_file(job_id: str, filename: str):
    try:
        job = VIDEO_JOB_STORE.get_job(job_id)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    path = job.dir / filename
    if not path.exists() or path.suffix.lower() != ".mp4":
        raise HTTPException(status_code=404, detail="Video file not found")
    return FileResponse(path, media_type="video/mp4", filename=filename)
```

- [ ] **Step 5: Run full backend tests**

Run:

```bash
cd vieneu-local-server
python3 -m unittest discover -s tests -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add vieneu-local-server/server.py vieneu-local-server/tests/test_video_routes.py
git commit -m "feat: add video render API"
```

---

### Task 7: Video Dubbing UI

**Files:**
- Modify: `vieneu-local-server/static/index.html`
- Modify: `vieneu-local-server/static/app.js`
- Modify: `vieneu-local-server/static/style.css`

- [ ] **Step 1: Add UI elements in HTML**

Modify `vieneu-local-server/static/index.html`:

Add a third tab inside `.tabs-container` after the conversation tab:

```html
<button class="tab" data-view="video" type="button">
  <svg viewBox="0 0 24 24" width="16" height="16" stroke="currentColor" stroke-width="2.5" fill="none" stroke-linecap="round" stroke-linejoin="round">
    <polygon points="23 7 16 12 23 17 23 7"></polygon>
    <rect x="1" y="5" width="15" height="14" rx="2" ry="2"></rect>
  </svg>
  Dịch video
</button>
```

Add a video editor block after `conversationView`:

```html
<div id="videoView" class="editor-block hidden">
  <div class="card-panel">
    <div class="video-upload-panel">
      <span class="editor-title">Video nước ngoài</span>
      <input id="videoFile" type="file" accept="video/*" />
      <div id="videoMeta" class="video-meta">Chưa chọn video.</div>
    </div>

    <div class="video-actions-grid">
      <button id="analyzeVideo" class="primary-action" type="button">
        <svg viewBox="0 0 24 24" width="16" height="16" stroke="currentColor" stroke-width="2.5" fill="none" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="11" cy="11" r="8"></circle>
          <path d="m21 21-4.3-4.3"></path>
        </svg>
        Phân tích
      </button>
      <button id="renderVideo" class="primary-action" type="button" disabled>
        <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor">
          <polygon points="5 3 19 12 5 21 5 3"></polygon>
        </svg>
        Xuất video
      </button>
    </div>

    <div id="videoTranscriptPanel" class="video-transcript-panel hidden">
      <div class="editor-title-container">
        <span class="editor-title">Bản dịch tiếng Việt</span>
        <span id="detectedLanguage" class="video-language-pill">--</span>
      </div>
      <div id="videoSegments" class="video-segments"></div>
    </div>
  </div>
</div>
```

Add a video preview in the result card after the audio player wrapper:

```html
<div id="videoResultWrapper" class="video-result-wrapper hidden">
  <span class="status-label">Video đã xuất</span>
  <video id="videoResult" controls playsinline></video>
  <a id="videoDownloadLink" class="ghost-link" href="#" download="vieneu-dubbed.mp4">Tải video</a>
</div>
```

- [ ] **Step 2: Add JS state and element references**

Modify the top of `vieneu-local-server/static/app.js`:

```javascript
const analyzeVideoBtn = document.querySelector("#analyzeVideo");
const renderVideoBtn = document.querySelector("#renderVideo");
const videoView = document.querySelector("#videoView");
const videoFileEl = document.querySelector("#videoFile");
const videoMetaEl = document.querySelector("#videoMeta");
const videoTranscriptPanel = document.querySelector("#videoTranscriptPanel");
const videoSegmentsEl = document.querySelector("#videoSegments");
const detectedLanguageEl = document.querySelector("#detectedLanguage");
const videoResultWrapper = document.querySelector("#videoResultWrapper");
const videoResultEl = document.querySelector("#videoResult");
const videoDownloadLink = document.querySelector("#videoDownloadLink");

let currentVideoJobId = null;
let currentVideoSegments = [];
```

- [ ] **Step 3: Update busy and reset behavior**

Modify `setBusy`:

```javascript
function setBusy(isBusy, text) {
  generateStoryBtn.disabled = isBusy;
  generateConversationBtn.disabled = isBusy;
  if (analyzeVideoBtn) analyzeVideoBtn.disabled = isBusy;
  if (renderVideoBtn) renderVideoBtn.disabled = isBusy || !currentVideoJobId;
  if (text) messageEl.textContent = text;
  if (isBusy) {
    startedAt = performance.now();
    timerId = setInterval(() => {
      const elapsed = (performance.now() - startedAt) / 1000;
      elapsedEl.textContent = `${elapsed.toFixed(1)}s`;
    }, 200);
  } else if (timerId) {
    clearInterval(timerId);
    timerId = null;
  }
}
```

Modify `resetResult`:

```javascript
function resetResult() {
  playerEl.removeAttribute("src");
  if (videoResultEl) videoResultEl.removeAttribute("src");
  if (videoResultWrapper) videoResultWrapper.classList.add("hidden");
  durationEl.textContent = "--";
  speedEl.textContent = "--";
  chunksEl.textContent = "--";

  seekBar.value = 0;
  seekBar.style.background = `linear-gradient(to right, #7c3aed 0%, #e9e6fa 0%)`;
  currentTimeEl.textContent = "0:00";
  totalDurationEl.textContent = "0:00";
  playIcon.classList.remove("hidden");
  pauseIcon.classList.add("hidden");

  customDownloadBtn.disabled = true;
}
```

- [ ] **Step 4: Add segment render helpers and API calls**

Add before the tab switcher code in `vieneu-local-server/static/app.js`:

```javascript
function renderVideoSegments(segments) {
  videoSegmentsEl.innerHTML = "";
  currentVideoSegments = segments;
  segments.forEach((segment, index) => {
    const row = document.createElement("div");
    row.className = "video-segment-row";
    row.dataset.segmentId = segment.id;
    row.innerHTML = `
      <div class="segment-time">${formatTime(segment.start)} - ${formatTime(segment.end)}</div>
      <div class="segment-source"></div>
      <textarea class="segment-translation" rows="3"></textarea>
    `;
    row.querySelector(".segment-source").textContent = segment.source_text;
    row.querySelector(".segment-translation").value = segment.vi_text || "";
    row.querySelector(".segment-translation").addEventListener("input", (event) => {
      currentVideoSegments[index] = {
        ...currentVideoSegments[index],
        vi_text: event.target.value,
      };
    });
    videoSegmentsEl.appendChild(row);
  });
}

async function analyzeVideo() {
  resetResult();
  const file = videoFileEl.files[0];
  if (!file) {
    messageEl.textContent = "Vui lòng chọn video trước khi phân tích.";
    return;
  }
  setBusy(true, "Đang tách audio, nhận diện lời thoại và dịch sang tiếng Việt...");
  try {
    const form = new FormData();
    form.set("video", file);
    const result = await apiJson("/video/analyze", { method: "POST", body: form });
    currentVideoJobId = result.job_id;
    detectedLanguageEl.textContent = `${result.language_name || result.language} (${result.language})`;
    videoMetaEl.textContent = `${file.name} · ${result.duration_seconds ? `${result.duration_seconds.toFixed(1)}s` : "không rõ thời lượng"}`;
    videoTranscriptPanel.classList.remove("hidden");
    renderVideoSegments(result.segments);
    renderVideoBtn.disabled = false;
    messageEl.textContent = `Đã phân tích ${result.segments.length} phân đoạn.`;
  } catch (error) {
    currentVideoJobId = null;
    renderVideoBtn.disabled = true;
    messageEl.textContent = `Lỗi: ${error.message}`;
  } finally {
    setBusy(false);
  }
}

async function renderDubbedVideo() {
  if (!currentVideoJobId) {
    messageEl.textContent = "Vui lòng phân tích video trước khi xuất.";
    return;
  }
  setBusy(true, "Đang tạo giọng Việt và xuất video mới...");
  try {
    const settings = commonSettings();
    const result = await apiJson("/video/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        job_id: currentVideoJobId,
        voice_id: voiceEl.value || "",
        segments: currentVideoSegments,
        ...settings,
      }),
    });
    videoResultEl.src = `${result.video_url}?t=${Date.now()}`;
    videoDownloadLink.href = videoResultEl.src;
    videoResultWrapper.classList.remove("hidden");
    elapsedEl.textContent = `${result.elapsed_seconds}s`;
    durationEl.textContent = result.duration_seconds ? `${result.duration_seconds}s` : "--";
    speedEl.textContent = "--";
    chunksEl.textContent = `${result.segments_count}`;
    messageEl.textContent = "Đã xuất video.";
  } catch (error) {
    messageEl.textContent = `Lỗi: ${error.message}`;
  } finally {
    setBusy(false);
  }
}
```

- [ ] **Step 5: Update tab switcher and listeners**

Modify tab switcher body:

```javascript
const view = button.dataset.view;
storyView.classList.toggle("hidden", view !== "story");
conversationView.classList.toggle("hidden", view !== "conversation");
videoView.classList.toggle("hidden", view !== "video");

document.body.classList.toggle("mode-story", view === "story");
document.body.classList.toggle("mode-conversation", view === "conversation");
document.body.classList.toggle("mode-video", view === "video");
```

Add listeners near existing `generateStoryBtn` and `generateConversationBtn` listeners:

```javascript
if (videoFileEl) {
  videoFileEl.addEventListener("change", () => {
    const file = videoFileEl.files[0];
    videoMetaEl.textContent = file ? file.name : "Chưa chọn video.";
    currentVideoJobId = null;
    currentVideoSegments = [];
    videoTranscriptPanel.classList.add("hidden");
    renderVideoBtn.disabled = true;
  });
}
if (analyzeVideoBtn) analyzeVideoBtn.addEventListener("click", analyzeVideo);
if (renderVideoBtn) renderVideoBtn.addEventListener("click", renderDubbedVideo);
```

- [ ] **Step 6: Add CSS for video workflow**

Add to `vieneu-local-server/static/style.css` near editor/result styles:

```css
.video-upload-panel,
.video-transcript-panel,
.video-result-wrapper {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.video-meta {
  color: var(--text-muted);
  font-size: 13px;
  font-weight: 600;
}

.video-actions-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.video-language-pill {
  background: var(--primary-light);
  border: 1px solid var(--primary-border);
  border-radius: var(--radius-sm);
  color: var(--primary);
  font-size: 12px;
  font-weight: 800;
  padding: 4px 8px;
}

.video-segments {
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-height: 52vh;
  overflow: auto;
  padding-right: 4px;
}

.video-segment-row {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--bg-page);
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.segment-time {
  color: var(--primary);
  font-size: 12px;
  font-weight: 800;
}

.segment-source {
  color: var(--text-muted);
  font-size: 13px;
  line-height: 1.5;
}

.segment-translation {
  min-height: 82px;
  resize: vertical;
}

#videoResult {
  width: 100%;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: #000000;
}
```

- [ ] **Step 7: Run static smoke checks and commit**

Run:

```bash
cd vieneu-local-server
node --check static/app.js
python3 -m unittest discover -s tests -v
```

Expected: `node --check` exits 0 and backend tests PASS.

Commit:

```bash
git add vieneu-local-server/static/index.html vieneu-local-server/static/app.js vieneu-local-server/static/style.css
git commit -m "feat: add video dubbing UI"
```

---

### Task 8: End-To-End Verification And Operator Notes

**Files:**
- Modify: `vieneu-local-server/PROJECT_GUARDRAILS.md`
- Optional generated files under: `vieneu-local-server/outputs/jobs/`

- [ ] **Step 1: Add dependency and runtime notes**

Append to `vieneu-local-server/PROJECT_GUARDRAILS.md`:

```markdown
## Video Dubbing Runtime Notes

The video dubbing workflow is local-only. It requires:

- `ffmpeg` and `ffprobe` available on PATH.
- Optional Python dependencies from `vieneu-local-server/requirements-video.txt`.
- First-run model downloads for `faster-whisper` and `facebook/nllb-200-distilled-600M`.

The wrapper must keep these dependencies lazy-loaded so the existing story and
conversation TTS flows continue to work even if video dubbing dependencies have
not been installed yet.
```

- [ ] **Step 2: Run backend test suite**

Run:

```bash
cd vieneu-local-server
python3 -m unittest discover -s tests -v
```

Expected: PASS.

- [ ] **Step 3: Check media tools**

Run:

```bash
ffmpeg -version
ffprobe -version
```

Expected: both commands print version information. If either command is missing, install ffmpeg before manual video verification.

- [ ] **Step 4: Start the local server**

Run from the repository root:

```bash
cd vieneu-local-server
python3 server.py --host 127.0.0.1 --port 8787
```

Expected: Uvicorn starts at `http://127.0.0.1:8787/`.

- [ ] **Step 5: Manual UI verification**

In the browser:

```text
1. Open http://127.0.0.1:8787/
2. Confirm "Đọc truyện" still generates an audio result.
3. Switch to "Dịch video".
4. Upload a short English MP4.
5. Click "Phân tích".
6. Confirm detected language shows English and each segment has Vietnamese text.
7. Edit one Vietnamese segment.
8. Click "Xuất video".
9. Confirm the result panel shows a video player and download link.
10. Play the MP4 and confirm the audio is Vietnamese.
```

- [ ] **Step 6: Commit verification notes**

```bash
git add vieneu-local-server/PROJECT_GUARDRAILS.md
git commit -m "docs: add video dubbing runtime notes"
```

---

## Self-Review Checklist

- Spec coverage:
  - New "Dich video" tab: Task 7.
  - Upload video: Tasks 5 and 7.
  - ffmpeg extract/mux: Tasks 2, 5, and 6.
  - faster-whisper ASR: Task 3 and Task 5.
  - NLLB-200 distilled 600M translation: Task 3 and Task 5.
  - Editable Vietnamese transcript: Task 7.
  - VieNeu preset TTS: Task 6.
  - MP4 output replacing original audio: Tasks 2 and 6.
  - Error handling: Tasks 2, 5, 6, and 7.
  - Tests/manual verification: all tasks, especially Task 8.
- No placeholders: every task has exact files, code blocks, commands, and expected results.
- Type consistency: `VideoSegment`, `VideoAnalyzeResponse`, `VideoRenderRequest`, `VideoRenderResponse`, `JobStore`, `FasterWhisperAsrProvider`, and `NllbTranslator` names are consistent across tasks.
