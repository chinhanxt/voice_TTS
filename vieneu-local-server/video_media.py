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
