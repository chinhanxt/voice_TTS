import argparse
import hashlib
import json
import logging
import os
import re
import shutil
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import soundfile as sf
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from audio_effects import (
    apply_effects,
    chain_from_preset,
    get_available_effects,
    get_builtin_presets,
    validate_effects_chain,
)
from emotion_tags import catalog as emotion_tag_catalog
from emotion_tags import parse_style_segments as parse_supported_style_segments
from emotion_tags import strip_unsupported_tags
from longform import (
    concatenate_audio_chunks as concatenate_longform_chunks,
    parse_podcast_script,
    split_text_by_pause_markers,
    split_text_into_natural_chunks,
)
from vieneu import Vieneu
from vieneu_utils.core_utils import join_audio_chunks
from video_asr import FasterWhisperAsrProvider
from video_jobs import JobStore
from video_language import display_name_for, normalize_language_code
from video_media import extract_audio, mux_video, probe_duration_seconds
from video_models import VideoAnalyzeResponse, VideoRenderRequest, VideoRenderResponse
from video_translate import NllbTranslator


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
OUTPUT_DIR = BASE_DIR / "outputs"
VOICE_DIR = BASE_DIR / "voices"
OUTPUT_DIR.mkdir(exist_ok=True)
VIDEO_JOB_STORE = JobStore(OUTPUT_DIR / "jobs")
logger = logging.getLogger("uvicorn.error")
ASR_PROVIDER = FasterWhisperAsrProvider(
    model_size=os.getenv("VIENEU_ASR_MODEL", "tiny"),
    device=os.getenv("VIENEU_ASR_DEVICE", "auto"),
    compute_type=os.getenv("VIENEU_ASR_COMPUTE", "auto"),
    beam_size=int(os.getenv("VIENEU_ASR_BEAM_SIZE", "1")),
)
TRANSLATOR = NllbTranslator(
    device=os.getenv("VIENEU_TRANSLATE_DEVICE", "auto"),
    batch_size=int(os.getenv("VIENEU_TRANSLATE_BATCH_SIZE", "16")),
    max_new_tokens=int(os.getenv("VIENEU_TRANSLATE_MAX_NEW_TOKENS", "160")),
)
CUSTOM_VOICE_PRESETS = {
    "custom:adam": {
        "name": "Adam",
        "env": "VIENEU_ADAM_REF_AUDIO",
        "default_path": VOICE_DIR / "adam.wav",
    },
}
TIMELINE_CLIP_CACHE: dict[str, tuple[np.ndarray, int]] = {}
TIMELINE_CLIP_CACHE_LIMIT = 128

tts: Any = None
loaded_at: Optional[float] = None
active_device = "auto"
inference_lock = threading.Lock()
STYLE_TAG_RE = re.compile(r"^\s*\[(natural|storytelling)\]\s*", re.IGNORECASE)


def _patch_broken_perth_watermarker() -> None:
    try:
        import perth
    except Exception:
        return
    if getattr(perth, "PerthImplicitWatermarker", None) is not None:
        return

    class NoopWatermarker:
        def apply_watermark(self, wav, sample_rate):
            return wav

    perth.PerthImplicitWatermarker = NoopWatermarker


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=120000)
    voice_id: Optional[str] = None
    device: str = "auto"
    batch_size: int = Field(default=32, ge=1, le=32)
    max_chars_per_chunk: int = Field(default=800, ge=80, le=5000)
    crossfade_ms: int = Field(default=50, ge=0, le=500)
    temperature: float = Field(default=0.8, ge=0.1, le=2.0)
    top_k: int = Field(default=25, ge=1, le=200)
    top_p: float = Field(default=0.95, ge=0.05, le=1.0)
    repetition_penalty: float = Field(default=1.2, ge=0.5, le=3.0)
    effects_preset: Optional[str] = None
    effects_chain: list[dict[str, Any]] = Field(default_factory=list)


class SpeakerConfig(BaseModel):
    speaker: str
    voice_id: str


