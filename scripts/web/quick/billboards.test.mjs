import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const base = new URL("../../../site/public/quick/", import.meta.url);
const code = ["courses", "race", "art", "scene"]
  .map(name => readFileSync(new URL(name + ".js", base), "utf8")).join("\n");

test("the same drive shows both faces on every map in portrait and landscape", () => {
  // Keep the road projection, depth ordering and billboard drawing. Skip unrelated art.
  const text = [], boards = [];
  const noop = () => {};
  const context = new Proxy({
    fillText(value) { text.push(value); },
    fillRect(x, y, w, h) {
      if (x === 5 && y === 5 && w === 470 && h === 170 && this.globalAlpha >= 0.75)
        boards.push(this.fillStyle);
    },
  }, { get: (target, key) => target[key] ?? noop });
  const game = vm.runInNewContext(code + `
    skyline = kart = prop = pickup = poly = label = noop;
    ({draw, makeRace, courses})
  `, { noop });
  for (const [width, height] of [[390, 844], [844, 390], [1280, 720]]) {
    const canvas = { width, height, getContext: () => context };
    for (const [course, route] of game.courses.entries()) {
      const race = game.makeRace(course, 0);
      for (let slot = 0; slot < 6; slot++) {
        const id = route.id + " slot " + slot + " at " + width;
        text.length = boards.length = 0;
        const station = race.length * (0.1 + 0.158 * slot);
        for (let d = 16; d <= 82; d += 2) {
          race.z = station - d;
          game.draw(canvas, race, 0, false, 0);
        }
        if (route.id === "jerusalem" && (slot === 0 || slot === 2)) {
          assert.deepEqual(boards, [], id);
          assert.deepEqual(text, [], id);
        } else if ([0, 3, 4].includes(slot)) {
          assert.ok(boards.includes("#fff5df"), id);
          assert.deepEqual(text.slice(0, 4), ["baba", "Translate and", "speak Hebrew", "Download at itsbaba.com"], id);
        } else {
          assert.ok(boards.includes("#f4f0e4"), id);
          assert.deepEqual(text, [], id);
        }
      }
    }
  }
});

test("a bend cannot move the board or its footing onto the road", () => {
  let left, scale, signs = 0, feet = 0;
  const noop = () => {};
  const context = new Proxy({
    translate(x) { left = x; },
    scale(s) { scale = s; },
    fillRect(x, y, width, height) {
      const panel = width === 480 && height === 184;
      const foot = width === 40 && height === 7 && y === 213;
      if (!panel && !foot) return;
      if (panel) signs++; else feet++;
      const inner = left + (x + (side < 0 ? width : 0)) * scale;
      assert.ok(side * (inner - road) >= half * 1.09 - 1e-6, JSON.stringify({inner, road, half, side, panel}));
    }
  }, { get: (obj, key) => obj[key] ?? noop });
  const project = vm.runInNewContext(code + `
    ctx = context;
    (width, height, side, x, w, d) => {
      W = width; H = height;
      projectBoard({ side, baba: false }, x, H * .47, w, d);
    }
  `, { context });
  let side, road, half;
  for (const [width, height] of [[390, 844], [844, 390], [1280, 720]]) {
    for (side of [-1, 1]) for (let offset = -4; offset <= 4; offset++) {
      for (let d = 10; d <= 92; d += 2) {
        half = Math.min(width * .46, height * .72) * 9 / (d + 9);
        road = width * (.5 + offset * .075);
        project(width, height, side, road, half, d);
      }
    }
  }
  assert.ok(signs > 0 && signs === feet);
});
