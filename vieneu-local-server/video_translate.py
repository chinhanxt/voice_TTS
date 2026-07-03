from video_language import nllb_source_code_for


NLLB_MODEL_ID = "facebook/nllb-200-distilled-600M"
TARGET_LANGUAGE = "vie_Latn"


class UnsupportedLanguageError(RuntimeError):
    pass


class NllbTranslator:
    def __init__(
        self,
        model_id: str = NLLB_MODEL_ID,
        device: str = "auto",
        batch_size: int = 16,
        max_new_tokens: int = 160,
        tokenizer=None,
        model=None,
    ):
        self.model_id = model_id
        self.device = device
        self.batch_size = batch_size
        self.max_new_tokens = max_new_tokens
        self._tokenizer = tokenizer
        self._model = model
        self._resolved_device: str | None = None

    def _torch(self):
        try:
            import torch

            return torch
        except Exception:
            return None

    def _resolve_device(self) -> str:
        requested = (self.device or "auto").strip().lower()
        if requested != "auto":
            return requested
        torch = self._torch()
        return "cuda" if torch is not None and torch.cuda.is_available() else "cpu"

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

            torch = self._torch()
            device = self._resolve_device()
            kwargs = {}
            if torch is not None and device == "cuda":
                kwargs["torch_dtype"] = torch.float16
            try:
                self._model = AutoModelForSeq2SeqLM.from_pretrained(self.model_id, **kwargs)
                if hasattr(self._model, "to"):
                    self._model = self._model.to(device)
                if hasattr(self._model, "eval"):
                    self._model.eval()
                self._resolved_device = device
            except Exception:
                if device != "cuda" or (self.device or "auto").strip().lower() != "auto":
                    raise
                self._model = AutoModelForSeq2SeqLM.from_pretrained(self.model_id)
                if hasattr(self._model, "eval"):
                    self._model.eval()
                self._resolved_device = "cpu"
        return self._model

    def _move_inputs_to_device(self, inputs):
        device = self._resolved_device or self._resolve_device()
        return {
            key: value.to(device) if hasattr(value, "to") else value
            for key, value in inputs.items()
        }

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
        model = self.model
        torch = self._torch()
        tokenizer.src_lang = source_code
        forced_bos_token_id = tokenizer.convert_tokens_to_ids(TARGET_LANGUAGE)
        translated = []
        batch_size = max(1, self.batch_size)
        for index in range(0, len(clean_texts), batch_size):
            batch = clean_texts[index : index + batch_size]
            inputs = tokenizer(batch, return_tensors="pt", padding=True, truncation=True)
            inputs = self._move_inputs_to_device(inputs)
            if torch is None:
                outputs = model.generate(
                    **inputs,
                    forced_bos_token_id=forced_bos_token_id,
                    num_beams=1,
                    do_sample=False,
                    max_new_tokens=self.max_new_tokens,
                )
            else:
                with torch.inference_mode():
                    outputs = model.generate(
                        **inputs,
                        forced_bos_token_id=forced_bos_token_id,
                        num_beams=1,
                        do_sample=False,
                        max_new_tokens=self.max_new_tokens,
                    )
            translated.extend(
                text.strip()
                for text in tokenizer.batch_decode(outputs, skip_special_tokens=True)
            )
        return translated
