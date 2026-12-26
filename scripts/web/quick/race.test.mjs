import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import vm from "node:vm";

const base = new URL("../../../site/public/quick/", import.meta.url);
const read = (name) => readFileSync(new URL(name, base), "utf8");
const api = vm.runInNewContext(
  read("courses.js") + "\n" + read("race.js") + "\n({makeRace,tick,reward,useItem,rides,courses,sample,finishJoke})",
);
const { makeRace, tick, reward, useItem, rides, courses, sample } = api;
const fresh = () => ({ xp: 0, wins: 0, finishes: 0, best: {} });

test("the bundle uses local assets and stable survey IDs", () => {
  const size = readdirSync(base, { recursive: true }).reduce((sum, file) => {
    const stat = statSync(new URL(file, base));
    return sum + (stat.isFile() ? stat.size : 0);
  }, 0);
  assert.ok(size < 2_000_000);
  assert.equal(
    courses.map((c) => c.id).join(","),
    "boardwalk,street,mixed,uman,jerusalem,haifa,rothschild,eilat,deadsea,intercity",
  );
  assert.equal(rides.length, 22);
  for (const [, portrait] of rides)
    assert.ok(statSync(new URL("racers/" + portrait + ".webp", base)).size > 0);
  const satire = rides.slice(16);
  assert.equal(satire.map(([name]) => name).join(","), "Eisenkot,Netanyahu,Bennett,Liberman,Golan,Ben Gvir");
  assert.equal(satire.map(([, portrait]) => portrait).join(","), "eisenkot,netanyahu,bennett,liberman,golan,bengvir");
  assert.ok(satire.every(([, , , vehicle]) => vehicle));
  assert.equal(new Set(satire.map((ride) => ride[3])).size, 6);
  for (const [, path] of read("index.html").matchAll(/(?:src|href)="([^"]+)"/g)) {
    assert.ok(new URL(path, base).href.startsWith(base.href));
    assert.ok(statSync(new URL(path, base)).isFile());
  }
  for (const c of courses) {
    assert.ok(c.places.length > 0);
    for (const k of ["bends", "hills", "widths"]) assert.ok(c[k].length > 100 && c[k].every(Number.isFinite));
  }
});

test("all ten courses and 22 rides finish with seven opponents and a single reward", () => {
  let podiums = 0;
  for (let course = 0; course < 10; course++)
    for (let ride = 0; ride < rides.length; ride++) {
      const r = makeRace(course, ride),
        profile = fresh();
      assert.equal(new Set([ride, ...r.bots.map((b) => b.ride)]).size, 8);
      assert.equal(reward(r, profile), undefined);
      for (let step = 0; step < 120 * 95 && !r.done; step++) {
        const next = r.drops.find((d) => d.z > r.z);
        const turn = (next?.x ?? 0) - r.x;
        const aim = turn * 2.4 + sample(r.route.bends, r.z / r.length) * 0.63;
        tick(r, aim, Math.abs(turn) > 0.15);
        if (r.item !== null) useItem(r);
      }
      assert.ok(r.done && r.time > 15 && r.time < 95);
      assert.ok(r.stars > 0);
      if (r.place <= 3) podiums++;
      const first = reward(r, profile);
      assert.ok(first.record && first.xp > 0);
      tick(r, 1, true);
      assert.equal(reward(r, profile), undefined);
      assert.equal(profile.finishes, 1);
      assert.equal(profile.xp, first.xp);
    }
  assert.ok(podiums > 0, "skilled steering should make a podium possible");
});

test("the speech follows an actual second-place finish and never awards a win", () => {
  for (let place = 1; place <= 8; place++) {
    const r = makeRace(0, 17), profile = fresh();
    r.z = r.length - 0.1;
    r.v = 39;
    for (const b of r.bots) b.z = r.length + (b.i < place - 1 ? 8 : -8);
    assert.equal(api.finishJoke(r), "");
    tick(r, 0, false);
    assert.ok(r.done);
    assert.equal(r.place, place);
    assert.equal(api.finishJoke(r).includes("victory speech"), place === 2);
    reward(r, profile);
    assert.equal(profile.wins, Number(place === 1));
  }
});

