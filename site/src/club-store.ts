import { Racers } from "./roster";

// Synchronous SQL so an entire command (including its receipt) fits in one DO transaction.
type Body = Record<string, unknown>;
type Player = { id: string; name: string; xp: number; rating: number; races: number; ranked: number; team: string | null };
type Office = { id: string; name: string; course: number; items: number };
type Time = { id: string; name: string; course: number; racer: number; items: number; ms: number; challenge: string | null };
type Start = { run: string; course: number; racer: number; items: number; at: number; target: number | null; office: string | null; receipt: string | null };
export type Result = { id: string; ms: number; late: boolean };
export type Credentials = { hash: string; secret: string; digest: string; codeHash: string };
export class Rejected extends Error {
  status: number;
  constructor(status: number, message: string) { super(message); this.status = status; }
}
function check(ok: unknown, status = 400, reason = "Invalid request"): asserts ok {
  if (!ok) throw new Rejected(status, reason);
}
const day = 86_400_000;
const week = (t: number) => Math.floor((t + 3 * day) / (7 * day));
const integer = (v: unknown, min: number, max: number): v is number => typeof v === "number" && Number.isInteger(v) && v >= min && v <= max;
const validId = (v: unknown): v is string => typeof v === "string" && /^[a-f0-9]{16}$/.test(v);
export const randomHex = (bytes: number) => Array.from(crypto.getRandomValues(new Uint8Array(bytes)), b => b.toString(16).padStart(2, "0")).join("");
function nameOf(v: unknown) {
  check(typeof v === "string" && /^[\p{L}\p{N}_ ]{1,16}$/u.test(v) && v.trim().length, 400, "Invalid name");
  return v.trim();
}

// Survey course lengths in metres. The game finishes 26 m before the end.
// Allow for boosts, the grid offset, projection jitter and a reset moving the kart backwards.
const lengths = [3534, 3484, 3512, 1743, 2132, 2430, 2239, 1990, 2372, 4057];
function recording(ghost: unknown, course: number, ms: number) {
  if (ghost === undefined || (Array.isArray(ghost) && !ghost.length)) return "[]";
  check(Array.isArray(ghost) && ghost.length >= 3 && ghost.length <= 512);
  const finish = lengths[course]! - 26;
  let t = -1, distance = 0;
  for (const sample of ghost) {
    check(Array.isArray(sample) && sample.length === 3);
    const [at, along, side] = sample;
    check(integer(at, t + 1, ms) && Number.isFinite(along) && Number.isFinite(side) && Math.abs(side) <= 100);
    check(along >= -10 && along <= finish + 35 && along <= 100 + at * .055);
    check(t < 0 ? at <= 5000 : along - distance <= (at - t) * .065 + 30);
    t = at; distance = along;
  }
  check(ms - t <= 5000 && distance >= finish - 35 - (ms - t) * .055);
  return JSON.stringify(ghost);
}

// Corroborate a visibility report against the recorded route. Count a run once,
// never a human impression. A sparse trace cannot establish a continuous pass.
function matchesSignApproach(course: number, trace: number[][], visibleMs: number) {
  if (visibleMs < 1000) return false;
  const length = lengths[course]!;
  for (let slot=0; slot<6; ++slot) {
    // The current campaign occupies slots 0, 3 and 4. A pass by a blank
    // board is not corroboration. Keep in sync with RaceSeries.h.
    if (slot !== 0 && slot !== 3 && slot !== 4) continue;
    const sign = length * (.10 + slot * .158);
    if (course === 4 && (sign <= 266 || (sign >= 780 && sign <= 970))) continue;
    let first = -1, previous = -1;
    for (const point of trace) {
      const at = point[0]!, along = point[1]!, distance = sign - along;
      if (distance < 14 || distance > 82 || (course === 4 && along >= 780 && along <= 970)) {
        first = -1;
        continue;
      }
      if (first < 0 || at - previous > 600) first = at;
      if (at - first >= 1000) return true;
      previous = at;
    }
  }
  return false;
}

