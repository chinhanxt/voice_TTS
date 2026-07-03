const statusEl = document.querySelector("#status");
const messageEl = document.querySelector("#message");
const playerEl = document.querySelector("#player");
const elapsedEl = document.querySelector("#elapsed");
const durationEl = document.querySelector("#duration");
const speedEl = document.querySelector("#speed");
const chunksEl = document.querySelector("#chunks");
const voiceEl = document.querySelector("#voice");
const reloadBtn = document.querySelector("#reloadVoices");
const generateStoryBtn = document.querySelector("#generateStory");
const generateConversationBtn = document.querySelector("#generateConversation");
const analyzeVideoBtn = document.querySelector("#analyzeVideo");
const renderVideoBtn = document.querySelector("#renderVideo");
const storyView = document.querySelector("#storyView");
const conversationView = document.querySelector("#conversationView");
const videoView = document.querySelector("#videoView");
const presetBlock = document.querySelector("#presetBlock");
const cloneBlock = document.querySelector("#cloneBlock");
const speakerRows = document.querySelector("#speakerRows");
const videoFileEl = document.querySelector("#videoFile");
const videoMetaEl = document.querySelector("#videoMeta");
const videoTranscriptPanel = document.querySelector("#videoTranscriptPanel");
const videoSegmentsEl = document.querySelector("#videoSegments");
const detectedLanguageEl = document.querySelector("#detectedLanguage");
const videoResultWrapper = document.querySelector("#videoResultWrapper");
const videoResultEl = document.querySelector("#videoResult");
const videoDownloadLink = document.querySelector("#videoDownloadLink");
const videoMinSpeedEl = document.querySelector("#videoMinSpeed");
const videoMaxSpeedEl = document.querySelector("#videoMaxSpeed");
const videoTimingWarningEl = document.querySelector("#videoTimingWarning");
const openEffectsStudioBtn = document.querySelector("#openEffectsStudioBtn");
const effectsStudioModal = document.querySelector("#effectsStudioModal");
const closeEffectsStudioBtn = document.querySelector("#closeEffectsStudioBtn");
const effectsPresetEl = document.querySelector("#effectsPreset");
const effectsRackEl = document.querySelector("#effectsRack");
const floatingEffectWindow = document.querySelector("#floatingEffectWindow");
const floatingEffectHeader = document.querySelector("#floatingEffectHeader");
const floatingEffectTitle = document.querySelector("#floatingEffectTitle");
const floatingEffectBody = document.querySelector("#floatingEffectBody");
const closeFloatingEffectBtn = document.querySelector("#closeFloatingEffectBtn");
const effectsTimelineEl = document.querySelector("#effectsTimeline");
const timelinePlayBtn = document.querySelector("#timelinePlayBtn");
const timelineClockEl = document.querySelector("#timelineClock");
const addTimelineTrackBtn = document.querySelector("#addTimelineTrackBtn");
const splitClipBtn = document.querySelector("#splitClipBtn");
const clipVoiceSelect = document.querySelector("#clipVoiceSelect");
const resetEffectsBtn = document.querySelector("#resetEffectsBtn");
const applyEffectsBtn = document.querySelector("#applyEffectsBtn");
const timelineRenderStatus = document.querySelector("#timelineRenderStatus");
const timelineRenderStatusText = document.querySelector("#timelineRenderStatusText");

// New Waveform & Custom Preset selectors
const customPresetTrigger = document.querySelector("#customPresetTrigger");
const customPresetLabel = document.querySelector("#customPresetLabel");
const customPresetMenu = document.querySelector("#customPresetMenu");
const studioWaveformCanvas = document.querySelector("#studioWaveformCanvas");
const clipTracksLayer = document.querySelector("#clipTracksLayer");
const waveformScrollContainer = document.querySelector("#waveformScrollContainer");
const waveformPlayhead = document.querySelector("#waveformPlayhead");
const waveformHoverhead = document.querySelector("#waveformHoverhead");
const waveformEmptyMessage = document.querySelector("#waveformEmptyMessage");
const timelineRuler = document.querySelector("#timelineRuler");
const timelineHeadersSidebar = document.querySelector("#timelineHeadersSidebar");
const timelineHeadersList = document.querySelector("#timelineHeadersList");

// Custom player elements
const customPlayPauseBtn = document.querySelector("#customPlayPauseBtn");
const seekBar = document.querySelector("#seekBar");
const currentTimeEl = document.querySelector("#currentTime");
const totalDurationEl = document.querySelector("#totalDuration");
const playIcon = customPlayPauseBtn.querySelector(".icon-play");
const pauseIcon = customPlayPauseBtn.querySelector(".icon-pause");
const canvas = document.querySelector("#visualizer");
const ctx = canvas.getContext("2d");
const customDownloadBtn = document.querySelector("#customDownloadBtn");
const speedBar = document.querySelector("#speedBar");
const speedValueEl = document.querySelector("#speedValue");

let voices = [];
let timerId = null;
let startedAt = 0;
let currentVideoJobId = null;
let currentVideoSegments = [];
let videoTimingHasErrors = false;
let currentAudioFilename = null;
let baseAudioFilename = null;
let baseAudioUrl = "";
let previewAudioFilename = null;
let previewAudioUrl = "";
let previewTimerId = null;
let previewRequestSerial = 0;
let timelineRenderTimerId = null;
let timelineRenderSerial = 0;
let timelineAudioDirty = false;
let timelineRenderInFlight = false;
let timelineRenderQueued = false;
let timelineRenderStatusTimer = null;
let effectsUndoStack = [];
let isRestoringEffects = false;
let effectDefinitions = [];
let effectPresets = {};
let effectsState = {};
let selectedEffectType = "";
let timelineState = null;
let initialTimelineState = null;
let timelineTrackCounter = 1;
let timelineUndoStack = [];

function updateTimelineState(newState, pushHistory = true) {
  if (!newState) return;
  if (pushHistory && timelineState) {
    timelineUndoStack.push(cloneTimelineState(timelineState));
    if (timelineUndoStack.length > 50) {
      timelineUndoStack.shift();
    }
  }
  timelineState = newState;
  if (pushHistory) {
    timelineAudioDirty = true;
    setTimelineRenderStatus("pending", "Có chỉnh sửa, chờ render");
  }
  renderClipVoiceOptions();
  syncEffectsFromSelectedClip();
  updateWaveformView();
}

function updateSelectedTimelineClip(updater) {
  if (!timelineState?.selectedClipId) return null;
  for (const track of timelineState.tracks) {
    const index = track.clips.findIndex((clip) => clip.id === timelineState.selectedClipId);
    if (index >= 0) {
      const nextClip = updater({ ...track.clips[index] });
      track.clips[index] = nextClip;
      return nextClip;
    }
  }
  return null;
}

function undoTimelineChange() {
  if (timelineUndoStack.length === 0) return;
  const previous = timelineUndoStack.pop();
  timelineState = previous;
  renderClipVoiceOptions();
  syncEffectsFromSelectedClip();
  updateWaveformView();
}

function setTimelineRenderStatus(state, text) {
  if (!timelineRenderStatus || !timelineRenderStatusText) return;
  clearTimeout(timelineRenderStatusTimer);
  timelineRenderStatus.className = `timeline-render-status ${state}`;
  timelineRenderStatusText.textContent = text;
  if (state === "done") {
    timelineRenderStatusTimer = setTimeout(() => {
      timelineRenderStatus.className = "timeline-render-status clean";
      timelineRenderStatusText.textContent = "Timeline sẵn sàng";
    }, 1800);
  }
}
let emotionTags = [
  { tag: "[storytelling]", label: "Kể chuyện", supported: true, type: "style" },
  { tag: "[cười]", label: "Cười", supported: true, type: "effect" },
  { tag: "[thở dài]", label: "Thở dài", supported: true, type: "effect" },
  { tag: "[hắng giọng]", label: "Hắng giọng", supported: true, type: "effect" },
];

// Audio context & visualization
let audioCtx = null;
let analyser = null;
let sourceNode = null;
let animationId = null;

let currentAudioBuffer = null;
let pixelsPerSecond = 80;
const audioBufferCache = new Map();

function cloneTimelineState(state) {
  return state ? JSON.parse(JSON.stringify(state)) : null;
}

async function apiJson(path, options = {}) {
  const response = await fetch(path, options);
  if (!response.ok) {
    let detail = await response.text();
    try {
      detail = JSON.parse(detail).detail || detail;
    } catch (_) {}
    throw new Error(detail || `HTTP ${response.status}`);
  }
  return response.json();
}

function selectedValue(name) {
  return document.querySelector(`input[name="${name}"]:checked`)?.value;
}

function commonSettings() {
  return {
    device: selectedValue("device"),
    batch_size: Number(document.querySelector("#batchSize").value),
    max_chars_per_chunk: Number(document.querySelector("#maxChars").value),
    crossfade_ms: Number(document.querySelector("#crossfadeMs").value),
    temperature: Number(document.querySelector("#temperature").value),
    effects_preset: effectsPresetEl?.value || "",
    effects_chain: currentEffectsChain(),
  };
}

function selectedVoiceOption() {
  return voiceEl?.options?.[voiceEl.selectedIndex] || null;
}

function setVoiceMode(mode) {
  const target = document.querySelector(`input[name="voiceMode"][value="${mode}"]`);
  if (target) {
    target.checked = true;
  }
  updateVoiceModeUi();
}

function updateVoiceModeUi() {
  const clone = selectedValue("voiceMode") === "clone";
  presetBlock.classList.remove("hidden");
  cloneBlock.classList.toggle("hidden", !clone);
}

function syncVoiceModeForSelectedVoice() {
  updateVoiceModeUi();
}

function videoTimingSettings() {
  return {
    timing_min_speed: Number(videoMinSpeedEl?.value || 0.85),
    timing_max_speed: Number(videoMaxSpeedEl?.value || 1.15),
  };
}

function refreshRenderVideoState() {
  if (renderVideoBtn) {
    renderVideoBtn.disabled = !currentVideoJobId || videoTimingHasErrors;
  }
}

function validateVideoTiming() {
  videoTimingHasErrors = false;
  let warning = "";
  for (let i = 0; i < currentVideoSegments.length; i++) {
    const segment = currentVideoSegments[i];
    const start = Number(segment.start);
    const end = Number(segment.end);
    if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start) {
      videoTimingHasErrors = true;
      warning = `Frame ${i + 1} có thời gian bắt đầu/kết thúc chưa hợp lệ.`;
      break;
    }
    if (i > 0) {
      const previousEnd = Number(currentVideoSegments[i - 1].end);
      if (Number.isFinite(previousEnd) && start < previousEnd) {
        videoTimingHasErrors = true;
        warning = `Frame ${i + 1} bắt đầu lúc ${start.toFixed(2)}s trước khi Frame ${i} kết thúc lúc ${previousEnd.toFixed(2)}s. Audio sẽ bị chồng nếu không sửa.`;
        break;
      }
    }
  }
  if (videoTimingWarningEl) {
    videoTimingWarningEl.textContent = warning;
    videoTimingWarningEl.classList.toggle("hidden", !warning);
  }
  refreshRenderVideoState();
}

function setBusy(isBusy, text) {
  generateStoryBtn.disabled = isBusy;
  generateConversationBtn.disabled = isBusy;
  if (analyzeVideoBtn) analyzeVideoBtn.disabled = isBusy;
  if (renderVideoBtn) renderVideoBtn.disabled = isBusy || !currentVideoJobId || videoTimingHasErrors;
  if (text) messageEl.textContent = text;
  if (isBusy) {
    startedAt = performance.now();
    timerId = setInterval(() => {
      const elapsed = (performance.now() - startedAt) / 1000;
      elapsedEl.textContent = `${elapsed.toFixed(1)}s`;
    }, 200);
  } else if (timerId) {
    clearInterval(timerId);
    timerId = null;
  }
}

function renderResult(result) {
  playerEl.src = `${result.audio_url}?t=${Date.now()}`;
  currentAudioFilename = result.filename || null;
  baseAudioFilename = currentAudioFilename;
  baseAudioUrl = result.audio_url || "";
  previewAudioFilename = null;
  previewAudioUrl = "";
  timelineAudioDirty = false;
  setTimelineRenderStatus("clean", "Timeline sẵn sàng");
  effectsUndoStack = [];
  // Set the playback rate based on the speed slider
  playerEl.playbackRate = parseFloat(speedBar.value);
  
  elapsedEl.textContent = typeof result.elapsed_seconds === "number" ? `${result.elapsed_seconds}s` : "--";
  durationEl.textContent = `${result.duration_seconds}s`;
  speedEl.textContent = typeof result.realtime_factor === "number" ? `${result.realtime_factor}x` : "--";
  chunksEl.textContent = `${result.chunks_count}`;
  const warnings = Array.isArray(result.warnings) && result.warnings.length
    ? ` ${result.warnings.join(" ")}`
    : "";
  messageEl.textContent = `Hoàn tất.${warnings}`;
  
  // Enable the download button
  customDownloadBtn.disabled = false;
  if (applyEffectsBtn) applyEffectsBtn.disabled = !currentAudioFilename;

  // Load and draw waveform
  loadWaveformForUrl(playerEl.src);
  initializePostTimeline(Number(result.duration_seconds) || 0);
}

