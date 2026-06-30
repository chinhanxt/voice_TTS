def _chatterbox_runtime_ready() -> bool:
    try:
        from chatterbox.tts_turbo import ChatterboxTurboTTS  # noqa: F401
    except Exception:
        return False
    return True


def voicebox_voices():
    return [
        {
            "id": "voicebox:chatterbox_turbo:clone",
            "name": "Chatterbox Turbo — clone voice, supports [laugh] [sigh]",
            "engine": "chatterbox_turbo",
            "group": "Voicebox / Chatterbox Turbo",
            "language": "en",
            "gender": "clone",
            "runtime_ready": _chatterbox_runtime_ready(),
        }
    ]