export class ClubStore {
  private sql: SqlStorage;
  constructor(sql: SqlStorage) {
    this.sql = sql;
    sql.exec(`
      CREATE TABLE IF NOT EXISTS limits (key TEXT PRIMARY KEY, window INTEGER, n INTEGER);
      CREATE TABLE IF NOT EXISTS players (id TEXT PRIMARY KEY, name TEXT, xp INTEGER DEFAULT 0,
        rating INTEGER DEFAULT 1000, races INTEGER DEFAULT 0, ranked INTEGER DEFAULT 0, team TEXT);
      CREATE INDEX IF NOT EXISTS ladder ON players(rating DESC,id) WHERE ranked>0;
      CREATE TABLE IF NOT EXISTS devices (hash TEXT PRIMARY KEY, id TEXT, added INTEGER);
      CREATE INDEX IF NOT EXISTS owner ON devices(id,added);
      CREATE TABLE IF NOT EXISTS links (id TEXT PRIMARY KEY, digest TEXT UNIQUE, expires INTEGER);
      CREATE TABLE IF NOT EXISTS friends (id TEXT, friend TEXT, PRIMARY KEY(id,friend));
      CREATE TABLE IF NOT EXISTS offices (id TEXT PRIMARY KEY, name TEXT, course INTEGER, items INTEGER, digest TEXT UNIQUE);
      CREATE TABLE IF NOT EXISTS members (id TEXT, office TEXT, PRIMARY KEY(id,office));
      CREATE INDEX IF NOT EXISTS roster ON members(office);
      CREATE TABLE IF NOT EXISTS starts (id TEXT PRIMARY KEY, run TEXT, course INTEGER, racer INTEGER, items INTEGER,
        at INTEGER, target INTEGER, office TEXT, receipt TEXT);
      CREATE TABLE IF NOT EXISTS shares (challenge TEXT PRIMARY KEY, id TEXT, run TEXT, course INTEGER, racer INTEGER,
        items INTEGER, ms INTEGER, ghost TEXT, at INTEGER, UNIQUE(id,run));
      CREATE INDEX IF NOT EXISTS expiry ON shares(at);
      CREATE TABLE IF NOT EXISTS times (scope TEXT, id TEXT, course INTEGER, items INTEGER, racer INTEGER,
        ms INTEGER, challenge TEXT, week INTEGER, PRIMARY KEY(scope,id,course,items));
      CREATE INDEX IF NOT EXISTS leaders ON times(scope,course,items,week,ms,id);
      CREATE TABLE IF NOT EXISTS scores (team TEXT PRIMARY KEY, wins INTEGER);
      CREATE TABLE IF NOT EXISTS rankedRaces (key TEXT PRIMARY KEY, at INTEGER);
      CREATE INDEX IF NOT EXISTS recent ON rankedRaces(at);
      CREATE TABLE IF NOT EXISTS contacts (course INTEGER PRIMARY KEY, inquiries INTEGER DEFAULT 0);
      CREATE TABLE IF NOT EXISTS lastContact (id TEXT PRIMARY KEY, run TEXT);
      CREATE TABLE IF NOT EXISTS passes (course INTEGER PRIMARY KEY, runs INTEGER DEFAULT 0);
      CREATE TABLE IF NOT EXISTS reports (course INTEGER PRIMARY KEY, starts INTEGER DEFAULT 0, finishes INTEGER DEFAULT 0,
        visibleRuns INTEGER DEFAULT 0, visibleMs INTEGER DEFAULT 0);
    `);
  }

