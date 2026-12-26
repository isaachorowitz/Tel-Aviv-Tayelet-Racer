// Offline. Resolve workerd's base class and its extensionless imports in Node.
// Run the real router, SQL statements and transaction boundaries with a controllable clock.
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import { DatabaseSync } from "node:sqlite";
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
const { default: worker, Club } = await import("../src/index.ts");
const { clubIdentity, rankRace } = await import("../src/club.ts");
hooks.deregister();

test("all ten surveyed finishes accept a run and its ghost", async t => {
  const { guest, api, advance }=fixture(t);
  const player=await guest();
  const survey=JSON.parse(readFileSync(new URL("../../unreal/Content/Survey/courses.json",import.meta.url)));
  assert.equal(survey.length,10);
  for (const [course,c] of survey.entries()) {
    const length=c.x.slice(1).reduce((s,x,i) => s+Math.hypot(x-c.x[i],c.y[i+1]-c.y[i],c.z[i+1]-c.z[i]),0);
    const end=Math.round(length-26);
    const run={run:"testcourse"+course,course,racer:15,items:true};
    await api("start",player,run);
    const ms=end*40;
    advance(ms);
    const ghost=[[0,14,1],[ms/2,end/2,-2],[ms,end,1]];
    const {challenge}=await api("finish",player,{...run,ms,place:1,ghost});
    assert.deepEqual((await api("challenge/"+challenge)).ghost,ghost);
  }
});

function fixture(t) {
  const db = new DatabaseSync(":memory:");
  t.after(() => db.close());
  let now = Date.UTC(2026, 11, 27, 23, 50);
  t.mock.method(Date, "now", () => now);
  const storage = {
    sql: { exec(query, ...args) {
      if (query.trim().startsWith("CREATE")) return db.exec(query);
      const rows = db.prepare(query).all(...args);
      return { toArray: () => rows };
    } },
    transactionSync(fn) {
      db.exec("BEGIN");
      try { const result = fn(); db.exec("COMMIT"); return result; }
      catch (e) { db.exec("ROLLBACK"); throw e; }
    },
  };
  let instance, calls = 0;
  const env = {
    CLUB_ENABLED: "on", CLUB_REQUESTS: { limit: async () => ({ success: true }) },
    CLUB: { getByName(key) { assert.equal(key, "all"); calls++; return instance; } },
  };
  const restart = () => { instance = new Club({ storage }, env); };
  restart();
  async function api(path, player, body, status = 200) {
    const headers = player ? { Authorization: "Bearer " + player.token } : {};
    const url = "https://example.test" + (path.startsWith("/") ? path : "/api/club/" + path);
    const response = await worker.fetch(new Request(url, {
      method: body === undefined ? "GET" : "POST", headers,
      body: typeof body === "string" ? body : JSON.stringify(body),
    }), env, {});
    const text = await response.text();
    assert.equal(response.status, status, path + " " + text.slice(0, 120).replace(/[a-f0-9]{16,}/g, "[redacted]"));
    assert.equal(response.headers.get("cache-control"), "no-store");
    return response.headers.get("content-type")?.includes("json") ? JSON.parse(text) : text;
  }
  return { api, env, restart, db, calls: () => calls, advance: ms => { now += ms; }, guest: () => api("guest", null, {}) };
}

const start = { run: "abc12345", course: 0, items: true, racer: 15 };
const finish = { ...start, ms: 120000, place: 2, ghost: [[0, 20, 0], [60000, 1700, 1.5], [120000, 3508, -1]] };

test("vehicle IDs survive Club storage and ghost retrieval without four-bit aliasing", async t => {
  const { api, guest, advance, restart } = fixture(t), player = await guest();
  for (const racer of [-1, 21.5, 22, "16"]) await api("start", player, { ...start, racer }, 400);
  for (const racer of [15, 16, 17, 18, 19, 20, 21]) {
    const run = { ...start, run: "vehicle_" + racer, racer };
    await api("start", player, run);
    advance(finish.ms);
    if (racer >= 16) await api("finish", player, { ...finish, ...run, racer: racer - 16 }, 409);
    const { challenge } = await api("finish", player, { ...finish, ...run });
    restart();
    const saved = await api("challenge/" + challenge);
    assert.equal(saved.racer, racer);
    assert.deepEqual(saved.ghost, finish.ghost);
  }
  assert.equal((await api("board?scope=all")).rows[0].racer, 15);
});