function resetResult() {
  playerEl.removeAttribute("src");
  currentAudioFilename = null;
  baseAudioFilename = null;
  baseAudioUrl = "";
  previewAudioFilename = null;
  previewAudioUrl = "";
  effectsUndoStack = [];
  if (videoResultEl) videoResultEl.removeAttribute("src");
  if (videoResultWrapper) videoResultWrapper.classList.add("hidden");
  timelineState = null;
  initialTimelineState = null;
  timelineUndoStack = [];
  timelineAudioDirty = false;
  setTimelineRenderStatus("clean", "Timeline sẵn sàng");
  renderClipTimeline();
  durationEl.textContent = "--";
  speedEl.textContent = "--";
  chunksEl.textContent = "--";
  
  // Reset custom player
  seekBar.value = 0;
  seekBar.style.background = `linear-gradient(to right, #7c3aed 0%, #e9e6fa 0%)`;
  currentTimeEl.textContent = "0:00";
  totalDurationEl.textContent = "0:00";
  playIcon.classList.remove("hidden");
  pauseIcon.classList.add("hidden");
  
  // Disable the download button
  customDownloadBtn.disabled = true;
  if (applyEffectsBtn) applyEffectsBtn.disabled = true;
}

async function loadHealth() {
  const health = await apiJson("/health");
  syncDeviceOptions(health);
  const engine = health.engine_device ? `${health.engine} / ${health.engine_device}` : health.engine;
  statusEl.textContent = `${health.model} · ${engine || "chưa load"} · thiết bị ${health.active_device}`;
}

function syncDeviceOptions(health) {
  const gpuInput = document.querySelector('input[name="device"][value="gpu"]');
  const autoInput = document.querySelector('input[name="device"][value="auto"]');
  if (!gpuInput) return;
  const gpuAvailable = Boolean(health.gpu_available);
  gpuInput.disabled = !gpuAvailable;
  gpuInput.closest("label")?.classList.toggle("disabled", !gpuAvailable);
  gpuInput.closest("label")?.setAttribute("title", gpuAvailable ? "" : (health.gpu_unavailable_reason || ""));
  if (!gpuAvailable && gpuInput.checked && autoInput) {
    autoInput.checked = true;
  }
}

function insertTagInto(textarea, tag, tagType = "effect") {
  if (!textarea) return;
  const start = textarea.selectionStart;
  const end = textarea.selectionEnd;
  const before = textarea.value.slice(0, start);
  const after = textarea.value.slice(end);
  const prefix = start > 0 && !/\s$/.test(before) ? " " : "";
  const suffix = after && !/^\s/.test(after) ? " " : "";
  const insertion = `${prefix}${tag}${suffix}`;
  textarea.value = before + insertion + after;
  textarea.selectionStart = textarea.selectionEnd = start + insertion.length;
  textarea.focus();
  textarea.dispatchEvent(new Event("input"));
}

function insertToolbarTag(textarea, tag, tagType = "effect") {
  if (!textarea) return;
  if (tagType === "style") {
    const start = textarea.selectionStart;
    const text = textarea.value;
    const lineStart = text.lastIndexOf("\n", Math.max(0, start - 1)) + 1;
    const beforeLine = text.slice(0, lineStart);
    const lineAndAfter = text.slice(lineStart).replace(/^\s*\[(natural|storytelling)\]\s*/i, "");
    const prefix = `${tag} `;
    textarea.value = beforeLine + prefix + lineAndAfter;
    textarea.selectionStart = textarea.selectionEnd = lineStart + prefix.length;
    textarea.focus();
    textarea.dispatchEvent(new Event("input"));
    return;
  }
  insertTagInto(textarea, tag, tagType);
}

function setupEditorToolbars() {
  document.querySelectorAll("[data-editor-toolbar]").forEach((toolbar) => {
    const textarea = document.getElementById(toolbar.dataset.editorToolbar);
    if (!textarea) return;
    toolbar.querySelectorAll("[data-insert-tag]").forEach((button) => {
      button.addEventListener("click", () => {
        insertToolbarTag(textarea, button.dataset.insertTag, button.dataset.tagType || "effect");
      });
    });
    toolbar.querySelectorAll("[data-insert-pause]").forEach((button) => {
      button.addEventListener("click", () => {
        const input = button.parentElement?.querySelector("input");
        const seconds = Math.max(0.1, Math.min(10, Number(input?.value || 1.2)));
        const label = Number.isInteger(seconds) ? seconds.toFixed(0) : seconds.toFixed(1);
        insertTagInto(textarea, `[pause:${label}]`, "effect");
      });
    });
  });
}

function renderEmotionPopovers() {
  document.querySelectorAll(".emotion-popover").forEach((popover) => {
    const textarea = document.getElementById(popover.dataset.target);
    if (!textarea) return;
    popover.innerHTML = "";
    emotionTags.forEach((item) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = `emotion-chip-sm ${item.supported ? "" : "future"}`;
      button.dataset.tag = item.tag;
      button.textContent = item.tag;
      button.title = item.supported ? item.label : `${item.label} · chờ engine hỗ trợ`;
      button.addEventListener("click", (e) => {
        e.stopPropagation();
        insertTagInto(textarea, item.tag, item.type);
        popover.classList.add("hidden");
      });
      popover.appendChild(button);
    });
  });
}

async function loadEmotionTags() {
  const data = await apiJson("/emotion-tags");
  emotionTags = data.tags || [];
  renderEmotionPopovers();
}

function effectDefaultParams(type) {
  const def = effectDefinitions.find((item) => item.type === type);
  const params = {};
  Object.entries(def?.params || {}).forEach(([name, spec]) => {
    params[name] = spec.default;
  });
  return params;
}

function cloneEffectsChain(chain) {
  return JSON.parse(JSON.stringify(chain || []));
}

function buildDefaultEffectsState() {
  const state = {};
  effectDefinitions.forEach((effect) => {
    state[effect.type] = {
      enabled: false,
      params: effectDefaultParams(effect.type),
    };
  });
  return state;
}

function ensureEffectsState() {
  if (!effectDefinitions.length) return;
  const defaults = buildDefaultEffectsState();
  effectsState = { ...defaults, ...effectsState };
  Object.keys(effectsState).forEach((type) => {
    if (!defaults[type]) delete effectsState[type];
  });
}

function effectsChainKey(chain) {
  return JSON.stringify(cloneEffectsChain(chain));
}

function pushEffectsUndoState() {
  if (isRestoringEffects) return;
  const current = cloneEffectsChain(currentEffectsChain());
  const last = effectsUndoStack[effectsUndoStack.length - 1];
  if (!last || effectsChainKey(last) !== effectsChainKey(current)) {
    effectsUndoStack.push(current);
    if (effectsUndoStack.length > 50) effectsUndoStack.shift();
  }
}

function markEffectsDirty() {
  if (isRestoringEffects) return;
  if (effectsPresetEl) effectsPresetEl.value = "";
  if (customPresetLabel) customPresetLabel.textContent = "Custom";
  if (applyCurrentEffectsToSelectedClip()) {
    scheduleTimelineRenderPreview();
    return;
  }
  scheduleEffectsPreview();
}

function setPlayerPreviewSource(url, filename, resumeAt = 0, shouldPlay = false) {
  previewAudioUrl = url;
  previewAudioFilename = filename || null;
  playerEl.src = `${url}?t=${Date.now()}`;
  playerEl.playbackRate = parseFloat(speedBar.value);
  playerEl.addEventListener("loadedmetadata", () => {
    if (resumeAt > 0 && Number.isFinite(playerEl.duration)) {
      playerEl.currentTime = Math.min(resumeAt, Math.max(0, playerEl.duration - 0.05));
    }
    if (shouldPlay) {
      playerEl.play().catch(() => {});
    }
  }, { once: true });
  loadWaveformForUrl(playerEl.src);
}

function restoreBaseAudio({ play = false } = {}) {
  if (!baseAudioUrl) return;
  const resumeAt = playerEl.currentTime || 0;
  previewAudioFilename = null;
  previewAudioUrl = "";
  playerEl.src = `${baseAudioUrl}${baseAudioUrl.includes("?") ? "&" : "?"}t=${Date.now()}`;
  playerEl.playbackRate = parseFloat(speedBar.value);
  playerEl.addEventListener("loadedmetadata", () => {
    if (resumeAt > 0 && Number.isFinite(playerEl.duration)) {
      playerEl.currentTime = Math.min(resumeAt, Math.max(0, playerEl.duration - 0.05));
    }
    if (play) {
      playerEl.play().catch(() => {});
    }
  }, { once: true });
  loadWaveformForUrl(playerEl.src);
}

async function renderEffectsPreview({ play = false } = {}) {
  if (!baseAudioFilename || !baseAudioUrl) return;
  const chain = currentEffectsChain();
  if (!chain.length) {
    restoreBaseAudio({ play });
    messageEl.textContent = "Preview hậu kỳ: bản gốc.";
    return;
  }
  const serial = ++previewRequestSerial;
  const resumeAt = playerEl.currentTime || 0;
  const wasPlaying = !playerEl.paused;
  messageEl.textContent = "Đang render preview hậu kỳ...";
  try {
    const result = await apiJson("/effects/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        filename: baseAudioFilename,
        effects_chain: chain,
      }),
    });
    if (serial !== previewRequestSerial) return;
    setPlayerPreviewSource(result.audio_url, result.filename, resumeAt, play || wasPlaying);
    messageEl.textContent = "Preview hậu kỳ đã sẵn sàng.";
  } catch (error) {
    if (serial === previewRequestSerial) {
      messageEl.textContent = `Lỗi preview hậu kỳ: ${error.message}`;
    }
  }
}

function scheduleEffectsPreview() {
  if (!baseAudioFilename) return;
  clearTimeout(previewTimerId);
  previewTimerId = setTimeout(() => {
    renderEffectsPreview();
  }, 280);
}

async function ensureFreshEffectsPreviewBeforePlay() {
  clearTimeout(previewTimerId);
  if (timelineState && timelineClipPayloads().length) {
    if (timelineAudioDirty) {
      await renderTimelineAudio({ play: true });
    } else {
      await playerEl.play().catch(() => {});
    }
    return;
  }
  if (!currentEffectsChain().length) {
    await playerEl.play().catch(() => {});
    return;
  }
  await renderEffectsPreview({ play: true });
}

function timelineClipPayloads() {
  if (!timelineState) return [];
  return timelineState.tracks
    .flatMap((track) => track.clips || [])
    .filter((clip) => (clip.text || "").trim())
    .map((clip) => ({
      id: clip.id,
      start: Number(clip.start || 0),
      text: clip.text,
      voice_id: clip.voiceId || voiceEl?.value || "",
      effects_chain: cloneEffectsChain(clip.effects_chain || []),
    }));
}

function applyCurrentEffectsToSelectedClip() {
  const selectedClip = selectedTimelineClip();
  if (!selectedClip?.text) return false;
  const chain = cloneEffectsChain(currentEffectsChain());
  updateSelectedTimelineClip((clip) => ({ ...clip, effects_chain: chain }));
  renderClipTimeline();
  return true;
}

async function renderTimelineAudio({ play = false, commit = false } = {}) {
  const clips = timelineClipPayloads();
  if (!clips.length) return null;
  if (timelineRenderInFlight) {
    timelineRenderQueued = true;
    setTimelineRenderStatus("pending", "Đang xếp render cuối");
    return null;
  }
  timelineRenderInFlight = true;
  setTimelineRenderStatus("rendering", "Đang render timeline...");
  const serial = ++timelineRenderSerial;
  clearTimeout(timelineRenderTimerId);
  const resumeAt = playerEl.currentTime || 0;
  const wasPlaying = !playerEl.paused;
  const settings = commonSettings();
  messageEl.textContent = "Đang render lại timeline theo clip...";
  try {
    const result = await apiJson("/timeline/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        clips,
        device: settings.device,
        batch_size: settings.batch_size,
        max_chars_per_chunk: settings.max_chars_per_chunk,
        crossfade_ms: settings.crossfade_ms,
        temperature: settings.temperature,
      }),
    });
    if (serial !== timelineRenderSerial) return null;
    timelineAudioDirty = false;
    if (commit) {
      currentAudioFilename = result.filename || currentAudioFilename;
      baseAudioFilename = currentAudioFilename;
      baseAudioUrl = result.audio_url || baseAudioUrl;
      previewAudioFilename = null;
      previewAudioUrl = "";
    }
    setPlayerPreviewSource(result.audio_url, result.filename, resumeAt, play || wasPlaying);
    elapsedEl.textContent = typeof result.elapsed_seconds === "number" ? `${result.elapsed_seconds}s` : elapsedEl.textContent;
    durationEl.textContent = `${result.duration_seconds}s`;
    chunksEl.textContent = `${result.chunks_count}`;
    const cacheText = result.cache_hits ? `, cache ${result.cache_hits}/${clips.length}` : "";
    setTimelineRenderStatus("done", `Render xong ${result.clips_count || clips.length} clip${cacheText}`);
    messageEl.textContent = `Đã render ${result.clips_count || clips.length} clip riêng.`;
    return result;
  } finally {
    timelineRenderInFlight = false;
    if (timelineRenderQueued || timelineAudioDirty) {
      timelineRenderQueued = false;
      scheduleTimelineRenderPreview();
    }
  }
}

