from vieneu import Vieneu


def main():
    tts = Vieneu()
    print(f"TTS class: {type(tts).__name__}")
    for attr in ("mode", "backbone_repo", "device", "engine"):
        if hasattr(tts, attr):
            print(f"{attr}: {getattr(tts, attr)}")

    voices = tts.list_preset_voices()
    with open("preset_voices.txt", "w", encoding="utf-8") as f:
        for label, voice_id in voices:
            f.write(f"{label}\t{voice_id}\n")
    print(f"Preset voices: {len(voices)}")

    text = "[cười] Xin chào, đây là bản test thử giọng nói tiếng Việt. [thở dài] Nghe thử xem chất lượng như nào nhé."
    audio = tts.infer(text)
    tts.save(audio, "test_output.wav")
    print("Saved: test_output.wav")

    if hasattr(tts, "close"):
        tts.close()


if __name__ == "__main__":
    main()