  private rows<T extends Record<string, SqlStorageValue>>(query: string, ...args: SqlStorageValue[]) {
    return this.sql.exec<T>(query, ...args).toArray();
  }
  // Fixed keys only. The shared request allowance commits even for refused commands.
  private take(key: string, window: number, max: number) {
    const hit = this.rows(`INSERT INTO limits VALUES(?,?,1) ON CONFLICT(key) DO UPDATE SET
      n=CASE WHEN limits.window=excluded.window THEN n+1 ELSE 1 END, window=excluded.window
      WHERE limits.window<excluded.window OR (limits.window=excluded.window AND n<?) RETURNING n`, key, window, max);
    check(hit.length, 429, "Club limit reached");
  }
  admit(now: number) {
    this.take("minute", Math.floor(now / 60000), 1200);
    this.take("day", Math.floor(now / day), 100000);
  }
  identity(hash: string) {
    return this.rows<{id:string}>("SELECT id FROM devices WHERE hash=?", hash)[0]?.id ?? null;
  }
  private player(id: string) {
    const p = this.rows<Player>("SELECT * FROM players WHERE id=?", id)[0];
    check(p, 401, "Sign in again");
    return p;
  }
  private issue(id: string, c: Credentials, now: number) {
    // Keep the seven newest previous sessions. A linked device gets its own revocable token.
    this.sql.exec("DELETE FROM devices WHERE hash IN (SELECT hash FROM devices WHERE id=? ORDER BY added DESC,rowid DESC LIMIT -1 OFFSET 7)", id);
    this.sql.exec("INSERT INTO devices VALUES(?,?,?)", c.digest, id, now);
    return { id, name: this.player(id).name, token: c.secret };
  }
  private office(id: string, office: unknown) {
    check(validId(office));
    const row = this.rows<Office>(`SELECT o.id,name,course,items FROM offices o JOIN members m ON o.id=m.office
      WHERE m.id=? AND o.id=?`, id, office)[0];
    check(row, 404, "Office unavailable");
    return { ...row, items: !!row.items };
  }
  private join(id: string, office: string) {
    if (!this.rows("SELECT 1 FROM members WHERE id=? AND office=?", id, office).length) {
      check(this.rows("SELECT 1 FROM members WHERE id=? LIMIT 8", id).length < 8 &&
        this.rows("SELECT 1 FROM members WHERE office=? LIMIT 128", office).length < 128, 409, "Membership limit");
      this.sql.exec("INSERT INTO members VALUES(?,?)", id, office);
    }
    return this.office(id, office);
  }
  private me(id: string, now: number) {
    const friends = this.rows("SELECT p.id,p.name FROM friends f JOIN players p ON p.id=f.friend WHERE f.id=?", id);
    const offices = this.rows<Office>("SELECT o.id,name,course,items FROM members m JOIN offices o ON o.id=m.office WHERE m.id=?", id)
      .map(o => ({ ...o, items: !!o.items }));
    return { ...this.player(id), friends, offices, bests: this.times("all", now, undefined, undefined, id) };
  }
  private times(scope: string, now: number, course?: number, items?: boolean, id?: string) {
    const filter = course === undefined ? "t.id=?" : "t.course=? AND t.items=?";
    const args: SqlStorageValue[] = course === undefined ? [id!] : [course, Number(items)];
    // Drive friend lookups from the bounded roster even if the public board is full.
    const roster = scope === "friends" ? "(SELECT friend FROM friends WHERE id=? UNION ALL SELECT ?) f CROSS JOIN " : "";
    return this.rows<Time>(`SELECT t.id,p.name,t.course,t.items,t.racer,t.ms,s.challenge
      FROM ${roster}times t JOIN players p ON p.id=t.id LEFT JOIN shares s ON s.challenge=t.challenge AND s.at>?
      WHERE t.scope=? AND t.week=? AND ${filter}
      ${scope === "friends" ? "AND t.id=f.friend" : ""}
      ORDER BY t.ms,t.id LIMIT 50`, ...(scope === "friends" ? [id!, id!] : []), now - 7 * day,
      scope === "friends" ? "all" : scope, scope === "week" ? week(now) : 0, ...args)
      .map(r => ({ ...r, items: !!r.items }));
  }
  private board(b: Body, hash: string, now: number) {
    const { scope, course, items } = b;
    check(scope === "all" || scope === "friends" || scope === "week" || scope === "ranked");
    const teams = { tlv: 0, jerusalem: 0 };
    for (const row of this.rows<{team:"tlv"|"jerusalem";wins:number}>("SELECT * FROM scores")) teams[row.team] = row.wins;
    if (scope === "ranked") return { teams, rows: this.rows("SELECT id,name,rating,ranked FROM players WHERE ranked>0 ORDER BY rating DESC,id LIMIT 50") };
    check(integer(course, 0, 9) && typeof items === "boolean");
    const id = scope === "friends" ? this.identity(hash) : undefined;
    check(id !== null, 401, "Sign in again");
    return { teams, rows: this.times(scope, now, course, items, id) };
  }