test("single-use links survive restart, expire and give independent revocable sessions", async t => {
  const { api, env, guest, restart, advance, db } = fixture(t), p = await guest();
  assert.equal(await clubIdentity(env, p.token), p.id);
  await api("profile", p, { name: "נועה", team: "tlv", rating: 9999, xp: 123 });
  const old = await api("link", p, {});
  advance(300001);
  await api("claim", null, { code: old.code }, 404);
  const { code } = await api("link", p, {});
  assert.ok(!db.prepare("SELECT digest FROM links").get().digest.includes(code));
  restart();
  const copy = await api("claim", null, { code });
  assert.equal(copy.id, p.id);
  assert.notEqual(copy.token, p.token);
  await api("claim", null, { code }, 404);
  await api("logout", p, {});
  await api("me", p, undefined, 401);
  const me = await api("me", copy);
  assert.deepEqual([me.name, me.rating, me.xp, me.team], ["נועה", 1000, 0, "tlv"]);
  assert.equal(await clubIdentity(env, p.token), null);
});

test("a timed finish is atomic, bounded, replayable once and reported behind Access", async t => {
  const { api, env, guest, advance, restart } = fixture(t), p = await guest();
  await api("finish", p, finish, 409);
  await api("start", p, start);
  await api("start", p, start);
  await api("finish", p, finish, 400);
  advance(120000);
  await api("finish", p, { ...finish, racer: 1 }, 409);
  await api("finish", p, { ...finish, ms: 60000, ghost: [] }, 400);
  await api("finish", p, { ...finish, visibleMs: 120001 }, 400);
  for (const ghost of [[[0, 0, 0], [60000, 19, 0], [120000, 25, 0]], [[0, 0, 0], [0, 3000, 0], [120000, 3508, 0]], Array(513).fill([0, 1, 0])])
    await api("finish", p, { ...finish, ghost }, 400);
  const receipt = await api("finish", p, { ...finish, rating: 9999, visibleMs: 890 });
  restart();
  assert.deepEqual(await api("finish", p, finish), receipt);
  assert.deepEqual([receipt.xp, receipt.rating, receipt.best, receipt.beat], [10, 1000, finish.ms, null]);
  assert.deepEqual((await api("challenge/" + receipt.challenge)).ghost, finish.ghost);
  await api("/stats/club", null, undefined, 403);
  env.LOCAL = "yes";
  await api("inquiry",p,{course:9,message:"ignore"});
  await api("inquiry",p,{});
  assert.deepEqual((await api("/stats/club")).contacts,[{course:0,inquiries:1}]);
  assert.deepEqual((await api("/stats/club")).courses, [{ course: 0, starts: 1, finishes: 1, visibleRuns: 1, visibleMs: 890 }]);
  const second = { ...start, run: "abc12346", challenge: receipt.challenge };
  await api("start", p, second);
  advance(100000);
  assert.equal((await api("finish", p, { ...second, ms: 100000, place: 1 })).beat, true);
  await api("start", p, start, 409);
  assert.equal((await api("board?scope=week")).rows[0].ms, 100000);
  advance(7 * 86400000);
  await api("challenge/" + receipt.challenge, null, undefined, 404);
  assert.deepEqual((await api("board?scope=week")).rows, []);
  assert.equal((await api("board")).rows[0].challenge, null);
});

test("a sign pass requires a continuous approach and visible time, deduplicated per finish", async t => {
  const { api, guest, env, advance } = fixture(t), p = await guest();
  env.LOCAL = "yes";
  const line = Array.from({length: 241}, (_, i) => [i*500, 3508*i/240, 0]);
  for (const [index, [ghost, visibleMs]] of [[[], 4500], [finish.ghost, 4500], [line, 999], [line, 1500]].entries()) {
    const run = "testpass" + index;
    await api("start", p, {...start, run});
    advance(120000);
    const body = {...finish, run, ghost, visibleMs};
    await api("finish", p, body);
    await api("finish", p, body);
    assert.deepEqual((await api("/stats/club")).passes, index===3 ? [{course:0,runs:1}] : []);
  }
});

