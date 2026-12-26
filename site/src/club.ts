import { DurableObject } from "cloudflare:workers";
import { ClubStore, randomHex, Rejected, type Credentials, type Result } from "./club-store";

const tokenPattern = /^[a-f0-9]{64}$/;
const object = (env: Env) => env.CLUB.getByName("all", { locationHint: "weur" });
const json = (body: unknown, status = 200) => Response.json(body, { status, headers: { "Cache-Control": "no-store" } });
const offline = () => json({ error: "Club unavailable" }, 503);
const digest = async (value: string) => Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value))),
  byte => byte.toString(16).padStart(2, "0")).join("");

/** No raw access tokens or invite codes are written to storage. */
async function credentials(path: string, token: string, code: unknown): Promise<Credentials> {
  const secret = path === "guest" || path === "claim" ? randomHex(32) :
    path === "link" || path === "office" ? randomHex(8) : "";
  const [hash, fingerprint, codeHash] = await Promise.all([
    token ? digest(token) : "", secret ? digest(secret) : "",
    typeof code === "string" && /^[a-fA-F0-9]{16}$/.test(code) ? digest(code.toLowerCase()) : "",
  ]);
  return { hash, secret, digest: fingerprint, codeHash };
}

export class Club extends DurableObject<Env> {
  private store = new ClubStore(this.ctx.storage.sql);
  private run<T>(action: (now: number) => T) {
    const now = Date.now();
    if (this.env.CLUB_ENABLED !== "on") throw new Rejected(503, "Club unavailable");
    this.ctx.storage.transactionSync(() => this.store.admit(now));
    return this.ctx.storage.transactionSync(() => action(now));
  }
  command(path: string, body: Record<string, unknown>, auth: Credentials) {
    try {
      return { status: 200, body: JSON.stringify(this.run(now => this.store.command(path, body, auth, now))) };
    } catch (e) {
      if (e instanceof Rejected) return { status: e.status, body: JSON.stringify({ error: e.message }) };
      throw e;
    }
  }
  identity(hash: string) { return this.run(() => this.store.identity(hash)); }
  rank(key: string, startedAt: number, results: Result[], course?: number) { this.run(now => this.store.rank(key, startedAt, results, now, course)); }
  report() { return this.run(() => this.store.report()); }
}

// Room is the sole caller. Optional account failures must not interrupt multiplayer.
export async function clubIdentity(env: Env, token: string): Promise<string | null> {
  if (env.CLUB_ENABLED !== "on" || !tokenPattern.test(token)) return null;
  try { return await object(env).identity(await digest(token)); } catch { return null; }
}
export async function rankRace(env: Env, key: string, startedAt: number, results: Result[], course?: number): Promise<void> {
  if (env.CLUB_ENABLED !== "on" || results.length < 2 || results.length > 8) return;
  await object(env).rank(key, startedAt, results, course);
}

/** Only called after the stats router verifies the Access assertion. */
export async function clubReport(request: Request, env: Env) {
  if (request.method !== "GET") return json({ error: "GET only" }, 405);
  if (env.CLUB_ENABLED !== "on") return offline();
  try { return json(await object(env).report()); } catch { return offline(); }
}

const maxBytes = 32768;
async function read(request: Request) {
  const size = Number(request.headers.get("Content-Length"));
  if (size > maxBytes) throw new Rejected(413, "Too long");
  if (!request.body) return {};
  const reader = request.body.getReader(), bytes = new Uint8Array(maxBytes);
  let length = 0;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    if (length + value.length > maxBytes) {
      void reader.cancel().catch(() => {});
      throw new Rejected(413, "Too long");
    }
    bytes.set(value, length);
    length += value.length;
  }
  if (!length) return {};
  let body: unknown;
  try {
    body = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes.subarray(0, length)));
  } catch {
    throw new Rejected(400, "Invalid request");
  }
  if (!body || typeof body !== "object" || Array.isArray(body)) throw new Rejected(400, "Expected an object");
  return body as Record<string, unknown>;
}

const posts = new Set(["guest", "claim", "link", "logout", "profile", "friend", "office", "join", "start", "finish", "inquiry"]);
const reads = /^(me|board|(?:office|challenge)\/[a-f0-9]{16})$/;
export async function club(request: Request, env: Env, path: string) {
  if (env.CLUB_ENABLED !== "on") return offline();
  const post = posts.has(path);
  if (!post && !reads.test(path)) return json({ error: "Not found" }, 404);
  if (request.method !== (post ? "POST" : "GET")) return json({ error: "Wrong method" }, 405);
  const url = new URL(request.url), origin = request.headers.get("Origin");
  if (origin && origin !== url.origin) return json({ error: "Wrong origin" }, 403);
  if (url.search.length > 100 || Array.from(url.searchParams.keys()).some(k => path !== "board" || !["course", "items", "scope"].includes(k)))
    return json({ error: "Unexpected parameters" }, 400);
  const token = request.headers.get("Authorization")?.match(/^Bearer ([0-9a-f]{64})$/i)?.[1] ?? "";
  if (!token && !["guest", "claim", "board"].includes(path) && !path.startsWith("challenge/"))
    return json({ error: "Sign in again" }, 401);
  try {
    const ip = request.headers.get("CF-Connecting-IP") ?? "local";
    if (!(await env.CLUB_REQUESTS.limit({ key: ip })).success) return json({ error: "Too many requests" }, 429);
    const body: Record<string, unknown> = post ? await read(request) : {};
    if (path === "board") {
      const q = url.searchParams, course = q.get("course") ?? "0", items = q.get("items") ?? "1";
      const scope = q.get("scope") ?? "all";
      if (!/^[0-9]$/.test(course) || !/^[01]$/.test(items) || !["all", "week", "friends", "ranked"].includes(scope))
        return json({ error: "Invalid board" }, 400);
      if (scope === "friends" && !token) return json({ error: "Sign in again" }, 401);
      Object.assign(body, { course: Number(course), items: items === "1", scope });
    }
    const auth = await credentials(path, token, body.code);
    delete body.code;
    const result = await object(env).command(path, body, auth);
    return new Response(result.body, { status: result.status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
  } catch (error) {
    if (error instanceof Rejected) return json({ error: error.message }, error.status);
    return offline();
  }
}
