(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.TimelineEditor = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  function roundTime(value) {
    return Math.max(0, Math.round(Number(value || 0) * 1000) / 1000);
  }

  function cloneTimeline(timeline) {
    return {
      ...timeline,
      tracks: (timeline.tracks || []).map((track) => ({
        ...track,
        clips: (track.clips || []).map((clip) => ({ ...clip })),
      })),
    };
  }

  function nextNumber(items, prefix) {
    return items.reduce((max, item) => {
      const value = Number(String(item.id || "").replace(`${prefix}-`, ""));
      return Number.isFinite(value) ? Math.max(max, value) : max;
    }, 0) + 1;
  }

  function allClips(timeline) {
    return (timeline.tracks || []).flatMap((track) => track.clips || []);
  }

  function createTimeline({ duration = 0, voiceId = "", label = "Audio" } = {}) {
    const end = roundTime(duration);
    return {
      selectedClipId: "clip-1",
      tracks: [
        {
          id: "track-1",
          name: "Master",
          clips: [
            {
              id: "clip-1",
              start: 0,
              end,
              sourceStart: 0,
              voiceId,
              label,
            },
          ],
        },
      ],
    };
  }

  function addTrack(timeline, { name = "" } = {}) {
    const next = cloneTimeline(timeline);
    const id = `track-${nextNumber(next.tracks, "track")}`;
    next.tracks.push({ id, name: name || `Track ${next.tracks.length + 1}`, clips: [] });
    return next;
  }

  function findClip(timeline, clipId) {
    for (const track of timeline.tracks || []) {
      const index = (track.clips || []).findIndex((clip) => clip.id === clipId);
      if (index >= 0) return { track, index, clip: track.clips[index] };
    }
    return null;
  }

  function splitClip(timeline, clipId, splitAt) {
    const next = cloneTimeline(timeline);
    const found = findClip(next, clipId);
    if (!found) return next;
    const at = roundTime(splitAt);
    const { track, index, clip } = found;
    if (at <= clip.start || at >= clip.end) return next;
    const newClip = {
      ...clip,
      id: `clip-${nextNumber(allClips(next), "clip")}`,
      start: at,
      sourceStart: roundTime((clip.sourceStart || 0) + (at - clip.start)),
    };
    const leftClip = { ...clip, end: at };
    track.clips.splice(index, 1, leftClip, newClip);
    next.selectedClipId = newClip.id;
    return next;
  }

  function moveClip(timeline, clipId, targetTrackId, newStart) {
    const next = cloneTimeline(timeline);
    const found = findClip(next, clipId);
    const targetTrack = next.tracks.find((track) => track.id === targetTrackId);
    if (!found || !targetTrack) return next;
    const [clip] = found.track.clips.splice(found.index, 1);
    const duration = clip.end - clip.start;
    const start = roundTime(newStart);
    const moved = { ...clip, start, end: roundTime(start + duration) };
    targetTrack.clips.push(moved);
    targetTrack.clips.sort((a, b) => a.start - b.start);
    next.selectedClipId = moved.id;
    return next;
  }

  function setClipVoice(timeline, clipId, voiceId) {
    const next = cloneTimeline(timeline);
    const found = findClip(next, clipId);
    if (found) {
      found.track.clips[found.index] = { ...found.clip, voiceId };
      next.selectedClipId = clipId;
    }
    return next;
  }

  return {
    addTrack,
    createTimeline,
    moveClip,
    setClipVoice,
    splitClip,
  };
});
