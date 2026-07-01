import unittest


class EmotionTagsTest(unittest.TestCase):
    def test_catalog_marks_vieneu_supported_tags(self):
        from emotion_tags import catalog

        tags = catalog()
        supported = {item["tag"] for item in tags if item["supported"]}

        self.assertNotIn("[natural]", supported)
        self.assertIn("[storytelling]", supported)
        self.assertIn("[cười]", supported)
        self.assertIn("[thở dài]", supported)
        self.assertIn("[hắng giọng]", supported)
        self.assertEqual(len(tags), 4)

    def test_parse_style_segments_uses_supported_line_tags(self):
        from emotion_tags import parse_style_segments

        segments = parse_style_segments(
            "Xin chào\n[storytelling] Đêm đó có tiếng gõ.\n[natural] Sáng hôm sau."
        )

        self.assertEqual(
            segments,
            [
                {"emotion": "natural", "text": "Xin chào"},
                {"emotion": "storytelling", "text": "Đêm đó có tiếng gõ."},
                {"emotion": "natural", "text": "Sáng hôm sau."},
            ],
        )

    def test_strip_unsupported_tags_keeps_unknown_tags_for_vieneu_parser(self):
        from emotion_tags import strip_unsupported_tags

        cleaned, warnings = strip_unsupported_tags("[custom] Xin chào bạn.")

        self.assertEqual(cleaned, "[custom] Xin chào bạn.")
        self.assertEqual(warnings, [])