class ConversationRequest(BaseModel):
    script: str = Field(min_length=1, max_length=80000)
    speakers: list[SpeakerConfig] = Field(default_factory=list)
    device: str = "auto"
    batch_size: int = Field(default=32, ge=1, le=32)
    max_chars_per_chunk: int = Field(default=800, ge=80, le=5000)
    crossfade_ms: int = Field(default=50, ge=0, le=500)
    turn_silence_seconds: float = Field(default=0.35, ge=0.0, le=5.0)
    temperature: float = Field(default=0.8, ge=0.1, le=2.0)
    top_k: int = Field(default=25, ge=1, le=200)
    top_p: float = Field(default=0.95, ge=0.05, le=1.0)
    repetition_penalty: float = Field(default=1.2, ge=0.5, le=3.0)
    effects_preset: Optional[str] = None
    effects_chain: list[dict[str, Any]] = Field(default_factory=list)


class EffectsApplyRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    effects_preset: Optional[str] = None
    effects_chain: list[dict[str, Any]] = Field(default_factory=list)


class TimelineClipRequest(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    start: float = Field(ge=0)
    text: str = Field(default="", max_length=120000)
    voice_id: Optional[str] = None
    effects_chain: list[dict[str, Any]] = Field(default_factory=list)


class TimelineRenderRequest(BaseModel):
    clips: list[TimelineClipRequest] = Field(min_length=1)
    device: str = "auto"
    batch_size: int = Field(default=32, ge=1, le=32)
    max_chars_per_chunk: int = Field(default=800, ge=80, le=5000)
    crossfade_ms: int = Field(default=50, ge=0, le=500)
    temperature: float = Field(default=0.8, ge=0.1, le=2.0)
    top_k: int = Field(default=25, ge=1, le=200)
    top_p: float = Field(default=0.95, ge=0.05, le=1.0)
    repetition_penalty: float = Field(default=1.2, ge=0.5, le=3.0)


def normalize_voices(raw_voices):
    result = []
    for voice in raw_voices or []:
        if isinstance(voice, tuple) and len(voice) >= 2:
            result.append({"id": str(voice[1]), "name": str(voice[0])})
        else:
            result.append({"id": str(voice), "name": str(voice)})
    return result


def custom_voice_path(voice_id: Optional[str]) -> Optional[Path]:
    preset = CUSTOM_VOICE_PRESETS.get(voice_id or "")
    if not preset:
        return None
    configured = os.getenv(preset["env"], "")
    return Path(configured).expanduser() if configured else preset["default_path"]


def available_custom_voices():
    voices = []
    for voice_id, preset in CUSTOM_VOICE_PRESETS.items():
        ref_path = custom_voice_path(voice_id)
        if ref_path and ref_path.exists():
            voices.append({"id": voice_id, "name": preset["name"]})
    return voices


def resolve_voice_reference(voice_id: Optional[str], ref_audio: Optional[str] = None):
    if ref_audio:
        return None, ref_audio
    custom_path = custom_voice_path(voice_id)
    if custom_path is None:
        return voice_id, None
    if not custom_path.exists():
        raise FileNotFoundError(
            f"Custom voice '{voice_id}' needs a reference audio file at {custom_path}"
        )
    return None, str(custom_path)


def normalize_device(device: Optional[str]) -> str:
    value = (device or "auto").strip().lower()
    if value not in {"auto", "gpu", "cpu"}:
        raise ValueError("device must be one of: auto, gpu, cpu")
    return value


def parse_conversation_script(script: str):
    lines = []
    for raw_line in script.splitlines():
        raw_line = raw_line.strip()
        if not raw_line or ":" not in raw_line:
            continue
        speaker, text = raw_line.split(":", 1)
        speaker = speaker.strip()
        text = text.strip()
        if speaker and text:
            lines.append({"speaker": speaker, "text": text})
    return lines


def parse_podcast_timeline(script: str):
    return parse_podcast_script(script)


def speaker_key(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip()).casefold()


def build_speaker_voice_map(speakers: list[SpeakerConfig]) -> dict[str, str]:
    return {
        speaker_key(item.speaker): item.voice_id
        for item in speakers
        if item.speaker.strip() and item.voice_id
    }


def voice_for_speaker(speaker: str, voice_map: dict[str, str], default_voice: Optional[str]) -> Optional[str]:
    return voice_map.get(speaker_key(speaker), default_voice)


def parse_style_segments(text: str):
    return parse_supported_style_segments(text)


def make_output_filename(seed: str = "") -> str:
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "-", seed).strip("-").lower()[:32]
    suffix = f"_{safe}" if safe else ""
    return f"tts_{int(time.time())}_{uuid.uuid4().hex[:8]}{suffix}.wav"


