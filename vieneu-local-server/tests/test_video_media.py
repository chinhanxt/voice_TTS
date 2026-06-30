import pathlib
import unittest


class VideoMediaTests(unittest.TestCase):
    def test_extract_audio_command_uses_mono_wav_16k(self):
        from video_media import build_extract_audio_command

        cmd = build_extract_audio_command(
            pathlib.Path("/tmp/input.mp4"),
            pathlib.Path("/tmp/source.wav"),
        )

        self.assertEqual(cmd[:2], ["ffmpeg", "-y"])
        self.assertIn("-vn", cmd)
        self.assertIn("-ac", cmd)
        self.assertIn("1", cmd)
        self.assertIn("-ar", cmd)
        self.assertIn("16000", cmd)
        self.assertEqual(cmd[-1], "/tmp/source.wav")

    def test_mux_command_copies_video_and_replaces_audio(self):
        from video_media import build_mux_video_command

        cmd = build_mux_video_command(
            pathlib.Path("/tmp/input.mp4"),
            pathlib.Path("/tmp/dubbed.wav"),
            pathlib.Path("/tmp/dubbed.mp4"),
        )

        self.assertEqual(cmd[:2], ["ffmpeg", "-y"])
        self.assertIn("-map", cmd)
        self.assertIn("0:v:0", cmd)
        self.assertIn("1:a:0", cmd)
        self.assertIn("-c:v", cmd)
        self.assertIn("copy", cmd)
        self.assertIn("-c:a", cmd)
        self.assertIn("aac", cmd)
        self.assertEqual(cmd[-1], "/tmp/dubbed.mp4")

    def test_require_binary_reports_missing_binary(self):
        from video_media import MissingMediaToolError, require_binary

        with self.assertRaises(MissingMediaToolError):
            require_binary("definitely-not-a-real-ffmpeg-binary")