  private target(challenge: unknown, now: number, course: number, items: boolean) {
    if (challenge === undefined) return null;
    check(validId(challenge));
    // A start only needs the goal. Leave the recording in SQLite until someone requests playback.
    const row = this.rows<{course:number;items:number;ms:number}>(
      "SELECT course,items,ms FROM shares WHERE challenge=? AND at>?", challenge, now - 7 * day)[0];
    check(row, 404, "Challenge unavailable");
    check(row.course === course && !!row.items === items, 409, "Wrong event");
    return row.ms;
  }
  private challenge(challenge: unknown, now: number) {
    check(validId(challenge));
    const row = this.rows<Time & {ghost:string}>(`SELECT s.challenge,s.id,p.name,s.course,s.racer,s.items,s.ms,s.ghost
      FROM shares s JOIN players p ON p.id=s.id WHERE challenge=? AND at>?`, challenge, now - 7 * day)[0];
    check(row, 404, "Challenge unavailable");
    // The game rejects the entire replay for one off-route point. Preserve the
    // accepted grid/finish tolerance, including old recordings, but serve points
    // inside the route (survey lengths here are rounded to whole meters).
    const ghost: [number, number, number][] = JSON.parse(row.ghost);
    for (const point of ghost) point[1] = Math.max(0, Math.min(lengths[row.course]! - 1, point[1]));
    return { ...row, items: !!row.items, ghost };
  }
  private race(id: string, path: string, b: Body, now: number) {
    const { run, course, items, racer, ms, place, visibleMs } = b;
    check(typeof run === "string" && /^[a-zA-Z0-9_-]{8,64}$/.test(run));
    check(integer(course, 0, 9) && integer(racer, 0, Racers - 1) && typeof items === "boolean");
    const s = this.rows<Start>("SELECT * FROM starts WHERE id=?", id)[0];
    const matches = s && s.run === run && s.course === course && s.racer === racer && !!s.items === items;
    if (path === "start") {
      if (matches) {
        // Retries must agree with the saved entry. Only the target time is persisted.
        check((s.office ?? undefined) === b.office &&
          s.target === this.target(b.challenge, now, course, items), 409, "Wrong event");
        return { run };
      }
      check(s?.run !== run && !this.rows("SELECT 1 FROM shares WHERE id=? AND run=?", id, run).length, 409, "Run already used");
      check(!s || now - s.at >= 5000, 429, "Too many starts");
      const target = this.target(b.challenge, now, course, items);
      const office = b.office === undefined ? null : this.office(id, b.office);
      check(!office || (office.course === course && office.items === items), 409, "Wrong event");
      this.sql.exec("INSERT OR REPLACE INTO starts VALUES(?,?,?,?,?,?,?,?,NULL)", id, run, course, racer, +items, now, target, office?.id ?? null);
      this.sql.exec("INSERT INTO reports(course,starts) VALUES(?,1) ON CONFLICT(course) DO UPDATE SET starts=starts+1", course);
      return { run };
    }
    check(matches, 409, "Start this race first");
    if (s.receipt) return JSON.parse(s.receipt);
    check(integer(ms, 15000, 600000) && integer(place, 1, 16));
    const elapsed = now - s.at;
    check(ms * .055 >= lengths[course]! - 100 && elapsed >= ms - 3000 && elapsed <= ms + 60000, 400, "Invalid race time");
    check(visibleMs === undefined || integer(visibleMs, 0, ms));
    const ghost = recording(b.ghost, course, ms);
    const challenge = randomHex(8);
    // One eviction per insert after the first 10,000. Expiry also applies on read.
    const limit = this.rows<{n:number}>("SELECT n FROM limits WHERE key='shares'")[0]?.n ?? 0;
    if (limit >= 10000) this.sql.exec("DELETE FROM shares WHERE challenge=(SELECT challenge FROM shares ORDER BY at LIMIT 1)");
    else this.take("shares", 0, 10000);
    this.sql.exec("INSERT INTO shares VALUES(?,?,?,?,?,?,?,?,?)", challenge, id, run, course, racer, +items, ms, ghost, now);
    for (const scope of ["all", "week", s.office]) {
      if (!scope) continue;
      this.sql.exec(`INSERT INTO times VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(scope,id,course,items) DO UPDATE SET
        ms=excluded.ms,racer=excluded.racer,challenge=excluded.challenge,week=excluded.week
        WHERE times.ms>excluded.ms OR times.week<>excluded.week`, scope, id, course, +items, racer, ms, challenge, scope === "week" ? week(now) : 0);
    }
    this.sql.exec("UPDATE reports SET finishes=finishes+1,visibleRuns=visibleRuns+?,visibleMs=visibleMs+? WHERE course=?", visibleMs ? 1 : 0, visibleMs ?? 0, course);
    if (typeof visibleMs === "number" && matchesSignApproach(course, JSON.parse(ghost), visibleMs))
      this.sql.exec("INSERT INTO passes VALUES(?,1) ON CONFLICT(course) DO UPDATE SET runs=runs+1", course);
    // Client-reported place and item use never increase rewards.
    this.sql.exec("UPDATE players SET xp=xp+10,races=races+1 WHERE id=?", id);
    const { xp, rating } = this.player(id);
    const best = this.rows("SELECT ms FROM times WHERE scope='all' AND id=? AND course=? AND items=?", id, course, +items)[0]!.ms;
    const receipt = { challenge, xp, rating, best, beat: s.target === null ? null : ms < s.target };
    this.sql.exec("UPDATE starts SET receipt=? WHERE id=?", JSON.stringify(receipt), id);
    return receipt;
  }