function scheduleTimelineRenderPreview() {
  if (!timelineClipPayloads().length) return;
  timelineAudioDirty = true;
  setTimelineRenderStatus("pending", "Đang chờ render");
  clearTimeout(timelineRenderTimerId);
  if (timelineRenderInFlight) {
    timelineRenderQueued = true;
    setTimelineRenderStatus("pending", "Đang xếp render cuối");
    return;
  }
  timelineRenderTimerId = setTimeout(() => {
    renderTimelineAudio().catch((error) => {
      timelineRenderInFlight = false;
      setTimelineRenderStatus("error", "Render lỗi");
      messageEl.textContent = `Lỗi render timeline: ${error.message}`;
    });
  }, 800);
}

function setEffectsChain(chain = [], options = {}) {
  effectsState = buildDefaultEffectsState();
  chain.forEach((effect) => {
    if (!effectsState[effect.type]) return;
    effectsState[effect.type] = {
      enabled: Boolean(effect.enabled),
      params: { ...effectDefaultParams(effect.type), ...(effect.params || {}) },
    };
  });
  selectedEffectType = chain.find((effect) => effect.enabled)?.type || selectedEffectType || effectDefinitions[0]?.type || "";
  renderEffectsRack();
  if (options.preview !== false) {
    scheduleEffectsPreview();
  }
}

function currentEffectsChain() {
  ensureEffectsState();
  return effectDefinitions
    .map((effect) => {
      const state = effectsState[effect.type] || { enabled: false, params: effectDefaultParams(effect.type) };
      return { type: effect.type, enabled: Boolean(state.enabled), params: state.params };
    })
    .filter((item) => item.enabled);
}

// Waveform Processing & Visualization
async function getAudioBuffer(url) {
  if (audioBufferCache.has(url)) {
    return audioBufferCache.get(url);
  }
  try {
    const response = await fetch(url);
    const arrayBuffer = await response.arrayBuffer();
    const tempCtx = new (window.AudioContext || window.webkitAudioContext)();
    const audioBuffer = await tempCtx.decodeAudioData(arrayBuffer);
    await tempCtx.close();
    audioBufferCache.set(url, audioBuffer);
    return audioBuffer;
  } catch (err) {
    console.error("Error decoding audio buffer:", err);
    return null;
  }
}

async function loadWaveformForUrl(url) {
  if (waveformEmptyMessage) {
    waveformEmptyMessage.classList.remove("hidden");
    waveformEmptyMessage.querySelector("span").textContent = "Đang phân tích âm thanh...";
  }
  currentAudioBuffer = await getAudioBuffer(url);
  if (currentAudioBuffer) {
    updateWaveformView();
  } else {
    if (waveformEmptyMessage) {
      waveformEmptyMessage.classList.remove("hidden");
      waveformEmptyMessage.querySelector("span").textContent = "Không load được file âm thanh.";
    }
  }
}

function drawRoundedRect(ctx, x, y, width, height, radius) {
  ctx.beginPath();
  ctx.moveTo(x + radius, y);
  ctx.lineTo(x + width - radius, y);
  ctx.quadraticCurveTo(x + width, y, x + width, y + radius);
  ctx.lineTo(x + width, y + height - radius);
  ctx.quadraticCurveTo(x + width, y + height, x + width - radius, y + height);
  ctx.lineTo(x + radius, y + height);
  ctx.quadraticCurveTo(x, y + height, x, y + height - radius);
  ctx.lineTo(x, y + radius);
  ctx.quadraticCurveTo(x, y, x + radius, y);
  ctx.closePath();
  ctx.fill();
}

function drawStudioWaveform(ctx, width, height) {
  if (!currentAudioBuffer) return;
  
  ctx.fillStyle = "#0b0a0f";
  ctx.fillRect(0, 0, width, height);
  
  // Subtle vertical grid lines every second
  ctx.strokeStyle = "rgba(255, 255, 255, 0.04)";
  ctx.lineWidth = 1;
  const duration = currentAudioBuffer.duration;
  for (let s = 0; s < duration; s++) {
    const gridX = s * pixelsPerSecond;
    ctx.beginPath();
    ctx.moveTo(gridX, 0);
    ctx.lineTo(gridX, height);
    ctx.stroke();
  }
}

function drawClipWaveform(canvas, startSec, endSec, width, height) {
  if (!currentAudioBuffer || !canvas) return;
  const dpr = window.devicePixelRatio || 1;
  
  canvas.width = width * dpr;
  canvas.height = height * dpr;
  canvas.style.width = `${width}px`;
  canvas.style.height = `${height}px`;
  
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  
  ctx.clearRect(0, 0, width, height);
  
  const sampleRate = currentAudioBuffer.sampleRate;
  const channelData = currentAudioBuffer.getChannelData(0);
  const totalSamples = channelData.length;
  
  const startSample = Math.max(0, Math.floor(startSec * sampleRate));
  const endSample = Math.min(totalSamples, Math.floor(endSec * sampleRate));
  const clipSamples = endSample - startSample;
  
  if (clipSamples <= 0) return;
  
  const centerY = height / 2;
  const barWidth = 1.5;
  const barGap = 1.5;
  const step = Math.max(1, Math.floor((clipSamples / width) * (barWidth + barGap)));
  
  ctx.fillStyle = "rgba(255, 255, 255, 0.55)";
  
  for (let x = 0; x < width; x += (barWidth + barGap)) {
    const relativeSampleIndex = Math.floor((x / width) * clipSamples);
    const sampleIndex = startSample + relativeSampleIndex;
    
    let maxVal = 0;
    for (let i = 0; i < step && (sampleIndex + i) < totalSamples; i++) {
      const val = Math.abs(channelData[sampleIndex + i]);
      if (val > maxVal) maxVal = val;
    }
    
    const peakHeight = Math.max(2, maxVal * (height - 8));
    const barX = x;
    const barY = centerY - peakHeight / 2;
    drawRoundedRect(ctx, barX, barY, barWidth, peakHeight, 0.7);
  }
}

function renderRuler(duration) {
  if (!timelineRuler) return;
  timelineRuler.innerHTML = "";
  
  let labelInterval = 5;
  let tickInterval = 1;
  
  if (pixelsPerSecond >= 150) {
    labelInterval = 1;
    tickInterval = 0.2;
  } else if (pixelsPerSecond >= 80) {
    labelInterval = 2;
    tickInterval = 0.5;
  } else if (pixelsPerSecond < 40) {
    labelInterval = 10;
    tickInterval = 2;
  }
  
  for (let t = 0; t <= duration; t += tickInterval) {
    const isMajor = (Math.round(t * 10) % Math.round(labelInterval * 10) === 0);
    const x = t * pixelsPerSecond;
    
    const tick = document.createElement("div");
    tick.className = `ruler-tick ${isMajor ? 'major' : ''}`;
    tick.style.left = `${x}px`;
    timelineRuler.appendChild(tick);
    
    if (isMajor) {
      const label = document.createElement("div");
      label.className = "ruler-label";
      label.style.left = `${x}px`;
      label.textContent = formatTimeMillisecond(t);
      timelineRuler.appendChild(label);
    }
  }
}

function currentEditorMode() {
  if (document.body.classList.contains("mode-conversation")) return "conversation";
  if (document.body.classList.contains("mode-video")) return "video";
  return "story";
}

function selectedVoiceName(voiceId) {
  const voice = voices.find((item) => item.id === voiceId);
  return voice?.name || voiceId || "Giọng hiện tại";
}

function speakerKey(value) {
  return (value || "").trim().replace(/\s+/g, " ").toLocaleLowerCase("vi-VN");
}

function conversationSpeakerVoices() {
  return [...document.querySelectorAll(".speaker-row")].map((row) => ({
    name: row.querySelector(".speaker-name")?.value?.trim() || "Speaker",
    voiceId: row.querySelector(".speaker-voice")?.value || voiceEl?.value || "",
  }));
}

function buildConversationClipTimeline(duration) {
  const lines = document.querySelector("#conversationText").value
    .split(/\n+/)
    .map((line) => line.trim())
    .filter((line) => /^[^:]{1,40}:\s+/.test(line));
  if (!lines.length) return window.TimelineEditor.createTimeline({ duration, voiceId: voiceEl?.value || "" });
  const speakerVoiceMap = new Map(conversationSpeakerVoices().map((item) => [speakerKey(item.name), item.voiceId]));
  const speakerNames = [...new Set(lines.map((line) => line.split(":")[0].trim()))];
  const tracks = speakerNames.map((name, index) => ({
    id: `track-${index + 1}`,
    name,
    clips: [],
  }));
  const step = duration / lines.length;
  let clipCounter = 1;
  lines.forEach((line, index) => {
    const [rawSpeaker, ...textParts] = line.split(":");
    const speaker = rawSpeaker.trim();
    const text = textParts.join(":").trim();
    const track = tracks.find((item) => item.name === speaker);
    const start = Math.round(index * step * 1000) / 1000;
    const end = Math.round((index === lines.length - 1 ? duration : (index + 1) * step) * 1000) / 1000;
    track.clips.push({
      id: `clip-${clipCounter++}`,
      start,
      end,
      sourceStart: start,
      voiceId: speakerVoiceMap.get(speakerKey(speaker)) || voiceEl?.value || "",
      label: speaker,
      text,
      effects_chain: [],
    });
  });
  timelineTrackCounter = tracks.length;
  return { selectedClipId: "clip-1", tracks };
}

function buildVideoClipTimeline(duration) {
  const segments = currentVideoSegments.filter((segment) => Number.isFinite(segment.start) && Number.isFinite(segment.end));
  if (!segments.length) return window.TimelineEditor.createTimeline({ duration, voiceId: voiceEl?.value || "" });
  return {
    selectedClipId: "clip-1",
    tracks: [
      {
        id: "track-1",
        name: selectedVoiceName(voiceEl?.value),
        clips: segments.map((segment, index) => ({
          id: `clip-${index + 1}`,
          start: Math.max(0, segment.start),
          end: Math.max(segment.start, segment.end),
          sourceStart: Math.max(0, segment.start),
          voiceId: voiceEl?.value || "",
          label: `Frame ${index + 1}`,
        })),
      },
    ],
  };
}

function initializePostTimeline(duration) {
  const mode = currentEditorMode();
  let initialTimeline;
  if (mode === "conversation") {
    initialTimeline = buildConversationClipTimeline(duration);
  } else if (mode === "video") {
    initialTimeline = buildVideoClipTimeline(duration);
  } else {
    initialTimeline = window.TimelineEditor.createTimeline({
      duration,
      voiceId: voiceEl?.value || "",
      label: "Story",
    });
    if (initialTimeline.tracks[0]?.clips[0]) {
      initialTimeline.tracks[0].clips[0].text = document.querySelector("#storyText")?.value || "";
      initialTimeline.tracks[0].clips[0].effects_chain = [];
    }
  }
  timelineUndoStack = [];
  initialTimelineState = cloneTimelineState(initialTimeline);
  timelineTrackCounter = initialTimeline.tracks.length;
  updateTimelineState(initialTimeline, false);
}

function selectedTimelineClip() {
  if (!timelineState) return null;
  for (const track of timelineState.tracks) {
    const clip = track.clips.find((item) => item.id === timelineState.selectedClipId);
    if (clip) return clip;
  }
  return null;
}

function syncEffectsFromSelectedClip() {
  const clip = selectedTimelineClip();
  if (clip?.text) {
    setEffectsChain(clip.effects_chain || [], { preview: false });
  }
}

function selectTimelineClip(clipId, { render = true } = {}) {
  if (!timelineState) return;
  timelineState.selectedClipId = clipId;
  renderClipVoiceOptions();
  syncEffectsFromSelectedClip();
  if (render) renderClipTimeline();
}

function renderClipVoiceOptions() {
  if (!clipVoiceSelect) return;
  const selectedClip = selectedTimelineClip();
  clipVoiceSelect.innerHTML = `<option value="">Đổi giọng clip</option>`;
  voices.forEach((voice) => {
    const option = document.createElement("option");
    option.value = voice.id;
    option.textContent = voice.name;
    clipVoiceSelect.appendChild(option);
  });
  clipVoiceSelect.disabled = !selectedClip;
  if (selectedClip?.voiceId) clipVoiceSelect.value = selectedClip.voiceId;
}

function getSnappedPosition(newStart, duration, currentClipId) {
  const snapThreshold = 0.12; // seconds
  let snappedStart = newStart;
  let showSnap = false;
  let snapTime = null;
  
  // Snap to integer seconds
  const roundedSec = Math.round(newStart);
  if (Math.abs(newStart - roundedSec) < snapThreshold) {
    snappedStart = roundedSec;
    showSnap = true;
    snapTime = roundedSec;
  }
  
  const roundedEndSec = Math.round(newStart + duration);
  if (!showSnap && Math.abs((newStart + duration) - roundedEndSec) < snapThreshold) {
    snappedStart = roundedEndSec - duration;
    showSnap = true;
    snapTime = roundedEndSec;
  }
  
  // Snap to playhead
  if (playerEl && !showSnap) {
    const playheadTime = playerEl.currentTime || 0;
    if (Math.abs(newStart - playheadTime) < snapThreshold) {
      snappedStart = playheadTime;
      showSnap = true;
      snapTime = playheadTime;
    } else if (Math.abs((newStart + duration) - playheadTime) < snapThreshold) {
      snappedStart = playheadTime - duration;
      showSnap = true;
      snapTime = playheadTime;
    }
  }
  
  // Snap to other clips
  if (!showSnap && timelineState) {
    for (const track of timelineState.tracks) {
      for (const otherClip of track.clips) {
        if (otherClip.id === currentClipId) continue;
        // Snap start to other clip's end
        if (Math.abs(newStart - otherClip.end) < snapThreshold) {
          snappedStart = otherClip.end;
          showSnap = true;
          snapTime = otherClip.end;
          break;
        }
        // Snap end to other clip's start
        if (Math.abs((newStart + duration) - otherClip.start) < snapThreshold) {
          snappedStart = otherClip.start - duration;
          showSnap = true;
          snapTime = otherClip.start;
          break;
        }
      }
      if (showSnap) break;
    }
  }
  
  return { start: snappedStart, showSnap, snapTime };
}

