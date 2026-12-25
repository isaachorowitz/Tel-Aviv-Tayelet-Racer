// Eight people at 15 messages a second for 20 seconds. Every message has to reach the other seven.
import assert from "node:assert/strict";
import { test } from "node:test";
import { Player, newId, state, wait } from "./player.mjs";
const site = process.env.SITE ?? "http://127.0.0.1:8799";

test("a full race loses nothing", async (t) => {
  const headers = { "X-Test-Address": newId() }, { code } = await fetch(`${site}/api/rooms`, { method: "POST", headers, body: JSON.stringify({ v: 2, quicker: { lead: 200 } }) }).then((r) => r.json());
  const all = []; for (let i = 0; i < 8; ++i) all.push(await new Player(site, code, { racer: i, headers }).until("arrival", (p) => p.room));
  all[0].say({ t: "go" }); await Promise.all(all.map((p) => p.until("start", () => p.start))); await wait(300);
  const sent = new Map(), late = []; let got = 0;
  for (const p of all) p.onbin = (b) => { ++got; late.push(performance.now() - sent.get(`${b[12]}:${b.readInt32LE(4)}`)); };
  const from = performance.now(), each = 300;
  await Promise.all(all.map(async (p, i) => {
    for (let n = 0; n < each; ++n) { await wait(Math.max(0, from + i * 8 + n * (1000 / 15) - performance.now())); sent.set(`${p.kart}:${n}`, performance.now()); p.send(state(1, n, [{ k: p.kart }])); }
  }));
  const took = (performance.now() - from) / 1000; await wait(1000); late.sort((a, b) => a - b);
  t.diagnostic(`${got} of ${8 * 7 * each} arrived in ${took.toFixed(1)} s; added delay: median ${late[late.length >> 1].toFixed(2)} ms, 99th percentile ${late[Math.floor(late.length * 0.99)].toFixed(2)} ms`);
  assert.equal(got, 8 * 7 * each); assert.ok(all.every((p) => !p.closed)); all.forEach((p) => p.leave());
});