  command(path: string, b: Body, c: Credentials, now: number) {
    if (path === "guest") {
      this.take("guests", Math.floor(now / day), 2000);
      this.take("players", 0, 50000);
      const id = randomHex(8);
      this.sql.exec("INSERT INTO players(id,name) VALUES(?,?)", id, "Racer " + id.slice(-6));
      return this.issue(id, c, now);
    }
    if (path === "claim") {
      const row = this.rows<{id:string}>("DELETE FROM links WHERE digest=? AND expires>? RETURNING id", c.codeHash, now)[0];
      check(row, 404, "Code unavailable");
      return this.issue(row.id, c, now);
    }
    if (path === "board") return this.board(b, c.hash, now);
    if (path.startsWith("challenge/")) return this.challenge(path.slice(10), now);
    const id = this.identity(c.hash);
    check(id, 401, "Sign in again");
    if (path === "me") return this.me(id, now);
    if (path === "inquiry") {
      // One explicit contact action per accepted finish. Store no message, link or destination.
      const run = this.rows<Start>("SELECT * FROM starts WHERE id=? AND receipt IS NOT NULL AND at>?", id, now - day)[0];
      if (run && this.rows("INSERT INTO lastContact VALUES(?,?) ON CONFLICT(id) DO UPDATE SET run=excluded.run WHERE lastContact.run<>excluded.run RETURNING run",id,run.run).length)
        this.sql.exec("INSERT INTO contacts VALUES(?,1) ON CONFLICT(course) DO UPDATE SET inquiries=inquiries+1",run.course);
      return { ok:true };
    }
    if (path === "logout") {
      this.sql.exec("DELETE FROM devices WHERE hash=?", c.hash);
      this.sql.exec("DELETE FROM links WHERE id=?", id);
      return { ok: true };
    }
    if (path === "link") {
      const expires = now + 300000;
      this.sql.exec("INSERT OR REPLACE INTO links VALUES(?,?,?)", id, c.digest, expires);
      return { code: c.secret, expires };
    }
    if (path === "profile") {
      const p = this.player(id);
      const team = b.team === undefined ? p.team : b.team;
      check(team === null || team === "tlv" || team === "jerusalem");
      const name = b.name === undefined ? p.name : nameOf(b.name);
      if (p.name !== name || p.team !== team) this.sql.exec("UPDATE players SET name=?,team=? WHERE id=?", name, team, id);
      return this.me(id, now);
    }
    if (path === "friend") {
      check(validId(b.id) && b.id !== id && (b.remove === undefined || typeof b.remove === "boolean"));
      if (b.remove) this.sql.exec("DELETE FROM friends WHERE id=? AND friend=?", id, b.id);
      else {
        check(this.rows("SELECT 1 FROM players WHERE id=?", b.id).length, 404, "Unknown player");
        this.sql.exec("INSERT OR IGNORE INTO friends VALUES(?,?)", id, b.id);
        check(this.rows("SELECT 1 FROM friends WHERE id=? LIMIT 51", id).length <= 50, 409, "Friend limit");
      }
      return this.me(id, now);
    }
    if (path === "office") {
      check(integer(b.course, 0, 9) && typeof b.items === "boolean");
      this.take("offices", 0, 5000);
      const office = randomHex(8);
      this.sql.exec("INSERT INTO offices VALUES(?,?,?,?,?)", office, nameOf(b.name), b.course, +b.items, c.digest);
      return { ...this.join(id, office), code: c.secret };
    }
    if (path === "join") {
      const o = this.rows<{id:string}>("SELECT id FROM offices WHERE digest=?", c.codeHash)[0];
      check(o, 404, "Office unavailable");
      return this.join(id, o.id);
    }
    if (path.startsWith("office/")) {
      const o = this.office(id, path.slice(7));
      return { ...o, rows: this.times(o.id, now, o.course, o.items) };
    }
    check(path === "start" || path === "finish", 404, "Not found");
    return this.race(id, path, b, now);
  }

