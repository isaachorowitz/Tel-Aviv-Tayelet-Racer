// Exercise room restoration and writes without a Worker, real timers or network traffic.
import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import { test } from "node:test";
import { state } from "./player.mjs";

const hooks = registerHooks({
  resolve(specifier, context, next) {
    if (specifier === "cloudflare:workers") return {
      shortCircuit: true, url: "data:text/javascript,export class DurableObject { constructor(ctx,env) { this.ctx=ctx; this.env=env } }",
    };
    if (/^\.\/[a-z-]+$/.test(specifier) && context.parentURL?.endsWith(".ts")) return next(specifier + ".ts", context);
    return next(specifier, context);
  },
});
const { Room } = await import("../src/room.ts");
hooks.deregister();

async function lobby(t, count, connected = count) {
  t.mock.timers.enable({ apis: ["Date", "setTimeout", "setInterval"], now: 1_000_000 });
  let saved, alarm, ready, writes = 0;
  const sockets = Array.from({ length: connected }, (_, i) => ({
    deserializeAttachment: () => String(i), readyState: WebSocket.OPEN, sent: [],
    send(data) { this.sent.push(typeof data === "string" ? JSON.parse(data) : data); },
  }));
  const ctx = {
    storage: {
      kv: { get: () => structuredClone(saved), put: (_, value) => { saved = structuredClone(value); ++writes; } },
      getAlarm: async () => alarm, setAlarm: at => { alarm = at; },
    },
    getWebSockets: () => sockets, blockConcurrencyWhile: fn => { ready = fn(); }, waitUntil() {},
  };
  const env = { ROOMS: "on", LOBBY: { getByName: () => ({ news: async () => {}, race: async () => {} }) } };
  const first = new Room(ctx, env);
  await ready;
  first.open("12345", true, { lead: 0 });
  saved.empty = 0;
  saved.host = 0;
  saved.seats = Array.from({ length: count }, (_, seat) => ({
    seat, id: String(seat), since: seat + 1, ready: seat !== 0, racer: seat, name: "", gone: 0, away: false, enters: true,
  }));
  const room = new Room(ctx, env);
  await ready;
  return { room, sockets, saved: () => saved, writes: () => writes };
}

test("the last ready message persists the public start before the lobby debounce", async t => {
  const { room, sockets, saved, writes } = await lobby(t, 8);
  room.webSocketMessage(sockets[0], JSON.stringify({ t: "me", ready: true }));
  const start = sockets[0].sent.find(m => m.t === "start");
  assert.ok(start);
  assert.equal(saved().state, "race");
  assert.deepEqual(saved().grid, start.grid);
  assert.equal(saved().seed, start.seed);
  const before = writes();
  for (const [i, socket] of sockets.entries()) {
    const packet = state(start.race, 0, [{ k: start.grid.findIndex(g => g.seat === i) }]);
    room.webSocketMessage(socket, packet.buffer.slice(packet.byteOffset, packet.byteOffset + packet.length));
  }
  for (const socket of sockets) assert.equal(socket.sent.filter(m => m instanceof ArrayBuffer).length, 7);
  t.mock.timers.tick(1000);
  assert.equal(writes(), before, "no deferred lobby save or per-packet storage writes");
});

test("a lobby restored without a socket clears that driver's readiness just like a disconnect", async t => {
  const { saved, sockets } = await lobby(t, 2, 1);
  const missing = saved().seats[1];
  assert.ok(missing.gone);
  assert.equal(missing.ready, false);
  assert.equal(sockets[0].sent.at(-1).players[1].ready, false);
});
