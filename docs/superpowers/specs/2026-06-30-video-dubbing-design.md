# Video Dubbing Design

## Goal

Add a personal video dubbing workflow to the existing VieNeu local UI at
`http://127.0.0.1:8787/`. The workflow takes a foreign-language video and
exports a new video with the original audio replaced by Vietnamese speech from
VieNeu-TTS.

The first version is fully local and does not require API keys.

## Scope

The feature belongs entirely in `vieneu-local-server/`. The original
`VieNeu-TTS-main/` repository remains the model/runtime provider and is not
modified.

MVP includes:

- A new "Dich video" tab in the existing local UI.
- Video upload from the browser.
- Audio extraction with `ffmpeg`.
- Speech-to-text with `faster-whisper`.
- Source language detection from the ASR result.
- Text translation to Vietnamese with NLLB-200 distilled 600M.
- Editable Vietnamese transcript before rendering.
- Vietnamese speech generation with the existing VieNeu-TTS wrapper.
- MP4 export with the source video stream preserved and the audio stream
  replaced by generated Vietnamese speech.

MVP excludes:

- Speaker diarization.
- Per-speaker voice assignment.
- Voice cloning from the original speaker.
- Lip-sync.
- Background music or ambience preservation.
- Cloud ASR or translation providers.

## User Flow

1. User opens the local UI at `http://127.0.0.1:8787/`.
2. User switches to the "Dich video" tab.
3. User uploads a video file.
4. User chooses a VieNeu preset voice and normal synthesis settings.
5. User clicks "Phan tich".
6. The server extracts audio, transcribes it, detects the source language, and
   translates each segment to Vietnamese.
7. The UI shows the detected language, original transcript, and Vietnamese
   translation.
8. User edits the Vietnamese text if needed.
9. User clicks "Xuat video".
10. The server synthesizes Vietnamese audio and muxes a new video file.
11. The UI shows a video preview and a download link.

## Architecture

The wrapper server gains a video dubbing pipeline with clear adapters:

- `VideoTools`: wraps `ffmpeg`/`ffprobe` calls for extraction, muxing, and basic
  media metadata.
- `AsrProvider`: transcribes extracted audio with `faster-whisper`.
- `Translator`: translates source text to Vietnamese with NLLB-200 distilled
  600M.
- `TtsRenderer`: reuses existing VieNeu helpers to synthesize translated
  segments.
- `JobStore`: stores uploaded video, extracted audio, transcript JSON, generated
  WAV, and final MP4 under `vieneu-local-server/outputs/`.

The first implementation should put video dubbing helpers in small files under
`vieneu-local-server/` once they grow beyond simple route glue. Each adapter
should hide its dependency details from the API routes.

## Data Flow

Analyze request:

```text
video file
  -> save upload under outputs/jobs/<job_id>/
  -> ffmpeg extracts mono WAV
  -> faster-whisper returns language and timestamped segments
  -> NLLB translates segment text to Vietnamese
  -> server stores transcript.json
  -> response returns job_id, language, segments
```

Render request:

```text
job_id + edited Vietnamese segments + voice/settings
  -> synthesize Vietnamese audio segment by segment
  -> place generated speech on a timeline in segment order
  -> write dubbed.wav
  -> ffmpeg muxes source video stream with dubbed.wav
  -> response returns video_url and metadata
```

Segment model:

```json
{
  "id": "seg_0001",
  "start": 0.0,
  "end": 4.2,
  "source_text": "Original transcript text",
  "vi_text": "Ban dich tieng Viet"
}
```

## Timing Strategy

The MVP prioritizes understandable Vietnamese dubbing over strict lip-sync.

Rendering synthesizes translated segments in order and inserts silence based on
the original segment start times when possible. If generated Vietnamese speech is
longer than the original segment, the first version allows it to run long and
continues with the next segment after the previous audio ends. This avoids
aggressive time-stretching artifacts.

Later versions can add optional shortening, speed adjustment, or text
compression to better match segment durations.

## Local Models

ASR:

- Default: `faster-whisper`.
- Default model size: `small`.
- The UI can expose `medium` as an advanced option after the base workflow is
  stable.

Translation:

- Default: NLLB-200 distilled 600M.
- Target language is Vietnamese.
- The server maps the detected ASR language to the NLLB source language code.
- If a language cannot be mapped confidently, the analyze response fails with a
  clear message naming the detected language and explaining that the language is
  not supported by the current mapping.

TTS:

- Existing VieNeu-TTS v3 Turbo path through `get_tts()`.
- MVP supports preset voices.
- Clone mode can be added after the base video flow is stable.

## API

`POST /video/analyze`

- Multipart form upload containing `video`.
- Optional settings: ASR model size, source language override.
- Returns `job_id`, detected language, video metadata, and segments.

`POST /video/render`

- JSON body containing `job_id`, edited segments, voice ID, device, batch size,
  max chars per chunk, temperature, and synthesis parameters.
- Returns `video_url`, `filename`, duration, elapsed time, and segment count.

`GET /video/{filename}`

- Serves generated MP4 files from the wrapper output directory.

## Error Handling

The UI should surface clear failures for:

- Missing `ffmpeg` or `ffprobe`.
- Unsupported or unreadable video files.
- ASR model load/download failure.
- Empty transcript.
- Unsupported language mapping for NLLB.
- Translation failure.
- TTS failure.
- Muxing/export failure.

Long operations should set the existing busy/status UI state so users know the
app is working.

## Testing

Backend tests:

- Language code mapping for common languages.
- Segment validation and serialization.
- Filename/path safety for uploaded and generated files.
- ffmpeg command construction can be unit-tested separately from actual media
  execution.

Manual verification:

- Short English video renders to MP4 with Vietnamese audio.
- Non-English sample, such as Japanese or Korean, analyzes and translates when
  supported by the language mapping.
- Edited Vietnamese transcript is reflected in the rendered video.
- Existing story and conversation TTS flows still work.

## Implementation Defaults

- ASR model size: `small`.
- Translation model: NLLB-200 distilled 600M.
- TTS voice mode: VieNeu preset voice.
- Output format: MP4 with copied video stream and replaced audio stream.