  report() {
    return { courses: this.rows("SELECT * FROM reports ORDER BY course"), contacts: this.rows("SELECT * FROM contacts ORDER BY course"), passes: this.rows("SELECT * FROM passes ORDER BY course") };
  }

  // Only Room calls this RPC. The receipt outlives the acceptance window, even across restarts.
  rank(key: string, startedAt: number, results: Result[], now: number, course?: number) {
    const age = now - startedAt;
    if (course !== undefined && !integer(course, 0, 9)) return;
    const minimum = Math.ceil(((course === undefined ? Math.min(...lengths) : lengths[course]!) - 100) / .055);
    if (!key || key.length > 128 || !Number.isSafeInteger(startedAt) || age < minimum || age > 720000 || results.length > 8) return;
    const seen = new Set<string>();
    const field: (Player & {ms:number})[] = [];
    for (const r of results) {
      if (r.late !== false || !validId(r.id) || !integer(r.ms, minimum, Math.min(age + 3500, 600000))) continue;
      if (seen.has(r.id)) return;
      seen.add(r.id);
      field.push({ ...this.player(r.id), ms: r.ms });
    }
    if (field.length < 2) return;
    this.sql.exec("DELETE FROM rankedRaces WHERE key IN (SELECT key FROM rankedRaces WHERE at<? ORDER BY at LIMIT 4)", now - 720000);
    if (!this.rows("INSERT OR IGNORE INTO rankedRaces VALUES(?,?) RETURNING key", key, startedAt).length) return;
    field.sort((a, b) => a.ms - b.ms);
    const winner = field[0]!;
    if (winner.team && winner.ms < field[1]!.ms)
      this.sql.exec("INSERT INTO scores VALUES(?,1) ON CONFLICT(team) DO UPDATE SET wins=wins+1", winner.team);
    for (const p of field) {
      let delta = 0;
      for (const q of field) if (q !== p) {
        const expected = 1 / (1 + 10 ** ((q.rating - p.rating) / 400));
        delta += (p.ms === q.ms ? .5 : p.ms < q.ms ? 1 : 0) - expected;
      }
      this.sql.exec("UPDATE players SET rating=MAX(0,rating+?),ranked=ranked+1 WHERE id=?", Math.round(32 * delta / (field.length - 1)), p.id);
    }
  }
}
