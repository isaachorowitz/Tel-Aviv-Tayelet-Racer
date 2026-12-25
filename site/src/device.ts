/** Phones and tablets. An iPad calls itself a Mac, so device.js finds it by its touch screen and leaves the cookie. */
export function phone(request: Request) {
  const h = request.headers;
  return /(?:^|;\s*)device=phone(?:;|$)/.test(h.get("Cookie") ?? "") || h.get("Sec-CH-UA-Mobile") === "?1" || /iPhone|iPad|iPod|Android|Mobile/.test(h.get("User-Agent") ?? "");
}

/** The first page: the phone demo's on a phone, the full game's on a computer. Each device gets only its own. */
export async function front(request: Request, env: Env) {
  const page = await env.ASSETS.fetch(new Request(new URL(phone(request) ? "/phone/" : "/", request.url), request)), headers = new Headers(page.headers);
  headers.set("Vary", "User-Agent, Sec-CH-UA-Mobile, Cookie"); headers.set("Cache-Control", "private, no-cache, no-transform");
  return new Response(page.body, { status: page.status, headers });
}

export const home = (request: Request) => new Response(null, { status: 302, headers: { Location: new URL("/", request.url).href, "Cache-Control": "no-store", Vary: "User-Agent, Sec-CH-UA-Mobile, Cookie" } });
