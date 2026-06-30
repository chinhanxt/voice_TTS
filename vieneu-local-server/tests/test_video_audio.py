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

    def test_build_timeline_stretches_short_audio_to_fill_original_slot(self):
        from video_audio import build_timeline_audio
        from video_models import VideoSegment

        segments = [
            VideoSegment(id="seg_0001", start=0.0, end=1.0, source_text="A", vi_text="Mot"),
        ]
        audio_by_segment = {"seg_0001": np.array([1, 2, 3, 4, 5], dtype=np.float32)}

        timeline = build_timeline_audio(segments, audio_by_segment, sample_rate=10)

        self.assertEqual(len(timeline), 10)
        self.assertAlmostEqual(float(timeline[0]), 1.0)
        self.assertAlmostEqual(float(timeline[-1]), 5.0)

    def test_build_timeline_compresses_long_audio_to_original_slot(self):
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

        self.assertEqual(len(timeline), 10)
        self.assertTrue(np.allclose(timeline[:5], 1.0))
        self.assertTrue(np.allclose(timeline[5:], 2.0))
