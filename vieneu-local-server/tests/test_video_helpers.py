import json
import pathlib
import tempfile
import unittest


class VideoHelperTests(unittest.TestCase):
    def test_language_mapping_supports_common_whisper_codes(self):
        from video_language import nllb_source_code_for

        self.assertEqual(nllb_source_code_for("en"), "eng_Latn")
        self.assertEqual(nllb_source_code_for("ja"), "jpn_Jpan")
        self.assertEqual(nllb_source_code_for("ko"), "kor_Hang")
        self.assertEqual(nllb_source_code_for("zh"), "zho_Hans")
        self.assertEqual(nllb_source_code_for("fr"), "fra_Latn")
        self.assertEqual(nllb_source_code_for("de"), "deu_Latn")
        self.assertEqual(nllb_source_code_for("es"), "spa_Latn")
        self.assertEqual(nllb_source_code_for("th"), "tha_Thai")
        self.assertIsNone(nllb_source_code_for("xx"))

    def test_job_store_creates_safe_paths_and_persists_transcript(self):
        from video_jobs import JobStore
        from video_models import VideoSegment

        with tempfile.TemporaryDirectory() as tmp:
            store = JobStore(pathlib.Path(tmp))
            job = store.create_job()

            self.assertRegex(job.job_id, r"^[a-f0-9]{16}$")
            self.assertTrue(job.dir.exists())
            self.assertEqual(job.upload_path("clip.MP4").suffix, ".mp4")
            self.assertNotIn("..", str(job.upload_path("../clip.MP4")))

            segments = [
                VideoSegment(id="seg_0001", start=0.0, end=1.5, source_text="Hello", vi_text="Xin chao"),
                VideoSegment(id="seg_0002", start=1.5, end=3.0, source_text="World", vi_text="The gioi"),
            ]
            job.write_transcript(language="en", segments=segments)

            payload = json.loads(job.transcript_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["language"], "en")
            self.assertEqual(payload["segments"][0]["id"], "seg_0001")
            self.assertEqual(job.read_transcript()["segments"][1]["vi_text"], "The gioi")

    def test_video_segment_rejects_invalid_time_order(self):
        from pydantic import ValidationError
        from video_models import VideoSegment

        with self.assertRaises(ValidationError):
            VideoSegment(id="seg_0001", start=5.0, end=4.0, source_text="bad", vi_text="bad")

    def test_render_request_rejects_overlapping_frames(self):
        from pydantic import ValidationError
        from video_models import VideoRenderRequest

        with self.assertRaises(ValidationError):
            VideoRenderRequest(
                job_id="abc",
                segments=[
                    {"id": "seg_0001", "start": 0.0, "end": 4.11, "source_text": "A", "vi_text": "Mot"},
                    {"id": "seg_0002", "start": 4.08, "end": 8.16, "source_text": "B", "vi_text": "Hai"},
                ],
            )
