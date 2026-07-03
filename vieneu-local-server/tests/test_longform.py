import unittest

import numpy as np


class LongformTest(unittest.TestCase):
    def test_split_text_uses_sentence_boundaries_for_long_text(self):
        from longform import split_text_into_natural_chunks

        chunks = split_text_into_natural_chunks(
            "Câu một rất ngắn. Câu hai cũng ngắn. Câu ba kết thúc ở đây.",
            max_chars=28,
        )

        self.assertGreater(len(chunks), 1)
        self.assertTrue(chunks[0].endswith("."))
        self.assertTrue(all(len(chunk) <= 28 for chunk in chunks))

    def test_concatenate_audio_chunks_crossfades_without_lengthening(self):
        from longform import concatenate_audio_chunks

        first = np.ones(10, dtype=np.float32)
        second = np.zeros(10, dtype=np.float32)

        joined = concatenate_audio_chunks([first, second], sample_rate=1000, crossfade_ms=5)

        self.assertEqual(len(joined), 15)
        self.assertLess(joined[8], 1.0)
        self.assertGreater(joined[8], 0.0)

    def test_parse_podcast_script_accepts_speech_and_pause_lines(self):
        from longform import parse_podcast_script

        items = parse_podcast_script("Lan: Xin chào\n[pause:1.5]\nMinh: Chào Lan")

        self.assertEqual(
            items,
            [
                {"type": "speech", "speaker": "Lan", "text": "Xin chào"},
                {"type": "pause", "seconds": 1.5},
                {"type": "speech", "speaker": "Minh", "text": "Chào Lan"},
            ],
        )

    def test_parse_podcast_script_continues_multiline_speaker_text(self):
        from longform import parse_podcast_script

        items = parse_podcast_script("Lan: Dòng một\nvẫn là lời Lan\nMinh: Câu mới")

        self.assertEqual(items[0]["text"], "Dòng một\nvẫn là lời Lan")
        self.assertEqual(items[1]["speaker"], "Minh")

    def test_split_text_by_pause_markers_accepts_inline_pause(self):
        from longform import split_text_by_pause_markers

        items = split_text_by_pause_markers("Xin chào [pause:1.2] quá đã rồi.")

        self.assertEqual(
            items,
            [
                {"type": "speech", "text": "Xin chào"},
                {"type": "pause", "seconds": 1.2},
                {"type": "speech", "text": "quá đã rồi."},
            ],
        )
