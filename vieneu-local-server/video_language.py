WHISPER_TO_NLLB = {
    "af": "afr_Latn",
    "ar": "arb_Arab",
    "de": "deu_Latn",
    "en": "eng_Latn",
    "es": "spa_Latn",
    "fr": "fra_Latn",
    "hi": "hin_Deva",
    "id": "ind_Latn",
    "it": "ita_Latn",
    "ja": "jpn_Jpan",
    "ko": "kor_Hang",
    "nl": "nld_Latn",
    "pl": "pol_Latn",
    "pt": "por_Latn",
    "ru": "rus_Cyrl",
    "th": "tha_Thai",
    "tr": "tur_Latn",
    "uk": "ukr_Cyrl",
    "vi": "vie_Latn",
    "zh": "zho_Hans",
}

LANGUAGE_NAMES = {
    "af": "Afrikaans",
    "ar": "Arabic",
    "de": "German",
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "hi": "Hindi",
    "id": "Indonesian",
    "it": "Italian",
    "ja": "Japanese",
    "ko": "Korean",
    "nl": "Dutch",
    "pl": "Polish",
    "pt": "Portuguese",
    "ru": "Russian",
    "th": "Thai",
    "tr": "Turkish",
    "uk": "Ukrainian",
    "vi": "Vietnamese",
    "zh": "Chinese",
}


def normalize_language_code(language: str | None) -> str:
    value = (language or "").strip().lower()
    if value in {"zh-cn", "zh-hans", "chinese"}:
        return "zh"
    if value in {"en-us", "en-gb", "english"}:
        return "en"
    return value.split("-", 1)[0]


def nllb_source_code_for(language: str | None) -> str | None:
    return WHISPER_TO_NLLB.get(normalize_language_code(language))


def display_name_for(language: str | None) -> str | None:
    return LANGUAGE_NAMES.get(normalize_language_code(language))
