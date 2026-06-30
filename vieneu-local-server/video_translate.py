from video_language import nllb_source_code_for


NLLB_MODEL_ID = "facebook/nllb-200-distilled-600M"
TARGET_LANGUAGE = "vie_Latn"


class UnsupportedLanguageError(RuntimeError):
    pass


class NllbTranslator:
    def __init__(self, model_id: str = NLLB_MODEL_ID, tokenizer=None, model=None):
        self.model_id = model_id
        self._tokenizer = tokenizer
        self._model = model

    @property
    def tokenizer(self):
        if self._tokenizer is None:
            from transformers import AutoTokenizer

            self._tokenizer = AutoTokenizer.from_pretrained(self.model_id)
        return self._tokenizer

    @property
    def model(self):
        if self._model is None:
            from transformers import AutoModelForSeq2SeqLM

            self._model = AutoModelForSeq2SeqLM.from_pretrained(self.model_id)
        return self._model

    def translate(self, texts: list[str], *, source_language: str) -> list[str]:
        source_code = nllb_source_code_for(source_language)
        if not source_code:
            raise UnsupportedLanguageError(
                f"Detected language '{source_language}' is not supported by the current NLLB mapping"
            )
        clean_texts = [text.strip() for text in texts]
        if not clean_texts:
            return []

        tokenizer = self.tokenizer
        tokenizer.src_lang = source_code
        inputs = tokenizer(clean_texts, return_tensors="pt", padding=True, truncation=True)
        forced_bos_token_id = tokenizer.convert_tokens_to_ids(TARGET_LANGUAGE)
        outputs = self.model.generate(**inputs, forced_bos_token_id=forced_bos_token_id)
        return [
            text.strip()
            for text in tokenizer.batch_decode(outputs, skip_special_tokens=True)
        ]
