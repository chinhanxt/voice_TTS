import numpy as np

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
    import soundfile as sf

    sf.write(str(path), as_mono_float32(audio), sample_rate)