test("photo finishes use crossing order and speed before any post-line contact", () => {
  for (const gap of [0.05, 0.15]) {
    const r = makeRace(0, 0);
    r.v = 24;
    r.z = r.length - 0.06;
    r.x = 0;
    const b = r.bots[0];
    b.z = r.length - gap;
    b.v = 48;
    b.x = 0;
    tick(r, 0, false);
    assert.equal(r.place, gap === 0.05 ? 2 : 1);
    assert.equal(r.hit, 0);
    assert.ok(Math.abs(r.time - 0.06 / (24 + 16 / 120)) < 1e-10);
  }
});

test("the buggy sheds exactly six panels and the props stop moving in quiet mode", () => {
  const operations = [];
  const context = new Proxy({ globalAlpha: 1 }, {
    get: (target, key) => target[key] ?? ((...args) => operations.push([key, ...args])),
  });
  const draw = vm.runInNewContext(
    read("race.js") + "\n" + read("art.js") +
      "\nctx = context; (id, time, progress, moving) => paradeCar(id, rides[id][2], time, progress, moving)",
    { context },
  );
  for (let lost = 0; lost <= 6; lost++) {
    operations.length = 0;
    draw(18, 3, (lost + 0.5) / 7, true);
    const bolts = operations.filter(([op, , , rx, ry]) => op === "ellipse" && rx === 2 && ry === 2);
    assert.equal(bolts.length, 6 - lost);
  }
  for (let id = 16; id <= 21; id++) {
    operations.length = 0;
    draw(id, 1, 0.5, false);
    const first = operations.splice(0);
    draw(id, 2, 0.5, false);
    assert.deepEqual(operations, first);
  }
});

test("drift needs steering, a rail tap costs speed and boosts expire", () => {
  const r = makeRace(0, 0);
  r.v = 38;
  r.bots = [];
  for (let i = 0; i < 60; i++) tick(r, 0, true);
  assert.equal(r.charge, 0);
  for (let i = 0; i < 64; i++) tick(r, 0.52, true);
  tick(r, 0, false);
  assert.ok(r.boost > 0);
  for (let i = 0; i < 400; i++) tick(r, 0, false);
  assert.equal(r.boost, 0);
  r.x = 0.999;
  r.vx = 2;
  r.v = 38;
  r.hit = 0;
  tick(r, 1, true);
  assert.ok(r.v < 30 && r.x <= 1 && r.charge === 0);
});

test("each item has a concrete effect and is consumed", () => {
  const r = makeRace(4, 11);
  r.item = 0;
  useItem(r);
  assert.ok(r.boost > 0 && r.item === null);
  r.item = 1;
  useItem(r);
  assert.ok(r.bots.some((b) => b.slow > 0) && r.item === null);
  r.item = 2;
  useItem(r);
  assert.ok(r.shield > 0 && r.item === null);
});
test("Jerusalem launch requires a new midair press and clean landing", () => {
  for (const action of ["tap", "hold", "rail", "skip"]) {
    const r = makeRace(4, 13);
    r.bots = [];
    r.x = 0;
    r.z = r.launch - 0.1;
    r.v = 39;
    tick(r, 0, action === "hold");
    assert.ok(r.air > 0);
    for (let i = 0; i < 200 && r.air; i++) {
      if (action === "rail" && i === 15) {
        r.x = 0.999;
        r.vx = 2;
      }
      tick(r, 0, action === "hold" || (action !== "skip" && i === 6));
    }
    assert.equal(r.air, 0);
    assert.equal(r.boost > 0, action === "tap", action);
    assert.equal(!!r.trick, action === "tap" || action === "rail");
  }
});
test("Kotel blocks pickups, use, slowing and remote targeting", () => {
  const r = makeRace(4, 13);
  const at = (m) => (m * r.length) / r.route.meters;
  assert.ok(!r.drops.some((d) => d.z >= at(780) && d.z <= at(970)));
  r.z = at(750);
  r.bots = [r.bots[0]];
  r.bots[0].z = at(840);
  r.item = 1;
  useItem(r);
  assert.equal(r.bots[0].slow, 0);
  r.z = at(800);
  r.bots[0].slow = 2;
  for (const item of [0, 1, 2]) {
    r.item = item;
    useItem(r);
    assert.equal(r.item, item);
  }
  tick(r, 0, false);
  assert.equal(r.bots[0].slow, 0);
  r.z = at(980);
  useItem(r);
  assert.equal(r.item, null);
});
