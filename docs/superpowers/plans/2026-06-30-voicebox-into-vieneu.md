# Voicebox Into VieNeu Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bring the most useful Voicebox-style studio features into `vieneu-local-server` through FastAPI while keeping VieNeu as the main TTS engine.

**Architecture:** Do not run the full Voicebox backend beside VieNeu. Copy or adapt small, useful pieces into focused `vieneu-local-server` modules, then expose them through new FastAPI routes and simple UI panels. Treat Voicebox as a reference library, not the new owner of the app.

**Tech Stack:** FastAPI, Pydantic, NumPy, SoundFile, optional `pedalboard`, existing VieNeu-TTS, existing static HTML/CSS/JS.

---

## Current Priority

Implement these six features, but split them into two waves.

Wave 1, highest priority:

1. Voice personality
2. Emotion/style tags
3. Full visual audio post-processing effects

Wave 2, after Wave 1 feels good:

1. Built-in voice presets and saved local profiles
2. Very long text with smoother joining
3. Conversation/podcast workflow

Leave these for later:

1. MCP / agent voice
2. Global dictation
3. LLM cleanup for spoken input

---

## Source Map

Use these Voicebox files as references:

- `voicebox-main/backend/utils/chunked_tts.py`: smarter long-text splitting and crossfade joining.
- `voicebox-main/backend/utils/effects.py`: audio effects registry and built-in presets.
- `voicebox-main/backend/services/personality.py`: personality prompt pattern.
- `voicebox-main/backend/routes/stories.py`: story/podcast API shape.
- `voicebox-main/app/src/components/StoriesTab/`: UI inspiration for timeline/podcast editing.
- `voicebox-main/app/src/components/Effects/`: UI inspiration for effects controls.
- `voicebox-main/app/src/stores/effectsStore.ts`: frontend state shape for effect chains.
- `voicebox-main/app/src/components/EffectsTab/`: larger effects page inspiration.

Use these VieNeu files as the integration point:

- `vieneu-local-server/server.py`: current FastAPI app and generation flow.
- `vieneu-local-server/video_audio.py`: existing audio timeline helpers.
- `vieneu-local-server/video_jobs.py`: existing job folder pattern.
- `vieneu-local-server/video_models.py`: Pydantic request/response models.
- `vieneu-local-server/static/index.html`: main local studio UI.
- `vieneu-local-server/static/app.js`: frontend behavior.
- `vieneu-local-server/static/style.css`: frontend styling.
- `vieneu-local-server/tests/test_server_helpers.py`: helper tests.
- `vieneu-local-server/tests/test_video_audio.py`: audio behavior tests.

---

## Sprint 1: Personality + Emotion + Full Effects

This is the first implementation slice. It should make the studio feel obviously more powerful before we touch MCP, dictation, or a large podcast timeline.

### Sprint 1A: Voice Personality

**User result:** A voice can have a character. The user writes normal text, presses “Nói theo tính cách,” sees the rewritten line, then generates audio from that rewritten line.

**Backend shape:**

- Add `vieneu-local-server/personality.py`.
- Add `POST /personality/rewrite`.
- Add `POST /personality/compose`.
- Add `personality` and `personality_enabled` fields to profile/TTS flows.
- Use a provider interface so the first version can work without committing to one LLM forever.

**Provider stages:**

1. `none`: no rewrite, returns input text and a clear `rewritten=false`.
2. `openai-compatible`: calls any local OpenAI-style server configured by env.
3. `voicebox-qwen`: optional later adapter to reuse Voicebox Qwen LLM code.

**UI shape:**

- Add a “Tính cách giọng” panel near voice settings.
- Fields:
  - Profile/personality name
  - Personality prompt textarea
  - Toggle: speak with personality
  - Button: rewrite preview
  - Button: compose one fresh line
- Show both:
  - “Text gốc”
  - “Text sẽ đọc”

### Sprint 1B: Emotion / Style Tags

**User result:** The editor has a clean tag toolbar. VieNeu-supported tags work now; richer Voicebox-style tags are visible as future/engine-specific tags, so the UI is ready for another engine later.

**Backend shape:**

