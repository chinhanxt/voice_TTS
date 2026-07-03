import unittest
from pathlib import Path
import tempfile

import numpy as np
import soundfile as sf


class AudioEffectsTest(unittest.TestCase):
    def test_effect_registry_exposes_studio_effects(self):
        from audio_effects import get_available_effects

        effect_types = {item["type"] for item in get_available_effects()}

        self.assertTrue(
            {
                "gain",
                "pitch_shift",
                "reverb",
                "delay",
                "chorus",
                "compressor",
                "highpass",
                "lowpass",
            }.issubset(effect_types)
        )

    def test_builtin_presets_include_radio_and_deep_voice(self):
        from audio_effects import get_builtin_presets

        presets = get_builtin_presets()

        self.assertIn("radio", presets)
        self.assertIn("deep_voice", presets)
        self.assertTrue(presets["radio"]["effects_chain"])

    def test_validate_effects_chain_rejects_unknown_effect(self):
        from audio_effects import validate_effects_chain

        error = validate_effects_chain([{"type": "unknown", "enabled": True, "params": {}}])

        self.assertIn("Unknown effect type", error)

    def test_apply_gain_effect_changes_audio_level(self):
        from audio_effects import apply_effects

        audio = np.array([0.25, -0.25], dtype=np.float32)

        processed = apply_effects(
            audio,
            48000,
            [{"type": "gain", "enabled": True, "params": {"gain_db": 6.0}}],
        )

        self.assertGreater(processed[0], audio[0])
        self.assertLess(processed[1], audio[1])

    def test_process_effects_file_can_create_preview_audio(self):
        import server

        with tempfile.TemporaryDirectory() as tmpdir:
            original_output_dir = server.OUTPUT_DIR
            server.OUTPUT_DIR = Path(tmpdir)
            try:
                source = server.OUTPUT_DIR / "source.wav"
                sf.write(source, np.array([0.2, -0.2, 0.1, -0.1], dtype=np.float32), 24000)
                req = server.EffectsApplyRequest(
                    filename=source.name,
                    effects_chain=[{"type": "gain", "enabled": True, "params": {"gain_db": 6.0}}],
                )

                result = server._process_effects_file(req, "effects-preview")

                processed, _sample_rate = sf.read(server.OUTPUT_DIR / result["filename"], dtype="float32")
            finally:
                server.OUTPUT_DIR = original_output_dir

        self.assertIn("effects-preview", result["filename"])
        self.assertGreater(abs(float(processed[0])), 0.2)

    def test_render_timeline_audio_uses_clip_voice_and_clip_effects(self):
        from unittest import mock
        import server

        class FakeEngine:
            sample_rate = 10

            def save(self, audio, path):
                sf.write(path, audio, self.sample_rate)

        req = server.TimelineRenderRequest(
            clips=[
                server.TimelineClipRequest(
                    id="clip-1",
                    start=0.0,
                    text="Xin chào",
                    voice_id="voice-a",
                    effects_chain=[],
                ),
                server.TimelineClipRequest(
                    id="clip-2",
                    start=0.5,
                    text="Chào bạn",
                    voice_id="voice-b",
                    effects_chain=[{"type": "gain", "enabled": True, "params": {"gain_db": 6.0}}],
                ),
            ],
            device="cpu",
        )
        calls = []

        def fake_generate(_engine, text, *, voice_id, **_kwargs):
            calls.append((text, voice_id))
            value = 0.1 if voice_id == "voice-a" else 0.2
            return np.full(5, value, dtype=np.float32), 1

        with tempfile.TemporaryDirectory() as tmpdir:
            original_output_dir = server.OUTPUT_DIR
            server.OUTPUT_DIR = Path(tmpdir)
            try:
                with mock.patch.object(server, "_generate_chunks", fake_generate):
                    result = server._render_timeline_audio(FakeEngine(), req, "timeline-test", started_at=0.0)
                mixed, _sample_rate = sf.read(server.OUTPUT_DIR / result["filename"], dtype="float32")
            finally:
                server.OUTPUT_DIR = original_output_dir

        self.assertEqual(calls, [("Xin chào", "voice-a"), ("Chào bạn", "voice-b")])
        self.assertAlmostEqual(float(mixed[0]), 0.1, places=3)
        self.assertGreater(float(mixed[5]), 0.28)

    def test_render_timeline_reuses_cached_clip_when_only_position_changes(self):
        from unittest import mock
        import server

        class FakeEngine:
            sample_rate = 10

            def save(self, audio, path):
                sf.write(path, audio, self.sample_rate)

        first = server.TimelineRenderRequest(
            clips=[server.TimelineClipRequest(id="clip-1", start=0.0, text="Xin chào", voice_id="voice-a")],
            device="cpu",
        )
        moved = server.TimelineRenderRequest(
            clips=[server.TimelineClipRequest(id="clip-1", start=1.0, text="Xin chào", voice_id="voice-a")],
            device="cpu",
        )
        calls = []

        def fake_generate(_engine, text, *, voice_id, **_kwargs):
            calls.append((text, voice_id))
            return np.full(5, 0.25, dtype=np.float32), 1

        with tempfile.TemporaryDirectory() as tmpdir:
            original_output_dir = server.OUTPUT_DIR
            server.OUTPUT_DIR = Path(tmpdir)
            server.TIMELINE_CLIP_CACHE.clear()
            try:
                with mock.patch.object(server, "_generate_chunks", fake_generate):
                    server._render_timeline_audio(FakeEngine(), first, "timeline-test", started_at=0.0)
                    result = server._render_timeline_audio(FakeEngine(), moved, "timeline-test", started_at=0.0)
                mixed, _sample_rate = sf.read(server.OUTPUT_DIR / result["filename"], dtype="float32")
            finally:
                server.TIMELINE_CLIP_CACHE.clear()
                server.OUTPUT_DIR = original_output_dir

        self.assertEqual(calls, [("Xin chào", "voice-a")])
        self.assertTrue(np.allclose(mixed[:10], 0.0))
        self.assertAlmostEqual(float(mixed[10]), 0.25, places=3)

    def test_conversation_generation_warms_timeline_clip_cache(self):
        from unittest import mock
        import server

        class FakeEngine:
            sample_rate = 10

            def save(self, audio, path):
                sf.write(path, audio, self.sample_rate)

        calls = []

        def fake_generate_many(_engine, texts, *, voice_id, **_kwargs):
            calls.extend((text, voice_id) for text in texts)
            return [
                np.full(5, 0.2 if voice_id == "voice-a" else 0.4, dtype=np.float32)
                for _text in texts
            ], [1 for _text in texts]

        conversation = server.ConversationRequest(
            script="Lan: Xin chào\nMinh: Chào bạn",
            speakers=[
                server.SpeakerConfig(speaker="Lan", voice_id="voice-a"),
                server.SpeakerConfig(speaker="Minh", voice_id="voice-b"),
            ],
            turn_silence_seconds=0,
            device="cpu",
        )
        moved = server.TimelineRenderRequest(
            clips=[
                server.TimelineClipRequest(id="clip-1", start=1.0, text="Xin chào", voice_id="voice-a"),
                server.TimelineClipRequest(id="clip-2", start=2.0, text="Chào bạn", voice_id="voice-b"),
            ],
            device="cpu",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            original_output_dir = server.OUTPUT_DIR
            server.OUTPUT_DIR = Path(tmpdir)
            server.TIMELINE_CLIP_CACHE.clear()
            try:
                with mock.patch.object(server, "get_tts", lambda _device="auto": FakeEngine()):
                    with mock.patch.object(server, "_generate_texts_for_voice", fake_generate_many):
                        server.synthesize_conversation(conversation)
                        result = server._render_timeline_audio(FakeEngine(), moved, "timeline-test", started_at=0.0)
                mixed, _sample_rate = sf.read(server.OUTPUT_DIR / result["filename"], dtype="float32")
            finally:
                server.TIMELINE_CLIP_CACHE.clear()
                server.OUTPUT_DIR = original_output_dir

        self.assertEqual(calls, [("Xin chào", "voice-a"), ("Chào bạn", "voice-b")])
        self.assertEqual(result["cache_hits"], 2)
        self.assertTrue(np.allclose(mixed[:10], 0.0))
        self.assertAlmostEqual(float(mixed[10]), 0.2, places=3)
