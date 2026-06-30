import numpy as np

from video_models import VideoSegment


def as_mono_float32(audio) -> np.ndarray:
    array = np.asarray(audio, dtype=np.float32)
    if array.ndim == 2:
        array = array.mean(axis=1)
    return array


def fit_audio_to_samples(audio, target_samples: int) -> np.ndarray:
    source = as_mono_float32(audio)
    if target_samples <= 0:
        return np.zeros(0, dtype=np.float32)
    if len(source) == target_samples:
        return source
    if len(source) == 0:
        return np.zeros(target_samples, dtype=np.float32)
    if len(source) == 1:
        return np.full(target_samples, float(source[0]), dtype=np.float32)

    source_positions = np.linspace(0.0, 1.0, num=len(source), dtype=np.float32)
    target_positions = np.linspace(0.0, 1.0, num=target_samples, dtype=np.float32)
    return np.interp(target_positions, source_positions, source).astype(np.float32)


def build_timeline_audio(
    segments: list[VideoSegment],
    audio_by_segment: dict[str, np.ndarray],
    *,
    sample_rate: int,
) -> np.ndarray:
    if not segments:
        return np.zeros(0, dtype=np.float32)

    timeline_samples = max(int(round(segment.end * sample_rate)) for segment in segments)
    timeline = np.zeros(max(0, timeline_samples), dtype=np.float32)

    for segment in segments:
        start_sample = int(round(segment.start * sample_rate))
        end_sample = int(round(segment.end * sample_rate))
        if end_sample <= start_sample:
            continue
        fitted = fit_audio_to_samples(
            audio_by_segment.get(segment.id, np.zeros(0, dtype=np.float32)),
            end_sample - start_sample,
        )
        timeline[start_sample:end_sample] += fitted[: end_sample - start_sample]

    return timeline.astype(np.float32)


def write_wav(path, audio: np.ndarray, *, sample_rate: int) -> None:
    import soundfile as sf

    sf.write(str(path), as_mono_float32(audio), sample_rate)
