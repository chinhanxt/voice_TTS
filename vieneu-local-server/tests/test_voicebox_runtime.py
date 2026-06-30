import unittest
import tempfile
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

import numpy as np


class VoiceboxRuntimeTest(unittest.TestCase):
    def test_parse_voicebox_voice_id_extracts_engine_and_voice(self):
        from voicebox_runtime import parse_voicebox_voice_id

        parsed = parse_voicebox_voice_id("voicebox:chatterbox_turbo:clone")

        self.assertEqual(parsed["engine"], "chatterbox_turbo")
        self.assertEqual(parsed["voice"], "clone")

    def test_parse_voicebox_voice_id_rejects_regular_voice(self):
        from voicebox_runtime import parse_voicebox_voice_id

        self.assertIsNone(parse_voicebox_voice_id("Ngọc Lan"))

    def test_unknown_voicebox_engine_is_rejected(self):
        import asyncio
        from voicebox_runtime import generate_voicebox_audio

        with self.assertRaisesRegex(ValueError, "chưa hỗ trợ"):
            asyncio.run(generate_voicebox_audio("Xin chào", voice_id="voicebox:legacy:adam"))

    def test_chatterbox_text_keeps_emotion_tags_for_runtime(self):
        from server import _prepare_text_for_tts

        source = SimpleNamespace(
            voice_id="voicebox:chatterbox_turbo:clone",
        )

        clean_text, warnings = _prepare_text_for_tts("[laugh] Hello [sigh]", source)

        self.assertEqual(clean_text, "[laugh] Hello [sigh]")
        self.assertEqual(warnings, [])

    def test_chatterbox_runtime_uses_reference_audio_and_preserves_tags(self):
        from voicebox_runtime import _generate_chatterbox_turbo_sync

        class FakeModel:
            sr = 24000

            def __init__(self):
                self.calls = []

            def generate(self, text, **kwargs):
                self.calls.append((text, kwargs))
                return np.array([0.0, 0.25, -0.25], dtype=np.float32)

        fake_model = FakeModel()
        with tempfile.TemporaryDirectory() as tmpdir:
            ref_path = Path(tmpdir) / "ref.wav"
            ref_path.write_bytes(b"fake")

            with patch("voicebox_runtime._load_chatterbox_model", return_value=fake_model):
                audio, sample_rate = _generate_chatterbox_turbo_sync("[laugh] Hello", str(ref_path))

        self.assertEqual(sample_rate, 24000)
        self.assertEqual(audio.dtype, np.float32)
        self.assertEqual(fake_model.calls[0][0], "[laugh] Hello")
        self.assertEqual(fake_model.calls[0][1]["audio_prompt_path"], str(ref_path))