function renderClipTimeline() {
  if (!clipTracksLayer) return;
  clipTracksLayer.innerHTML = "";
  if (timelineHeadersList) timelineHeadersList.innerHTML = "";
  
  if (!timelineState || !currentAudioBuffer) {
    clipTracksLayer.classList.add("hidden");
    if (timelineHeadersSidebar) timelineHeadersSidebar.classList.add("hidden");
    return;
  }
  clipTracksLayer.classList.remove("hidden");
  if (timelineHeadersSidebar) timelineHeadersSidebar.classList.remove("hidden");
  
  // Track selection fade logic
  const activeTrackId = timelineState.tracks.find(t => t.clips.some(c => c.id === timelineState.selectedClipId))?.id || null;
  if (activeTrackId) {
    clipTracksLayer.classList.add("has-selection");
    if (timelineHeadersList) timelineHeadersList.classList.add("has-selection");
  } else {
    clipTracksLayer.classList.remove("has-selection");
    if (timelineHeadersList) timelineHeadersList.classList.remove("has-selection");
  }
  
  const width = Math.max((currentAudioBuffer.duration || 0) * pixelsPerSecond, waveformScrollContainer?.clientWidth || 0);
  const trackHeight = 58;
  const height = Math.max(trackHeight, timelineState.tracks.length * trackHeight);
  clipTracksLayer.style.width = `${width}px`;
  clipTracksLayer.style.height = `${height}px`;
  
  // Clear any old drop handlers
  clipTracksLayer.ondragover = null;
  clipTracksLayer.ondrop = null;
  
  // Ensure snap line exists
  let snapLine = document.getElementById("timelineSnapLine");
  if (!snapLine) {
    snapLine = document.createElement("div");
    snapLine.id = "timelineSnapLine";
    snapLine.style.position = "absolute";
    snapLine.style.top = "0";
    snapLine.style.bottom = "0";
    snapLine.style.width = "1.5px";
    snapLine.style.background = "#db2777";
    snapLine.style.boxShadow = "0 0 8px #db2777";
    snapLine.style.zIndex = "20";
    snapLine.style.pointerEvents = "none";
    snapLine.style.display = "none";
    clipTracksLayer.appendChild(snapLine);
  }
  
  timelineState.tracks.forEach((track, trackIndex) => {
    const isRowActive = activeTrackId === track.id;
    const row = document.createElement("div");
    row.className = `clip-track-row ${isRowActive ? "active-track" : ""}`;
    row.dataset.trackId = track.id;
    row.style.top = `${trackIndex * trackHeight}px`;
    row.style.height = `${trackHeight}px`;
    clipTracksLayer.appendChild(row);
    
    // Add track cell in sidebar
    if (timelineHeadersList) {
      const headerCell = document.createElement("div");
      headerCell.className = `track-header-cell ${isRowActive ? "active-track" : ""}`;
      headerCell.style.height = `${trackHeight}px`;
      headerCell.innerHTML = `
        <span>${track.name}</span>
        ${timelineState.tracks.length > 1 ? `<button class="delete-track-btn" title="Xóa track này" type="button">&times;</button>` : ''}
      `;
      timelineHeadersList.appendChild(headerCell);
      
      const delBtn = headerCell.querySelector(".delete-track-btn");
      if (delBtn) {
        delBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          const next = JSON.parse(JSON.stringify(timelineState));
          const tIndex = next.tracks.findIndex(t => t.id === track.id);
          if (tIndex >= 0) {
            next.tracks.splice(tIndex, 1);
            const remainingClips = next.tracks.flatMap(t => t.clips);
            if (!remainingClips.some(c => c.id === next.selectedClipId)) {
              next.selectedClipId = remainingClips.length > 0 ? remainingClips[0].id : null;
            }
            updateTimelineState(next);
          }
        });
      }
    }
    
    track.clips.forEach((clip) => {
      const item = document.createElement("button");
      item.type = "button";
      item.draggable = false;
      item.className = `timeline-clip ${clip.id === timelineState.selectedClipId ? "selected" : ""}`;
      item.dataset.clipId = clip.id;
      item.style.left = `${clip.start * pixelsPerSecond}px`;
      const clipWidth = Math.max(36, (clip.end - clip.start) * pixelsPerSecond);
      item.style.width = `${clipWidth}px`;
      item.style.top = `${trackIndex * trackHeight + 10}px`;
      
      // Dynamic speaker-specific colors
      if (typeof getAvatarGradient === "function") {
        item.style.background = getAvatarGradient(clip.label || track.name);
      }
      
      item.innerHTML = `
        <canvas class="clip-waveform-canvas"></canvas>
        <div class="clip-text-overlay">
          <span>${clip.label || "Clip"}</span>
          <small>${selectedVoiceName(clip.voiceId)}</small>
        </div>
      `;
      
      item.addEventListener("click", () => {
        if (timelineState.selectedClipId !== clip.id) {
          selectTimelineClip(clip.id);
        }
      });
      
      // Pointer drag interaction
      item.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        event.preventDefault();
        item.setPointerCapture(event.pointerId);
        
        if (timelineState.selectedClipId !== clip.id) {
          selectTimelineClip(clip.id, { render: false });
          document.querySelectorAll(".timeline-clip").forEach(c => c.classList.remove("selected"));
          item.classList.add("selected");
        }
        
        const startX = event.clientX;
        const startY = event.clientY;
        const clipStartVal = clip.start;
        const clipDuration = clip.end - clip.start;
        const initialTrackIndex = trackIndex;
        
        let currentTrackIndex = trackIndex;
        let finalStart = clip.start;
        let targetTrackId = track.id;
        
        const clipTracksRect = clipTracksLayer.getBoundingClientRect();
        item.classList.add("dragging");
        
        const onPointerMove = (moveEvent) => {
          const deltaX = (moveEvent.clientX - startX) / pixelsPerSecond;
          let newStart = Math.max(0, clipStartVal + deltaX);
          
          const snapResult = getSnappedPosition(newStart, clipDuration, clip.id);
          newStart = snapResult.start;
          
          const sLine = document.getElementById("timelineSnapLine");
          if (snapResult.showSnap && sLine) {
            sLine.style.left = `${snapResult.snapTime * pixelsPerSecond}px`;
            sLine.style.display = "block";
          } else if (sLine) {
            sLine.style.display = "none";
          }
          
          finalStart = newStart;
          
          const relativeY = moveEvent.clientY - clipTracksRect.top;
          let trackIdx = Math.floor(relativeY / trackHeight);
          
          if (trackIdx >= timelineState.tracks.length) {
            const nextState = window.TimelineEditor.addTrack(timelineState, { name: `Track ${timelineState.tracks.length + 1}` });
            timelineState = nextState;
            updateWaveformView();
          }
          
          trackIdx = Math.min(timelineState.tracks.length - 1, Math.max(0, trackIdx));
          currentTrackIndex = trackIdx;
          targetTrackId = timelineState.tracks[trackIdx].id;
          
          item.style.left = `${newStart * pixelsPerSecond}px`;
          item.style.top = `${trackIdx * trackHeight + 10}px`;
        };
        
        const onPointerUp = (upEvent) => {
          item.releasePointerCapture(event.pointerId);
          item.classList.remove("dragging");
          const sLine = document.getElementById("timelineSnapLine");
          if (sLine) sLine.style.display = "none";
          
          item.removeEventListener("pointermove", onPointerMove);
          item.removeEventListener("pointerup", onPointerUp);
          
          if (finalStart !== clipStartVal || currentTrackIndex !== initialTrackIndex) {
            const nextState = window.TimelineEditor.moveClip(timelineState, clip.id, targetTrackId, finalStart);
            updateTimelineState(nextState);
          } else {
            renderClipTimeline();
          }
        };
        
        item.addEventListener("pointermove", onPointerMove);
        item.addEventListener("pointerup", onPointerUp);
      });
      
      clipTracksLayer.appendChild(item);
      
      const clipCanvas = item.querySelector(".clip-waveform-canvas");
      if (clipCanvas) {
        drawClipWaveform(clipCanvas, clip.start, clip.end, clipWidth, 38);
      }
    });
  });
}

function formatTimeMillisecond(secs) {
  const m = Math.floor(secs / 60);
  const s = Math.floor(secs % 60);
  const ms = Math.floor((secs % 1) * 10);
  return `${m}:${s < 10 ? '0' : ''}${s}.${ms}`;
}

function updateWaveformView() {
  if (!currentAudioBuffer) {
    if (waveformEmptyMessage) waveformEmptyMessage.classList.remove("hidden");
    if (waveformScrollContainer) waveformScrollContainer.classList.add("hidden");
    return;
  }
  if (waveformEmptyMessage) waveformEmptyMessage.classList.add("hidden");
  if (waveformScrollContainer) waveformScrollContainer.classList.remove("hidden");

  const duration = currentAudioBuffer.duration;
  const canvasWidth = duration * pixelsPerSecond;
  const dpr = window.devicePixelRatio || 1;
  const trackCount = Math.max(1, timelineState?.tracks?.length || 1);
  const rectHeight = Math.max(280, trackCount * 58);
  if (effectsTimelineEl) effectsTimelineEl.style.minHeight = `${rectHeight}px`;
  if (waveformScrollContainer) waveformScrollContainer.style.height = `${rectHeight}px`;
  
  studioWaveformCanvas.style.width = `${canvasWidth}px`;
  studioWaveformCanvas.style.height = `${rectHeight}px`;
  studioWaveformCanvas.width = canvasWidth * dpr;
  studioWaveformCanvas.height = rectHeight * dpr;
  
  const ctx = studioWaveformCanvas.getContext("2d");
  ctx.scale(dpr, dpr);
  
  drawStudioWaveform(ctx, canvasWidth, rectHeight);
  renderRuler(duration);
  renderClipTimeline();
  updatePlayheadPosition();
}

function updatePlayheadPosition() {
  if (!currentAudioBuffer || !playerEl || !waveformPlayhead) return;
  const duration = currentAudioBuffer.duration;
  const currentTime = playerEl.currentTime || 0;
  const leftPx = currentTime * pixelsPerSecond;
  waveformPlayhead.style.left = `${leftPx}px`;
  
  if (timelineClockEl) {
    timelineClockEl.textContent = `${formatTime(currentTime)} / ${formatTime(duration)}`;
  }
}

function renderEffectsTimeline() {
  // timeline lanes are removed, no-op or custom timeline markers update
}

// Custom Preset select dropdown
function renderCustomPresetsMenu() {
  if (!customPresetMenu) return;
  customPresetMenu.innerHTML = "";
  
  const cleanItem = document.createElement("div");
  cleanItem.className = "custom-preset-item selected";
  cleanItem.dataset.value = "";
  cleanItem.innerHTML = `
    <span class="preset-name">Clean</span>
    <span class="preset-desc">Giọng mộc, không sử dụng hiệu ứng</span>
  `;
  customPresetMenu.appendChild(cleanItem);
  
  const presetDescriptions = {
    radio: "Giọng phát thanh radio cổ điển, cắt dải tần cực trầm/bổng",
    deep_voice: "Tông giọng trầm ấm, tăng độ ấm áp và uy lực",
    echo_chamber: "Vang phòng lớn như nhà thờ hoặc hang động rộng",
    robotic: "Giọng nói robot cơ khí kỹ thuật số dày đặc"
  };
  
  Object.entries(effectPresets).forEach(([id, preset]) => {
    if (id === "clean") return;
    const item = document.createElement("div");
    item.className = "custom-preset-item";
    item.dataset.value = id;
    const desc = presetDescriptions[id] || "Tinh chỉnh hiệu ứng âm thanh";
    item.innerHTML = `
      <span class="preset-name">${preset.name || id}</span>
      <span class="preset-desc">${desc}</span>
    `;
    customPresetMenu.appendChild(item);
  });
  
  customPresetMenu.querySelectorAll(".custom-preset-item").forEach((item) => {
    item.addEventListener("click", () => {
      pushEffectsUndoState();
      customPresetMenu.querySelectorAll(".custom-preset-item").forEach((i) => i.classList.remove("selected"));
      item.classList.add("selected");
      
      const val = item.dataset.value;
      effectsPresetEl.value = val;
      customPresetLabel.textContent = item.querySelector(".preset-name").textContent;
      
      const preset = effectPresets[val];
      setEffectsChain(preset?.effects_chain || []);
      
      customPresetMenu.classList.add("hidden");
    });
  });
}

