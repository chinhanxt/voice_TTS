import pathlib
import unittest


class VideoModelAdapterTests(unittest.TestCase):
    def test_asr_provider_normalizes_segments_from_model(self):
        from video_asr import FasterWhisperAsrProvider

        class FakeSegment:
            start = 0.2
            end = 1.7
            text = " Hello world "

        class FakeInfo:
            language = "en"
            language_probability = 0.99

        class FakeModel:
            def transcribe(self, path, **kwargs):
                self.last_args = (path, kwargs)
                return [FakeSegment()], FakeInfo()

        model = FakeModel()
        provider = FasterWhisperAsrProvider(model=model)
        result = provider.transcribe(pathlib.Path("/tmp/source.wav"))

        self.assertEqual(result.language, "en")
        self.assertEqual(result.segments[0].id, "seg_0001")
        self.assertEqual(result.segments[0].source_text, "Hello world")
        self.assertEqual(result.segments[0].start, 0.2)
        self.assertEqual(result.segments[0].end, 1.7)
        self.assertEqual(model.last_args[1]["beam_size"], 1)
        self.assertEqual(model.last_args[1]["best_of"], 1)
        self.assertFalse(model.last_args[1]["condition_on_previous_text"])

    def test_translator_uses_nllb_source_and_target_codes(self):
        from video_translate import NllbTranslator

        class FakeTokenizer:
            src_lang = None

            def __call__(self, texts, return_tensors, padding, truncation):
                self.last_texts = texts
                return {"input_ids": [[1, 2, 3]]}

            def convert_tokens_to_ids(self, token):
                self.last_forced_token = token
                return 42

            def batch_decode(self, outputs, skip_special_tokens):
                return ["Xin chao", "Tam biet"]

        class FakeModel:
            def generate(self, **kwargs):
                self.last_kwargs = kwargs
                return [[10, 20], [30, 40]]

        tokenizer = FakeTokenizer()
        model = FakeModel()
        translator = NllbTranslator(tokenizer=tokenizer, model=model)

        translated = translator.translate(["Hello", "Goodbye"], source_language="en")

        self.assertEqual(translated, ["Xin chao", "Tam biet"])
        self.assertEqual(tokenizer.src_lang, "eng_Latn")
        self.assertEqual(tokenizer.last_forced_token, "vie_Latn")
        self.assertEqual(model.last_kwargs["forced_bos_token_id"], 42)

    def test_translator_rejects_unmapped_language(self):
        from video_translate import UnsupportedLanguageError, NllbTranslator

        translator = NllbTranslator(tokenizer=object(), model=object())

        with self.assertRaises(UnsupportedLanguageError):
            translator.translate(["Hello"], source_language="xx")
