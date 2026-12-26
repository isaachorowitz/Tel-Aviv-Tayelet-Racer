// Runs against `npm run dev` on this machine, with real connections: node --test "test/*.test.js"
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { get } from "node:http";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, test } from "node:test";
import { Player, item, newId, state, wait } from "./player.mjs";
const site = process.env.SITE ?? "http://127.0.0.1:8799";

/** A test's own home or office, so the limits for each address do not mix. */
function place() {
  const headers = { "X-Test-Address": newId() }, all = [];
  const ask = (path, b = {}, on = site) => fetch(`${on}/api/rooms${path}`, { method: "POST", headers, body: JSON.stringify({ v: 2, ...b }) });
  return {
    headers, ask, look: (code) => fetch(`${site}/api/rooms/${code}?v=2`, { headers }),
    room: async (quicker) => (await ask("", { quicker }).then((r) => r.json())).code,
    quick: async (enter = false, quicker, like = "") => (await ask(`/quick?${enter ? "enter=1" : ""}${like}`, { quicker }).then((r) => r.json())).code,
    join: (code, o = {}, on = site) => { const p = new Player(on, code, { headers, ...o }); all.push(p); return p.until("arrival", () => p.room || p.closed); },
    end: () => all.forEach((p) => p.leave()),
  };
}
/** A private room with some people in it, racing. The signal comes at once unless `lead` says otherwise. */
async function race(n, quicker = {}, setup = { field: n }) {
  const at = place(), code = await at.room({ lead: 0, ...quicker }), all = [];
  for (let i = 0; i < n; ++i) all.push(await at.join(code, { racer: i }));
  all[0].say({ t: "set", setup }); all[0].say({ t: "go" });
  for (const p of all) await p.until("start", () => p.start && p.room.state === "race");
  return { at, code, all };
}
const kinds = (p) => p.log.map((m) => (Buffer.isBuffer(m) ? "state" : m.t));