- Add `vieneu-local-server/emotion_tags.py`.
- Add `GET /emotion-tags`.
- Keep current working tags:
  - `[natural]`
  - `[storytelling]`
- Add catalog tags:
  - `[laugh]`
  - `[chuckle]`
  - `[gasp]`
  - `[cough]`
  - `[sigh]`
  - `[groan]`
  - `[sniff]`
  - `[shush]`
  - `[clear throat]`
- For VieNeu, route only supported style tags into the `emotion=` argument.
- Unsupported tags should not silently ruin output. The API should return warnings when tags are ignored or stripped.

**UI shape:**

- Add a tag toolbar above story and conversation textareas.
- Show supported tags as normal buttons.
- Show unsupported/future tags dimmed or labeled “engine khác.”
- Keep slash menu insertion working.
- Let the user insert tags at cursor position.

### Sprint 1C: Full Visual Audio Effects

**User result:** The app has a proper effects panel like a mini audio rack, not just a preset dropdown.

**Backend shape:**

- Add `vieneu-local-server/audio_effects.py`.
- Add `pedalboard>=0.9.0` to `vieneu-local-server/requirements-video.txt`.
- Add effects:
  - Gain
  - Pitch Shift
  - Reverb
  - Delay
  - Chorus / Flanger
  - Compressor
  - High-Pass Filter
  - Low-Pass Filter
- Add built-in presets:
  - Clean
  - Radio
  - Deep Voice
  - Echo Chamber
  - Robotic
- Add API:

```text
GET /effects
GET /effects/presets
POST /effects/preview
POST /effects/apply
```

**UI shape:**

- Add an “Hậu kỳ giọng” panel.
- Required controls:
  - Preset selector
  - Enable/disable effect toggles
  - Reorderable chain if easy; otherwise ordered list with up/down buttons
  - Sliders for every numeric parameter
  - Reset effect
  - Reset all
  - Preview current audio with effects
  - Apply effects to current output
- Effects should be visually grouped as rack modules, each module showing:
  - Effect name
  - On/off switch
  - Important sliders
  - Remove button
- Save selected effects into voice profiles once profiles are implemented.

**Important UI constraint:** This panel should be a working tool surface, not a marketing/card-heavy section. Keep it dense, readable, and close to the audio player.

---

## Phase 1: Long Text + Crossfade

**User result:** Long text sounds smoother, especially chapters, long narration, and podcast scripts.

**Files:**

- Create: `vieneu-local-server/audio_chunking.py`
- Modify: `vieneu-local-server/server.py`
- Test: `vieneu-local-server/tests/test_audio_chunking.py`

### Task 1: Add smarter chunk splitting

- [ ] Create `audio_chunking.py`.
- [ ] Port the useful idea from Voicebox: split at sentence endings first, then commas/clauses, then spaces.
- [ ] Preserve bracket tags like `[laugh]`, `[sigh]`, `[storytelling]` so chunks do not cut inside them.
- [ ] Add tests for Vietnamese punctuation: `.`, `!`, `?`, `。`, `！`, `？`.
- [ ] Run:

```bash
cd vieneu-local-server
python -m pytest tests/test_audio_chunking.py -q
```

### Task 2: Add crossfade joining

- [ ] Add `concatenate_audio_chunks(chunks, sample_rate, crossfade_ms)` to `audio_chunking.py`.
- [ ] Keep current silence-join behavior available as an option.
- [ ] Add `crossfade_ms` to `TTSRequest`, `ConversationRequest`, and `VideoRenderRequest`.
- [ ] Change `_generate_chunks()` in `server.py` to use crossfade when `crossfade_ms > 0`.
- [ ] Keep default gentle: `crossfade_ms=50`.
- [ ] Run:

```bash
cd vieneu-local-server
python -m pytest tests/test_audio_chunking.py tests/test_server_helpers.py -q
```

---

## Phase 2: Voice Preset Profiles

**User result:** The page has a nicer voice picker: built-in VieNeu voices, Adam/custom voices, and saved local profiles.

**Files:**

- Create: `vieneu-local-server/voice_profiles.py`
- Modify: `vieneu-local-server/server.py`
- Modify: `vieneu-local-server/voices/README.md`
- Test: `vieneu-local-server/tests/test_voice_profiles.py`