function renderEffectsRack() {
  if (!effectsRackEl) return;
  ensureEffectsState();
  effectsRackEl.innerHTML = "";
  
  const sortedDefinitions = [...effectDefinitions].sort((a, b) => {
    const aCount = Object.keys(a.params || {}).length;
    const bCount = Object.keys(b.params || {}).length;
    return aCount - bCount;
  });
  
  sortedDefinitions.forEach((effect) => {
    const state = effectsState[effect.type] || { enabled: false };
    const button = document.createElement("button");
    const isWinOpen = floatingEffectWindow && !floatingEffectWindow.classList.contains("hidden");
    button.className = `effect-rack-btn ${state.enabled ? "active" : ""} ${selectedEffectType === effect.type && isWinOpen ? "selected" : ""}`;
    button.type = "button";
    button.dataset.effectType = effect.type;
    button.innerHTML = `
      <span class="effect-status-dot"></span>
      <span>${effect.label}</span>
    `;
    button.addEventListener("click", () => {
      selectedEffectType = effect.type;
      if (floatingEffectWindow) {
        floatingEffectWindow.classList.remove("hidden");
      }
      renderEffectsRack();
      renderEffectConfigPanel();
    });
    effectsRackEl.appendChild(button);
  });
}

function renderEffectConfigPanel() {
  if (!floatingEffectBody || !floatingEffectTitle) return;
  const effect = effectDefinitions.find((item) => item.type === selectedEffectType) || effectDefinitions[0];
  if (!effect) {
    floatingEffectBody.innerHTML = `<div class="effect-config-empty">Chưa có effect để chỉnh.</div>`;
    return;
  }
  selectedEffectType = effect.type;
  floatingEffectTitle.textContent = `${effect.label}`;
  
  const state = effectsState[effect.type] || { enabled: false, params: effectDefaultParams(effect.type) };
  const controls = Object.entries(effect.params || {}).map(([name, spec]) => {
    const value = state.params?.[name] ?? spec.default;
    return `
      <div class="effect-slider">
        <div class="effect-slider-header">
          <span>${name.replaceAll("_", " ")}</span>
          <b data-param-value="${name}">${value}</b>
        </div>
        <input data-param="${name}" type="range" min="${spec.min}" max="${spec.max}" step="${spec.step}" value="${value}" />
      </div>
    `;
  }).join("");
  floatingEffectBody.innerHTML = `
    <div class="effect-module active">
      <div class="effect-module-head">
        <label class="toggle-row">
          <input class="effect-enabled" type="checkbox" ${state.enabled ? "checked" : ""} />
          <span>Bật/Tắt hiệu ứng</span>
        </label>
        <small>${effect.description}</small>
      </div>
      <div class="effect-controls">${controls}</div>
    </div>
  `;
  const enabled = floatingEffectBody.querySelector(".effect-enabled");
  enabled.addEventListener("pointerdown", pushEffectsUndoState);
  enabled.addEventListener("change", (event) => {
    effectsState[effect.type] = {
      enabled: event.target.checked,
      params: { ...effectDefaultParams(effect.type), ...(effectsState[effect.type]?.params || {}) },
    };
    renderEffectsRack();
    markEffectsDirty();
  });
  floatingEffectBody.querySelectorAll("[data-param]").forEach((input) => {
    input.addEventListener("pointerdown", pushEffectsUndoState);
    input.addEventListener("focus", pushEffectsUndoState);
    input.addEventListener("input", () => {
      const current = effectsState[effect.type] || { enabled: false, params: effectDefaultParams(effect.type) };
      effectsState[effect.type] = {
        enabled: current.enabled,
        params: { ...current.params, [input.dataset.param]: Number(input.value) },
      };
      const valueEl = floatingEffectBody.querySelector(`[data-param-value="${input.dataset.param}"]`);
      if (valueEl) valueEl.textContent = input.value;
      markEffectsDirty();
    });
  });
}

async function loadEffects() {
  const [effectsData, presetsData] = await Promise.all([
    apiJson("/effects"),
    apiJson("/effects/presets"),
  ]);
  effectDefinitions = effectsData.effects || [];
  effectPresets = presetsData.presets || {};
  effectsState = buildDefaultEffectsState();
  selectedEffectType = effectDefinitions[0]?.type || "";
  if (effectsPresetEl) {
    effectsPresetEl.innerHTML = `<option value="">Clean</option>`;
    Object.entries(effectPresets).forEach(([id, preset]) => {
      if (id === "clean") return;
      const option = document.createElement("option");
      option.value = id;
      option.textContent = preset.name || id;
      effectsPresetEl.appendChild(option);
    });
  }
  renderEffectsRack();
  renderEffectsTimeline();
  renderCustomPresetsMenu();
}

function getAvatarGradient(name) {
  const nameClean = (name || "").trim().toLowerCase();
  if (nameClean.includes("lan")) {
    return "linear-gradient(135deg, #f43f5e, #ec4899)"; // rose-pink
  } else if (nameClean.includes("minh")) {
    return "linear-gradient(135deg, #2563eb, #06b6d4)"; // blue-cyan
  } else if (nameClean.includes("phương") || nameClean.includes("phuong")) {
    return "linear-gradient(135deg, #8b5cf6, #6366f1)"; // violet-indigo
  } else if (nameClean.includes("dũng") || nameClean.includes("dung")) {
    return "linear-gradient(135deg, #f97316, #eab308)"; // orange-yellow
  } else if (nameClean.includes("nữ") || nameClean.includes("nu")) {
    return "linear-gradient(135deg, #ec4899, #f43f5e)";
  } else if (nameClean.includes("nam")) {
    return "linear-gradient(135deg, #3b82f6, #1d4ed8)";
  }
  return "linear-gradient(135deg, #7c3aed, #c084fc)"; // Default purple-violet
}

let currentActiveSelect = null;
let currentOnSelectCallback = null;

function openVoiceSelectorModal(selectEl, onSelectCallback) {
  currentActiveSelect = selectEl;
  currentOnSelectCallback = onSelectCallback;
  
  const modal = document.getElementById("voiceModal");
  const searchInput = document.getElementById("voiceSearchInput");
  
  if (searchInput) {
    searchInput.value = "";
  }
  if (modal) {
    modal.classList.remove("hidden");
    setTimeout(() => {
      searchInput.focus();
    }, 50);
  }
  
  renderVoiceModalItems("");
}

function renderVoiceModalItems(filterText) {
  const grid = document.getElementById("voiceModalGrid");
  if (!grid || !currentActiveSelect) return;
  
  grid.innerHTML = "";
  const query = (filterText || "").trim().toLowerCase();
  let currentGroup = "";
  
  Array.from(currentActiveSelect.options).forEach((opt) => {
    const text = opt.textContent || "";
    const val = opt.value;
    const group = opt.dataset.group || "VieNeu";
    const runtimeReady = opt.dataset.runtimeReady !== "false";
    
    // Filter matches name or description
    if (query && !`${text} ${group}`.toLowerCase().includes(query)) {
      return;
    }

    if (group !== currentGroup) {
      currentGroup = group;
      const label = document.createElement("div");
      label.className = "voice-group-label";
      label.textContent = group;
      grid.appendChild(label);
    }
    
    const isSelected = (val === currentActiveSelect.value);
    
    const item = document.createElement("div");
    item.className = `voice-modal-item ${isSelected ? "selected" : ""} ${runtimeReady ? "" : "runtime-pending"}`;
    
    // Parse name and description
    let nameText = text;
    let descText = "";
    const parts = text.split(/ - | — |-/);
    if (parts.length > 1) {
      nameText = parts[0].trim();
      descText = parts.slice(1).join(" - ").trim();
    }
    
    // Avatar
    const avatar = document.createElement("div");
    avatar.className = "voice-avatar";
    avatar.textContent = nameText ? nameText.trim().charAt(0).toUpperCase() : "?";
    avatar.style.background = getAvatarGradient(text);
    
    // Info block
    const info = document.createElement("div");
    info.className = "voice-info";
    
    const nameSpan = document.createElement("span");
    nameSpan.className = "voice-name";
    nameSpan.textContent = nameText;
    
    const descSpan = document.createElement("span");
    descSpan.className = "voice-desc";
    descSpan.textContent = runtimeReady ? descText : `${descText || group} · runtime chưa nối`;
    
    info.appendChild(nameSpan);
    info.appendChild(descSpan);
    
    // Checkmark indicator
    const indicator = document.createElement("div");
    indicator.className = "select-indicator";
    indicator.innerHTML = `
      <svg viewBox="0 0 24 24" width="10" height="10" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
        <polyline points="20 6 9 17 4 12"></polyline>
      </svg>
    `;
    
    item.appendChild(avatar);
    item.appendChild(info);
    item.appendChild(indicator);
    
    item.addEventListener("click", () => {
      currentActiveSelect.value = val;
      if (currentOnSelectCallback) {
        currentOnSelectCallback(val, text);
      }
      currentActiveSelect.dispatchEvent(new Event("change"));
      document.getElementById("voiceModal").classList.add("hidden");
    });
    
    grid.appendChild(item);
  });
}

function setupCustomSelect(selectEl) {
  // Clear any existing custom select next to it
  let wrapper = selectEl.nextElementSibling;
  if (wrapper && wrapper.classList.contains("custom-select")) {
    wrapper.remove();
  }
  
  selectEl.classList.add("hidden");
  
  wrapper = document.createElement("div");
  wrapper.className = "custom-select";
  
  const trigger = document.createElement("div");
  trigger.className = "custom-select-trigger";
  
  const avatar = document.createElement("div");
  avatar.className = "voice-avatar";
  
  const nameSpan = document.createElement("span");
  nameSpan.className = "voice-name-span";
  
  const chevron = document.createElement("span");
  chevron.className = "chevron-icon-wrapper";
  chevron.innerHTML = `
    <svg class="chevron-icon" viewBox="0 0 24 24" width="16" height="16">
      <polyline points="6 9 12 15 18 9"></polyline>
    </svg>
  `;
  
  trigger.appendChild(avatar);
  trigger.appendChild(nameSpan);
  trigger.appendChild(chevron);
  
  wrapper.appendChild(trigger);
  selectEl.parentNode.insertBefore(wrapper, selectEl.nextSibling);
  
  const updateTrigger = (val, text) => {
    nameSpan.textContent = text;
    avatar.textContent = text ? text.trim().charAt(0).toUpperCase() : "?";
    avatar.style.background = getAvatarGradient(text);
  };
  
  const selectedOpt = selectEl.options[selectEl.selectedIndex] || selectEl.options[0];
  if (selectedOpt) {
    updateTrigger(selectedOpt.value, selectedOpt.textContent);
  }

  selectEl.addEventListener("change", () => {
    const opt = selectEl.options[selectEl.selectedIndex] || selectEl.options[0];
    if (opt) updateTrigger(opt.value, opt.textContent);
    if (selectEl === voiceEl) {
      syncVoiceModeForSelectedVoice();
    }
  });
  
  trigger.addEventListener("click", (e) => {
    e.stopPropagation();
    openVoiceSelectorModal(selectEl, (val, text) => {
      updateTrigger(val, text);
    });
  });
}

// Modal event listeners
const voiceModalEl = document.getElementById("voiceModal");
const closeVoiceModalBtn = document.getElementById("closeVoiceModalBtn");
const voiceSearchInputEl = document.getElementById("voiceSearchInput");

if (closeVoiceModalBtn) {
  closeVoiceModalBtn.addEventListener("click", () => {
    voiceModalEl.classList.add("hidden");
  });
}

if (voiceModalEl) {
  voiceModalEl.addEventListener("click", (e) => {
    if (e.target === voiceModalEl) {
      voiceModalEl.classList.add("hidden");
    }
  });
}

if (voiceSearchInputEl) {
  voiceSearchInputEl.addEventListener("input", (e) => {
    renderVoiceModalItems(e.target.value);
  });
}

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && voiceModalEl && !voiceModalEl.classList.contains("hidden")) {
    voiceModalEl.classList.add("hidden");
  }
});

function fillSelect(select, selected) {
  select.innerHTML = "";
  for (const voice of voices) {
    const option = document.createElement("option");
    option.value = voice.id;
    option.textContent = voice.name;
    option.dataset.group = voice.group || "VieNeu";
    option.dataset.runtimeReady = voice.runtime_ready === false ? "false" : "true";
    option.dataset.engine = voice.engine || "vieneu";
    select.appendChild(option);
  }
  if (selected) select.value = selected;
  setupCustomSelect(select);
}

function renderSpeakerRows() {
  const defaults = [
    ["Lan", voices[0]?.id],
    ["Minh", voices[1]?.id],
    ["Phương", voices[2]?.id],
    ["Dũng", voices[3]?.id],
  ];
  speakerRows.innerHTML = "";
  for (const [name, voice] of defaults) {
    const row = document.createElement("div");
    row.className = "speaker-row";
    row.innerHTML = `
      <input class="speaker-name" value="${name}" aria-label="Tên speaker" />
      <select class="speaker-voice" aria-label="Giọng speaker"></select>
    `;
    speakerRows.appendChild(row);
    fillSelect(row.querySelector(".speaker-voice"), voice);
  }
}

async function loadVoices() {
  const data = await apiJson("/voices");
  voices = data.voices;
  fillSelect(voiceEl, voices[0]?.id);
  syncVoiceModeForSelectedVoice();
  renderSpeakerRows();
  renderClipVoiceOptions();
}