// On a busy computer the short waits below run over when everything goes at once: AT_ONCE=1 takes the tests one by one.
describe("rooms", { concurrency: Number(process.env.AT_ONCE) || true }, () => {
  test("a returning unfinished driver cancels the moving rival countdown without repeated room updates", async t => {
    const { at, code, all: [a, b] } = await race(2, {}, { field: 3 });
    t.after(at.end);
    const rival = a.start.grid.findIndex(g => g.seat === -1);
    a.drive(15, k => ({ k, v: 22 }));
    await b.until("moving rival", () => b.bin.length);
    b.leave();
    await a.until("guest away", () => a.karts.includes(b.kart));
    a.done();
    const back = await at.join(code, { id: b.id });
    await back.until("host crossed", () => back.log.some(m => m.t === "done" && m.k === a.kart));
    back.say({ t: "back" });
    await back.until("guest driving", () => !back.seat.away);
    back.drive();
    const snapshots = () => back.log.filter(m => m.t === "room").length;
    const count = snapshots();
    await wait(10_800);
    assert.equal(back.over, null);
    assert.equal(snapshots(), count, "the expired timer must not wake the room again");
    back.done(12000);
    await a.until("guest crossed", () => a.log.some(m => m.t === "done" && m.k === back.kart));
    assert.equal(a.over, null, "the rival gets its window when the last driver actually finishes");
    a.done(13000, rival);
    await back.until("results", () => back.over);
    assert.equal(back.over.results.find(d => d.k === rival).ms, 13000);
  });

  test("a reserved driver receives missed results before the rematch lobby", async t => {
    const { at, code, all: [a, b] } = await race(2);
    t.after(at.end);
    b.leave();
    await a.until("guest away", () => a.karts.includes(b.kart));
    a.done(42000, b.kart);
    a.done(43000);
    await a.until("results", () => a.over);
    a.say({ t: "again" });
    await a.until("rematch", () => a.room.state === "lobby");
    const back = await at.join(code, { id: b.id });
    assert.equal(back.room.state, "lobby");
    assert.deepEqual(kinds(back).slice(0, 2), ["over", "room"]);
    assert.deepEqual(back.over, a.over);
    a.say({ t: "go" });
    await back.until("next race", () => back.start?.race === 2);
    assert.equal(back.over, null);
  });

  test("a spectator reconnecting in a reused seat gets no previous driver's results", async t => {
    const { at, code, all: [a, b] } = await race(2, { keep: 300 });
    t.after(at.end);
    b.leave();
    await a.until("reservation released", () => a.room.players.length === 1);
    a.done();
    await a.until("results", () => a.over);
    const spectator = await at.join(code);
    assert.equal(spectator.room.you, b.room.you);
    const back = await at.join(code, { id: spectator.id });
    assert.equal(back.room.state, "over");
    assert.equal(back.over, null);
  });

  test("players get one result for a moving rival behind the last human", async (t) => {
    const { at, all: [a, b] } = await race(2, {}, { field: 3 });
    t.after(at.end);
    const rival = a.start.grid.findIndex(g => g.seat === -1);
    a.tell([{ k: a.kart }, { k: rival, v: 22 }]);
    await b.until("rival in motion", () => b.bin.length);
    b.done(83000); a.done(83100);
    await b.until("last player finished", () => b.log.some(m => m.t === "done" && m.k === a.kart));
    assert.equal(b.over, null);
    a.done(84999, rival);
    await b.until("shared times", () => a.over && b.over);
    assert.deepEqual(a.over, b.over);
    assert.equal(b.over.results.find(d => d.k === rival).ms, 84999);
  });
  test("a moving rival keeps its finish window through a full reconnect", async t => {
    const { at, code, all: [a,b] } = await race(2, {}, { field: 3 });
    t.after(at.end);
    const k = a.start.grid.findIndex(g => g.seat === -1);
    a.tell([{ k:a.kart }, { k, v:21 }]);
    await b.until("rival", () => b.bin.length);
    b.done(70000); a.done(70200);
    await b.until("human finish", () => b.log.some(m => m.t === "done" && m.k === a.kart));
    a.ws.close(); b.ws.close();
    await b.until("connections closed", () => a.closed && b.closed);
    const back = await at.join(code, {id:a.id});
    await back.until("room recovered", () => back.over || back.start);
    assert.equal(back.over,null);
    back.say({t:"back"});
    await back.until("bot restored", () => back.karts.includes(k) && !back.seat.away);
    back.done(72100,k);
    await back.until("results", () => back.over);
    assert.equal(back.over.results.find(r => r.k === k).ms,72100);
  });
  test("a private room: arriving, rules, names, start, finish and again", async () => {
    const at = place(), code = await at.room({ lead: 300 });
    assert.match(code, /^[1-9]\d{4}$/);
    const a = await at.join(code, { name: "Noa\u202e the Longest Name", racer: 2 }), b = await at.join(code, { name: "Dan", racer: 99 });
    await a.until("both there", () => a.room.players.length === 2);
    assert.deepEqual(a.room, { t: "room", code, public: false, you: 0, host: 0, state: "lobby", setup: { course: 0, balagan: true, sunset: false, level: 1, field: 8 }, startsAt: 0,
      players: [{ seat: 0, racer: 2, name: "Noa the Long", ready: false, away: false }, { seat: 1, racer: 0, name: "Dan", ready: false, away: false }] });
    assert.deepEqual(await at.look(code).then((r) => r.json()), { open: true, players: 2 });
    b.say({ t: "set", setup: { field: 1 } }); b.say({ t: "go" }); b.ws.send("not json"); b.ws.send("null"); b.say({ t: "me", ready: true, racer: 9 }); b.say({ t: "me", racer: 8 });
    a.say({ t: "set", setup: { course: 3, sunset: true, level: 9, field: 5 } }); a.say({ t: "set", setup: { course: 10 } });
    await a.until("rules and readiness", () => a.room.setup.course === 3 && a.room.players[1].racer === 8);
    assert.deepEqual(a.room.setup, { course: 3, balagan: true, sunset: true, level: 1, field: 5 }); assert.equal(a.room.players[1].ready, true); assert.equal(a.start, null);
    a.say({ t: "ping", c: 12.5 }); await a.until("pong", () => a.log.some((m) => m.t === "pong"));
    const pong = a.log.find((m) => m.t === "pong"); assert.equal(pong.c, 12.5); assert.ok(Math.abs(pong.s - Date.now()) < 1000);
    a.say({ t: "go" }); await b.until("start", () => b.room.state === "race");
    const { start } = b; assert.deepEqual(start, a.start); assert.equal(start.race, 1); assert.equal(start.grid.length, 5);
    assert.deepEqual(start.grid.map((g) => g.seat).sort(), [-1, -1, -1, 0, 1]); assert.equal(new Set(start.grid.map((g) => g.racer)).size, 5);
    assert.equal(start.grid.find((g) => g.seat === 0).name, "Noa the Long"); assert.ok(start.seed > 0 && Number.isInteger(start.seed));
    assert.ok(kinds(b).indexOf("start") < b.log.findIndex((m) => m.t === "room" && m.state === "race"));
    a.drive(); b.drive(); await wait(400);
    const rival = start.grid.findIndex((g) => g.seat === -1);
    b.done(1, rival); b.done(1, a.kart); a.done(9000, rival); b.done(8000); b.done(7000);
    await a.until("b's finish", () => a.log.some((m) => m.t === "done")); a.done(8500);
    await b.until("over", () => b.over);
    assert.deepEqual(b.over.results.slice(0, 3), [{ k: b.kart, ms: 8000, hits: 2 }, { k: a.kart, ms: 8500, hits: 2 }, { k: rival, ms: 9000, hits: 2 }]);
    assert.deepEqual(b.over.results.slice(3).map((r) => r.ms), [0, 0]);
    assert.deepEqual(a.log.filter((m) => m.t === "done"), [{ t: "done", race: 1, k: b.kart, ms: 8000, hits: 2 }]);
    await b.until("results", () => b.room.state === "over"); b.say({ t: "again" }); a.say({ t: "again" });
    await a.until("lobby", () => a.room.state === "lobby"); assert.equal(a.room.players[1].ready, false); assert.equal(a.room.host, 0);
    a.say({ t: "go" }); await a.until("second race", () => a.start.race === 2); at.end();
  });

  test("refusals say why", async () => {
    const at = place(), code = await at.room(), free = await at.look("10000").then((r) => (r.status === 404 ? "10000" : "10001"));
    for (const path of ["", "/quick"]) {
      const old = await at.ask(path, { v: 1 }); assert.equal(old.status, 426); assert.deepEqual(await old.json(), { refused: 4001 });
    }
    const lookup = await fetch(`${site}/api/rooms/${code}?v=1`, { headers: at.headers });
    assert.equal(lookup.status, 426); assert.deepEqual(await lookup.json(), { refused: 4001 });
    assert.equal((await at.join(code, { v: 1 })).closed, 4001); assert.equal((await at.join(code, { v: 3 })).closed, 4001); assert.equal((await at.join(free)).closed, 4003);
    assert.equal((await at.look(free)).status, 404); assert.equal((await at.ask("", { v: 7 })).status, 426);
    for (const body of ["", "[]", "{}"]) assert.equal((await fetch(`${site}/api/rooms`, { method: "POST", headers: at.headers, body })).status, 400);
    assert.equal((await fetch(`${site}/api/rooms`, { method: "POST", body: "x".repeat(400) })).status, 413); assert.equal((await fetch(`${site}/api/rooms`)).status, 405);
    assert.equal((await fetch(`${site}/api/rooms/1234/ws?v=2`)).status, 404); assert.equal((await fetch(`${site}/api/rooms/${code}/ws?v=2&id=${newId()}`)).status, 426);
    // Another website is turned away before anything opens. The game's page and a native game are not.
    const from = (Origin) => ({ headers: { ...at.headers, Origin } });
    for (const bad of ["https://example.com", "null", "https://tayelet.ziplyne.agency.example.com", "http://tayelet.ziplyne.agency.example.com"]) assert.equal((await at.join(code, from(bad))).closed, 1006, bad);
    for (const good of ["https://tayelet.ziplyne.agency", "http://tayelet.ziplyne.agency", "http://localhost:8811"]) assert.equal((await at.join(code, from(good))).closed, 0, good);
    at.end();
  });

  test("a full room, and a late arrival who never gets a seat with a kart", async () => {
    const { at, code, all } = await race(7, { keep: 300 }, { field: 8 });
    all.forEach((p) => p.drive());
    const late = await at.join(code, { racer: 7 });
    assert.equal(late.room.state, "race"); assert.equal(late.room.you, 7); assert.equal(late.start, null);
    assert.equal((await at.join(code)).closed, 4002); assert.deepEqual(await at.look(code).then((r) => r.json()), { open: false, players: 8 });
    late.send(state(1, 0, [{ k: 0 }])); await late.until("others' karts", () => late.bin.length > 20);
    all[6].leave(); await late.until("an empty seat", () => late.room.players.length === 7);
    assert.equal((await at.join(code)).closed, 4002, "that seat still has a kart in the race");
    all.slice(0, 6).forEach((p) => p.done()); await late.until("over", () => late.room.state === "over");
    assert.equal((await at.join(code)).room.you, 6); at.end();
  });

  test("karts are passed on unchanged, and only by whoever they belong to", async () => {
    const at = place(), code = await at.room({ lead: 5600 }), a = await at.join(code), b = await at.join(code, { racer: 1 }), c = await at.join(code, { racer: 2 });
    a.say({ t: "set", setup: { field: 4 } }); a.say({ t: "go" }); await c.until("start", () => c.room.state === "race");
    const rival = a.start.grid.findIndex((g) => g.seat === -1), mine = state(1, -5000, [{ k: a.kart, x: 1, y: -2, z: 3, yaw: 1, v: 20 }, { k: rival, x: 9 }]);
    a.send(mine); await wait(200); assert.equal(b.bin.length, 0, "nothing earlier than five seconds before the signal");
    await wait(Math.max(0, a.start.at - 4950 - Date.now())); a.send(mine); a.send(item(1, rival));
    await b.until("both messages", () => b.bin.length === 2); assert.deepEqual(b.bin, [mine, item(1, rival)]); await c.until("both messages", () => c.bin.length === 2); assert.equal(a.bin.length, 0);
    const ok = state(1, 0, [{ k: b.kart }]), long = Buffer.concat([ok, Buffer.alloc(1)]), none = Buffer.from(ok), odd = Buffer.from(ok); none[8] = 0; odd[0] = 3;
    for (const bad of [state(2, 0, [{ k: b.kart }]), state(1, 0, [{ k: rival }]), state(1, 0, [{ k: b.kart }, { k: a.kart }]), state(1, 0, [{ k: b.kart + 32 }]), item(1, a.kart), item(1, 200), long, none, odd, Buffer.alloc(0), Buffer.alloc(5)]) b.send(bad);
    b.send(ok); await a.until("the good one", () => a.bin.length); await wait(150); assert.deepEqual(a.bin, [ok]); assert.equal(b.closed, 0); at.end();
  });

  test("v2 relays the eleven new items and timers and drops malformed, stale and foreign packets", async (t) => {
    const at = place(), code = await at.room({ lead: 0 }); t.after(at.end);
    const a = await at.join(code, { racer: 9 }), b = await at.join(code, { racer: 16 });
    a.say({ t: "me", racer: 21 }); a.say({ t: "me", racer: 22 });
    a.say({ t: "set", setup: { field: 2, course: 3 } }); a.say({ t: "go" });
    await b.until("race", () => b.start && b.room.state === "race");
    assert.equal(b.start.setup.course, 3); assert.equal(b.start.grid[a.kart].racer, 21);
    assert.equal(b.start.grid[b.kart].racer, 16);
    const good = state(1, 100, [{ k: a.kart, item: 14, smoke: 11, arak: 22, ride: 33, mercy: 44 }]);
    assert.equal(good.length, 52); assert.deepEqual([...good.subarray(48)], [11, 22, 33, 44]);
    a.send(good);
    const uses = [11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21].map((index) => item(1, a.kart, index));
    for (const use of uses) { assert.equal(use.length, 32); a.send(use); }
    for (const [offset, value] of [[1, 2], [2, 1], [4, 6], [5, b.kart], [6, 2], [7, 22], [10, 254]]) {
      const bad = Buffer.from(uses[0]); bad[offset] = value; a.send(bad);
    }
    for (const v of [NaN, Infinity, -Infinity, 1e30]) for (const offset of [12, 16, 20, 24, 28]) {
      const bad = Buffer.from(uses[1]); bad.writeFloatLE(v, offset); a.send(bad);
    }
    const hit = item(1, a.kart, 14); hit[4] = 1; hit[6] = b.kart; hit.writeFloatLE(2.4, 12); hit.writeFloatLE(-1, 16);
    for (const [offset, value] of [[12, -1], [12, 900], [16, 0], [20, 3]]) {
      const bad = Buffer.from(hit); bad.writeFloatLE(value, offset); a.send(bad);
    }
    const boost = Buffer.from(hit); boost[7] = 13; a.send(boost); a.send(hit);
    a.send(good.subarray(0, 48)); a.send(uses[0].subarray(0, 31));
    a.send(state(1, 99, [{ k: a.kart }])); a.send(state(1, 200, [{ k: a.kart }, { k: a.kart }]));
    for (const index of [-2, 22]) a.send(state(1, 200, [{ k: a.kart, item: index }]));
    const end = state(1, 201, [{ k: a.kart }]); a.send(end);
    await b.until("end marker", () => b.bin.at(-1)?.equals(end));
    assert.deepEqual(b.bin, [good, ...uses, hit, end]);
    b.ws.send("א".repeat(1025)); await b.until("UTF-8 byte limit", () => b.closed); assert.equal(b.closed, 4005);
  });

  test("foreign state cannot keep a silent host in charge, and a reconnect recovers missed results", async (t) => {
    const { all: [a, b], at, code } = await race(2); t.after(at.end); b.drive();
    const fake = setInterval(() => a.send(state(1, Date.now() - a.start.at, [{ k: b.kart }])), 150);
    t.after(() => clearInterval(fake));
    await b.until("new host", () => b.room.host === b.room.you && b.room.players[0].away);
    a.leave(); b.done(); await b.until("results", () => b.over);
    const again = await at.join(code, { id: a.id }); assert.deepEqual(again.over, b.over);
    assert.equal(again.room.state, "over"); assert.equal(again.room.host, b.room.you);
  });

  test("somebody quiet for 2.5 seconds is driven by the host, and comes back in the right order", async () => {
    const { all: [a, b, c], at } = await race(3, {}, { field: 4 });
    [a, b, c].forEach((p) => p.drive()); await wait(600); const rival = a.start.grid.findIndex((g) => g.seat === -1);
    assert.deepEqual(a.karts, [a.kart, rival].sort());
    const from = Date.now(); a.park(); await b.until("a away", () => b.room.players[0].away); const took = Date.now() - from;
    assert.ok(took > 2300 && took < 3300, `took ${took}`);
    // The very message that says the host is away already names the next one.
    assert.equal(b.log.find((m) => m.t === "room" && m.players[0].away).host, 1); assert.deepEqual(b.karts, [b.kart, a.kart, rival].sort());
    await wait(300); const heard = a.bin.length, was = a.log.length; a.done(); a.send(state(1, 1, [{ k: a.kart }]));
    await c.until("the host with a's kart", () => c.bin.some((m) => m[8] === 3)); await wait(300);
    assert.equal(a.bin.length, heard, "nothing but text for somebody who is away"); assert.equal(c.log.some((m) => m.t === "done"), false);
    a.say({ t: "back" }); await a.until("back", () => !a.seat.away);
    const news = a.log.slice(was), room = news.findIndex((m) => m.t === "room"), first = news.slice(0, room);
    assert.equal(first.length, 2); assert.ok(first.every(Buffer.isBuffer));
    assert.ok(first.some((m) => m[8] === 3 && [0, 1, 2].some((i) => m[12 + 40 * i] === a.kart)), "the host's last word on a's own kart"); assert.ok(first.some((m) => m[8] === 1 && m[12] === c.kart));
    assert.equal(a.room.host, 1); a.drive(); await c.until("a's kart from a", () => c.bin.at(-1)[8] === 1 && c.bin.at(-1)[12] === a.kart);
    // The host may finish the race for somebody who is away. That does not keep the others, or hurry them.
    c.park(); await a.until("c away", () => a.room.players[2].away); b.done(5, c.kart); await a.until("c's kart done", () => a.log.some((m) => m.t === "done")); assert.equal(a.over, null);
    a.done(); b.done(); await a.until("over", () => a.over); assert.equal(a.over.results.filter((r) => r.ms).length, 3); at.end();
  });

  test("when everybody goes quiet at once the line stood still, and nobody loses their kart", async () => {
    const { all: [a, b], at } = await race(2, {}, { field: 3 }); a.drive(); b.drive(); await wait(500);
    a.park(); b.park(); await wait(4000); assert.deepEqual(a.room.players.map((p) => p.away), [false, false]);
    b.drive(); await b.until("a away", () => b.room.players[0].away); assert.equal(b.room.players[1].away, false); at.end();
  });

  test("a lost connection gets its seat back", async () => {
    const { all: [a, b], at, code } = await race(2, { keep: 1500 });
    b.drive(); a.drive(); a.leave(); await b.until("a away, b host", () => b.room.players[0].away && b.room.host === 1);
    const again = await at.join(code, { id: a.id }); assert.deepEqual(again.start, a.start); assert.equal(again.room.you, 0); assert.equal(again.seat.away, true);
    assert.deepEqual(kinds(again).slice(0, 2), ["start", "room"]); again.say({ t: "back" }); await again.until("there", () => !again.seat.away); again.drive(); assert.deepEqual(again.karts, [again.kart]);
    // The same player from somewhere else: the first one is told, and its closing takes nothing from the second.
    const twin = await at.join(code, { id: a.id }); await again.until("sent off", () => again.closed); assert.equal(again.closed, 4006); await wait(200); assert.equal(twin.closed, 0); assert.equal(b.room.players.length, 2);
    twin.leave(); await b.until("a gone for good", () => b.room.players.length === 1, 4000); assert.deepEqual(b.karts, [0, 1]);
    b.done(); await b.until("over", () => b.over); assert.equal(b.over.results.length, 2);
    // In the lobby nobody is marked away on return, and the host's place goes to who has been there longest.
    b.say({ t: "again" }); await b.until("lobby", () => b.room.state === "lobby"); const c = await at.join(code), d = await at.join(code); b.leave();
    await d.until("c host", () => d.room.host === c.room.you); const home = await at.join(code, { id: b.id }); assert.equal(home.room.you, 1); assert.equal(home.seat.away, false); assert.equal(home.start, null); at.end();
  });

  test("everyone leaving in the middle of a race ends it, and the empty room goes", async () => {
    const { all, at, code } = await race(3, { keep: 400, empty: 1500 }); all.forEach((p) => p.drive()); await wait(300); at.end(); await wait(900);
    assert.deepEqual(await at.look(code).then((r) => r.json()), { open: true, players: 0 }); const next = await at.join(code); assert.equal(next.room.state, "over"); assert.equal(next.room.host, next.room.you);
    next.say({ t: "again" }); await next.until("lobby", () => next.room.state === "lobby"); next.leave(); await wait(2200); assert.equal((await at.look(code)).status, 404); assert.equal((await at.join(code)).closed, 4003);
  });

  test("no race lasts for ever", async () => {
    const [none, one, quiet] = await Promise.all([race(2, { race: 1500 }), race(2, { rest: 1200 }), race(1, { keep: 1200 })]);
    [...none.all, ...one.all].forEach((p) => p.drive());
    const a = none.all[0]; await a.until("the time limit", () => a.over, 3000); assert.deepEqual(a.over.results.map((r) => r.ms), [0, 0]);
    const [b, c] = one.all; b.done(); await c.until("the end after the first finisher", () => c.over, 3000); assert.deepEqual(c.over.results.map((r) => r.ms), [1000, 0]);
    // Alone and in another tab: the race waits a while, and then lets go.
    const d = quiet.all[0]; await d.until("away", () => d.seat.away); assert.equal(d.over, null); d.say({ t: "back" }); await d.until("back", () => !d.seat.away);
    await d.until("away again", () => d.seat.away); await d.until("over", () => d.over, 3000); for (const r of [none, one, quiet]) r.at.end();
  });

  test("too much is refused, a hiccup is not", async () => {
    const { all: [a, b, c], at, code } = await race(3); [a, b, c].forEach((p) => p.drive());
    for (let i = 0; i < 100; ++i) b.send(state(1, i, [{ k: b.kart }])); await c.until("the late messages", () => c.bin.filter((m) => m[12] === b.kart).length >= 100); assert.equal(b.closed, 0);
    for (let i = 0; i < 400; ++i) c.send(Buffer.alloc(12)); await c.until("closed", () => c.closed); assert.equal(c.closed, 4005);
    b.send(Buffer.alloc(2049)); await b.until("closed", () => b.closed); assert.equal(b.closed, 4005);
    const d = await at.join(code), big = "x".repeat(2000); for (let i = 0; i < 60; ++i) d.ws.send(big); await d.until("closed", () => d.closed); assert.equal(d.closed, 4005); assert.equal(a.closed, 0); at.end();
  });

  test("a room that nobody uses, or that is too old, closes", async () => {
    const at = place(), [idle, old] = await Promise.all([at.room({ idle: 1500 }), at.room({ life: 2500 })]), a = await at.join(idle), b = await at.join(old);
    const pings = setInterval(() => { if (!a.closed) a.say({ t: "ping", c: 1 }); if (!b.closed) b.say({ t: "me", ready: true }); }, 200);
    await a.until("idle", () => a.closed, 4000); assert.equal(a.closed, 4003); await b.until("old", () => b.closed, 4000); assert.equal(b.closed, 4003); clearInterval(pings); await wait(200); assert.equal((await at.look(idle)).status, 404);
  });

  test("repeated unchanged settings cannot hold a lobby open or flood peers", async (t) => {
    const at = place(); t.after(at.end);
    const code = await at.room({ idle: 900 }), a = await at.join(code), b = await at.join(code);
    await a.until("both seats", () => a.room.players.length === 2);
    b.say({ t: "ping", c: 1 }); await b.until("initial pong", () => b.log.some((m) => m.t === "pong"));
    const count = b.log.length;
    const timer = setInterval(() => {
      if (a.ws.readyState !== 1) return;
      a.say({ t: "me", ready: false }); a.say({ t: "set", setup: { course: 0 } });
    }, 100);
    t.after(() => clearInterval(timer));
    await wait(1500);
    assert.equal(b.log.length, count);
    assert.equal((await at.look(code)).status, 404);
    await b.until("idle expiry", () => b.closed, 1500); assert.equal(b.closed, 4003); assert.equal(a.closed, 4003);
  });

  test("a lobby that slept remembers everyone", async () => {
    const at = place(), code = await at.room({ lead: 0 }), a = await at.join(code, { name: "Noa", racer: 3 }), b = await at.join(code, { name: "Dan", racer: 4 });
    a.say({ t: "set", setup: { course: 1, field: 3 } }); b.say({ t: "me", ready: true }); await wait(14_000); const n = a.log.length;
    b.say({ t: "me", racer: 5 }); await a.until("the change", () => a.log.length > n);
    assert.deepEqual(a.room.players, [{ seat: 0, racer: 3, name: "Noa", ready: false, away: false }, { seat: 1, racer: 5, name: "Dan", ready: true, away: false }]); assert.equal(a.room.setup.course, 1);
    a.say({ t: "go" }); await b.until("start", () => b.start); a.drive(); await b.until("karts", () => b.bin.length > 3); at.end();
  });

  test("one address cannot take all the rooms", async () => {
    const at = place(), all = await Promise.all(Array.from({ length: 62 }, () => at.ask("", { quicker: { empty: 1500 } }).then((r) => r.status)));
    assert.equal(all.filter((s) => s === 200).length, 40); assert.equal(all.filter((s) => s === 429).length, 22); assert.equal((await place().ask("")).status, 200);
  });

  test("the numbers for /stats", async () => {
    const data = () => fetch(`${site}/stats/data`).then((r) => r.json()), was = await data(), { all, at } = await race(2); all.forEach((p) => p.drive()); await wait(300);
    const now = await data(); assert.ok(now.online > was.online); assert.ok(now.rooms >= 1 && now.inRooms >= 2); all.forEach((p) => p.done()); await all[0].until("over", () => all[0].over); await wait(300); assert.ok((await data()).onlineDone > was.onlineDone); at.end();
  });

  test("the invite link", async () => {
    const at = place(), code = await at.room(), ua = { chrome: "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36", safari: "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15", phone: "Mozilla/5.0 (Linux; Android 16; Pixel 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36", chat: "WhatsApp/2.23.20.0" };
    // Node's fetch writes its own Sec-Fetch-Mode, so this one is asked for by hand.
    const open = (path, who) => new Promise((done, fail) => get(`${site}${path}`, { headers: { "User-Agent": ua[who], ...(who === "chat" ? {} : { "Sec-Fetch-Mode": "navigate" }) } }, async (r) => {
      let html = ""; for await (const part of r) html += part; done(new Response(html, { status: r.statusCode, headers: Object.entries(r.headers).filter(([, v]) => typeof v === "string") }));
    }).on("error", fail));
    const go = await open(`/r/${code}`, "chrome"); assert.equal(go.status, 302); assert.equal(go.headers.get("location"), `/play/?room=${code}`);
    for (const who of ["safari", "chat"]) {
      const r = await open(`/r/${code}`, who), html = await r.text(); assert.equal(r.status, 200, who); assert.match(html, new RegExp(`data-room="${code}"`)); assert.match(html, /A friend is waiting to race you/); assert.match(html, new RegExp(`Race Friends and type ${code}<`)); assert.doesNotMatch(html, /class="go friends"/);
      assert.match(html, /og:title" content="Join the Race/); assert.match(html, /og:image" content="https:\/\/tayelet\.ziplyne\.agency\/card\.jpg/); assert.match(html, new RegExp(`og:url" content="https://tayelet.ziplyne.agency/r/${code}"`)); assert.equal(html.match(new RegExp(`href="/play/\\?room=${code}"`, "g")).length, 2); assert.match(r.headers.get("content-security-policy"), /script-src 'self'/);
    }
    { const r = await open(`/r/${code}`, "phone"), html = await r.text(); assert.equal(r.status, 200); assert.match(html, new RegExp(`data-room="${code}"`)); assert.match(html, /waiting to race you on a computer/); assert.match(html, new RegExp(`tayelet.ziplyne.agency/r/${code}<`)); assert.match(html, /This Is Just a Demo/); assert.doesNotMatch(html, /href="\/play/); }
    for (const path of ["/r/99999", "/r/abc", "/r/"]) { const r = await open(path, "chrome"), html = await r.text(); if (path === "/r/99999" && r.status === 302) continue; assert.equal(r.status, 404, path); assert.match(html, /This race has closed/); assert.match(html, /href="\/play\/"/); assert.doesNotMatch(html, /data-room/); }
    // The local R2 bucket may be empty. Every browser must reach the same loader without a redirect.
    for (const path of [`/play/?room=${code}`, "/play/?room=../x"]) {
      const chrome = await open(path, "chrome");
      assert.ok([200, 404].includes(chrome.status)); assert.equal(chrome.headers.get("cross-origin-embedder-policy"), "require-corp");
      for (const who of ["safari"]) {
        const r = await open(path, who); assert.equal(r.status, chrome.status, who); assert.equal(r.headers.get("location"), null, who);
        assert.equal(r.headers.get("cross-origin-embedder-policy"), "require-corp", who);
      }
    }
  });

  test("a phone gets only the demo and a computer only the full game", async () => {
    const open = (path, headers) => new Promise((done, fail) => get(`${site}${path}`, { headers }, async (r) => { let html = ""; for await (const part of r) html += part; done({ status: r.statusCode, to: r.headers.location && new URL(r.headers.location, site).pathname, vary: r.headers.vary ?? "", html }); }).on("error", fail));
    const mac = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Version/26.0 Safari/605.1.15";
    const phones = [{ "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) Mobile/15E148 Safari/604.1" }, { "User-Agent": "Mozilla/5.0 (Linux; Android 16; Tablet) Chrome/143 Safari/537.36" }, { "User-Agent": mac, Cookie: "a=b; device=phone" }, { "User-Agent": "Chrome/143", "Sec-CH-UA-Mobile": "?1" }];
    for (const headers of phones) {
      for (const path of ["/", "/play", "/play/", "/play/?challenge=x"]) { const r = await open(path, headers); assert.equal(r.status, 200, path); assert.match(r.html, /This Is Just a Demo/, path); assert.match(r.html, /href="\/quick\/"/); assert.doesNotMatch(r.html, /href="\/(play|download)/); assert.match(r.vary, /User-Agent/); }
      const demo = await open("/quick/", headers); assert.equal(demo.status, 200); assert.match(demo.html, /id="garage"/);
    }
    for (const agent of [mac, "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/143.0.0.0 Safari/537.36"]) {
      const headers = { "User-Agent": agent }, r = await open("/", headers); assert.match(r.html, /href="\/play\/"/); assert.doesNotMatch(r.html, /href="\/quick|Just a Demo/);
      for (const path of ["/quick", "/quick/", "/quick/?course=3", "/quick/index.html", "/phone/", "/phone"]) { const x = await open(path, headers); assert.equal(x.status, 302, path); assert.equal(x.to, "/", path); }
      assert.equal((await open("/quick/audience.js", headers)).status, 200);
    }
  });

  test("a restart keeps the seats, and ROOMS off closes everything", async () => {
    const folder = await mkdtemp(join(tmpdir(), "tayelet-")), port = 18793, on = `http://127.0.0.1:${port}`; let run;
    const up = async (rooms) => {
      run = spawn("node_modules/.bin/wrangler", ["dev", "--port", String(port), "--inspector-port", "0", "--persist-to", folder, "--var", `ROOMS:${rooms}`], { cwd: new URL("..", import.meta.url), stdio: "ignore", detached: true });
      for (let i = 0; i < 150; ++i) { if (await fetch(`${on}/robots.txt`).then((r) => r.ok, () => false)) return; await wait(200); } throw new Error("The second site did not start");
    };
    const down = async () => { if (!run) return; const gone = new Promise((r) => run.once("exit", r)); process.kill(-run.pid, "SIGTERM"); await gone; run = undefined; };
    try {
      await up("on"); const at = place(), { code } = await at.ask("", { quicker: { keep: 60_000, empty: 60_000 } }, on).then((r) => r.json());
      const a = await at.join(code, { name: "Noa" }, on), b = await at.join(code, { racer: 6 }, on); a.say({ t: "go" }); await b.until("start", () => b.start); await wait(300);
      await down(); await up("on"); const back = await at.join(code, { id: b.id }, on);
      assert.equal(back.room.you, 1); assert.deepEqual(back.start, b.start); back.say({ t: "back" }); await back.until("host", () => !back.seat.away && back.room.host === 1);
      await down(); await up("off"); assert.equal((await at.join(code, { id: a.id }, on)).closed, 4004); assert.equal((await at.ask("", {}, on)).status, 503); assert.equal((await at.ask("/quick", {}, on)).status, 503);
      assert.match(await fetch(`${on}/r/${code}`).then((r) => r.text()), /This race has closed/);
    } finally { await down(); await rm(folder, { recursive: true, force: true }); }
  });
});

// Everybody who wants a public race is sent to the same place, so these go one by one, each when the rooms of the last have closed.
describe("public rooms", { concurrency: 1 }, () => {
  /** A public room nobody has been in, however many earlier tests left waiting for people. */
  const fresh = async (at, quicker) => { for (const seen = new Set(); ; ) { const code = await at.quick(true, { empty: 300, ...quicker }), p = await at.join(code, { enter: true, racer: 1 }); if (p.room.players.length === 1 && p.room.state === "lobby" && p.room.startsAt > Date.now() + 9_500) return [code, p]; seen.add(code); p.leave(); if (seen.size > 20) throw new Error("no fresh room"); await wait(400); } };
  test("a newcomer takes over a computer rival in a public race that is on", async () => {
    const at = place(), me = { enter: true }, [code, a] = await fresh(at, { lead: 0, enter: 6000 });
    a.say({ t: "me", ready: true }); await a.until("a race alone", () => a.start && a.room.state === "race"); a.drive(); const was = a.start.grid;
    const [b, c] = await Promise.all([at.join(code, { ...me, racer: was.find((g) => g.seat < 0).racer }), at.join(code, { ...me, racer: 1 })]);
    for (const p of [b, c]) {
      await p.until("its start", () => p.start); assert.equal(p.start.race, a.start.race); assert.equal(p.start.at, a.start.at); assert.ok(p.kart >= 0); assert.equal(p.start.grid.length, 8);
      assert.ok(kinds(p).indexOf("room") < kinds(p).indexOf("start"), "it knows its seat before it looks for itself on the grid"); assert.equal(p.seat.away, true);
    }
    await a.until("news of both", () => a.kart >= 0 && [b, c].every((p) => a.start.grid[p.kart]?.seat === p.room.you)); assert.equal(a.kart, was.findIndex((g) => g.seat === a.room.you));
    assert.equal(was[b.kart].racer, b.start.grid[b.kart].racer, "the rival with the face they picked"); assert.equal(a.start.grid[c.kart].racer, 1);
    // Until its game is there the host drives the kart, and tells it where. Then it is the newcomer's.
    assert.ok(a.karts.includes(b.kart)); a.drive(15, (k) => ({ k, x: 100 + k })); await wait(200); assert.equal(b.bin.length, 0);
    b.say({ t: "back" }); await b.until("its own kart, where the host had it", () => !b.seat.away && b.bin.length); assert.equal(b.bin[0].readInt32LE(12 + 40 * a.karts.concat(b.kart).sort((x, y) => x - y).indexOf(b.kart) + 4), (100 + b.kart) * 1000);
    await a.until("one kart less", () => !a.karts.includes(b.kart)); b.drive(15, (k) => ({ k, x: 500 })); const from = a.bin.length; await a.until("b's driving", () => a.bin.slice(from).some((m) => m[12] === b.kart));
    c.say({ t: "back" }); c.drive(); await wait(100); const later = await at.quick(true); assert.equal(later, code, "the next one is sent here too"); const old = await at.quick(false, { empty: 100 }); assert.notEqual(old, code, "a game that cannot enter is not");
    a.done(); b.done(1200); c.done(1300); for (const p of [a, b, c]) await p.until("the end", () => p.over); assert.deepEqual(a.over.results.slice(0, 3).map((r) => r.k), [a.kart, b.kart, c.kart]); at.end(); await wait(500);
  });

  test("a race is closed to newcomers late, after a finish, when a game there would not understand, and when private", async () => {
    const at = place(), ready = async (p) => { p.say({ t: "me", ready: true }); await p.until("a race", () => p.start && p.room.state === "race"); p.drive(); };
    const [late, a] = await fresh(at, { lead: 0, enter: 500 }); await ready(a); await wait(700); const b = await at.join(late, { enter: true }); await wait(200); assert.equal(b.start, null); assert.equal(b.room.state, "race"); assert.notEqual(await at.quick(true), late);
    a.done(); await a.until("the end", () => a.over); assert.equal(b.room.players.length, 2); at.end();
    const to = place(), [mixed, c] = await fresh(to, { lead: 0 }), d = await to.join(mixed); c.say({ t: "me", ready: true }); await ready(d); c.drive(); const e = await to.join(mixed, { enter: true }); await wait(200); assert.equal(e.start, null);
    to.end(); const { at: own, code, all } = await race(1, {}, { field: 8 }); all[0].drive(); const f = await own.join(code, { enter: true }); await wait(200); assert.equal(f.start, null); own.end();
  });

  test("a reconnect receives grid changes and finishes missed while offline", async (t) => {
    const at = place(); t.after(at.end);
    const [code, a] = await fresh(at, { lead: 0 }), b = await at.join(code, { enter: true });
    a.say({ t: "me", ready: true }); b.say({ t: "me", ready: true });
    await a.until("start", () => a.start && a.room.state === "race"); a.drive(); b.leave();
    await a.until("seat reserved", () => a.room.players[1].away);
    const c = await at.join(code, { enter: true, racer: 9 }); await c.until("grid", () => c.start);
    c.say({ t: "back" }); await c.until("driving", () => !c.seat.away); c.drive(); c.done(1234);
    await a.until("finish", () => a.log.some((m) => m.t === "done" && m.k === c.kart));
    const again = await at.join(code, { id: b.id, enter: true });
    await again.until("missed finish", () => again.log.some((m) => m.t === "done" && m.k === c.kart && m.ms === 1234));
    assert.deepEqual(again.log.find((m) => m.t === "grid").grid, a.start.grid);
    assert.equal(again.seat.away, true); again.say({ t: "back" }); await again.until("resumed", () => !again.seat.away);
    at.end(); await wait(500);
  });

  test("a full public grid releases the expired driver's seat and skips completed races", async (t) => {
    const at = place(); t.after(at.end);
    const [code, host] = await fresh(at, { lead: 0, keep: 400 }), all = [host];
    for (let i = 1; i < 8; ++i) all.push(await at.join(code, { enter: true, racer: i }));
    for (const p of all) p.say({ t: "me", ready: true });
    await Promise.all(all.map((p) => p.until("full grid", () => p.start && p.room.state === "race")));
    for (const p of all) p.drive();
    const kart = host.kart, next = all[1]; host.leave();
    await next.until("host migration", () => next.room.host === next.room.you);
    assert.equal((await at.join(code, { enter: true })).closed, 4002);
    await next.until("vacant kart", () => next.start.grid[kart].seat === -1 && next.room.players.length === 7);
    for (let i = 0; i < 50 && !(await at.look(code).then((r) => r.json())).open; ++i) await wait(10);
    assert.equal(await at.quick(true), code);
    const joined = await at.join(code, { enter: true, racer: 9 }); await joined.until("start", () => joined.start);
    assert.equal(joined.kart, kart); assert.equal(joined.seat.away, true);
    joined.say({ t: "back" }); await joined.until("control", () => !joined.seat.away);
    await next.until("handoff", () => !next.karts.includes(kart)); assert.equal(next.start.grid[kart].racer, 9);
    for (const p of [...all.slice(1), joined]) p.done();
    await next.until("over", () => next.over); joined.leave();
    await next.until("vacancy after finish", () => next.room.players.length === 7);
    assert.notEqual(await at.quick(true, { empty: 100 }), code);
    at.end(); await wait(500);
  });

  test("a new public room is set up like its first player's menu", async () => {
    const at = place(), seen = []; for (const like of ["&course=2&balagan=0&sunset=1&level=2", "&course=3&balagan=1&sunset=0&level=7"]) { await wait(600); const code = await at.quick(true, { empty: 100 }, like), p = await at.join(code, { enter: true }); seen.push(p.room.setup); p.leave(); await wait(600); }
    assert.deepEqual(seen[0], { course: 2, balagan: false, sunset: true, level: 2, field: 8 }); assert.ok([0,1,2,4,5,6,7,8,9].includes(seen[1].course)); assert.equal(seen[1].level, 1); at.end();
  });

  test("two people looking for a race in the same instant meet, and nine need two rooms", async () => {
    const two = [place(), place()], codes = await Promise.all(two.map((p) => p.quick())); assert.equal(codes[0], codes[1]);
    const [a, b] = await Promise.all(two.map((p, i) => p.join(codes[0], { name: "Secret", racer: i })));
    await a.until("each other", () => a.room.players.length === 2); assert.equal(a.room.public, true); assert.deepEqual(a.room.players.map((p) => p.name), ["", ""]);
    const planned = a.room.startsAt; assert.ok(planned - Date.now() > 8_000 && planned - Date.now() <= 10_000);
    a.say({ t: "go" }); a.say({ t: "set", setup: { field: 2 } }); a.say({ t: "me", name: "Noa", ready: true }); await b.until("a ready", () => b.room.players.some((p) => p.ready)); assert.equal(b.room.state, "lobby"); assert.equal(b.room.players.some((p) => p.name), false);
    b.say({ t: "me", ready: true }); await b.until("a start at once", () => b.start); assert.equal(b.start.grid.length, 8); assert.ok([0,1,2,4,5,6,7,8,9].includes(b.start.setup.course) && b.start.grid.every((g) => g.racer >= 0 && g.racer < 22)); assert.ok(Math.abs(b.start.at - Date.now() - 7200) < 300); assert.equal(new Set(b.start.grid.map((g) => g.racer)).size, 8);
    const nine = Array.from({ length: 9 }, place), where = await Promise.all(nine.map((p) => p.quick())), all = await Promise.all(nine.map((p, i) => p.join(where[i])));
    assert.ok(all.every((p) => !p.closed)); assert.ok(new Set(where).size >= 2); assert.ok(!where.includes(codes[0]), "a race that is on is not offered to a game that cannot enter it");
    const first = all[0]; await first.until("its own start", () => first.start, 12_000); assert.ok(Date.now() - first.room.startsAt > 0);
    [...two, ...nine].forEach((p) => p.end());
  });
});
