import argparse
import os
import re
import shutil
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

import soundfile as sf
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from vieneu import Vieneu
from vieneu_utils.core_utils import join_audio_chunks, split_text_into_chunks
from video_asr import FasterWhisperAsrProvider
from video_jobs import JobStore
from video_language import display_name_for, normalize_language_code
from video_media import extract_audio, mux_video, probe_duration_seconds
from video_models import VideoAnalyzeResponse, VideoRenderRequest, VideoRenderResponse
from video_translate import NllbTranslator


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
OUTPUT_DIR = BASE_DIR / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)
VIDEO_JOB_STORE = JobStore(OUTPUT_DIR / "jobs")
ASR_PROVIDER = FasterWhisperAsrProvider(model_size=os.getenv("VIENEU_ASR_MODEL", "small"))
TRANSLATOR = NllbTranslator()

tts: Any = None
loaded_at: Optional[float] = None
active_device = "auto"
inference_lock = threading.Lock()
STYLE_TAG_RE = re.compile(r"^\s*\[(natural|storytelling)\]\s*", re.IGNORECASE)


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    voice_id: Optional[str] = None
    device: str = "auto"
    batch_size: int = Field(default=32, ge=1, le=32)
    max_chars_per_chunk: int = Field(default=256, ge=64, le=1000)
    temperature: float = Field(default=0.8, ge=0.1, le=2.0)
    top_k: int = Field(default=25, ge=1, le=200)
    top_p: float = Field(default=0.95, ge=0.05, le=1.0)
    repetition_penalty: float = Field(default=1.2, ge=0.5, le=3.0)


class SpeakerConfig(BaseModel):
    speaker: str
    voice_id: str


class ConversationRequest(BaseModel):
    script: str = Field(min_length=1, max_length=10000)
    speakers: list[SpeakerConfig] = Field(default_factory=list)
    device: str = "auto"
    batch_size: int = Field(default=32, ge=1, le=32)
    max_chars_per_chunk: int = Field(default=256, ge=64, le=1000)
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


def parse_style_segments(text: str):
    segments = []
    current_emotion = "natural"
    current_lines = []

    def flush():
        nonlocal current_lines
        segment_text = "\n".join(line for line in current_lines).strip()
        if segment_text:
            segments.append({"emotion": current_emotion, "text": segment_text})
        current_lines = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = STYLE_TAG_RE.match(line)
        if match:
            flush()
            current_emotion = match.group(1).lower()
            line = line[match.end():].strip()
            if not line:
                continue
        current_lines.append(line)

    flush()
    return segments or [{"emotion": "natural", "text": text.strip()}]


def make_output_filename(seed: str = "") -> str:
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "-", seed).strip("-").lower()[:32]
    suffix = f"_{safe}" if safe else ""
    return f"tts_{int(time.time())}_{uuid.uuid4().hex[:8]}{suffix}.wav"


def _assert_gpu_available():
    try:
        import torch

        if not torch.cuda.is_available():
            raise RuntimeError("GPU mode was requested, but torch.cuda.is_available() is False")
    except ImportError as exc:
        raise RuntimeError("GPU mode requires PyTorch with CUDA installed") from exc


def _device_for_vieneu(device: str) -> str:
    if device == "cpu":
        return "cpu"
    if device == "gpu":
        _assert_gpu_available()
    return "auto"


def get_tts(device: str = "auto"):
    global tts, loaded_at, active_device
    device = normalize_device(device)
    if tts is None or active_device != device:
        if tts is not None and hasattr(tts, "close"):
            tts.close()
        tts = Vieneu(mode="v3turbo", device=_device_for_vieneu(device))
        loaded_at = time.time()
        active_device = device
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
    return {
        "ok": True,
        "model": "VieNeu-TTS-v3-Turbo",
        "active_device": active_device,
        "engine_device": str(engine_device) if engine_device is not None else None,
        "model_loaded": tts is not None,
        "tts_class": type(tts).__name__ if tts is not None else None,
        "engine": engine.__name__ if engine else None,
        "loaded_at": loaded_at,
    }


@app.get("/voices")
def voices():
    engine = get_tts()
    return {"voices": normalize_voices(engine.list_preset_voices())}


