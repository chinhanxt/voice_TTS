from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import numpy as np


EFFECT_REGISTRY: Dict[str, Dict[str, Any]] = {
    "gain": {
        "label": "Gain",
        "description": "Tăng hoặc giảm âm lượng.",
        "params": {
            "gain_db": {"default": 0.0, "min": -40.0, "max": 40.0, "step": 0.5},
        },
    },
    "pitch_shift": {
        "label": "Pitch Shift",
        "description": "Nâng hoặc hạ cao độ giọng.",
        "params": {
            "semitones": {"default": 0.0, "min": -12.0, "max": 12.0, "step": 0.5},
        },
    },
    "reverb": {
        "label": "Reverb",
        "description": "Tạo cảm giác vang phòng.",
        "params": {
            "room_size": {"default": 0.5, "min": 0.0, "max": 1.0, "step": 0.01},
            "damping": {"default": 0.5, "min": 0.0, "max": 1.0, "step": 0.01},
            "wet_level": {"default": 0.33, "min": 0.0, "max": 1.0, "step": 0.01},
            "dry_level": {"default": 0.4, "min": 0.0, "max": 1.0, "step": 0.01},
            "width": {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.01},
        },
    },
    "delay": {
        "label": "Delay",
        "description": "Echo lặp lại phía sau giọng.",
        "params": {
            "delay_seconds": {"default": 0.3, "min": 0.01, "max": 2.0, "step": 0.01},
            "feedback": {"default": 0.3, "min": 0.0, "max": 0.95, "step": 0.01},
            "mix": {"default": 0.3, "min": 0.0, "max": 1.0, "step": 0.01},
        },
    },
    "chorus": {
        "label": "Chorus / Flanger",
        "description": "Tạo độ dày hoặc chất robot nhẹ.",
        "params": {
            "rate_hz": {"default": 1.0, "min": 0.01, "max": 20.0, "step": 0.01},
            "depth": {"default": 0.5, "min": 0.0, "max": 1.0, "step": 0.01},
            "feedback": {"default": 0.0, "min": 0.0, "max": 0.95, "step": 0.01},
            "centre_delay_ms": {"default": 7.0, "min": 0.5, "max": 50.0, "step": 0.1},
            "mix": {"default": 0.5, "min": 0.0, "max": 1.0, "step": 0.01},
        },
    },
    "compressor": {
        "label": "Compressor",
        "description": "Làm âm lượng đều và chắc hơn.",
        "params": {
            "threshold_db": {"default": -20.0, "min": -60.0, "max": 0.0, "step": 0.5},
            "ratio": {"default": 4.0, "min": 1.0, "max": 20.0, "step": 0.1},
            "attack_ms": {"default": 10.0, "min": 0.1, "max": 100.0, "step": 0.1},
            "release_ms": {"default": 100.0, "min": 10.0, "max": 1000.0, "step": 1.0},
        },
    },
    "highpass": {
        "label": "High-Pass Filter",
        "description": "Cắt bớt âm trầm thấp.",
        "params": {
            "cutoff_frequency_hz": {"default": 80.0, "min": 20.0, "max": 8000.0, "step": 1.0},
        },
    },
    "lowpass": {
        "label": "Low-Pass Filter",
        "description": "Cắt bớt âm cao gắt.",
        "params": {
            "cutoff_frequency_hz": {"default": 8000.0, "min": 200.0, "max": 20000.0, "step": 1.0},
        },
    },
}


BUILTIN_PRESETS = {
    "clean": {"name": "Clean", "effects_chain": []},
    "radio": {
        "name": "Radio",
        "effects_chain": [
            {"type": "highpass", "enabled": True, "params": {"cutoff_frequency_hz": 300.0}},
            {"type": "lowpass", "enabled": True, "params": {"cutoff_frequency_hz": 3500.0}},
            {"type": "compressor", "enabled": True, "params": {"threshold_db": -15.0, "ratio": 6.0}},
            {"type": "gain", "enabled": True, "params": {"gain_db": 6.0}},
        ],
    },
    "deep_voice": {
        "name": "Deep Voice",
        "effects_chain": [
            {"type": "pitch_shift", "enabled": True, "params": {"semitones": -3.0}},
            {"type": "lowpass", "enabled": True, "params": {"cutoff_frequency_hz": 6000.0}},
            {"type": "compressor", "enabled": True, "params": {"threshold_db": -18.0, "ratio": 3.0}},
        ],
    },
    "echo_chamber": {
        "name": "Echo Chamber",
        "effects_chain": [
            {"type": "reverb", "enabled": True, "params": {"room_size": 0.85, "wet_level": 0.45}},
            {"type": "delay", "enabled": True, "params": {"delay_seconds": 0.25, "feedback": 0.3, "mix": 0.2}},
        ],
    },
    "robotic": {
        "name": "Robotic",
        "effects_chain": [
            {
                "type": "chorus",
                "enabled": True,
                "params": {"rate_hz": 0.2, "depth": 1.0, "feedback": 0.35, "mix": 0.5},
            },
        ],
    },
}


def get_available_effects() -> List[Dict[str, Any]]:
    return [
        {
            "type": effect_type,
            "label": info["label"],
            "description": info["description"],
            "params": info["params"],
        }
        for effect_type, info in EFFECT_REGISTRY.items()
    ]