test("driving past an empty billboard or through the Jaffa Gate cannot confirm an ad view", async t => {
  const { api, guest, advance, env } = fixture(t), p = await guest();
  env.LOCAL = "yes";
  // Only these five closely spaced samples could corroborate a continuous pass.
  for (const [course, slot, length] of [[0, 1, 3534], [4, 0, 2132], [4, 2, 2132], [4, 3, 2132]]) {
    const at = length * (.1 + slot * .158);
    const samples = Array.from({length: 5}, (_, i) => [Math.round((at-78)*34) + i*500, at-78 + i*14, 0]);
    const ghost = [[0, 0, 0], ...samples, [120000, length-26, 0]];
    const run = "onlysign" + course + slot;
    await api("start", p, { ...start, run, course });
    advance(120000);
    await api("finish", p, { ...finish, run, course, ghost, visibleMs: 1800 });
    assert.deepEqual((await api("/stats/club")).passes, slot===3 ? [{ course:4, runs:1 }] : []);
  }
});

test("office standings require membership and friend boards filter the field", async t => {
  const { api, guest, advance } = fixture(t), p = await guest(), q = await guest(), other = await guest();
  const office = await api("office", p, { name: "Office", course: 0, items: true });
  await api("office/" + office.id, other, undefined, 404);
  await api("start", other, { ...start, office: office.id }, 404);
  await api("join", q, { code: office.code });
  await api("start", q, { ...start, office: office.id, items: false }, 409);
  await api("start", q, { ...start, office: office.id });
  await api("start", other, start);
  advance(120000);
  await api("finish", q, finish);
  await api("finish", other, finish);
  assert.deepEqual((await api("office/" + office.id, p)).rows.map(r => r.id), [q.id]);
  await api("board?scope=friends", null, undefined, 401);
  await api("friend", p, { id: q.id });
  assert.deepEqual((await api("board?scope=friends", p)).rows.map(r => r.id), [q.id]);
  assert.equal((await api("board")).rows.length, 2);
  assert.equal((await api("board?items=0")).rows.length, 0);
});

test("only authenticated room results affect rank, once, excluding late and duplicate identities", async t => {
  const { api, guest, env, restart } = fixture(t), p = await guest(), q = await guest(), late = await guest();
  await api("profile", p, { team: "tlv" });
  const field = [ { id: p.id, ms: 90000, late: false }, { id: q.id, ms: 95000, late: false }, { id: late.id, ms: 80000, late: true } ];
  await api("rank", p, { results: field }, 404);
  const at = Date.now() - 100000;
  await rankRace(env, "duplicate", at, [...field, field[0]], 0);
  await rankRace(env, "too fast", at, [{ ...field[0], ms: 30000 }, field[1]], 0);
  await rankRace(env, "old", at - 720000, field, 0);
  assert.deepEqual((await api("board?scope=ranked")).rows, []);
  await rankRace(env, "race", at, field, 0);
  restart();
  await rankRace(env, "race", at, field, 0);
  const { rows, teams } = await api("board?scope=ranked");
  assert.deepEqual(rows.map(r => [r.id, r.ranked, r.rating]), [[p.id, 1, 1016], [q.id, 1, 984]]);
  assert.deepEqual(teams, { tlv: 1, jerusalem: 0 });
});

test("edge checks precede object calls, shared quotas persist and fail closed", async t => {
  const { api, guest, env, calls, db, restart, advance } = fixture(t);
  await api("board?scope=friends", null, undefined, 401);
  await api("board?scope=private", null, undefined, 400);
  env.CLUB_REQUESTS.limit = async () => { throw new TypeError("binding unavailable"); };
  await api("board", null, undefined, 503);
  env.CLUB_REQUESTS.limit = async () => ({ success: true });
  await api("guest", null, "x".repeat(32769), 413);
  await api("me?token=no", null, undefined, 400);
  await api("guest", null, "{", 400);
  env.CLUB_ENABLED = "off";
  await api("guest", null, {}, 503);
  env.CLUB_ENABLED = "on";
  env.CLUB_REQUESTS.limit = async () => ({ success: false });
  await api("guest", null, {}, 429);
  assert.equal(calls(), 0);
  env.CLUB_REQUESTS.limit = async () => ({ success: true });
  await guest();
  db.exec("UPDATE limits SET n=1199 WHERE key='minute'");
  restart();
  await Promise.all([api("board"), api("board", null, undefined, 429)]);
  advance(60000);
  await api("board");
  db.exec("UPDATE limits SET n=100000 WHERE key='day'");
  await api("guest", null, {}, 429);
  assert.equal(db.prepare("SELECT COUNT(*) n FROM players").get().n, 1);
});