async function generateStory() {
  resetResult();
  setBusy(true, "Đang xử lý tạo giọng đọc truyện...");
  try {
    const form = new FormData();
    const mode = selectedValue("voiceMode");
    const settings = commonSettings();
    form.set("mode", mode);
    form.set("text", document.querySelector("#storyText").value);
    form.set("voice_id", voiceEl.value || "");
    form.set("device", settings.device);
    form.set("batch_size", settings.batch_size);
    form.set("max_chars_per_chunk", settings.max_chars_per_chunk);
    form.set("crossfade_ms", settings.crossfade_ms);
    form.set("temperature", settings.temperature);
    form.set("effects_preset", settings.effects_preset);
    form.set("effects_chain_json", JSON.stringify(settings.effects_chain));
    if (mode === "clone") {
      const file = document.querySelector("#refAudio").files[0];
      if (!file) throw new Error("Vui lòng chọn tệp âm thanh mẫu trước khi nhân bản giọng nói.");
      form.set("ref_audio", file);
    }
    const result = await apiJson("/tts-form", { method: "POST", body: form });
    renderResult(result);
    await loadHealth();
  } catch (error) {
    messageEl.textContent = `Lỗi: ${error.message}`;
  } finally {
    setBusy(false);
  }
}

async function generateConversation() {
  resetResult();
  setBusy(true, "Đang xử lý tạo giọng hội thoại...");
  try {
    const settings = commonSettings();
    const speakers = [...document.querySelectorAll(".speaker-row")].map((row) => ({
      speaker: row.querySelector(".speaker-name").value.trim(),
      voice_id: row.querySelector(".speaker-voice").value,
    })).filter((item) => item.speaker && item.voice_id);
    const result = await apiJson("/conversation", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        script: document.querySelector("#conversationText").value,
        speakers,
        turn_silence_seconds: Number(document.querySelector("#turnSilence").value),
        ...settings,
      }),
    });
    renderResult(result);
    const pauseInfo = result.pauses_count ? `, ${result.pauses_count} khoảng nghỉ` : "";
    messageEl.textContent = `Đã hoàn tất ${result.turns_count} lượt hội thoại${pauseInfo}.`;
    await loadHealth();
  } catch (error) {
    messageEl.textContent = `Lỗi: ${error.message}`;
  } finally {
    setBusy(false);
  }
}

function renderVideoSegments(segments) {
  videoSegmentsEl.innerHTML = "";
  currentVideoSegments = segments.map((segment) => ({
    speed: null,
    ...segment,
  }));
  currentVideoSegments.forEach((segment, index) => {
    const row = document.createElement("div");
    row.className = "video-segment-row";
    row.dataset.segmentId = segment.id;
    row.innerHTML = `
      <div class="segment-frame-header">
        <div>
          <span class="segment-frame-id">Frame ${index + 1}</span>
          <span class="segment-time">${formatTime(segment.start)} - ${formatTime(segment.end)}</span>
        </div>
        <button class="split-frame-btn" type="button">Tách frame</button>
      </div>
      <div class="segment-controls-grid">
        <label>
          <span>Bắt đầu</span>
          <input class="segment-start" type="number" min="0" step="0.01" value="${Number(segment.start).toFixed(2)}" />
        </label>
        <label>
          <span>Kết thúc</span>
          <input class="segment-end" type="number" min="0.01" step="0.01" value="${Number(segment.end).toFixed(2)}" />
        </label>
        <label>
          <span>Tốc độ</span>
          <input class="segment-speed" type="number" min="0.5" max="2" step="0.05" placeholder="Auto" value="${segment.speed ?? ""}" />
        </label>
      </div>
      <textarea class="segment-source" rows="2"></textarea>
      <textarea class="segment-translation" rows="3"></textarea>
    `;
    row.querySelector(".segment-source").value = segment.source_text || "";
    row.querySelector(".segment-translation").value = segment.vi_text || "";
    row.querySelector(".segment-start").addEventListener("input", (event) => {
      currentVideoSegments[index] = {
        ...currentVideoSegments[index],
        start: Number(event.target.value || 0),
      };
      updateFrameIds();
      validateVideoTiming();
    });
    row.querySelector(".segment-end").addEventListener("input", (event) => {
      currentVideoSegments[index] = {
        ...currentVideoSegments[index],
        end: Number(event.target.value || 0),
      };
      updateFrameIds();
      validateVideoTiming();
    });
    row.querySelector(".segment-speed").addEventListener("input", (event) => {
      currentVideoSegments[index] = {
        ...currentVideoSegments[index],
        speed: event.target.value === "" ? null : Number(event.target.value),
      };
    });
    row.querySelector(".segment-source").addEventListener("input", (event) => {
      currentVideoSegments[index] = {
        ...currentVideoSegments[index],
        source_text: event.target.value,
      };
    });
    row.querySelector(".segment-translation").addEventListener("input", (event) => {
      currentVideoSegments[index] = {
        ...currentVideoSegments[index],
        vi_text: event.target.value,
      };
    });
    row.querySelector(".split-frame-btn").addEventListener("click", () => {
      splitVideoFrame(index);
    });
    videoSegmentsEl.appendChild(row);
  });
  validateVideoTiming();
}

function splitTextNearMiddle(text) {
  const clean = text || "";
  if (!clean.trim()) return ["", ""];
  const mid = Math.floor(clean.length / 2);
  const leftSpace = clean.lastIndexOf(" ", mid);
  const rightSpace = clean.indexOf(" ", mid + 1);
  const splitAt = leftSpace > clean.length * 0.25 ? leftSpace : (rightSpace > -1 ? rightSpace : mid);
  return [clean.slice(0, splitAt).trim(), clean.slice(splitAt).trim()];
}

function updateFrameIds() {
  currentVideoSegments = currentVideoSegments.map((segment, index) => ({
    ...segment,
    id: `seg_${String(index + 1).padStart(4, "0")}`,
  }));
}

function splitVideoFrame(index) {
  const segment = currentVideoSegments[index];
  if (!segment) return;
  const start = Number(segment.start);
  const end = Number(segment.end);
  if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start) return;
  const middle = Number(((start + end) / 2).toFixed(2));
  const [sourceA, sourceB] = splitTextNearMiddle(segment.source_text);
  const [viA, viB] = splitTextNearMiddle(segment.vi_text);
  const first = {
    ...segment,
    start,
    end: middle,
    source_text: sourceA,
    vi_text: viA,
  };
  const second = {
    ...segment,
    start: middle,
    end,
    source_text: sourceB,
    vi_text: viB,
  };
  currentVideoSegments.splice(index, 1, first, second);
  updateFrameIds();
  renderVideoSegments(currentVideoSegments);
}

async function analyzeVideo() {
  resetResult();
  const file = videoFileEl.files[0];
  if (!file) {
    messageEl.textContent = "Vui lòng chọn video trước khi phân tích.";
    return;
  }
  setBusy(true, "Đang tách audio, nhận diện lời thoại và dịch sang tiếng Việt...");
  try {
    const form = new FormData();
    form.set("video", file);
    const result = await apiJson("/video/analyze", { method: "POST", body: form });
    currentVideoJobId = result.job_id;
    detectedLanguageEl.textContent = `${result.language_name || result.language} (${result.language})`;
    videoMetaEl.textContent = `${file.name} · ${result.duration_seconds ? `${result.duration_seconds.toFixed(1)}s` : "không rõ thời lượng"}`;
    videoTranscriptPanel.classList.remove("hidden");
    renderVideoSegments(result.segments);
    renderVideoBtn.disabled = false;
    messageEl.textContent = `Đã phân tích ${result.segments.length} phân đoạn.`;
  } catch (error) {
    currentVideoJobId = null;
    renderVideoBtn.disabled = true;
    messageEl.textContent = `Lỗi: ${error.message}`;
  } finally {
    setBusy(false);
  }
}

async function renderDubbedVideo() {
  if (!currentVideoJobId) {
    messageEl.textContent = "Vui lòng phân tích video trước khi xuất.";
    return;
  }
  validateVideoTiming();
  if (videoTimingHasErrors) {
    messageEl.textContent = "Vui lòng sửa lỗi timing frame trước khi xuất video.";
    return;
  }
  setBusy(true, "Đang tạo giọng Việt và xuất video mới...");
  try {
    const settings = commonSettings();
    const result = await apiJson("/video/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        job_id: currentVideoJobId,
        voice_id: voiceEl.value || "",
        segments: currentVideoSegments,
        ...settings,
        ...videoTimingSettings(),
      }),
    });
    videoResultEl.src = `${result.video_url}?t=${Date.now()}`;
    videoDownloadLink.href = videoResultEl.src;
    videoResultWrapper.classList.remove("hidden");
    elapsedEl.textContent = `${result.elapsed_seconds}s`;
    durationEl.textContent = result.duration_seconds ? `${result.duration_seconds}s` : "--";
    speedEl.textContent = "--";
    chunksEl.textContent = `${result.segments_count}`;
    messageEl.textContent = "Đã xuất video.";
  } catch (error) {
    messageEl.textContent = `Lỗi: ${error.message}`;
  } finally {
    setBusy(false);
  }
}

// Tab switcher
document.querySelectorAll(".tab").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((tab) => tab.classList.remove("active"));
    button.classList.add("active");
    const view = button.dataset.view;
    storyView.classList.toggle("hidden", view !== "story");
    conversationView.classList.toggle("hidden", view !== "conversation");
    videoView.classList.toggle("hidden", view !== "video");
    
    // Toggle body class for styling layout settings
    document.body.classList.toggle("mode-story", view === "story");
    document.body.classList.toggle("mode-conversation", view === "conversation");
    document.body.classList.toggle("mode-video", view === "video");
  });
});

document.querySelectorAll('input[name="voiceMode"]').forEach((input) => {
  input.addEventListener("change", () => {
    updateVoiceModeUi();
  });
});

// Custom Sliders value listener
const batchSizeInput = document.querySelector("#batchSize");
const batchSizeValue = document.querySelector("#batchSizeValue");
const temperatureInput = document.querySelector("#temperature");
const temperatureValue = document.querySelector("#temperatureValue");
const maxCharsInput = document.querySelector("#maxChars");
const maxCharsValue = document.querySelector("#maxCharsValue");
const crossfadeMsInput = document.querySelector("#crossfadeMs");
const crossfadeMsValue = document.querySelector("#crossfadeMsValue");
const turnSilenceInput = document.querySelector("#turnSilence");
const turnSilenceValue = document.querySelector("#turnSilenceValue");

function updateSliderValues() {
  batchSizeValue.textContent = batchSizeInput.value;
  temperatureValue.textContent = temperatureInput.value;
  maxCharsValue.textContent = maxCharsInput.value;
  crossfadeMsValue.textContent = `${crossfadeMsInput.value}ms`;
  turnSilenceValue.textContent = `${Number(turnSilenceInput.value).toFixed(2)}s`;
}

batchSizeInput.addEventListener("input", updateSliderValues);
temperatureInput.addEventListener("input", updateSliderValues);
maxCharsInput.addEventListener("input", updateSliderValues);
crossfadeMsInput.addEventListener("input", updateSliderValues);
turnSilenceInput.addEventListener("input", updateSliderValues);

// Custom Player Event Listeners
customPlayPauseBtn.addEventListener("click", async () => {
  if (!playerEl.src) return;
  if (playerEl.paused) {
    await ensureFreshEffectsPreviewBeforePlay();
  } else {
    playerEl.pause();
  }
});

playerEl.addEventListener("play", () => {
  playIcon.classList.add("hidden");
  pauseIcon.classList.remove("hidden");
  initVisualizer();
  if (audioCtx && audioCtx.state === "suspended") {
    audioCtx.resume();
  }
  // Enforce playback rate from speed slider when starting playback
  playerEl.playbackRate = parseFloat(speedBar.value);
});

playerEl.addEventListener("pause", () => {
  playIcon.classList.remove("hidden");
  pauseIcon.classList.add("hidden");
});

playerEl.addEventListener("ended", () => {
  playIcon.classList.remove("hidden");
  pauseIcon.classList.add("hidden");
});

playerEl.addEventListener("timeupdate", () => {
  if (!playerEl.duration) return;
  const pct = (playerEl.currentTime / playerEl.duration) * 100;
  seekBar.value = pct;
  seekBar.style.background = `linear-gradient(to right, var(--primary) ${pct}%, #e9e6fa ${pct}%)`;
  currentTimeEl.textContent = formatTime(playerEl.currentTime);
  if (timelineClockEl) {
    timelineClockEl.textContent = `${formatTime(playerEl.currentTime)} / ${formatTime(playerEl.duration)}`;
  }
  // Waveform playhead update
  if (currentAudioBuffer && studioWaveformCanvas) {
    const leftPx = playerEl.currentTime * pixelsPerSecond;
    if (waveformPlayhead) {
      waveformPlayhead.style.left = `${leftPx}px`;
    }
    // Follow playhead scroll
    if (!playerEl.paused && waveformScrollContainer) {
      const containerWidth = waveformScrollContainer.clientWidth;
      const scrollLeft = waveformScrollContainer.scrollLeft;
      if (leftPx > scrollLeft + containerWidth - 100 || leftPx < scrollLeft) {
        waveformScrollContainer.scrollLeft = leftPx - 100;
      }
    }
    // Redraw waveform to update progress color
    const dpr = window.devicePixelRatio || 1;
    const ctx = studioWaveformCanvas.getContext("2d");
    const rectWidth = currentAudioBuffer.duration * pixelsPerSecond;
    drawStudioWaveform(ctx, rectWidth, studioWaveformCanvas.clientHeight || 230);
  }
});

