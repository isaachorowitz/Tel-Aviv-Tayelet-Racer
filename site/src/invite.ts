import { phone } from "./device";
import { look } from "./rooms";

const Site = "https://tayelet.ziplyne.agency";
const Title = "Join the Race · Tel Aviv Tayelet Racer", Line = "A friend is waiting to race you on the real Tel Aviv seafront. Free in a supported browser or on Mac.";

/**
 * The invite link. A computer goes straight to the race. A phone gets the page that sends it to a computer. Everyone else gets the front page as an invitation: Safari, and the
 * programs that make the picture in a chat, which are told apart by what only a browser opening a page sends.
 */
export async function invite(request: Request, env: Env, path: string) {
  if (request.method !== "GET" && request.method !== "HEAD") return new Response(null, { status: 405, headers: { Allow: "GET, HEAD" } });
  const url = new URL(request.url), code = /^\/r\/([1-9]\d{4})$/.exec(path)?.[1], who = request.headers.get("User-Agent") ?? "";
  const alive = code ? await look(code, request, env) : null;
  const safari = /Safari\//.test(who) && !/Chrome|Chromium|Edg|OPR/.test(who), small = phone(request);
  if (alive && request.headers.get("Sec-Fetch-Mode") === "navigate" && !small && !safari)
    return new Response(null, { status: 302, headers: { Location: `/play/?room=${code}`, "Cache-Control": "no-store", Vary: "User-Agent, Sec-CH-UA-Mobile, Cookie, Sec-Fetch-Mode" } });

  const page = await env.ASSETS.fetch(new Request(new URL(small ? "/phone/" : "/", url))), headers = new Headers(page.headers);
  headers.delete("ETag"); headers.set("Cache-Control", "no-store"); headers.set("X-Robots-Tag", "noindex");
  const change = new HTMLRewriter(), text = (at: string, to: string) => change.on(at, { element: (e) => void e.setInnerContent(to) }), set = (at: string, to: string) => change.on(at, { element: (e) => void e.setAttribute("content", to) });
  if (alive) {
    const to = `/play/?room=${code}`;
    text("title", Title);
    set('meta[property="og:title"]', Title); set('meta[name="description"], meta[property="og:description"]', Line);
    set('meta[property="og:url"]', `${Site}/r/${code}`);
    change.on('link[rel="canonical"]', { element: (e) => void e.setAttribute("href", `${Site}/r/${code}`) });
    text(".lead", small ? "A friend is waiting to race you on a computer." : "A friend is waiting to race you along the real Tel Aviv seafront. Join in your browser or enter the room number on Mac.");
    text(".address", `${Site.slice(8)}/r/${code}`);
    // app.js reads the room here and sends the invite link instead of the plain one.
    change.on("html", { element: (e) => void e.setAttribute("data-room", code!) });
    change.on(".play .go", { element: (e) => { e.setAttribute("href", to); e.setInnerContent("Join the Race"); } });
    // Safari is the one computer browser that sees this page, so the Mac game stays, with the number to type into it.
    change.on(".friends", { element: (e) => void e.remove() });
    text(".best", `In the game, select Race Friends and type ${code}`);
  } else text(".lead", small ? "This race has closed." : "This race has closed. Start a new one and invite your friends.");
  return change.transform(new Response(page.body, { status: alive ? 200 : 404, headers }));
}
