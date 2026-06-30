import pathlib
import tempfile
import unittest
from unittest import mock

from fastapi.testclient import TestClient


class VideoRouteTests(unittest.TestCase):
    def test_video_analyze_returns_translated_segments(self):
        import server
        from video_asr import AsrResult
        from video_models import VideoSegment

        class FakeAsr:
            def transcribe(self, audio_path):
                return AsrResult(
                    language="en",
                    language_probability=0.99,
                    segments=[
                        VideoSegment(id="seg_0001", start=0.0, end=1.0, source_text="Hello", vi_text=""),
                        VideoSegment(id="seg_0002", start=1.0, end=2.0, source_text="World", vi_text=""),
                    ],
                )

        class FakeTranslator:
            def translate(self, texts, *, source_language):
                self.last_source_language = source_language
                return ["Xin chao", "The gioi"]

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(server, "VIDEO_JOB_STORE", server.JobStore(pathlib.Path(tmp))):
                with mock.patch.object(server, "extract_audio", lambda video, audio: audio.write_bytes(b"wav")):
                    with mock.patch.object(server, "probe_duration_seconds", lambda path: 2.0):
                        with mock.patch.object(server, "ASR_PROVIDER", FakeAsr()):
                            with mock.patch.object(server, "TRANSLATOR", FakeTranslator()):
                                client = TestClient(server.app)
                                response = client.post(
                                    "/video/analyze",
                                    files={"video": ("sample.mp4", b"fake video", "video/mp4")},
                                )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["language"], "en")
        self.assertEqual(payload["language_name"], "English")
        self.assertEqual(payload["duration_seconds"], 2.0)
        self.assertEqual(payload["segments"][0]["vi_text"], "Xin chao")
        self.assertEqual(payload["segments"][1]["vi_text"], "The gioi")

    def test_video_render_synthesizes_and_muxes_video(self):
        import server
        from video_models import VideoSegment

        class FakeEngine:
            sample_rate = 10

            def infer(self, text, **kwargs):
                import numpy as np

                if "Mot" in text:
                    return np.ones(5, dtype=np.float32)
                return np.ones(5, dtype=np.float32) * 2

            def save(self, audio, path):
                pass

        with tempfile.TemporaryDirectory() as tmp:
            store = server.JobStore(pathlib.Path(tmp))
            job = store.create_job()
            source_video = job.upload_path("source.mp4")
            source_video.write_bytes(b"video")
            job.write_transcript(
                language="en",
                segments=[
                    VideoSegment(id="seg_0001", start=0.0, end=1.0, source_text="One", vi_text="Mot"),
                    VideoSegment(id="seg_0002", start=1.0, end=2.0, source_text="Two", vi_text="Hai"),
                ],
            )

            def fake_mux(video_path, audio_path, output_path):
                self.assertEqual(video_path, source_video)
                self.assertTrue(audio_path.exists())
                output_path.write_bytes(b"mp4")

            with mock.patch.object(server, "VIDEO_JOB_STORE", store):
                with mock.patch.object(server, "get_tts", lambda device="auto": FakeEngine()):
                    with mock.patch.object(server, "mux_video", fake_mux):
                        with mock.patch.object(server, "probe_duration_seconds", lambda path: 2.0):
                            client = TestClient(server.app)
                            response = client.post(
                                "/video/render",
                                json={
                                    "job_id": job.job_id,
                                    "voice_id": "Ngọc Lan",
                                    "segments": [
                                        {"id": "seg_0001", "start": 0.0, "end": 1.0, "source_text": "One", "vi_text": "Mot"},
                                        {"id": "seg_0002", "start": 1.0, "end": 2.0, "source_text": "Two", "vi_text": "Hai"},
                                    ],
                                },
                            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["filename"], "dubbed.mp4")
        self.assertEqual(payload["video_url"], f"/video/{job.job_id}/dubbed.mp4")
        self.assertEqual(payload["segments_count"], 2)