playerEl.addEventListener("durationchange", () => {
  totalDurationEl.textContent = formatTime(playerEl.duration);
  if (timelineClockEl) {
    timelineClockEl.textContent = `0:00 / ${formatTime(playerEl.duration)}`;
  }
  if (currentAudioBuffer) {
    updateWaveformView();
  }
});

seekBar.addEventListener("input", () => {
  if (!playerEl.duration) return;
  const targetTime = (seekBar.value / 100) * playerEl.duration;
  playerEl.currentTime = targetTime;
  seekBar.style.background = `linear-gradient(to right, var(--primary) ${seekBar.value}%, #e9e6fa ${seekBar.value}%)`;
  currentTimeEl.textContent = formatTime(targetTime);
  if (currentAudioBuffer) {
    updatePlayheadPosition();
  }
});

// Speed Slider Listener
speedBar.addEventListener("input", () => {
  const speed = parseFloat(speedBar.value);
  speedValueEl.textContent = `${speed.toFixed(1)}x`;
  playerEl.playbackRate = speed;
  const pct = ((speed - 0.5) / 1.5) * 100;
  speedBar.style.background = `linear-gradient(to right, var(--primary) ${pct}%, #e9e6fa ${pct}%)`;
});

// Download Button Listener
customDownloadBtn.addEventListener("click", () => {
  if (!playerEl.src) return;
  const a = document.createElement("a");
  a.href = playerEl.src;
  a.download = "vieneu_audio.wav";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
});

function formatTime(secs) {
  if (isNaN(secs)) return "0:00";
  const m = Math.floor(secs / 60);
  const s = Math.floor(secs % 60);
  return `${m}:${s < 10 ? '0' : ''}${s}`;
}

// Canvas sizing & state
let width = 500;
let height = 100;
let smoothedVolume = 0;
let phaseOffset = 0;

function resizeCanvas() {
  if (!canvas) return;
  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  width = rect.width || 500;
  height = rect.height || 100;
  canvas.width = width * dpr;
  canvas.height = height * dpr;
  ctx.scale(dpr, dpr);
}

// Listen for resize
window.addEventListener("resize", resizeCanvas);

// Waveform Canvas visualizer logic
function initVisualizer() {
  if (audioCtx) return;
  try {
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    audioCtx = new AudioContext();
    analyser = audioCtx.createAnalyser();
    analyser.fftSize = 256;
    sourceNode = audioCtx.createMediaElementSource(playerEl);
    sourceNode.connect(analyser);
    analyser.connect(audioCtx.destination);
  } catch (e) {
    console.error("Failed to initialize Web Audio API:", e);
  }
}

const siriWaves = [
  { frequency: 0.015, amplitude: 22, speed: 0.08, color: "rgba(124, 58, 237, 0.65)", stroke: 2 }, // Purple
  { frequency: 0.025, amplitude: 16, speed: -0.05, color: "rgba(236, 72, 153, 0.55)", stroke: 1.2 }, // Pink
  { frequency: 0.012, amplitude: 12, speed: 0.06, color: "rgba(6, 182, 212, 0.5)", stroke: 1 }, // Cyan
  { frequency: 0.03, amplitude: 8, speed: -0.07, color: "rgba(139, 92, 246, 0.35)", stroke: 0.8 } // Light violet
];

function draw() {
  requestAnimationFrame(draw);
  
  let targetVolume = 0;
  let isPlaying = analyser && !playerEl.paused;
  
  const bufferLength = analyser ? analyser.frequencyBinCount : 0;
  const dataArray = analyser ? new Uint8Array(bufferLength) : null;
  
  if (isPlaying) {
    analyser.getByteFrequencyData(dataArray);
    let sum = 0;
    for (let i = 0; i < bufferLength; i++) {
      sum += dataArray[i];
    }
    targetVolume = sum / bufferLength / 180; // normalized scale
    if (targetVolume > 1) targetVolume = 1;
  } else {
    // breathing animation when idle/paused
    targetVolume = 0.03;
  }
  
  // smooth the volume parameter for ultimate fluid animation
  smoothedVolume = smoothedVolume * 0.88 + targetVolume * 0.12;
  
  ctx.clearRect(0, 0, width, height);
  
  // iPhone Siri style multi-overlapping waves
  ctx.globalCompositeOperation = "screen";
  phaseOffset += 0.02 + smoothedVolume * 0.05;
  
  siriWaves.forEach((wave) => {
    ctx.beginPath();
    ctx.lineWidth = wave.stroke;
    ctx.strokeStyle = wave.color;
    ctx.shadowBlur = isPlaying ? 4 : 0;
    ctx.shadowColor = wave.color;
    
    const currentPhase = phaseOffset * (wave.speed > 0 ? 1 : -1) * Math.abs(wave.speed) * 10;
    
    for (let x = 0; x <= width; x += 3) {
      // Bell-curve damping window (0 at sides, 1 in the middle)
      const edgeMultiplier = Math.sin((x / width) * Math.PI);
      const y = Math.sin(x * wave.frequency + currentPhase)
                * wave.amplitude
                * (0.15 + smoothedVolume * 2.5) // scale size with audio volume
                * edgeMultiplier
                + (height / 2);
                
      if (x === 0) {
        ctx.moveTo(x, y);
      } else {
        ctx.lineTo(x, y);
      }
    }
    ctx.stroke();
  });
}

// Caret coordinates calculator for Slash Command positioning
function getCaretCoordinates(textarea, position) {
  const div = document.createElement("div");
  const style = window.getComputedStyle(textarea);
  
  const properties = [
    "fontFamily", "fontSize", "fontWeight", "fontStyle",
    "letterSpacing", "lineHeight", "padding", "border",
    "boxSizing", "width", "height", "textTransform",
    "wordBreak", "wordWrap", "whiteSpace"
  ];
  
  properties.forEach(prop => {
    div.style[prop] = style[prop];
  });
  
  div.style.position = "absolute";
  div.style.visibility = "hidden";
  div.style.overflow = "hidden";
  div.style.whiteSpace = "pre-wrap";
  div.style.wordWrap = "break-word";
  
  const text = textarea.value.substring(0, position);
  div.textContent = text;
  
  const span = document.createElement("span");
  span.textContent = "/";
  div.appendChild(span);
  
  document.body.appendChild(div);
  
  const textareaRect = textarea.getBoundingClientRect();
  const spanRect = span.getBoundingClientRect();
  const divRect = div.getBoundingClientRect();
  
  const top = spanRect.top - divRect.top;
  const left = spanRect.left - divRect.left;
  
  document.body.removeChild(div);
  
  return {
    top: textareaRect.top + window.scrollY + top - textarea.scrollTop,
    left: textareaRect.left + window.scrollX + left
  };
}

// Slash Command Menu Logic
const slashMenu = document.getElementById("slashMenu");
const slashItems = Array.from(document.querySelectorAll(".slash-menu-item"));
let activeTextarea = null;
let slashIndex = -1;
let selectedItemIndex = 0;

function showSlashMenu(textarea, index) {
  activeTextarea = textarea;
  slashIndex = index;
  selectedItemIndex = 0;
  
  slashItems.forEach(item => {
    item.style.display = "flex";
  });
  
  const coords = getCaretCoordinates(textarea, index + 1);
  slashMenu.style.top = `${coords.top + 20}px`;
  slashMenu.style.left = `${coords.left}px`;
  
  updateSlashSelection();
  slashMenu.classList.remove("hidden");
}

function hideSlashMenu() {
  if (slashMenu) slashMenu.classList.add("hidden");
  activeTextarea = null;
  slashIndex = -1;
}

function updateSlashSelection() {
  slashItems.forEach((item, idx) => {
    if (idx === selectedItemIndex) {
      item.classList.add("selected");
    } else {
      item.classList.remove("selected");
    }
  });
}

function filterSlashMenu(query) {
  let firstVisibleIdx = -1;
  let visibleCount = 0;
  
  slashItems.forEach((item, idx) => {
    const tagText = item.dataset.label || item.dataset.tag.replace("[", "").replace("]", "");
    if (tagText.includes(query)) {
      item.style.display = "flex";
      visibleCount++;
      if (firstVisibleIdx === -1) {
        firstVisibleIdx = idx;
      }
    } else {
      item.style.display = "none";
      if (selectedItemIndex === idx) {
        selectedItemIndex = -1;
      }
    }
  });
  
  if (visibleCount === 0) {
    slashMenu.classList.add("hidden");
  } else {
    slashMenu.classList.remove("hidden");
    if (selectedItemIndex === -1 || slashItems[selectedItemIndex].style.display === "none") {
      selectedItemIndex = firstVisibleIdx;
    }
    updateSlashSelection();
  }
}

function insertEmotionTag(tag) {
  if (!activeTextarea || slashIndex === -1) return;

  const item = slashItems.find(el => el.dataset.tag === tag);
  const result = window.TagInsertion.applySlashTag({
    text: activeTextarea.value,
    slashIndex,
    selectionStart: activeTextarea.selectionStart,
    tag,
    tagType: item?.dataset.type || "effect",
  });

  activeTextarea.value = result.text;
  activeTextarea.selectionStart = result.selectionStart;
  activeTextarea.selectionEnd = result.selectionEnd;
  activeTextarea.focus();
  
  activeTextarea.dispatchEvent(new Event("input"));
  hideSlashMenu();
}

// Attach event listeners to textareas for Slash Command
const textareas = [
  document.getElementById("storyText"),
  document.getElementById("conversationText")
];

textareas.forEach(textarea => {
  if (!textarea) return;
  
  textarea.addEventListener("keydown", (e) => {
    if (slashMenu && !slashMenu.classList.contains("hidden")) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        let nextIdx = selectedItemIndex;
        for (let i = 1; i <= slashItems.length; i++) {
          const checkIdx = (selectedItemIndex + i) % slashItems.length;
          if (slashItems[checkIdx].style.display !== "none") {
            nextIdx = checkIdx;
            break;
          }
        }
        selectedItemIndex = nextIdx;
        updateSlashSelection();
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        let prevIdx = selectedItemIndex;
        for (let i = 1; i <= slashItems.length; i++) {
          const checkIdx = (selectedItemIndex - i + slashItems.length) % slashItems.length;
          if (slashItems[checkIdx].style.display !== "none") {
            prevIdx = checkIdx;
            break;
          }
        }
        selectedItemIndex = prevIdx;
        updateSlashSelection();
      } else if (e.key === "Tab") {
        if (selectedItemIndex !== -1 && slashItems[selectedItemIndex].style.display !== "none") {
          e.preventDefault();
          const tag = slashItems[selectedItemIndex].dataset.tag;
          insertEmotionTag(tag);
        }
      } else if (e.key === "Escape") {
        e.preventDefault();
        hideSlashMenu();
      }
    }
  });
  
  textarea.addEventListener("input", (e) => {
    const val = textarea.value;
    const pos = textarea.selectionStart;
    
    if (slashIndex === -1) {
      if (pos > 0 && val.charAt(pos - 1) === "/") {
        const prevChar = pos > 1 ? val.charAt(pos - 2) : " ";
        if (prevChar === " " || prevChar === "\n") {
          showSlashMenu(textarea, pos - 1);
        }
      }
    } else {
      if (pos <= slashIndex || val.charAt(slashIndex) !== "/") {
        hideSlashMenu();
      } else {
        const query = val.substring(slashIndex + 1, pos).toLowerCase();
        filterSlashMenu(query);
      }
    }
  });
  
  textarea.addEventListener("click", () => {
    hideSlashMenu();
  });
});

// Click behavior for Slash Menu Items
slashItems.forEach((item) => {
  item.addEventListener("click", () => {
    const tag = item.dataset.tag;
    insertEmotionTag(tag);
  });
});

// Hide slash menu and popovers on document click
document.addEventListener("click", (e) => {
  if (slashMenu && !slashMenu.contains(e.target) && !textareas.some(ta => ta && ta.contains(e.target))) {
    hideSlashMenu();
  }
  
  // Close emotion popovers if clicked outside
  document.querySelectorAll(".emotion-popover").forEach(popover => {
    const wrapper = popover.closest(".emotion-dropdown-wrapper");
    if (wrapper && !wrapper.contains(e.target)) {
      popover.classList.add("hidden");
    }
  });
});

// Toggle Emotion Popovers
document.querySelectorAll(".emotion-trigger-btn").forEach(btn => {
  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    const popover = btn.nextElementSibling;
    if (!popover) return;
    
    // Close other popovers
    document.querySelectorAll(".emotion-popover").forEach(p => {
      if (p !== popover) p.classList.add("hidden");
    });
    
    popover.classList.toggle("hidden");
  });
});

// Initial setup
document.body.classList.add("mode-story");
updateSliderValues();
renderEmotionPopovers();
setupEditorToolbars();
resizeCanvas();
draw();

reloadBtn.addEventListener("click", () => loadVoices().then(loadHealth));
generateStoryBtn.addEventListener("click", generateStory);
generateConversationBtn.addEventListener("click", generateConversation);
if (effectsPresetEl) {
  effectsPresetEl.addEventListener("change", () => {
    pushEffectsUndoState();
    const preset = effectPresets[effectsPresetEl.value];
    setEffectsChain(preset?.effects_chain || []);
  });
}
if (customPresetTrigger) {
  customPresetTrigger.addEventListener("click", (e) => {
    e.stopPropagation();
    customPresetMenu.classList.toggle("hidden");
  });
}
document.addEventListener("click", () => {
  if (customPresetMenu) {
    customPresetMenu.classList.add("hidden");
  }
});

