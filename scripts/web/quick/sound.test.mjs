import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const base = new URL("../../../site/public/quick/", import.meta.url);
const code = ["courses", "race", "sound"]
  .map((file) => readFileSync(new URL(file + ".js", base), "utf8")).join("\n");

async function setup(clips) {
  let loader;
  const active = new Set();
  const globals = {
    atob, window: { raceBank: Object.fromEntries(clips.map((key) => [key, btoa(key)])) },
    document: { createElement: () => ({}), head: { appendChild(el) { loader = el; } } },
  };
  const api = vm.runInNewContext(code + "\n({raceSound, makeRace, courses})", globals);
  const connect = (next) => next;
  const parameter = () => ({ setTargetAtTime(value) { this.value = value; } });
  const sound = api.raceSound({
    currentTime: 0,
    createDynamicsCompressor: () => ({ connect, threshold: {}, ratio: {} }),
    createGain: () => ({ connect, gain: parameter(), disconnect() {} }),
    decodeAudioData: async (data) => Buffer.from(data).toString(),
    createBufferSource: () => ({
      playbackRate: parameter(), disconnect() {},
      connect(node) { this.level = node.gain; return node; },
      start() { active.add(this); },
      stop() { active.delete(this); this.onended(); },
    }),
  });
  assert.equal(loader.src, "race-bank.js");
  await loader.onload();
  return { ...api, sound, active };
}

const beds = ["Surf", "DryWind", "Boulevard", "Alley"];
const clips = [...beds, "Motor_Idle", "Motor_Low", "Motor_Mid", "Motor_High",
  "Scrub", "Tarmac", "Music_Balagan", "Turbo", "Finish", "V_Savta_Win"];

test("course changes leave one ambience, quiet zone lowers the music and pausing stops every source", async () => {
  const { sound, active, makeRace, courses } = await setup(clips);
  const gain = (name) => [...active].find((s) => s.buffer === name).level.value;
  for (const [index, course] of courses.entries()) {
    const r = Object.assign(makeRace(index, 0), { time: 3, v: 38, held: true, steer: .8 });
    assert(sound.drive(r));
    const layers = [...active].filter((s) => beds.includes(s.buffer));
    assert.equal(layers.length, 1);
    if (["jerusalem", "uman", "rothschild", "intercity"].includes(course.id))
      assert.notEqual(layers[0].buffer, "Surf");
    if (course.id === "jerusalem") {
      const normal = gain("Music_Balagan");
      r.z = r.quietStart;
      sound.drive(r);
      assert(gain("Music_Balagan") < normal / 4);
    }
    assert(gain("Scrub") > 0 && gain("Tarmac") > 0);
    r.air = 1;
    sound.drive(r);
    assert.equal(gain("Scrub") + gain("Tarmac"), 0);
    for (let i = 0; i < 20; ++i) sound.cue(740, r);
    assert.equal([...active].filter((s) => !s.loop).length, 6);
    sound.stop();
    assert.equal(active.size, 0);
  }
});

test("satire drivers use the finish cue without a winner voice", async () => {
  const { sound, active } = await setup(clips);
  for (let ride = 16; ride <= 21; ride++) {
    sound.cue(880, { place: 1, ride });
    assert.deepEqual([...active].map((s) => s.buffer), ["Finish"]);
    sound.stop();
  }
});

test("only a winner speaks and a missing bank leaves the original tone path active", async () => {
  const { sound, active } = await setup(clips);
  sound.cue(880, { place: 2, ride: 0 });
  assert.deepEqual([...active].map((s) => s.buffer), ["Finish"]);
  sound.stop();
  sound.cue(880, { place: 1, ride: 0 });
  assert.deepEqual([...active].map((s) => s.buffer), ["V_Savta_Win", "Finish"]);
  const silent = await setup([]);
  assert.equal(silent.sound.drive(silent.makeRace(0, 0)), false);
  assert.equal(silent.sound.cue(740), false);
  assert.equal(silent.active.size, 0);
});
