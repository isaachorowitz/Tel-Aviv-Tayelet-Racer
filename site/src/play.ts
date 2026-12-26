// The browser version: one folder per release in the bucket. PLAY names the live folder, so a new release or a step back changes only that.
// Rules from Epic's web hosting guide: a whole file goes out Brotli-packed, a byte range goes out raw, and the page is isolated so the game may use threads.
const Types: Record<string, string> = {
  wasm: "application/wasm", js: "text/javascript", json: "application/json", webmanifest: "application/manifest+json", html: "text/html; charset=utf-8",
  css: "text/css", png: "image/png", jpg: "image/jpeg", webp: "image/webp", txt: "text/plain; charset=utf-8", woff2: "font/woff2",
};

export async function play(request: Request, env: Env) {
  if (request.method !== "GET" && request.method !== "HEAD") return new Response(null, { status: 405, headers: { Allow: "GET, HEAD" } });
  const url = new URL(request.url);
  if (!env.PLAY) return Response.redirect(new URL("/", url).href, 302);
  // The loader checks the actual WebGPU adapter, texture sets and Wasm features.
  // Files are found beside the page, so it must be opened as a folder.
  if (url.pathname === "/play") return Response.redirect(new URL(`/play/${url.search}`, url).href, 308);
  let name: string;
  try { name = decodeURIComponent(url.pathname.slice(6)).replace(/\/{2,}/g, "/").replace(/^\//, "") || "index.html"; } catch { return new Response(null, { status: 400 }); }
  if (name === "_headers" || name.endsWith(".br") || name.includes("..")) return new Response(null, { status: 404 });
  const headers = new Headers({
    "Content-Type": Types[name.slice(name.lastIndexOf(".") + 1).toLowerCase()] ?? "application/octet-stream",
    "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Embedder-Policy": "require-corp", "Cross-Origin-Resource-Policy": "same-origin",
    // The page's own worker keeps the files and checks their versions.
    "Cache-Control": "no-cache, no-transform", "X-Content-Type-Options": "nosniff", "Accept-Ranges": "bytes",
  });
  if (name === "index.html") headers.set("Content-Security-Policy", "frame-ancestors 'none'");
  const key = `web/${env.PLAY}/${name}`, range = request.headers.has("Range"), head = request.method === "HEAD", known = request.headers.get("If-None-Match");
  const takes = String((request.cf as { clientAcceptEncoding?: string } | undefined)?.clientAcceptEncoding ?? request.headers.get("Accept-Encoding") ?? "");
  // A returning player can validate a large binary without opening its body.
  // Match the selected representation only. Byte offsets always refer to raw data.
  const validator = !range && known?.match(/^(?:W\/)?"([^"]+)"$/)?.[1];
  const read = (path: string) => {
    if (head || (!range && known === "*")) return env.FILES.head(path);
    if (validator) return env.FILES.get(path, { onlyIf: { etagDoesNotMatch: validator } });
    return env.FILES.get(path, range ? { range: request.headers } : {});
  };
  const fresh = (file: R2Object) => !range && (known === "*" ||
    known?.split(",").some(tag => tag.trim().replace(/^W\//, "") === file.httpEtag));
  if (!range) headers.set("Vary", "Accept-Encoding");
  if (!range && /(^|[\s,])br\s*(,|$|;\s*q=(1|0?\.\d*[1-9]))/.test(takes)) {
    const packed = await read(`${key}.br`);
    if (packed) {
      headers.set("Content-Encoding", "br"); headers.set("ETag", packed.httpEtag);
      if (fresh(packed)) return new Response(null, { status: 304, headers });
      return new Response(head ? null : (packed as R2ObjectBody).body, { headers, encodeBody: "manual" });
    }
  }
  const file = await read(key);
  if (!file) return new Response(null, { status: 404, headers });
  headers.set("ETag", file.httpEtag);
  if (fresh(file)) return new Response(null, { status: 304, headers });
  if (range && !head && file.range) {
    const r = file.range as { offset?: number; length?: number; suffix?: number }, from = r.offset ?? file.size - (r.suffix ?? 0), size = r.length ?? file.size - from;
    headers.set("Content-Range", `bytes ${from}-${from + size - 1}/${file.size}`); headers.set("Content-Length", String(size));
    return new Response((file as R2ObjectBody).body, { status: 206, headers });
  }
  headers.set("Content-Length", String(file.size));
  return new Response(head ? null : (file as R2ObjectBody).body, { headers });
}
