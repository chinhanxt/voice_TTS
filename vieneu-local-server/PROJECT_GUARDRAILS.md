# Project Guardrails

This folder is a separate client/server wrapper around the original VieNeu-TTS
repository.

## Hard Rule

Do not modify the original VieNeu-TTS repository for this custom UI/server work.

Original repo:

```text
/home/chinhan/Downloads/adam/VieNeu-TTS-main
```

Custom wrapper:

```text
/home/chinhan/Downloads/adam/vieneu-local-server
```

## Architecture

- VieNeu-TTS remains the model/runtime provider.
- This project imports and calls the VieNeu SDK through the existing `uv`
  environment in `VieNeu-TTS-main`.
- All custom API routes, HTML, CSS, JavaScript, generated audio files, and future
  UI changes belong in this folder.
- If a VieNeu feature is needed, expose it through this wrapper server instead of
  editing `apps/gradio_main.py` or other original UI files.

## Allowed Changes

- Add or edit files under `vieneu-local-server/`.
- Read files from `VieNeu-TTS-main/`.
- Run commands in `VieNeu-TTS-main/` to use its `.venv` and installed package.

## Not Allowed

- Editing the original Gradio UI.
- Moving files into the VieNeu repo for this custom UI.
- Changing VieNeu model code unless explicitly requested as a separate task.
- Treating generated outputs in the original repo as part of this wrapper.

## Video Dubbing Runtime Notes

The video dubbing workflow is local-only. It requires:

- `ffmpeg` and `ffprobe` available on PATH.
- Optional Python dependencies from `vieneu-local-server/requirements-video.txt`.
- First-run model downloads for `faster-whisper` and `facebook/nllb-200-distilled-600M`.

The wrapper must keep these dependencies lazy-loaded so the existing story and
conversation TTS flows continue to work even if video dubbing dependencies have
not been installed yet.
