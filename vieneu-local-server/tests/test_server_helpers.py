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

    def test_failed_gpu_request_keeps_existing_tts_engine_alive(self):
        from unittest import mock
        import server

        class FakeEngine:
            def __init__(self):
                self.closed = False

            def close(self):
                self.closed = True

        existing = FakeEngine()
        original_tts = server.tts
        original_active_device = server.active_device
        original_loaded_at = server.loaded_at
        try:
            server.tts = existing
            server.active_device = "auto"
            server.loaded_at = 123.0

            with mock.patch.object(
                server,
                "_assert_gpu_available",
                side_effect=RuntimeError("GPU mode requires PyTorch with CUDA installed"),
            ):
                with self.assertRaisesRegex(RuntimeError, "GPU mode requires"):
                    server.get_tts("gpu")

            self.assertIs(server.tts, existing)
            self.assertFalse(existing.closed)
            self.assertEqual(server.active_device, "auto")
            self.assertEqual(server.loaded_at, 123.0)
        finally:
            server.tts = original_tts
            server.active_device = original_active_device
            server.loaded_at = original_loaded_at

    def test_gpu_request_uses_xpu_when_cuda_is_unavailable(self):
        from types import SimpleNamespace
        from unittest import mock
        import server

        fake_torch = SimpleNamespace(
            cuda=SimpleNamespace(is_available=lambda: False),
            xpu=SimpleNamespace(is_available=lambda: True),
            backends=SimpleNamespace(mps=SimpleNamespace(is_available=lambda: False)),
        )

        with mock.patch.dict("sys.modules", {"torch": fake_torch}):
            self.assertEqual(server._device_for_vieneu("gpu"), "xpu")
            self.assertEqual(server.gpu_status()["device"], "xpu")

    def test_gpu_request_uses_mps_when_cuda_and_xpu_are_unavailable(self):
        from types import SimpleNamespace
        from unittest import mock
        import server

        fake_torch = SimpleNamespace(
            cuda=SimpleNamespace(is_available=lambda: False),
            backends=SimpleNamespace(mps=SimpleNamespace(is_available=lambda: True)),
        )

        with mock.patch.dict("sys.modules", {"torch": fake_torch}):
            self.assertEqual(server._device_for_vieneu("gpu"), "mps")
            self.assertEqual(server.gpu_status()["device"], "mps")

    def test_configure_torch_performance_enables_cuda_fast_paths(self):
        from types import SimpleNamespace
        from unittest import mock
        import server

        calls = []
        fake_torch = SimpleNamespace(
            backends=SimpleNamespace(
                cuda=SimpleNamespace(matmul=SimpleNamespace(allow_tf32=False)),
                cudnn=SimpleNamespace(allow_tf32=False, benchmark=False),
            ),
            set_float32_matmul_precision=lambda value: calls.append(value),
        )

        with mock.patch.dict("sys.modules", {"torch": fake_torch}):
            server._configure_torch_performance("cuda")

        self.assertTrue(fake_torch.backends.cuda.matmul.allow_tf32)
        self.assertTrue(fake_torch.backends.cudnn.allow_tf32)
        self.assertTrue(fake_torch.backends.cudnn.benchmark)
        self.assertEqual(calls, ["high"])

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

    def test_generate_chunks_uses_engine_batch_for_chunk_groups(self):
        from unittest import mock
        import numpy as np
        import server

        class BatchEngine:
            sample_rate = 10

            def __init__(self):
                self.infer_calls = []
                self.infer_batch_calls = []

            def infer(self, text, **_kwargs):
                self.infer_calls.append(text)
                return np.ones(2, dtype=np.float32)

            def infer_batch(self, texts, **_kwargs):
                self.infer_batch_calls.append(list(texts))
                return [np.full(2, idx + 1, dtype=np.float32) for idx, _text in enumerate(texts)]

        engine = BatchEngine()

        with mock.patch.object(server, "split_text_into_natural_chunks", return_value=["Một", "Hai", "Ba"]):
            audio, chunks_count = server._generate_chunks(
                engine,
                "Không dùng trực tiếp",
                voice_id="voice-a",
                ref_audio=None,
                params={"temperature": 0.8},
                max_chars_per_chunk=80,
                batch_size=3,
                crossfade_ms=0,
            )

        self.assertEqual(chunks_count, 3)
        self.assertEqual(engine.infer_batch_calls, [["Một", "Hai", "Ba"]])
        self.assertEqual(engine.infer_calls, [])
        self.assertGreater(len(audio), 0)

    def test_generate_chunks_uses_engine_batch_for_single_chunk_on_gpu_path(self):
        from unittest import mock
        import numpy as np
        import server

        class BatchEngine:
            sample_rate = 10
            backend = "pytorch"

            def __init__(self):
                self.infer_calls = []
                self.infer_batch_kwargs = []

            def infer(self, text, **_kwargs):
                self.infer_calls.append(text)
                return np.ones(2, dtype=np.float32)

            def infer_batch(self, texts, **kwargs):
                self.infer_batch_kwargs.append(kwargs)
                return [np.full(2, 1.0, dtype=np.float32) for _text in texts]

        engine = BatchEngine()

        with mock.patch.object(server, "split_text_into_natural_chunks", return_value=["Một"]):
            server._generate_chunks(
                engine,
                "Không dùng trực tiếp",
                voice_id="voice-a",
                ref_audio=None,
                params={"temperature": 0.8, "repetition_penalty": 1.2},
                max_chars_per_chunk=80,
                batch_size=32,
                crossfade_ms=0,
            )

        self.assertEqual(engine.infer_calls, [])
        self.assertEqual(engine.infer_batch_kwargs[0]["use_cudagraph"], False)

    def test_generate_chunks_turns_inline_pause_into_silence(self):
        import numpy as np
        import server

        class BatchEngine:
            sample_rate = 10

            def __init__(self):
                self.infer_batch_calls = []

            def infer_batch(self, texts, **_kwargs):
                self.infer_batch_calls.append(list(texts))
                return [
                    np.full(4, 0.25 if idx == 0 else 0.5, dtype=np.float32)
                    for idx, _text in enumerate(texts)
                ]

        engine = BatchEngine()

        audio, chunks_count = server._generate_chunks(
            engine,
            "Xin chào [pause:1.2] quá đã rồi.",
            voice_id="voice-a",
            ref_audio=None,
            params={"temperature": 0.8},
            max_chars_per_chunk=80,
            batch_size=32,
            crossfade_ms=0,
        )

        self.assertEqual(chunks_count, 2)
        self.assertEqual(engine.infer_batch_calls, [["Xin chào", "quá đã rồi."]])
        self.assertEqual(len(audio), 20)
        self.assertTrue(np.allclose(audio[4:16], 0.0))


if __name__ == "__main__":
    unittest.main()