test("start retries preserve the original event, member privacy and score across restart", async t => {
  const { api, guest, advance, restart, db } = fixture(t);
  const host = await guest(), racer = await guest(), visitor = await guest();
  const options = { name: "Team A", course: 0, items: true };
  const a = await api("office", host, options), b = await api("office", visitor, { ...options, name: "Team B" });
  for (const { code } of [a, b]) await api("join", racer, { code });
  await api("start", host, start);
  advance(finish.ms);
  const { challenge } = await api("finish", host, finish);
  const entry = { ...start, office: a.id, challenge };
  await api("start", racer, entry);
  advance(110000);
  restart();
  await api("start", racer, entry);
  for (const change of [{ office: b.id }, { office: undefined }, { challenge: undefined }])
    await api("start", racer, { ...entry, ...change }, 409);
  const result = await api("finish", racer, { ...finish, ms: 110000, ghost: [], office: b.id });
  assert.equal(result.beat, true);
  assert.equal(db.prepare("SELECT starts FROM reports").get().starts, 2);
  assert.deepEqual((await api("office/" + a.id, host)).rows.map(r => r.id), [racer.id]);
  await api("office/" + a.id, visitor, undefined, 404);
  assert.deepEqual((await api("office/" + b.id, visitor)).rows, []);
  assert.deepEqual((await api("me", host)).offices, [{ ...options, id: a.id }]);
  for (const data of [await api("board"), await api("challenge/" + result.challenge)])
    for (const secret of [a.id, a.code, b.id, b.code]) assert.equal(JSON.stringify(data).includes(secret), false);
});

test("elapsed time boundaries, replacement and day-old inquiries use the recorded start", async t => {
  const { api, guest, advance, db } = fixture(t), p = await guest();
  await api("start", p, start);
  advance(4999);
  const next = { ...start, run: "newstart" };
  await api("start", p, next, 429);
  advance(1);
  await api("start", p, next);
  advance(finish.ms - 3001);
  await api("finish", p, finish, 409);
  await api("finish", p, { ...finish, ...next }, 400);
  advance(1);
  await api("finish", p, { ...finish, ...next });
  advance(86400000 - finish.ms + 3000);
  await api("inquiry", p, {});
  assert.equal(db.prepare("SELECT count(*) n FROM contacts").get().n, 0);
  await api("start", p, start);
  advance(finish.ms + 60001);
  await api("finish", p, finish, 400);
  await api("finish", p, { ...finish, ms: finish.ms + 1 });
  assert.equal((await api("me", p)).xp, 20);
});

test("tolerated grid and finish overshoots remain playable, then expire exactly at seven days", async t => {
  const { api, guest, advance } = fixture(t), p = await guest();
  await api("start", p, start);
  advance(finish.ms);
  const ghost = [[0, -10, 0], [60000, 1700, 0], [120000, 3543, 1]];
  const { challenge } = await api("finish", p, { ...finish, ghost });
  advance(7 * 86400000 - 1);
  const saved = await api("challenge/" + challenge);
  assert.equal(saved.ghost[0][1], 0);
  assert.ok(saved.ghost[2][1] >= 3508 && saved.ghost[2][1] <= 3534);
  advance(1);
  await api("challenge/" + challenge, null, undefined, 404);
  await api("start", p, { ...start, run: "expired1", challenge }, 404);
  assert.equal((await api("me", p)).bests[0].challenge, null);
});

