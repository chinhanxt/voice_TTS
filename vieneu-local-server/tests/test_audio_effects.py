import unittest
from pathlib import Path
import tempfile

import numpy as np
import soundfile as sf


class AudioEffectsTest(unittest.TestCase):
    def test_effect_registry_exposes_voicebox_style_effects(self):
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
