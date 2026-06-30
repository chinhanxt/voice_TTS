import unittest


class VoiceboxCatalogTest(unittest.TestCase):
    def test_voicebox_catalog_keeps_only_vietnamese_relevant_voicebox_runtime(self):
        from voicebox_catalog import voicebox_voices

        voices = voicebox_voices()
        ids = {voice["id"] for voice in voices}

        self.assertEqual(len(voices), 1)
        self.assertIn("voicebox:chatterbox_turbo:clone", ids)

    def test_voicebox_catalog_marks_chatterbox_runtime_ready(self):
        from voicebox_catalog import voicebox_voices

        voice = next(item for item in voicebox_voices() if item["id"] == "voicebox:chatterbox_turbo:clone")

        self.assertEqual(voice["engine"], "chatterbox_turbo")
        self.assertTrue(voice["runtime_ready"])
