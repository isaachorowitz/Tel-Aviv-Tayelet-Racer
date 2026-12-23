// Runs against `npm run dev` on this machine: node --test test/
import assert from "node:assert/strict";
import { randomBytes } from "node:crypto";
import { test } from "node:test";
const site = process.env.SITE ?? "http://127.0.0.1:8799";
const id = () => randomBytes(16).toString("hex");
const beat = (b, init = {}) => fetch(`${site}/api/beat`, { method: "POST", body: typeof b === "string" ? b : JSON.stringify(b), ...init });
const data = () => fetch(`${site}/stats/data`).then((r) => r.json());
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

test("one player is counted once, and each race once", async () => {
  const was = await data(), me = id();
  const first = await beat({ id: me, os: "mac", s: "menu", e: "open" }).then((r) => r.json());
  assert.equal(first.now, was.now + 1); assert.equal(first.next, 60);
  await wait(2100); await beat({ id: me, os: "mac", s: "race", e: "start" });
  await beat({ id: me, os: "mac", s: "race", e: "start" }); // sent twice by a bad connection
  await wait(2100); await beat({ id: me, os: "mac", s: "race", e: "finish" });
  await beat({ id: me, os: "mac", s: "menu", e: "" });
  const now = await data();
  assert.deepEqual([now.players - was.players, now.opens - was.opens, now.starts - was.starts, now.finishes - was.finishes, now.now - was.now], [1, 1, 1, 1, 1]);
  assert.equal(now.racing, was.racing); assert.equal(now.days[0].day, now.today); assert.ok(now.days[0].peak >= now.now);
});
test("refuses what the game never sends", async () => {
  for (const b of ["", "nonsense", "[]", { id: "x", e: "" }, { id: id().toUpperCase() + "G", e: "" }, { id: id(), e: "win" }, { id: id() }]) assert.equal((await beat(b)).status, 400, JSON.stringify(b));
  assert.equal((await beat({ id: id(), e: "", pad: "x".repeat(400) })).status, 413);
  assert.equal((await fetch(`${site}/api/beat`)).status, 405);
  assert.equal((await fetch(`${site}/api/other`)).status, 404);
});
test("the download counts and leads to the file", async () => {
  const was = await data();
  const r = await fetch(`${site}/download`, { redirect: "manual" });
  assert.equal(r.status, 302); assert.match(r.headers.get("location"), /^https:\/\/tayelet-files\.ziplyne\.agency\/TayeletRacer-[\d.]+\.dmg$/);
  await fetch(`${site}/download`, { method: "HEAD", redirect: "manual" }); await wait(300);
  assert.equal((await data()).downloads - was.downloads, 1);
});
test("the public count shows no more than one number", async () => {
  assert.deepEqual(Object.keys(await fetch(`${site}/api/now`).then((r) => r.json())), ["now"]);
});