def get_builtin_presets() -> Dict[str, Dict[str, Any]]:
    return BUILTIN_PRESETS


def chain_from_preset(preset: Optional[str]) -> list[dict]:
    if not preset:
        return []
    return [dict(item) for item in BUILTIN_PRESETS.get(preset, {}).get("effects_chain", [])]


def validate_effects_chain(effects_chain: List[Dict[str, Any]]) -> Optional[str]:
    if not isinstance(effects_chain, list):
        return "effects_chain must be a list"
    for index, effect in enumerate(effects_chain):
        if not isinstance(effect, dict):
            return f"Effect at index {index} must be a dict"
        effect_type = effect.get("type")
        if effect_type not in EFFECT_REGISTRY:
            return f"Unknown effect type '{effect_type}' at index {index}."
        params = effect.get("params", {})
        if not isinstance(params, dict):
            return f"Effect '{effect_type}' at index {index}: params must be a dict"
        for name, value in params.items():
            registry_param = EFFECT_REGISTRY[effect_type]["params"].get(name)
            if registry_param is None:
                return f"Effect '{effect_type}' at index {index}: unknown param '{name}'"
            if not isinstance(value, (int, float)):
                return f"Effect '{effect_type}' at index {index}: param '{name}' must be a number"
            if value < registry_param["min"] or value > registry_param["max"]:
                return f"Effect '{effect_type}' at index {index}: param '{name}' out of range"
    return None


def _with_defaults(effect: dict) -> dict:
    effect_type = effect["type"]
    params = {
        name: spec["default"]
        for name, spec in EFFECT_REGISTRY[effect_type]["params"].items()
    }
    params.update(effect.get("params", {}))
    return {"type": effect_type, "enabled": effect.get("enabled", True), "params": params}


def _apply_gain(audio: np.ndarray, gain_db: float) -> np.ndarray:
    return audio * math.pow(10.0, gain_db / 20.0)


def _apply_delay(audio: np.ndarray, sample_rate: int, delay_seconds: float, feedback: float, mix: float) -> np.ndarray:
    delay_samples = max(1, int(sample_rate * delay_seconds))
    out = np.array(audio, dtype=np.float32, copy=True)
    echo = np.zeros(len(out) + delay_samples, dtype=np.float32)
    echo[: len(out)] += out
    echo[delay_samples : delay_samples + len(out)] += out * feedback
    mixed = np.zeros_like(echo)
    mixed[: len(out)] += out * (1.0 - mix)
    mixed += echo * mix
    return mixed


def _apply_simple_effect(audio: np.ndarray, sample_rate: int, effect: dict) -> np.ndarray:
    params = effect["params"]
    effect_type = effect["type"]
    if effect_type == "gain":
        return _apply_gain(audio, params["gain_db"])
    if effect_type == "delay":
        return _apply_delay(audio, sample_rate, params["delay_seconds"], params["feedback"], params["mix"])
    if effect_type == "compressor":
        threshold = math.pow(10.0, params["threshold_db"] / 20.0)
        ratio = params["ratio"]
        sign = np.sign(audio)
        magnitude = np.abs(audio)
        compressed = np.where(
            magnitude > threshold,
            threshold + (magnitude - threshold) / ratio,
            magnitude,
        )
        return sign * compressed
    return audio


def _apply_with_pedalboard(audio: np.ndarray, sample_rate: int, effects_chain: List[Dict[str, Any]]) -> Optional[np.ndarray]:
    try:
        from pedalboard import (
            Chorus,
            Compressor,
            Delay,
            Gain,
            HighpassFilter,
            LowpassFilter,
            Pedalboard,
            PitchShift,
            Reverb,
        )
    except ImportError:
        return None

    classes = {
        "gain": Gain,
        "pitch_shift": PitchShift,
        "reverb": Reverb,
        "delay": Delay,
        "chorus": Chorus,
        "compressor": Compressor,
        "highpass": HighpassFilter,
        "lowpass": LowpassFilter,
    }
    plugins = []
    for raw_effect in effects_chain:
        effect = _with_defaults(raw_effect)
        if not effect["enabled"]:
            continue
        cls = classes[effect["type"]]
        plugins.append(cls(**effect["params"]))
    if not plugins:
        return audio
    return Pedalboard(plugins)(audio, sample_rate).astype(np.float32)


def apply_effects(audio, sample_rate: int, effects_chain: List[Dict[str, Any]]) -> np.ndarray:
    error = validate_effects_chain(effects_chain)
    if error:
        raise ValueError(error)
    result = np.asarray(audio, dtype=np.float32)
    pedalboard_result = _apply_with_pedalboard(result, sample_rate, effects_chain)
    if pedalboard_result is not None:
        return np.clip(pedalboard_result, -1.0, 1.0).astype(np.float32)
    for raw_effect in effects_chain:
        effect = _with_defaults(raw_effect)
        if not effect["enabled"]:
            continue
        result = _apply_simple_effect(result, sample_rate, effect).astype(np.float32)
    return np.clip(result, -1.0, 1.0).astype(np.float32)
