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

    def test_build_timeline_only_stretches_short_audio_within_natural_limit(self):
        from video_audio import build_timeline_audio
        from video_models import VideoSegment

        segments = [
            VideoSegment(id="seg_0001", start=0.0, end=1.0, source_text="A", vi_text="Mot"),
        ]
        audio_by_segment = {"seg_0001": np.ones(4, dtype=np.float32)}

        timeline = build_timeline_audio(segments, audio_by_segment, sample_rate=10)

        self.assertEqual(len(timeline), 10)
        self.assertEqual(int(np.count_nonzero(timeline)), 5)
        self.assertTrue(np.allclose(timeline[:5], 1.0))
        self.assertTrue(np.allclose(timeline[5:], 0.0))

    def test_build_timeline_only_compresses_long_audio_within_natural_limit(self):
        from video_audio import build_timeline_audio
        from video_models import VideoSegment

        segments = [
            VideoSegment(id="seg_0001", start=0.0, end=0.5, source_text="A", vi_text="Mot"),
        ]
        audio_by_segment = {"seg_0001": np.ones(10, dtype=np.float32)}

        timeline = build_timeline_audio(segments, audio_by_segment, sample_rate=10)

        self.assertEqual(len(timeline), 9)
        self.assertTrue(np.allclose(timeline, 1.0))

    def test_build_timeline_uses_segment_speed_override(self):
        from video_audio import build_timeline_audio
        from video_models import VideoSegment

        segments = [
            VideoSegment(id="seg_0001", start=0.0, end=2.0, source_text="A", vi_text="Mot", speed=2.0),
        ]
        audio_by_segment = {"seg_0001": np.ones(10, dtype=np.float32)}

        timeline = build_timeline_audio(segments, audio_by_segment, sample_rate=10)

        self.assertEqual(len(timeline), 20)
        self.assertTrue(np.allclose(timeline[:5], 1.0))
        self.assertTrue(np.allclose(timeline[5:], 0.0))

    def test_build_timeline_accepts_custom_natural_speed_limits(self):
        from video_audio import build_timeline_audio
        from video_models import VideoSegment

        segments = [
            VideoSegment(id="seg_0001", start=0.0, end=1.0, source_text="A", vi_text="Mot"),
        ]
        audio_by_segment = {"seg_0001": np.ones(4, dtype=np.float32)}

        timeline = build_timeline_audio(
            segments,
            audio_by_segment,
            sample_rate=10,
            min_speed=0.5,
            max_speed=2.0,
        )

        self.assertEqual(len(timeline), 10)
        self.assertTrue(np.allclose(timeline[:8], 1.0))
        self.assertTrue(np.allclose(timeline[8:], 0.0))