def _accelerator_status() -> dict[str, Any]:
    try:
        import torch
    except ImportError as exc:
        return {
            "available": False,
            "device": None,
            "reason": "GPU mode requires PyTorch with CUDA, XPU, or MPS installed",
            "error": exc,
        }

    checks = [
        ("cuda", lambda: hasattr(torch, "cuda") and torch.cuda.is_available()),
        ("xpu", lambda: hasattr(torch, "xpu") and torch.xpu.is_available()),
        (
            "mps",
            lambda: (
                hasattr(torch, "backends")
                and hasattr(torch.backends, "mps")
                and torch.backends.mps.is_available()
            ),
        ),
    ]
    errors = []
    for device, is_available in checks:
        try:
            if is_available():
                return {
                    "available": True,
                    "device": device,
                    "reason": None,
                    "error": None,
                }
        except Exception as exc:
            errors.append(f"{device}: {exc}")
    reason = "GPU mode was requested, but no CUDA, XPU, or MPS accelerator is available"
    if errors:
        reason = f"{reason} ({'; '.join(errors)})"
    return {
        "available": False,
        "device": None,
        "reason": reason,
        "error": None,
    }


def _assert_gpu_available() -> str:
    status = _accelerator_status()
    if status["available"]:
        return str(status["device"])
    error = status.get("error")
    if error is not None:
        raise RuntimeError(status["reason"]) from error
    raise RuntimeError(status["reason"])


def _configure_torch_performance(device: str) -> None:
    if device != "cuda":
        return
    try:
        import torch
    except Exception:
        return
    try:
        torch.set_float32_matmul_precision("high")
    except Exception:
        pass
    cuda_backend = getattr(getattr(torch, "backends", None), "cuda", None)
    matmul_backend = getattr(cuda_backend, "matmul", None)
    if matmul_backend is not None:
        try:
            matmul_backend.allow_tf32 = True
        except Exception:
            pass
    cudnn_backend = getattr(getattr(torch, "backends", None), "cudnn", None)
    if cudnn_backend is not None:
        for attr, value in (("allow_tf32", True), ("benchmark", True)):
            try:
                setattr(cudnn_backend, attr, value)
            except Exception:
                pass


def _device_for_vieneu(device: str) -> str:
    if device == "cpu":
        return "cpu"
    if device == "gpu":
        return _assert_gpu_available()
    return "auto"


def gpu_status() -> dict[str, Any]:
    status = _accelerator_status()
    return {
        "available": status["available"],
        "device": status["device"],
        "reason": status["reason"],
    }


def get_tts(device: str = "auto"):
    global tts, loaded_at, active_device
    device = normalize_device(device)
    if tts is None or active_device != device:
        vieneu_device = _device_for_vieneu(device)
        _configure_torch_performance(vieneu_device)
        _patch_broken_perth_watermarker()
        next_tts = Vieneu(mode="v3turbo", device=vieneu_device)
        old_tts = tts
        tts = next_tts
        loaded_at = time.time()
        active_device = device
        if old_tts is not None and hasattr(old_tts, "close"):
            old_tts.close()
    return tts


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if os.getenv("VIENEU_PRELOAD", "1") == "1":
        get_tts(os.getenv("VIENEU_DEVICE", "auto"))
    yield


