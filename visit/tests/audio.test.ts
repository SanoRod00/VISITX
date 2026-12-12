// The audio guide's pure parts: node --test tests/audio.test.ts
import { test } from "node:test";
import assert from "node:assert/strict";

import { forVisitors, stopScript } from "../src/audio/script.ts";
import { pickVoice, sentences } from "../src/audio/speech.ts";
import type { Stop } from "../src/engine/index.ts";

const stop: Stop = {
  ref: "hackathon-room-tour-4", position: 4, title: "Safety, exits and toilets",
  text: "Here is how to stay safe.", simpleText: "", markerId: null, pictureSteps: [],
  audioDescription: "Stop 4. Safety. The nearest exit is behind you. The toilets are left.",
  touchNote: "You may touch the walls and door handles to find your way.",
  audioMore: "Use the reply card if you need help.", sensoryNote: "Alarms are loud.", media: {},
};

test("stopScript: intro, description, touch note in order", () => {
  const s = stopScript(stop, 4, 4);
  assert.deepEqual(s.parts, [
    "Stop 4 of 4. Safety, exits and toilets.",
    stop.audioDescription,
    "Touch: You may touch the walls and door handles to find your way.",
  ]);
  assert.equal(s.announce, "Stop 4: Safety, exits and toilets");
  assert.equal(s.full, s.parts.join(" "));
  assert.equal(s.more, "Use the reply card if you need help.");
});

test("stopScript: no audio description or touch note", () => {
  const s = stopScript({ ...stop, audioDescription: "", touchNote: null, audioMore: null }, 1, 3);
  assert.deepEqual(s.parts, ["Stop 1 of 3. Safety, exits and toilets.", "Here is how to stay safe."]);
  assert.equal(s.more, "");
});

test("sentences: one per utterance, long ones broken at commas", () => {
  assert.deepEqual(sentences("One. Two! Three?"), ["One.", "Two!", "Three?"]);
  const long = Array.from({ length: 30 }, (_, i) => `part ${i}`).join(", ") + ".";
  const pieces = sentences(long);
  assert.ok(pieces.length > 1);
  assert.ok(pieces.every((p) => p.length <= 180));
  assert.equal(pieces.join(" "), long);
});

test("pickVoice: local enhanced voice of the language first", () => {
  const voices = [
    { name: "Google UK English", lang: "en-GB", localService: false, default: false },
    { name: "Microsoft Hazel", lang: "en-GB", localService: true, default: true },
    { name: "Samantha (Enhanced)", lang: "en-US", localService: true, default: false },
    { name: "Amélie", lang: "fr-FR", localService: true, default: false },
  ];
  const g = globalThis as Record<string, unknown>;
  g.window = { speechSynthesis: {} };
  g.speechSynthesis = { getVoices: () => voices };
  g.SpeechSynthesisUtterance = class {};
  try {
    assert.equal(pickVoice("en")?.name, "Samantha (Enhanced)");
    assert.equal(pickVoice("fr")?.name, "Amélie");
    assert.equal(pickVoice("rw"), null);
  } finally {
    delete g.window; delete g.speechSynthesis; delete g.SpeechSynthesisUtterance;
  }
});

test("forVisitors: drops CHECK notes and placeholder sentences, everywhere", () => {
  assert.equal(
    forVisitors("The map hangs on a wall. CHECK: say which wall. It is old."),
    "The map hangs on a wall. It is old.",
  );
  assert.equal(forVisitors("Stop 4. The exit is [EXIT LOCATION]. Stay calm!"), "Stop 4. Stay calm!");
  assert.equal(forVisitors("CHECK: only a note."), "");
  assert.equal(forVisitors(null), "");
  const s = stopScript({
    ...stop,
    audioDescription: "CHECK: describe it. The desk is [DESK].",
    text: "A long desk. Ask at [DESK].",
    touchNote: "CHECK: confirm touching is allowed.",
    sensoryNote: "Quiet spot: [QUIET SPOT]. The room is loud.",
    audioMore: "CHECK: more.",
  }, 1, 4);
  assert.equal(s.description, "A long desk.");
  assert.equal(s.touch, "");
  assert.equal(s.sensory, "The room is loud.");
  assert.equal(s.more, "");
  assert.ok(!s.full.includes("CHECK") && !s.full.includes("["));
});
