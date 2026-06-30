from __future__ import annotations

import asyncio
import os
from pathlib import Path
import platform
import threading
from typing import Optional

import numpy as np


CHATTERBOX_TURBO_HF_REPO = "ResembleAI/chatterbox-turbo"
_CHATTERBOX_LOAD_LOCK = threading.Lock()
_CHATTERBOX_MODEL = None


def parse_voicebox_voice_id(voice_id: Optional[str]):
    if not voice_id or not voice_id.startswith("voicebox:"):
        return None
    parts = voice_id.split(":", 2)
    if len(parts) != 3:
        raise ValueError("Voicebox voice id must look like voicebox:<engine>:<voice>")
    return {"engine": parts[1], "voice": parts[2]}


def _torch_device_for_voicebox() -> str:
    configured = os.getenv("VOICEBOX_TURBO_DEVICE", "cpu").strip().lower()
    if configured and configured != "auto":
        return configured

    import torch

    if platform.system() != "Darwin" and torch.cuda.is_available():
        return "cuda"
    if hasattr(torch, "xpu") and torch.xpu.is_available():
        return "xpu"
    return "cpu"


def _patch_chatterbox_float32(model) -> None:
    import types

    tokenizer = getattr(getattr(model, "s3gen", None), "tokenizer", None)
    if tokenizer and hasattr(tokenizer, "log_mel_spectrogram"):
        original_log_mel = tokenizer.log_mel_spectrogram.__func__

        def f32_log_mel(self_tokenizer, audio, padding=0):
            import torch

            if torch.is_tensor(audio):
                audio = audio.float()
            return original_log_mel(self_tokenizer, audio, padding)

        tokenizer.log_mel_spectrogram = types.MethodType(f32_log_mel, tokenizer)

    voice_encoder = getattr(model, "ve", None)
    if voice_encoder and hasattr(voice_encoder, "forward"):
        original_forward = voice_encoder.forward.__func__

        def f32_voice_encoder_forward(self_voice_encoder, mels):
            return original_forward(self_voice_encoder, mels.float())

        voice_encoder.forward = types.MethodType(f32_voice_encoder_forward, voice_encoder)


def _load_chatterbox_model():
    global _CHATTERBOX_MODEL
    if _CHATTERBOX_MODEL is not None:
        return _CHATTERBOX_MODEL

    with _CHATTERBOX_LOAD_LOCK:
        if _CHATTERBOX_MODEL is not None:
            return _CHATTERBOX_MODEL

        import torch
        import chatterbox.tts_turbo as chatterbox_turbo
        from chatterbox.tts_turbo import ChatterboxTurboTTS
        from huggingface_hub import snapshot_download

        device = _torch_device_for_voicebox()
        watermarker_factory = getattr(chatterbox_turbo.perth, "PerthImplicitWatermarker", None)
        if watermarker_factory is None:
            class NoopWatermarker:
                def apply_watermark(self, wav, sample_rate):
                    return wav

            chatterbox_turbo.perth.PerthImplicitWatermarker = NoopWatermarker

        local_path = snapshot_download(
            repo_id=CHATTERBOX_TURBO_HF_REPO,
            token=None,
            allow_patterns=["*.safetensors", "*.json", "*.txt", "*.pt", "*.model"],
        )

        if device == "cpu":
            original_torch_load = torch.load

            def patched_load(*args, **kwargs):
                kwargs.setdefault("map_location", "cpu")
                return original_torch_load(*args, **kwargs)

            torch.load = patched_load
            try:
                model = ChatterboxTurboTTS.from_local(local_path, device)
            finally:
                torch.load = original_torch_load
        else:
            model = ChatterboxTurboTTS.from_local(local_path, device)

        _patch_chatterbox_float32(model)
        _CHATTERBOX_MODEL = model
        return _CHATTERBOX_MODEL


def _generate_chatterbox_turbo_sync(text: str, ref_audio: str):
    ref_path = Path(ref_audio)
    if not ref_path.exists():
        raise ValueError(f"Không tìm thấy file giọng mẫu cho Chatterbox Turbo: {ref_audio}")

    model = _load_chatterbox_model()
    wav = model.generate(
        text,
        audio_prompt_path=str(ref_path),
        temperature=0.8,
        top_k=1000,
        top_p=0.95,
        repetition_penalty=1.2,
    )

    try:
        import torch
    except ImportError:
        torch = None

    if torch is not None and hasattr(torch, "Tensor") and isinstance(wav, torch.Tensor):
        audio = wav.squeeze().detach().cpu().numpy()
    else:
        audio = np.asarray(wav)

    sample_rate = getattr(model, "sr", None) or getattr(model, "sample_rate", 24000)
    return np.asarray(audio, dtype=np.float32).squeeze(), int(sample_rate)


async def generate_voicebox_audio(
    text: str,
    *,
    voice_id: str,
    ref_audio: Optional[str] = None,
    language: str = "en",
):
    parsed = parse_voicebox_voice_id(voice_id)
    if not parsed:
        raise ValueError("Not a Voicebox voice id")

    if parsed["engine"] == "chatterbox_turbo":
        if not ref_audio:
            raise ValueError("Chatterbox Turbo cần file giọng mẫu. Chọn Clone và upload audio mẫu.")
        return await asyncio.to_thread(_generate_chatterbox_turbo_sync, text, ref_audio)

    raise ValueError(f"Voicebox engine chưa hỗ trợ: {parsed['engine']}")