app = FastAPI(title="VieNeu Local Wrapper", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:8787", "http://localhost:8787"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    engine = getattr(getattr(tts, "engine", None), "__class__", None)
    engine_device = getattr(getattr(tts, "engine", None), "device", None)
    gpu = gpu_status()
    return {
        "ok": True,
        "model": "VieNeu-TTS-v3-Turbo",
        "active_device": active_device,
        "engine_device": str(engine_device) if engine_device is not None else None,
        "gpu_available": gpu["available"],
        "gpu_unavailable_reason": gpu["reason"],
        "model_loaded": tts is not None,
        "tts_class": type(tts).__name__ if tts is not None else None,
        "engine": engine.__name__ if engine else None,
        "loaded_at": loaded_at,
    }


@app.get("/voices")
def voices():
    engine = get_tts()
    vieneu_voices = [
        {**voice, "group": "VieNeu", "runtime_ready": True}
        for voice in normalize_voices(engine.list_preset_voices())
    ]
    custom_voices = [
        {**voice, "group": "Local custom", "runtime_ready": True}
        for voice in available_custom_voices()
    ]
    return {"voices": vieneu_voices + custom_voices}


@app.get("/emotion-tags")
def emotion_tags():
    return {"tags": emotion_tag_catalog()}


@app.get("/effects")
def effects():
    return {"effects": get_available_effects()}


@app.get("/effects/presets")
def effect_presets():
    return {"presets": get_builtin_presets()}


@app.post("/effects/apply")
def apply_effects_to_file(req: EffectsApplyRequest):
    try:
        return _process_effects_file(req, "effects")
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Audio file not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/effects/preview")
def preview_effects_for_file(req: EffectsApplyRequest):
    try:
        return _process_effects_file(req, "effects-preview")
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Audio file not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/timeline/render")
def render_timeline(req: TimelineRenderRequest):
    started_at = time.time()
    try:
        with inference_lock:
            engine = get_tts(req.device)
            return _render_timeline_audio(engine, req, "timeline", started_at)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


def _process_effects_file(req: EffectsApplyRequest, filename_seed: str):
    source_path = OUTPUT_DIR / req.filename
    if not source_path.exists() or source_path.suffix.lower() != ".wav":
        raise FileNotFoundError(req.filename)
    audio, sample_rate = sf.read(str(source_path), dtype="float32")
    processed = _apply_requested_effects(audio, sample_rate, req)
    filename = make_output_filename(filename_seed)
    output_path = OUTPUT_DIR / filename
    sf.write(str(output_path), processed, sample_rate)
    info = sf.info(str(output_path))
    return {
        "audio_url": f"/audio/{filename}",
        "filename": filename,
        "sample_rate": info.samplerate,
        "duration_seconds": round(info.frames / info.samplerate, 3),
        "preview": filename_seed == "effects-preview",
    }


def _params(source):
    return {
        "temperature": source.temperature,
        "top_k": source.top_k,
        "top_p": source.top_p,
        "repetition_penalty": source.repetition_penalty,
        "use_cudagraph": False,
    }


def _infer_chunk_group(engine, chunks: list[str], kwargs: dict[str, Any], batch_size: int) -> list[np.ndarray]:
    if not chunks:
        return []
    kwargs = dict(kwargs)
    if getattr(engine, "backend", None) == "pytorch":
        kwargs.setdefault("repetition_penalty", 1.2)
        kwargs.setdefault("use_cudagraph", False)
    if not hasattr(engine, "infer_batch"):
        return [engine.infer(chunk, **kwargs) for chunk in chunks]
    results = engine.infer_batch(
        chunks,
        max_batch_size=max(1, batch_size),
        apply_watermark=True,
        **kwargs,
    )
    if results is None or len(results) != len(chunks):
        raise RuntimeError("Batch inference returned an unexpected number of audio chunks")
    return list(results)


def _generate_texts_for_voice(engine, texts: list[str], *, voice_id: Optional[str], ref_audio: Optional[str],
                              params: dict, max_chars_per_chunk: int, batch_size: int,
                              crossfade_ms: int = 50):
    preset_voice_id, resolved_ref_audio = resolve_voice_reference(voice_id, ref_audio)
    sample_rate = getattr(engine, "sample_rate", 48000)
    per_text_wavs: list[list[Optional[np.ndarray]]] = [[] for _ in texts]
    per_text_counts = [0 for _ in texts]
    pending: dict[str, list[tuple[int, int, str]]] = {}

    for text_index, text in enumerate(texts):
        for segment in parse_style_segments(text):
            for item in split_text_by_pause_markers(segment["text"]):
                if item["type"] == "pause":
                    silence = np.zeros(int(sample_rate * item["seconds"]), dtype=np.float32)
                    per_text_wavs[text_index].append(silence)
                    continue
                chunks = split_text_into_natural_chunks(item["text"], max_chars=max_chars_per_chunk) or [item["text"]]
                for chunk in chunks:
                    chunk_index = len(per_text_wavs[text_index])
                    per_text_counts[text_index] += 1
                    per_text_wavs[text_index].append(None)
                    pending.setdefault(segment["emotion"], []).append((text_index, chunk_index, chunk))

    for emotion, entries in pending.items():
        kwargs = dict(params)
        kwargs["emotion"] = emotion
        if resolved_ref_audio:
            kwargs["ref_audio"] = resolved_ref_audio
        elif preset_voice_id:
            kwargs["voice"] = preset_voice_id
        for i in range(0, len(entries), max(1, batch_size)):
            group = entries[i : i + max(1, batch_size)]
            wavs = _infer_chunk_group(engine, [chunk for _text_index, _chunk_index, chunk in group], kwargs, batch_size)
            for (text_index, chunk_index, _chunk), wav in zip(group, wavs):
                per_text_wavs[text_index][chunk_index] = wav

    results = []
    for wavs in per_text_wavs:
        complete_wavs = [wav for wav in wavs if wav is not None]
        if len(complete_wavs) == 1:
            results.append(complete_wavs[0])
        else:
            results.append(concatenate_longform_chunks(
                complete_wavs,
                sample_rate=sample_rate,
                crossfade_ms=crossfade_ms,
            ))
    return results, per_text_counts


def _generate_chunks(engine, text: str, *, voice_id: Optional[str], ref_audio: Optional[str], params: dict,
                     max_chars_per_chunk: int, batch_size: int, crossfade_ms: int = 50):
    audios, counts = _generate_texts_for_voice(
        engine,
        [text],
        voice_id=voice_id,
        ref_audio=ref_audio,
        params=params,
        max_chars_per_chunk=max_chars_per_chunk,
        batch_size=batch_size,
        crossfade_ms=crossfade_ms,
    )
    return audios[0], counts[0]


def _save_result(engine, audio, filename_seed: str, started_at: float, chunks_count: int):
    filename = make_output_filename(filename_seed)
    output_path = OUTPUT_DIR / filename
    engine.save(audio, str(output_path))
    info = sf.info(str(output_path))
    elapsed = time.time() - started_at
    duration = info.frames / info.samplerate
    return {
        "audio_url": f"/audio/{filename}",
        "filename": filename,
        "sample_rate": info.samplerate,
        "duration_seconds": round(duration, 3),
        "elapsed_seconds": round(elapsed, 3),
        "realtime_factor": round(duration / elapsed, 3) if elapsed > 0 else None,
        "chunks_count": chunks_count,
    }


def _effects_chain(source) -> list[dict[str, Any]]:
    chain = list(getattr(source, "effects_chain", None) or [])
    if chain:
        error = validate_effects_chain(chain)
        if error:
            raise ValueError(error)
        return chain
    return chain_from_preset(getattr(source, "effects_preset", None))


def _apply_requested_effects(audio, sample_rate: int, source):
    chain = _effects_chain(source)
    if not chain:
        return audio
    return apply_effects(audio, sample_rate, chain)


def _mix_positioned_clips(clips: list[tuple[float, np.ndarray]], sample_rate: int) -> np.ndarray:
    if not clips:
        return np.array([], dtype=np.float32)
    end_sample = 0
    normalized = []
    for start_seconds, audio in clips:
        clip_audio = np.asarray(audio, dtype=np.float32).squeeze()
        if clip_audio.size == 0:
            continue
        start_sample = max(0, int(round(start_seconds * sample_rate)))
        end_sample = max(end_sample, start_sample + len(clip_audio))
        normalized.append((start_sample, clip_audio))
    mixed = np.zeros(end_sample, dtype=np.float32)
    for start_sample, clip_audio in normalized:
        mixed[start_sample : start_sample + len(clip_audio)] += clip_audio
    return np.clip(mixed, -1.0, 1.0).astype(np.float32)


def _timeline_clip_cache_key(clip: TimelineClipRequest, req: TimelineRenderRequest, clean_text: str) -> str:
    payload = {
        "text": clean_text,
        "voice_id": clip.voice_id,
        "effects_chain": clip.effects_chain,
        "batch_size": req.batch_size,
        "max_chars_per_chunk": req.max_chars_per_chunk,
        "crossfade_ms": req.crossfade_ms,
        "temperature": req.temperature,
        "top_k": req.top_k,
        "top_p": req.top_p,
        "repetition_penalty": req.repetition_penalty,
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _remember_timeline_clip(cache_key: str, audio: np.ndarray, chunks_count: int) -> None:
    TIMELINE_CLIP_CACHE[cache_key] = (np.asarray(audio, dtype=np.float32).copy(), chunks_count)
    while len(TIMELINE_CLIP_CACHE) > TIMELINE_CLIP_CACHE_LIMIT:
        TIMELINE_CLIP_CACHE.pop(next(iter(TIMELINE_CLIP_CACHE)))


def _render_timeline_audio(engine, req: TimelineRenderRequest, filename_seed: str, started_at: float):
    sample_rate = getattr(engine, "sample_rate", 48000)
    positioned_clips: list[tuple[float, np.ndarray]] = []
    chunks_total = 0
    rendered_count = 0
    cache_hits = 0
    for clip in req.clips:
        text = clip.text.strip()
        if not text:
            continue
        clean_text, _warnings = _prepare_text_for_tts(text, req)
        if clip.effects_chain:
            error = validate_effects_chain(clip.effects_chain)
            if error:
                raise ValueError(error)
        cache_key = _timeline_clip_cache_key(clip, req, clean_text)
        cached = TIMELINE_CLIP_CACHE.get(cache_key)
        if cached is not None:
            audio, chunks_count = cached
            audio = np.asarray(audio, dtype=np.float32).copy()
            cache_hits += 1
        else:
            audio, chunks_count = _generate_chunks(
                engine,
                clean_text,
                voice_id=clip.voice_id,
                ref_audio=None,
                params=_params(req),
                max_chars_per_chunk=req.max_chars_per_chunk,
                batch_size=req.batch_size,
                crossfade_ms=req.crossfade_ms,
            )
            if clip.effects_chain:
                audio = apply_effects(audio, sample_rate, clip.effects_chain)
            _remember_timeline_clip(cache_key, audio, chunks_count)
        positioned_clips.append((clip.start, audio))
        chunks_total += chunks_count
        rendered_count += 1
    if not positioned_clips:
        raise ValueError("Timeline must contain at least one clip with text")
    mixed = _mix_positioned_clips(positioned_clips, sample_rate)
    result = _save_result(engine, mixed, filename_seed, started_at, chunks_total)
    result["clips_count"] = rendered_count
    result["cache_hits"] = cache_hits
    return result


def _prepare_text_for_tts(text: str, source) -> tuple[str, list[str]]:
    clean_text, warnings = strip_unsupported_tags(text)
    return clean_text, warnings


def _find_job_source_video(job) -> Path:
    matches = sorted(job.dir.glob("source-*"))
    if not matches:
        raise FileNotFoundError("Source video for job was not found")
    return matches[0]


@app.post("/tts")
def synthesize(req: TTSRequest):
    started_at = time.time()
    try:
        with inference_lock:
            clean_text, warnings = _prepare_text_for_tts(req.text, req)
            engine = get_tts(req.device)
            audio, chunks_count = _generate_chunks(
                engine,
                clean_text,
                voice_id=req.voice_id,
                ref_audio=None,
                params=_params(req),
                max_chars_per_chunk=req.max_chars_per_chunk,
                batch_size=req.batch_size,
                crossfade_ms=req.crossfade_ms,
            )
            audio = _apply_requested_effects(audio, getattr(engine, "sample_rate", 48000), req)
            result = _save_result(engine, audio, req.voice_id or "preset", started_at, chunks_count)
            result["input_text"] = req.text
            result["spoken_text"] = clean_text
            result["warnings"] = warnings
            return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/tts-form")
def synthesize_form(
    text: str = Form(...),
    voice_id: Optional[str] = Form(None),
    mode: str = Form("preset"),
    device: str = Form("auto"),
    batch_size: int = Form(32),
    max_chars_per_chunk: int = Form(800),
    crossfade_ms: int = Form(50),
    temperature: float = Form(0.8),
    top_k: int = Form(25),
    top_p: float = Form(0.95),
    repetition_penalty: float = Form(1.2),
    effects_preset: Optional[str] = Form(None),
    effects_chain_json: str = Form(""),
    ref_audio: Optional[UploadFile] = File(None),
):
    try:
        effects_chain = json.loads(effects_chain_json) if effects_chain_json.strip() else []
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="effects_chain_json is not valid JSON") from exc
    req = TTSRequest(
        text=text,
        voice_id=voice_id,
        device=device,
        batch_size=batch_size,
        max_chars_per_chunk=max_chars_per_chunk,
        crossfade_ms=crossfade_ms,
        temperature=temperature,
        top_k=top_k,
        top_p=top_p,
        repetition_penalty=repetition_penalty,
        effects_preset=effects_preset,
        effects_chain=effects_chain,
    )
    started_at = time.time()
    temp_path = None
    try:
        with inference_lock:
            if mode == "clone":
                if ref_audio is None:
                    raise HTTPException(status_code=400, detail="Voice cloning requires ref_audio")
                temp_path = OUTPUT_DIR / f"ref_{uuid.uuid4().hex}_{ref_audio.filename or 'audio.wav'}"
                with temp_path.open("wb") as f:
                    shutil.copyfileobj(ref_audio.file, f)
                voice_for_preset = None
                clone_path = str(temp_path)
            else:
                voice_for_preset = req.voice_id
                clone_path = None
            clean_text, warnings = _prepare_text_for_tts(req.text, req)
            engine = get_tts(req.device)
            audio, chunks_count = _generate_chunks(
                engine,
                clean_text,
                voice_id=voice_for_preset,
                ref_audio=clone_path,
                params=_params(req),
                max_chars_per_chunk=req.max_chars_per_chunk,
                batch_size=req.batch_size,
                crossfade_ms=req.crossfade_ms,
            )
            audio = _apply_requested_effects(audio, getattr(engine, "sample_rate", 48000), req)
            result = _save_result(engine, audio, mode, started_at, chunks_count)
            result["input_text"] = req.text
            result["spoken_text"] = clean_text
            result["warnings"] = warnings
            return result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()


@app.post("/conversation")
def synthesize_conversation(req: ConversationRequest):
    started_at = time.time()
    timeline = parse_podcast_timeline(req.script)
    speech_items = [item for item in timeline if item["type"] == "speech"]
    if not speech_items:
        raise HTTPException(status_code=400, detail="Conversation script must contain lines like 'Speaker: text'")
    voice_map = build_speaker_voice_map(req.speakers)
    default_voice = req.speakers[0].voice_id if req.speakers else None
    try:
        with inference_lock:
            engine = get_tts(req.device)
            wavs: list[np.ndarray] = []
            chunks_total = 0
            target_sample_rate = getattr(engine, "sample_rate", 48000)
            speech_jobs = []
            generated_by_timeline_index: dict[int, tuple[np.ndarray, int, str, Optional[str]]] = {}
            for timeline_index, item in enumerate(timeline):
                if item["type"] != "speech":
                    continue
                voice_id = voice_for_speaker(item["speaker"], voice_map, default_voice)
                clean_text, _warnings = _prepare_text_for_tts(item["text"], req)
                speech_jobs.append((timeline_index, item, voice_id, clean_text))

            jobs_by_voice: dict[Optional[str], list[tuple[int, dict[str, Any], str]]] = {}
            for timeline_index, item, voice_id, clean_text in speech_jobs:
                jobs_by_voice.setdefault(voice_id, []).append((timeline_index, item, clean_text))

            for voice_id, jobs in jobs_by_voice.items():
                audios, counts = _generate_texts_for_voice(
                    engine,
                    [clean_text for _timeline_index, _item, clean_text in jobs],
                    voice_id=voice_id,
                    ref_audio=None,
                    params=_params(req),
                    max_chars_per_chunk=req.max_chars_per_chunk,
                    batch_size=req.batch_size,
                    crossfade_ms=req.crossfade_ms,
                )
                for (timeline_index, item, clean_text), audio, chunks_count in zip(jobs, audios, counts):
                    generated_by_timeline_index[timeline_index] = (audio, chunks_count, clean_text, voice_id)

            for timeline_index, item in enumerate(timeline):
                if item["type"] == "pause":
                    pause = np.zeros(int(target_sample_rate * item["seconds"]), dtype=np.float32)
                    wavs.append(pause)
                    continue
                audio, chunks_count, clean_text, voice_id = generated_by_timeline_index[timeline_index]
                cache_clip = TimelineClipRequest(
                    id=f"{item['speaker']}-{chunks_total}",
                    start=0.0,
                    text=item["text"],
                    voice_id=voice_id,
                    effects_chain=[],
                )
                _remember_timeline_clip(
                    _timeline_clip_cache_key(cache_clip, req, clean_text),
                    audio,
                    chunks_count,
                )
                chunks_total += chunks_count
                wavs.append(audio)
                if req.turn_silence_seconds > 0:
                    wavs.append(np.zeros(int(target_sample_rate * req.turn_silence_seconds), dtype=np.float32))
            joined = join_audio_chunks(wavs, sr=target_sample_rate, silence_p=0.0)
            joined = _apply_requested_effects(joined, target_sample_rate, req)
            result = _save_result(engine, joined, "conversation", started_at, chunks_total)
            result["turns_count"] = len(speech_items)
            result["pauses_count"] = len([item for item in timeline if item["type"] == "pause"])
            result["timeline_items_count"] = len(timeline)
            return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/video/analyze", response_model=VideoAnalyzeResponse)
def analyze_video(video: UploadFile = File(...)):
    started_at = time.time()
    timings: dict[str, float] = {}
    job = VIDEO_JOB_STORE.create_job()
    upload_path = job.upload_path(video.filename or "video.mp4")
    try:
        step_started = time.time()
        with upload_path.open("wb") as f:
            shutil.copyfileobj(video.file, f)
        timings["save"] = time.time() - step_started

        step_started = time.time()
        extract_audio(upload_path, job.source_audio_path)
        timings["extract"] = time.time() - step_started

        step_started = time.time()
        asr_result = ASR_PROVIDER.transcribe(job.source_audio_path)
        timings["asr"] = time.time() - step_started

        language = normalize_language_code(asr_result.language)
        if not asr_result.segments:
            raise HTTPException(status_code=400, detail="Không nhận diện được lời thoại trong video.")

        step_started = time.time()
        translated = TRANSLATOR.translate(
            [segment.source_text for segment in asr_result.segments],
            source_language=language,
        )
        timings["translate"] = time.time() - step_started

        segments = [
            segment.model_copy(update={"vi_text": vi_text})
            for segment, vi_text in zip(asr_result.segments, translated)
        ]
        job.write_transcript(language=language, segments=segments)
        step_started = time.time()
        duration = probe_duration_seconds(upload_path)
        timings["probe"] = time.time() - step_started
        elapsed = time.time() - started_at
        logger.info(
            "video analyze completed in %.3fs: save=%.3fs extract=%.3fs asr=%.3fs translate=%.3fs probe=%.3fs segments=%d lang=%s asr_model=%s",
            elapsed,
            timings.get("save", 0.0),
            timings.get("extract", 0.0),
            timings.get("asr", 0.0),
            timings.get("translate", 0.0),
            timings.get("probe", 0.0),
            len(segments),
            language,
            getattr(ASR_PROVIDER, "model_size", "unknown"),
        )
        return VideoAnalyzeResponse(
            job_id=job.job_id,
            language=language,
            language_name=display_name_for(language),
            duration_seconds=duration,
            segments=segments,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/video/render", response_model=VideoRenderResponse)
def render_video(req: VideoRenderRequest):
    started_at = time.time()
    try:
        job = VIDEO_JOB_STORE.get_job(req.job_id)
        source_video_path = _find_job_source_video(job)
        engine = get_tts(req.device)
        params = _params(req)
        sample_rate = getattr(engine, "sample_rate", 48000)

        with inference_lock:
            renderable_segments = [
                segment for segment in req.segments
                if segment.vi_text.strip()
            ]
            clean_texts = [segment.vi_text.strip() for segment in renderable_segments]
            audios, _counts = _generate_texts_for_voice(
                engine,
                clean_texts,
                voice_id=req.voice_id,
                ref_audio=None,
                params=params,
                max_chars_per_chunk=req.max_chars_per_chunk,
                batch_size=req.batch_size,
                crossfade_ms=req.crossfade_ms,
            )
            audio_by_segment = {
                segment.id: audio
                for segment, audio in zip(renderable_segments, audios)
            }

        from video_audio import build_timeline_audio, write_wav

        timeline = build_timeline_audio(
            req.segments,
            audio_by_segment,
            sample_rate=sample_rate,
            min_speed=req.timing_min_speed,
            max_speed=req.timing_max_speed,
        )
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


@app.get("/audio/{filename}")
def audio_file(filename: str):
    path = OUTPUT_DIR / filename
    if not path.exists() or path.suffix.lower() != ".wav":
        raise HTTPException(status_code=404, detail="Audio file not found")
    return FileResponse(path, media_type="audio/wav", filename=filename)


if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")


def main():
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
