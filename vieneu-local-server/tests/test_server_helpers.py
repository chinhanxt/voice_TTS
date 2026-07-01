import pathlib
import sys
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class ServerHelperTests(unittest.TestCase):
    def test_normalize_voices_accepts_tuple_presets(self):
        from server import normalize_voices

        voices = normalize_voices([
            ("Ngoc Lan - nu, giong diu dang", "Ngọc Lan"),
            ("Binh An - nam, giong diem dam", "Bình An"),
        ])

        self.assertEqual(
            voices,
            [
                {"id": "Ngọc Lan", "name": "Ngoc Lan - nu, giong diu dang"},
                {"id": "Bình An", "name": "Binh An - nam, giong diem dam"},
            ],
        )

    def test_available_custom_voices_includes_adam_when_reference_exists(self):
        from unittest import mock
        import server

        with mock.patch.dict(server.os.environ, {"VIENEU_ADAM_REF_AUDIO": __file__}):
            self.assertEqual(
                server.available_custom_voices(),
                [{"id": "custom:adam", "name": "Adam"}],
            )

    def test_resolve_voice_reference_uses_adam_reference_audio(self):
        from unittest import mock
        import server

        with mock.patch.dict(server.os.environ, {"VIENEU_ADAM_REF_AUDIO": __file__}):
            preset_voice, ref_audio = server.resolve_voice_reference("custom:adam")

        self.assertIsNone(preset_voice)
        self.assertEqual(ref_audio, __file__)

    def test_resolve_voice_reference_keeps_regular_preset_voice(self):
        from server import resolve_voice_reference

        preset_voice, ref_audio = resolve_voice_reference("Ngọc Lan")

        self.assertEqual(preset_voice, "Ngọc Lan")
        self.assertIsNone(ref_audio)

    def test_make_output_filename_is_wav_and_safe(self):
        from server import make_output_filename

        filename = make_output_filename("hello/world")

        self.assertTrue(filename.endswith(".wav"))
        self.assertNotIn("/", filename)
        self.assertIn("tts_", filename)

    def test_tts_request_defaults_are_gpu_friendly(self):
        from server import TTSRequest

        req = TTSRequest(text="[cười] Xin chào")

        self.assertEqual(req.temperature, 0.8)
        self.assertEqual(req.top_k, 25)
        self.assertEqual(req.top_p, 0.95)
        self.assertEqual(req.device, "auto")
        self.assertEqual(req.batch_size, 32)
        self.assertEqual(req.max_chars_per_chunk, 800)

    def test_tts_request_accepts_very_long_text(self):
        from server import TTSRequest

        req = TTSRequest(text="Xin chào. " * 8000)

        self.assertGreater(len(req.text), 50000)

    def test_normalize_device_accepts_known_values(self):
        from server import normalize_device

        self.assertEqual(normalize_device("GPU"), "gpu")
        self.assertEqual(normalize_device(" cpu "), "cpu")
        self.assertEqual(normalize_device(None), "auto")

        with self.assertRaises(ValueError):
            normalize_device("cuda:0")

    def test_parse_conversation_script_extracts_speakers(self):
        from server import parse_conversation_script

        lines = parse_conversation_script("Lan: Xin chào\nMinh: Chào Lan\nkhông hợp lệ")

        self.assertEqual(
            lines,
            [
                {"speaker": "Lan", "text": "Xin chào"},
                {"speaker": "Minh", "text": "Chào Lan"},
            ],
        )

    def test_parse_podcast_timeline_extracts_pause_and_speech(self):
        from server import parse_podcast_timeline

        items = parse_podcast_timeline("Lan: Xin chào\n[pause:1.25]\nMinh: Chào Lan")

        self.assertEqual(items[1], {"type": "pause", "seconds": 1.25})
        self.assertEqual(items[2]["speaker"], "Minh")

    def test_conversation_voice_map_ignores_speaker_case_and_spacing(self):
        from server import SpeakerConfig, build_speaker_voice_map, voice_for_speaker

        voice_map = build_speaker_voice_map([
            SpeakerConfig(speaker="Lan", voice_id="voice-a"),
            SpeakerConfig(speaker="Minh", voice_id="voice-b"),
        ])

        self.assertEqual(voice_for_speaker(" lan ", voice_map, "fallback"), "voice-a")
        self.assertEqual(voice_for_speaker("MINH", voice_map, "fallback"), "voice-b")

    def test_parse_style_segments_uses_line_style_tags(self):
        from server import parse_style_segments

        segments = parse_style_segments(
            "Hôm nay anh làm gì?\n"
            "[storytelling] Đêm đó, cô nghe tiếng gõ cửa.\n"
            "Cô im lặng.\n"
            "[natural] Sáng hôm sau mọi thứ bình thường."
        )

        self.assertEqual(
            segments,
            [
                {"emotion": "natural", "text": "Hôm nay anh làm gì?"},
                {"emotion": "storytelling", "text": "Đêm đó, cô nghe tiếng gõ cửa.\nCô im lặng."},
                {"emotion": "natural", "text": "Sáng hôm sau mọi thứ bình thường."},
            ],
        )

    def test_strip_style_tags_prevents_style_words_from_being_spoken(self):
        from vieneu_utils.phonemize_text import strip_style_tags

        text = "[natural] xin chào\n[storytelling] Đêm đó [cười] cô quay lại."

        self.assertEqual(strip_style_tags(text), "xin chào\nĐêm đó [cười] cô quay lại.")


if __name__ == "__main__":
    unittest.main()
