const assert = require("node:assert/strict");
const test = require("node:test");

const TimelineEditor = require("../static/timelineEditor.js");

test("creates one master track with the full audio clip", () => {
  const timeline = TimelineEditor.createTimeline({ duration: 12.5, voiceId: "voice-a" });

  assert.equal(timeline.tracks.length, 1);
  assert.equal(timeline.tracks[0].name, "Master");
  assert.deepEqual(timeline.tracks[0].clips[0], {
    id: "clip-1",
    start: 0,
    end: 12.5,
    sourceStart: 0,
    voiceId: "voice-a",
    label: "Audio",
  });
});

test("splits a clip into two clips at the requested time", () => {
  const timeline = TimelineEditor.createTimeline({ duration: 10, voiceId: "voice-a" });

  const next = TimelineEditor.splitClip(timeline, "clip-1", 4);

  assert.equal(next.tracks[0].clips.length, 2);
  assert.equal(next.tracks[0].clips[0].end, 4);
  assert.equal(next.tracks[0].clips[1].start, 4);
  assert.equal(next.tracks[0].clips[1].end, 10);
  assert.equal(next.tracks[0].clips[1].sourceStart, 4);
  assert.equal(next.selectedClipId, "clip-2");
});

test("moves a clip to another track without changing its length", () => {
  const timeline = TimelineEditor.addTrack(
    TimelineEditor.splitClip(TimelineEditor.createTimeline({ duration: 10 }), "clip-1", 4),
    { name: "Lan" },
  );

  const next = TimelineEditor.moveClip(timeline, "clip-2", "track-2", 1.5);

  assert.equal(next.tracks[0].clips.length, 1);
  assert.equal(next.tracks[1].clips.length, 1);
  assert.equal(next.tracks[1].clips[0].start, 1.5);
  assert.equal(next.tracks[1].clips[0].end, 7.5);
});

test("sets a different voice on a selected clip", () => {
  const timeline = TimelineEditor.createTimeline({ duration: 5, voiceId: "voice-a" });

  const next = TimelineEditor.setClipVoice(timeline, "clip-1", "voice-b");

  assert.equal(next.tracks[0].clips[0].voiceId, "voice-b");
});
