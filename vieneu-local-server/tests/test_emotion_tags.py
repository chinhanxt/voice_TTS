import unittest


class EmotionTagsTest(unittest.TestCase):
    def test_catalog_marks_vieneu_supported_tags(self):
        from emotion_tags import catalog

        tags = catalog()
        supported = {item["tag"] for item in tags if item["supported"]}
        future = {item["tag"] for item in tags if not item["supported"]}

        self.assertIn("[natural]", supported)
        self.assertIn("[storytelling]", supported)
        self.assertIn("[laugh]", future)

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

    def test_strip_unsupported_tags_removes_future_tags_and_reports_warnings(self):
        from emotion_tags import strip_unsupported_tags

        cleaned, warnings = strip_unsupported_tags("[laugh] Xin chào [sigh] bạn.")

        self.assertEqual(cleaned, "Xin chào bạn.")
        self.assertEqual(
            warnings,
            [
                "Tag [laugh] chưa được VieNeu hỗ trợ nên đã bỏ qua.",
                "Tag [sigh] chưa được VieNeu hỗ trợ nên đã bỏ qua.",
            ],
        )