### Task 3: Add simple file-backed profiles

- [ ] Store profile metadata in `vieneu-local-server/voices/profiles.json`.
- [ ] Support profile fields: `id`, `name`, `kind`, `voice_id`, `ref_audio`, `personality`, `effects_preset`.
- [ ] Keep `custom:adam` working exactly as it works now.
- [ ] Add API:

```text
GET /voice-profiles
POST /voice-profiles
PUT /voice-profiles/{profile_id}
DELETE /voice-profiles/{profile_id}
```

- [ ] Add tests that a missing `profiles.json` returns built-ins instead of crashing.
- [ ] Run:

```bash
cd vieneu-local-server
python -m pytest tests/test_voice_profiles.py tests/test_server_helpers.py -q
```

### Task 4: Update UI voice picker

- [ ] Show profiles first, raw VieNeu voices second.
- [ ] Mark Adam/custom voices clearly.
- [ ] Add a small form for saving a reference audio as a profile.
- [ ] Keep the old preset/clone controls working while profiles mature.

---

## Phase 3: Emotion And Style Tags

**User result:** The user can insert expressive tags from the page and know which ones the current engine can actually use.

**Files:**

- Create: `vieneu-local-server/emotion_tags.py`
- Modify: `vieneu-local-server/server.py`
- Modify: `vieneu-local-server/static/index.html`
- Modify: `vieneu-local-server/static/app.js`
- Test: `vieneu-local-server/tests/test_emotion_tags.py`

### Task 5: Normalize tags

- [ ] Keep current VieNeu tags: `[natural]`, `[storytelling]`.
- [ ] Add a tag catalog for future engines:

```text
[laugh]
[chuckle]
[gasp]
[cough]
[sigh]
[groan]
[sniff]
[shush]
[clear throat]
```

- [ ] For VieNeu mode, pass only supported style tags into `engine.infer(..., emotion=...)`.
- [ ] For unsupported emotion tags, keep them in text only if the selected engine supports them later; otherwise strip or warn.
- [ ] Add `/emotion-tags` endpoint so UI does not hardcode everything.

### Task 6: UI tag bar

- [ ] Add a compact tag bar near story and conversation text areas.
- [ ] Show `[natural]` and `[storytelling]` as active for VieNeu.
- [ ] Show richer tags as “future/engine-specific” until Chatterbox-style engine is connected.
- [ ] Reuse current slash menu behavior from `static/tagInsertion.js`.
- [ ] Add ignored-tag warnings to the status box after generation.

---

## Phase 4: Audio Effects

**User result:** After generating, user can make the voice deeper, radio-like, echo-like, louder, cleaner, or more compressed.

**Files:**

- Create: `vieneu-local-server/audio_effects.py`
- Modify: `vieneu-local-server/requirements-video.txt`
- Modify: `vieneu-local-server/server.py`
- Modify: `vieneu-local-server/static/index.html`
- Modify: `vieneu-local-server/static/app.js`
- Test: `vieneu-local-server/tests/test_audio_effects.py`

### Task 7: Add effects backend

- [ ] Add dependency:

```text
pedalboard>=0.9.0
```

- [ ] Adapt Voicebox effects registry: gain, pitch shift, reverb, delay, chorus, compressor, highpass, lowpass.
- [ ] Add built-in presets: `clean`, `radio`, `deep_voice`, `echo`, `robotic`.
- [ ] Add API:

```text
GET /effects
GET /effects/presets
POST /effects/apply
```

- [ ] Let `/tts`, `/tts-form`, `/conversation`, and `/video/render` accept `effects_preset` or `effects_chain`.
- [ ] Apply effects after TTS and before saving.

### Task 8: Add effects UI

- [ ] Add a full visual effects rack, not just a preset dropdown.
- [ ] Add preset selector.
- [ ] Add effect modules with on/off switches.
- [ ] Add sliders for all numeric effect parameters.
- [ ] Add add/remove/reorder controls for the chain.
- [ ] Add preview/apply buttons against the current generated audio.
- [ ] Save selected effects with voice profile when profile support exists.