if (resetEffectsBtn) {
  resetEffectsBtn.addEventListener("click", () => {
    effectsPresetEl.value = "";
    if (customPresetLabel) customPresetLabel.textContent = "Clean";
    if (customPresetMenu) {
      customPresetMenu.querySelectorAll(".custom-preset-item").forEach((i) => i.classList.remove("selected"));
      const cleanItem = customPresetMenu.querySelector('[data-value=""]');
      if (cleanItem) cleanItem.classList.add("selected");
    }
    setEffectsChain([]);
    if (initialTimelineState) {
      timelineUndoStack = [];
      timelineTrackCounter = initialTimelineState.tracks.length;
      updateTimelineState(cloneTimelineState(initialTimelineState), false);
      restoreBaseAudio();
      timelineAudioDirty = false;
      setTimelineRenderStatus("clean", "Đã reset về timeline gốc");
    } else {
      restoreBaseAudio();
    }
  });
}
if (applyEffectsBtn) {
  applyEffectsBtn.addEventListener("click", async () => {
    if (!baseAudioFilename) return;
    try {
      if (timelineState && timelineClipPayloads().length) {
        messageEl.textContent = "Đang apply timeline theo từng clip...";
        await renderTimelineAudio({ commit: true });
        messageEl.textContent = "Đã apply timeline từng clip.";
        return;
      }
      messageEl.textContent = "Đang apply hậu kỳ vào audio hiện tại...";
      const result = await apiJson("/effects/apply", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          filename: baseAudioFilename,
          effects_chain: currentEffectsChain(),
        }),
      });
      renderResult({
        ...result,
        elapsed_seconds: "--",
        realtime_factor: "--",
        chunks_count: chunksEl.textContent === "--" ? 0 : chunksEl.textContent,
      });
      setEffectsChain([], { preview: false });
      if (effectsPresetEl) effectsPresetEl.value = "";
      if (customPresetLabel) customPresetLabel.textContent = "Clean";
      messageEl.textContent = "Đã apply hậu kỳ.";
    } catch (error) {
      messageEl.textContent = `Lỗi hậu kỳ: ${error.message}`;
    }
  });
}
if (openEffectsStudioBtn && effectsStudioModal) {
  openEffectsStudioBtn.addEventListener("click", () => {
    effectsStudioModal.classList.remove("hidden");
    if (playerEl.src) {
      loadWaveformForUrl(playerEl.src);
    } else {
      updateWaveformView();
    }
  });
}
if (closeEffectsStudioBtn && effectsStudioModal) {
  closeEffectsStudioBtn.addEventListener("click", () => {
    effectsStudioModal.classList.add("hidden");
    if (floatingEffectWindow) floatingEffectWindow.classList.add("hidden");
  });
}
if (effectsStudioModal) {
  effectsStudioModal.addEventListener("click", (event) => {
    if (event.target === effectsStudioModal) {
      effectsStudioModal.classList.add("hidden");
      if (floatingEffectWindow) floatingEffectWindow.classList.add("hidden");
    }
  });
}
async function toggleTimelinePlay() {
  if (!playerEl || !playerEl.src) return;
  if (playerEl.paused) {
    await ensureFreshEffectsPreviewBeforePlay();
  } else {
    playerEl.pause();
  }
}

if (timelinePlayBtn) {
  timelinePlayBtn.addEventListener("click", toggleTimelinePlay);
}

const deleteClipBtn = document.querySelector("#deleteClipBtn");

if (addTimelineTrackBtn) {
  addTimelineTrackBtn.addEventListener("click", () => {
    if (!timelineState && currentAudioBuffer) {
      initializePostTimeline(currentAudioBuffer.duration || playerEl.duration || 0);
    }
    if (!timelineState) return;
    timelineTrackCounter += 1;
    const next = window.TimelineEditor.addTrack(timelineState, { name: `Track ${timelineTrackCounter}` });
    updateTimelineState(next);
  });
}

if (splitClipBtn) {
  splitClipBtn.addEventListener("click", () => {
    if (!timelineState || !timelineState.selectedClipId) return;
    const next = window.TimelineEditor.splitClip(timelineState, timelineState.selectedClipId, playerEl.currentTime || 0);
    updateTimelineState(next);
  });
}

function deleteSelectedClip() {
  if (!timelineState || !timelineState.selectedClipId) return;
  const clipId = timelineState.selectedClipId;
  const next = JSON.parse(JSON.stringify(timelineState));
  let removed = false;
  for (const track of next.tracks) {
    const idx = track.clips.findIndex(c => c.id === clipId);
    if (idx >= 0) {
      track.clips.splice(idx, 1);
      removed = true;
      break;
    }
  }
  if (removed) {
    next.selectedClipId = null;
    const remaining = next.tracks.flatMap(t => t.clips);
    if (remaining.length > 0) {
      next.selectedClipId = remaining[0].id;
    }
    updateTimelineState(next);
  }
}

if (deleteClipBtn) {
  deleteClipBtn.addEventListener("click", deleteSelectedClip);
}

if (clipVoiceSelect) {
  clipVoiceSelect.addEventListener("change", () => {
    if (!timelineState || !timelineState.selectedClipId || !clipVoiceSelect.value) return;
    const next = window.TimelineEditor.setClipVoice(timelineState, timelineState.selectedClipId, clipVoiceSelect.value);
    updateTimelineState(next);
    scheduleTimelineRenderPreview();
  });
}

// Synced ruler scrolling and track header scrolling
if (waveformScrollContainer) {
  waveformScrollContainer.addEventListener("scroll", () => {
    if (timelineRuler) {
      timelineRuler.scrollLeft = waveformScrollContainer.scrollLeft;
    }
    if (timelineHeadersList) {
      timelineHeadersList.scrollTop = waveformScrollContainer.scrollTop;
    }
  });
}

// Mouse Wheel Zoom (Ctrl + Wheel) and horizontal scroll (Wheel only)
if (waveformScrollContainer) {
  waveformScrollContainer.addEventListener("wheel", (event) => {
    if (event.ctrlKey) {
      event.preventDefault();
      const rect = waveformScrollContainer.getBoundingClientRect();
      const mouseXInContainer = event.clientX - rect.left;
      const mouseXInContent = mouseXInContainer + waveformScrollContainer.scrollLeft;
      
      const timeAtMouse = mouseXInContent / pixelsPerSecond;
      
      if (event.deltaY < 0) {
        pixelsPerSecond = Math.min(600, pixelsPerSecond * 1.15);
      } else {
        pixelsPerSecond = Math.max(20, pixelsPerSecond / 1.15);
      }
      
      updateWaveformView();
      
      const newMouseXInContent = timeAtMouse * pixelsPerSecond;
      waveformScrollContainer.scrollLeft = newMouseXInContent - mouseXInContainer;
    } else {
      // Horizontal scroll
      event.preventDefault();
      waveformScrollContainer.scrollLeft += event.deltaY;
    }
  }, { passive: false });
}

// Keyboard shortcuts for DAW operations: Undo (Ctrl + Z), Delete/Backspace (Delete selected clip), Space (Play/Pause when mouse is in timeline)
let isMouseInTimeline = false;
let isFocusedInTimeline = false;

if (effectsTimelineEl) {
  effectsTimelineEl.addEventListener("mouseenter", () => {
    isMouseInTimeline = true;
  });
  effectsTimelineEl.addEventListener("mouseleave", () => {
    isMouseInTimeline = false;
  });
}

document.addEventListener("click", (e) => {
  if (effectsTimelineEl && effectsTimelineEl.contains(e.target)) {
    isFocusedInTimeline = true;
  } else {
    isFocusedInTimeline = false;
  }
});

window.addEventListener("keydown", (event) => {
  if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
    return;
  }
  
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "z") {
    event.preventDefault();
    undoTimelineChange();
  }
  
  if (event.key === "Delete" || event.key === "Backspace") {
    event.preventDefault();
    deleteSelectedClip();
  }
  
  if ((event.key === " " || event.code === "Space") && (isMouseInTimeline || isFocusedInTimeline)) {
    event.preventDefault();
    toggleTimelinePlay();
  }
});

// Click empty space in tracks layer to deselect selected clip
if (clipTracksLayer) {
  clipTracksLayer.addEventListener("click", (event) => {
    if (event.target === clipTracksLayer || event.target.classList.contains("clip-track-row")) {
      if (timelineState && timelineState.selectedClipId) {
        timelineState.selectedClipId = null;
        renderClipVoiceOptions();
        setEffectsChain([], { preview: false });
        renderClipTimeline();
      }
    }
  });
}

// Waveform seeking and interactions
if (studioWaveformCanvas) {
  studioWaveformCanvas.addEventListener("click", (event) => {
    if (!currentAudioBuffer || !playerEl) return;
    const rect = studioWaveformCanvas.getBoundingClientRect();
    const clickX = event.clientX - rect.left;
    const duration = currentAudioBuffer.duration;
    const targetTime = (clickX / rect.width) * duration;
    playerEl.currentTime = targetTime;
    updatePlayheadPosition();
  });

  studioWaveformCanvas.addEventListener("mousemove", (event) => {
    if (!currentAudioBuffer || !waveformHoverhead) return;
    const rect = studioWaveformCanvas.getBoundingClientRect();
    const hoverX = event.clientX - rect.left;
    const duration = currentAudioBuffer.duration;
    const hoverTime = (hoverX / rect.width) * duration;
    
    waveformHoverhead.classList.remove("hidden");
    waveformHoverhead.style.left = `${hoverX}px`;
    const timeTooltip = waveformHoverhead.querySelector(".hoverhead-time");
    if (timeTooltip) {
      timeTooltip.textContent = formatTimeMillisecond(hoverTime);
    }
  });

  studioWaveformCanvas.addEventListener("mouseleave", () => {
    if (waveformHoverhead) {
      waveformHoverhead.classList.add("hidden");
    }
  });
}

// Zoom control bindings
document.querySelectorAll(".timeline-zoom button").forEach((btn) => {
  btn.addEventListener("click", () => {
    const direction = btn.dataset.zoom;
    if (direction === "in") {
      pixelsPerSecond = Math.min(320, pixelsPerSecond * 1.4);
    } else {
      pixelsPerSecond = Math.max(30, pixelsPerSecond / 1.4);
    }
    updateWaveformView();
  });
});
if (videoFileEl) {
  videoFileEl.addEventListener("change", () => {
    const file = videoFileEl.files[0];
    videoMetaEl.textContent = file ? file.name : "Chưa chọn video.";
    currentVideoJobId = null;
    currentVideoSegments = [];
    videoTimingHasErrors = false;
    if (videoTimingWarningEl) videoTimingWarningEl.classList.add("hidden");
    videoTranscriptPanel.classList.add("hidden");
    renderVideoBtn.disabled = true;
  });
}
if (analyzeVideoBtn) analyzeVideoBtn.addEventListener("click", analyzeVideo);
if (renderVideoBtn) renderVideoBtn.addEventListener("click", renderDubbedVideo);

loadHealth().catch((error) => {
  statusEl.textContent = `Không kết nối được server: ${error.message}`;
});
loadVoices().catch((error) => {
  messageEl.textContent = `Không tải được danh sách giọng: ${error.message}`;
});
loadEmotionTags().catch(() => {
  renderEmotionPopovers();
});
loadEffects().catch((error) => {
  messageEl.textContent = `Không tải được hậu kỳ giọng: ${error.message}`;
});

// Close button click for floating settings window
if (closeFloatingEffectBtn) {
  closeFloatingEffectBtn.addEventListener("click", () => {
    if (floatingEffectWindow) {
      floatingEffectWindow.classList.add("hidden");
      renderEffectsRack();
    }
  });
}

// Drag and drop helper for floating window
function makeElementDraggable(elmnt, header) {
  let pos1 = 0, pos2 = 0, pos3 = 0, pos4 = 0;
  if (header) {
    header.onpointerdown = dragMouseDown;
  } else {
    elmnt.onpointerdown = dragMouseDown;
  }

  function dragMouseDown(e) {
    if (e.target.closest('button') || e.target.closest('input') || e.target.closest('select')) return; // Avoid drag on controls
    e.preventDefault();
    pos3 = e.clientX;
    pos4 = e.clientY;
    document.onpointermove = elementDrag;
    document.onpointerup = closeDragElement;
    if (elmnt.setPointerCapture) {
      elmnt.setPointerCapture(e.pointerId);
    }
  }

  function elementDrag(e) {
    e.preventDefault();
    pos1 = pos3 - e.clientX;
    pos2 = pos4 - e.clientY;
    pos3 = e.clientX;
    pos4 = e.clientY;
    elmnt.style.top = (elmnt.offsetTop - pos2) + "px";
    elmnt.style.left = (elmnt.offsetLeft - pos1) + "px";
  }

  function closeDragElement(e) {
    document.onpointermove = null;
    document.onpointerup = null;
    if (elmnt.releasePointerCapture) {
      elmnt.releasePointerCapture(e.pointerId);
    }
  }
}

if (floatingEffectWindow && floatingEffectHeader) {
  makeElementDraggable(floatingEffectWindow, floatingEffectHeader);
}