test("unchanged profiles avoid writes and rejected edits leave both fields intact", async t => {
  const { api, guest, db } = fixture(t), p = await guest();
  const update = { name: "   תל אביב  ", team: "jerusalem" };
  const me = await api("profile", p, update);
  assert.equal(me.name, "תל אביב");
  db.exec("CREATE TEMP TRIGGER unchanged BEFORE UPDATE ON players BEGIN SELECT RAISE(ABORT, 'unexpected profile write'); END");
  assert.deepEqual(await api("profile", p, update), me);
  await api("profile", p, { name: "  ", team: null }, 400);
  await api("profile", p, { name: "Other", team: "unknown" }, 400);
  assert.deepEqual(await api("me", p), me);
});

test("a tied win splits Elo without awarding a city and receipts survive the deadline", async t => {
  const { api, guest, advance, env, db } = fixture(t);
  const players = [await guest(), await guest(), await guest()];
  for (const p of players) await api("profile", p, { team: "tlv" });
  const results = players.map(({ id }, i) => ({ id, ms: i === 2 ? 110000 : 100000, late: false }));
  const at = Date.now() - 720000;
  await rankRace(env, "tie", at, results, 0);
  await rankRace(env, "tie", at, results, 0);
  const board = await api("board?scope=ranked");
  assert.deepEqual(board.rows.map(r => r.rating), [1008, 1008, 984]);
  assert.equal(board.teams.tlv, 0);
  advance(1);
  await rankRace(env, "tie", at, results, 0);
  await rankRace(env, "fresh", Date.now() - 120000, results, 0);
  assert.deepEqual(db.prepare("SELECT key FROM rankedRaces").all().map(r => r.key), ["fresh"]);
  assert.equal((await api("me", players[0])).ranked, 2);
});

test("a ninth simultaneous device retires only the oldest session and a new link supersedes the old", async t => {
  const { api, guest, db, restart } = fixture(t), p = await guest();
  const old = await api("link", p, {});
  const copies = [];
  for (let i = 0; i < 8; i++) {
    const { code } = await api("link", p, {});
    if (!i) await api("claim", null, old, 404);
    copies.push(await api("claim", null, { code }));
  }
  restart();
  assert.equal(db.prepare("SELECT count(*) n FROM devices").get().n, 8);
  await api("me", p, undefined, 401);
  for (const copy of copies) assert.equal((await api("me", copy)).id, p.id);
});

test("rejected office creation rolls back its capacity charge and duplicate joins remain free", async t => {
  const { api, guest, db } = fixture(t), p = await guest();
  const options = { name: "Tournament", course: 0, items: false };
  let office;
  for (let i = 0; i < 8; i++) office = await api("office", p, options);
  await api("office", p, options, 409);
  await api("join", p, { code: office.code });
  assert.equal((await api("me", p)).offices.length, 8);
  assert.equal(db.prepare("SELECT count(*) n FROM offices").get().n, 8);
  assert.equal(db.prepare("SELECT n FROM limits WHERE key='offices'").get().n, 8);
});

test("at capacity one new finish evicts only the oldest recording, even after a retry", async t => {
  const { api, guest, db, advance } = fixture(t), p = await guest();
  await api("start", p, start);
  advance(finish.ms);
  const first = await api("finish", p, finish);
  db.prepare(`WITH RECURSIVE seq(n) AS (VALUES(1) UNION ALL SELECT n+1 FROM seq WHERE n<9999)
    INSERT INTO shares SELECT printf('%016x',n),?,'filler_'||n,0,15,1,120000,'[]',?+n FROM seq`).run(p.id, Date.now());
  db.exec("UPDATE limits SET n=10000 WHERE key='shares'");
  const run = "newshare";
  await api("start", p, { ...start, run });
  advance(finish.ms);
  const body = { ...finish, run, ms: finish.ms + 1 };
  const second = await api("finish", p, body);
  assert.deepEqual(await api("finish", p, body), second);
  assert.equal(db.prepare("SELECT COUNT(*) n FROM shares").get().n, 10000);
  await api("challenge/" + first.challenge, null, undefined, 404);
  await api("challenge/0000000000000001");
  await api("challenge/" + second.challenge);
  assert.equal((await api("board")).rows[0].challenge, null);
});