def _params(source):
    return {
        "temperature": source.temperature,
        "top_k": source.top_k,
        "top_p": source.top_p,
        "repetition_penalty": source.repetition_penalty,
    }


def _generate_chunks(engine, text: str, *, voice_id: Optional[str], ref_audio: Optional[str], params: dict,
                     max_chars_per_chunk: int, batch_size: int):
    style_segments = parse_style_segments(text)
    wavs = []
    chunks_count = 0
    for segment in style_segments:
        chunks = split_text_into_chunks(segment["text"], max_chars=max_chars_per_chunk) or [segment["text"]]
        chunks_count += len(chunks)
        for i in range(0, len(chunks), max(1, batch_size)):
            group = chunks[i:i + max(1, batch_size)]
            for chunk in group:
                kwargs = dict(params)
                kwargs["emotion"] = segment["emotion"]
                if ref_audio:
                    kwargs["ref_audio"] = ref_audio
                elif voice_id:
                    kwargs["voice"] = voice_id
                wavs.append(engine.infer(chunk, **kwargs))
    if len(wavs) == 1:
        return wavs[0], chunks_count
    return join_audio_chunks(wavs, sr=getattr(engine, "sample_rate", 48000), silence_p=0.15), chunks_count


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
            engine = get_tts(req.device)
            audio, chunks_count = _generate_chunks(
                engine,
                req.text,
                voice_id=req.voice_id,
                ref_audio=None,
                params=_params(req),
                max_chars_per_chunk=req.max_chars_per_chunk,
                batch_size=req.batch_size,
            )
            return _save_result(engine, audio, req.voice_id or "preset", started_at, chunks_count)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/tts-form")
def synthesize_form(
    text: str = Form(...),
    voice_id: Optional[str] = Form(None),
    mode: str = Form("preset"),
    device: str = Form("auto"),
    batch_size: int = Form(32),
    max_chars_per_chunk: int = Form(256),
    temperature: float = Form(0.8),
    top_k: int = Form(25),
    top_p: float = Form(0.95),
    repetition_penalty: float = Form(1.2),
    ref_audio: Optional[UploadFile] = File(None),
):
    req = TTSRequest(
        text=text,
        voice_id=voice_id,
        device=device,
        batch_size=batch_size,
        max_chars_per_chunk=max_chars_per_chunk,
        temperature=temperature,
        top_k=top_k,
        top_p=top_p,
        repetition_penalty=repetition_penalty,
    )
    started_at = time.time()
    temp_path = None
    try:
        with inference_lock:
            engine = get_tts(req.device)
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
            audio, chunks_count = _generate_chunks(
                engine,
                req.text,
                voice_id=voice_for_preset,
                ref_audio=clone_path,
                params=_params(req),
                max_chars_per_chunk=req.max_chars_per_chunk,
                batch_size=req.batch_size,
            )
            return _save_result(engine, audio, mode, started_at, chunks_count)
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
    lines = parse_conversation_script(req.script)
    if not lines:
        raise HTTPException(status_code=400, detail="Conversation script must contain lines like 'Speaker: text'")
    voice_map = {item.speaker.strip(): item.voice_id for item in req.speakers if item.speaker.strip()}
    default_voice = req.speakers[0].voice_id if req.speakers else None
    try:
        with inference_lock:
            engine = get_tts(req.device)
            wavs = []
            chunks_total = 0
            for line in lines:
                voice_id = voice_map.get(line["speaker"], default_voice)
                audio, chunks_count = _generate_chunks(
                    engine,
                    line["text"],
                    voice_id=voice_id,
                    ref_audio=None,
                    params=_params(req),
                    max_chars_per_chunk=req.max_chars_per_chunk,
                    batch_size=req.batch_size,
                )
                chunks_total += chunks_count
                wavs.append(audio)
            joined = join_audio_chunks(wavs, sr=getattr(engine, "sample_rate", 48000), silence_p=0.25)
            result = _save_result(engine, joined, "conversation", started_at, chunks_total)
            result["turns_count"] = len(lines)
            return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/video/analyze", response_model=VideoAnalyzeResponse)
def analyze_video(video: UploadFile = File(...)):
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
