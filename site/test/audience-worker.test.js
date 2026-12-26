// Exercise the actual Worker and counter with in-memory fakes only.
import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import { test } from "node:test";

const hooks = registerHooks({
  resolve(specifier, context, next) {
    if (specifier === "cloudflare:workers") return {
      shortCircuit: true, url: "data:text/javascript,export class DurableObject { constructor(ctx,env) { this.ctx=ctx; this.env=env } }",
    };
    if (specifier === "./stats.html") return { shortCircuit: true, url: "data:text/javascript,export default ''" };
    if (/^\.\/[a-z-]+$/.test(specifier) && context.parentURL?.endsWith(".ts")) return next(specifier + ".ts", context);
    return next(specifier, context);
  },
});
const { default: worker, Counter } = await import("../src/index.ts");
hooks.deregister();

function fixture(t, total = 0, live = []) {
  let time = Date.UTC(2026,11,24,10), accesses = 0;
  t.mock.method(Date, "now", () => time);
  const ids = new Map(), kv = new Map([["total", total], ["live", live]]), cache = new Map();
  const storage = {
    kv: { get: key => kv.get(key), put: (key,value) => kv.set(key, value) },
    sql: { exec(query, id, day, last, os) {
      if (query.startsWith("INSERT INTO players")) {
        assert.ok(!ids.has(id));
        ids.set(id, { last, os });
      }
      if (query.startsWith("SELECT last")) return { toArray: () => ids.has(id) ? [ids.get(id)] : [] };
      if (query.startsWith("SELECT peak")) return { toArray: () => [] };
      if (query.startsWith("SELECT TOTAL")) return { one: () => ({}) };
      if (query.startsWith("SELECT * FROM days")) return { toArray: () => [] };
      assert.match(query, /^(CREATE TABLE|INSERT INTO days|INSERT INTO players)/);
    } },
  };
  const counter = new Counter({ storage }, {});
  const env = {
    COUNT: "on",
    COUNTER: { getByName(name) { assert.equal(name, "all"); accesses++; return counter; } },
    BEATS: { limit: () => ({ success:true }) },
  };
  globalThis.caches = { default: {
    match: key => cache.get(key.url)?.clone(),
    put: async (key, answer) => { cache.set(key.url, answer); },
  } };
  t.after(() => { delete globalThis.caches; });
  const request = (path, options) => worker.fetch(new Request("https://local.invalid/api/" + path, options), env, { waitUntil() {} });
  const beat = async (id, os) => {
    const body = JSON.stringify({ id, os, s:"menu", e:"open" });
    return (await request("beat", { method:"POST", body, headers:{ "Content-Length":String(body.length) } })).json();
  };
  return { env, counter, ids, request, beat, accesses: () => accesses, advance(ms) { time += ms; cache.clear(); } };
}

test("public reads, game beats and private stats share one total, even after online expiry", async t => {
  const f = fixture(t);
  const id = "a".repeat(32);
  assert.deepEqual(await f.beat(id, "ios"), { players:1, now:1, capped:false, next:60 });
  assert.equal(f.ids.get(id).os, "ios");
  await f.beat(id, "ios");
  const r = await f.request("audience?ignored=1");
  assert.equal(r.headers.get("Cache-Control"), "public, max-age=15");
  assert.deepEqual(await r.json(), { players:1, now:1, capped:false });
  const before = f.accesses();
  await f.request("audience?ignored=2");
  assert.equal(f.accesses(), before);
  assert.deepEqual(await (await f.request("now")).json(), { now:1 });
  f.advance(150001);
  assert.deepEqual(await (await f.request("audience")).json(), { players:1, now:0, capped:false });
  assert.equal((await f.beat(id, "ios")).players, 1);
  assert.equal((await f.beat("b".repeat(32), "android")).players, 2);
  assert.equal(f.counter.figures().players, 2);
});

test("mixed heartbeat intervals survive an unordered snapshot, renewal and expiry", t => {
  const now = Date.UTC(2026,11,24,10);
  const at = (age, every) => ({at:now-age, every, day:"2026-12-24", race:true});
  const f = fixture(t, 4, [
    ["recent",at(1,60)], ["gone",at(150001,60)],
    ["slow",at(250000,120)], ["renew",at(740000,300)],
  ]);
  assert.equal(f.counter.now(),3);
  assert.equal(f.counter.beat("renew","web",false,"").next,60);
  f.advance(50000);
  assert.equal(f.counter.now(),3);
  f.advance(1);
  assert.equal(f.counter.now(),2);
  f.advance(99999);
  assert.equal(f.counter.figures().racing,0);
  assert.equal(f.counter.now(),1);
  f.advance(1);
  assert.equal(f.counter.now(),0);
});

test("the storage ceiling reports a lower bound even while new IDs are online", async t => {
  const f = fixture(t, 1999999);
  const first = await f.beat("c".repeat(32), "mac");
  assert.equal(first.capped, true);
  await f.beat("d".repeat(32), "web");
  assert.equal(f.ids.size, 1);
  assert.deepEqual(await (await f.request("audience")).json(), { players:2000000, now:2, capped:true });
  assert.equal(f.counter.figures().capped, true);
});

test("disabled counting and rejected requests never touch the counter or fabricate totals", async t => {
  const f = fixture(t);
  assert.equal((await f.request("audience", { method:"POST" })).status, 405);
  f.env.BEATS.limit = () => ({ success:false });
  assert.equal((await f.request("audience")).status, 429);
  f.env.COUNT = "off";
  const off = await f.request("audience");
  assert.equal(off.status, 503);
  assert.equal((await off.json()).available, false);
  assert.deepEqual(await f.beat("a".repeat(32), "web"), { available:false, next:3600 });
  assert.equal(f.accesses(), 0);
});
