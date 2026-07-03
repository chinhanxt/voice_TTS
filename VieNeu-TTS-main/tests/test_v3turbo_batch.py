from unittest.mock import patch
import unittest

import numpy as np

from vieneu.v3turbo import V3TurboVieNeuTTS


class V3TurboBatchTests(unittest.TestCase):
    def test_v3turbo_infer_batch_uses_static_batch_engine_for_pytorch_backend(self):
        tts = V3TurboVieNeuTTS.__new__(V3TurboVieNeuTTS)
        tts.backend = "pytorch"
        tts.engine = object()
        tts._batch_engine = None
        tts.sample_rate = 48000
        tts._resolve_v3_ref = lambda voice, ref_audio, ref_codes: (np.zeros((2, 16), dtype=np.int64), 17)
        tts._apply_watermark = lambda wav: wav
        tts.infer = lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("serial infer used"))

        class FakeBatchEngine:
            def __init__(self, engine):
                self.engine = engine

            def generate_batch(self, requests, **kwargs):
                self.requests = requests
                self.kwargs = kwargs
                return [np.full(3, idx + 1, dtype=np.float32) for idx, _req in enumerate(requests)]

        with patch("vieneu.v3turbo.phonemize_text_with_emotions", side_effect=lambda text: f"ph:{text}"):
            with patch("vieneu.v3turbo.V3TurboBatchEngine", FakeBatchEngine, create=True):
                wavs = tts.infer_batch(["Xin chào", "Chào bạn"], emotion="storytelling", apply_watermark=False)

        self.assertEqual(len(wavs), 2)
        self.assertTrue(np.allclose(wavs[0], np.ones(3, dtype=np.float32)))
        self.assertEqual(tts._batch_engine.requests[0]["phonemes"], "ph:Xin chào")
        self.assertEqual(tts._batch_engine.requests[0]["voice_token_id"], 17)
        self.assertEqual(tts._batch_engine.kwargs["temperature"], 0.8)

    def test_v3turbo_infer_batch_uses_static_batch_engine_for_single_text(self):
        tts = V3TurboVieNeuTTS.__new__(V3TurboVieNeuTTS)
        tts.backend = "pytorch"
        tts.engine = object()
        tts._batch_engine = None
        tts.sample_rate = 48000
        tts._resolve_v3_ref = lambda voice, ref_audio, ref_codes: (np.zeros((2, 16), dtype=np.int64), 17)
        tts._apply_watermark = lambda wav: wav
        tts.infer = lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("serial infer used"))

        class FakeBatchEngine:
            def __init__(self, engine):
                self.engine = engine

            def generate_batch(self, requests, **kwargs):
                self.requests = requests
                self.kwargs = kwargs
                return [np.ones(3, dtype=np.float32)]

        with patch("vieneu.v3turbo.phonemize_text_with_emotions", side_effect=lambda text: f"ph:{text}"):
            with patch("vieneu.v3turbo.V3TurboBatchEngine", FakeBatchEngine, create=True):
                wavs = tts.infer_batch(
                    ["Xin chào"],
                    repetition_penalty=1.0,
                    use_cudagraph=True,
                    apply_watermark=False,
                )

        self.assertEqual(len(wavs), 1)
        self.assertEqual(tts._batch_engine.kwargs["use_cudagraph"], True)


if __name__ == "__main__":
    unittest.main()