---

## Phase 5: Voice Personality

**User result:** A saved voice can have a “character.” User enters normal text; the page can rewrite it into that character before speaking.

**Files:**

- Create: `vieneu-local-server/personality.py`
- Modify: `vieneu-local-server/voice_profiles.py`
- Modify: `vieneu-local-server/server.py`
- Modify: `vieneu-local-server/static/index.html`
- Modify: `vieneu-local-server/static/app.js`
- Test: `vieneu-local-server/tests/test_personality.py`

### Task 9: Add personality prompt builder

- [ ] Copy the idea from Voicebox: character description + strict rewrite task.
- [ ] Start with a clean interface:

```python
class PersonalityRewriter:
    def rewrite(self, personality: str, text: str) -> str:
        ...
```

- [ ] First implementation may be a no-op when no local LLM is configured.
- [ ] Support env vars:

```text
VIENEU_PERSONALITY_PROVIDER=none|openai-compatible|voicebox-qwen
VIENEU_PERSONALITY_BASE_URL=http://127.0.0.1:...
VIENEU_PERSONALITY_MODEL=...
```

- [ ] Add API:

```text
POST /personality/rewrite
POST /personality/compose
```

### Task 10: Speak with personality

- [ ] Add `personality_enabled` to TTS/conversation requests.
- [ ] If enabled and selected profile has personality, rewrite text before TTS.
- [ ] Return both `input_text` and `spoken_text` in response, so the user can see what changed.

---

## Phase 6: Conversation / Podcast

**User result:** The current “Hội thoại” tab grows into a small podcast maker: speakers, clips, timing, preview, export.

**Files:**

- Create: `vieneu-local-server/podcast_models.py`
- Create: `vieneu-local-server/podcast_jobs.py`
- Modify: `vieneu-local-server/server.py`
- Modify: `vieneu-local-server/video_audio.py`
- Modify: `vieneu-local-server/static/index.html`
- Modify: `vieneu-local-server/static/app.js`
- Test: `vieneu-local-server/tests/test_podcast_jobs.py`

### Task 11: Save podcast projects

- [ ] Store project JSON under `outputs/podcasts/{podcast_id}/podcast.json`.
- [ ] Model a podcast as clips:

```text
speaker
voice_profile_id
text
start
end
volume
effects_preset
```

- [ ] Add API:

```text
POST /podcasts
GET /podcasts/{podcast_id}
PUT /podcasts/{podcast_id}
POST /podcasts/{podcast_id}/render
```

### Task 12: Render podcast audio

- [ ] Reuse `build_timeline_audio()` from `video_audio.py`.
- [ ] Generate each clip with the selected voice/personality/effects.
- [ ] Export one WAV.
- [ ] Later, reuse the same model for video dubbing segments.

---

## Phase 7: Later Features

Do these only after the studio pieces above feel stable:

1. MCP / agent voice:
   - Adapt `voicebox-main/backend/mcp_server/tools.py`.
   - Expose `vieneu.speak`, `vieneu.list_voices`, `vieneu.render_podcast`.

2. Global dictation:
   - Keep separate from browser UI.
   - It likely needs Tauri/Rust or OS-specific helpers.

3. Spoken-input cleanup:
   - Reuse the personality/LLM provider once it exists.
   - Apply to Whisper transcript before paste.

---

## Testing Checklist

- [ ] `python -m pytest vieneu-local-server/tests -q`
- [ ] Generate normal TTS with a preset voice.
- [ ] Generate TTS with `custom:adam`.
- [ ] Generate long text over 5,000 characters.
- [ ] Generate conversation with at least two speakers.
- [ ] Apply `radio` and `deep_voice` effects and confirm WAV is playable.
- [ ] Render one video after effects changes to confirm video dubbing still works.

---

## Build Order Recommendation

1. Phase 5: personality
2. Phase 3: emotion/style tags
3. Phase 4: full visual effects
4. Phase 2: voice profiles
5. Phase 1: long text + crossfade
6. Phase 6: podcast workflow
7. Phase 7 later features

This order matches the current product goal: make each voice feel more alive, more controllable, and more finished before expanding into agent/dictation features.
