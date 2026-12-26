import test from "node:test";
import assert from "node:assert/strict";
import { play } from "../src/play.ts";

function fixture() {
  const opened = [];
  const head = async key => ({ httpEtag: key.endsWith(".br") ? '"packed"' : '"raw"', size: 6 });
  const env = { PLAY:"fixture", FILES:{ head, async get(key, options) {
    const file = await head(key);
    if (options?.onlyIf?.etagDoesNotMatch === file.httpEtag.slice(1,-1)) return file;
    opened.push(key);
    if (options?.range?.get("Range") === "bytes=1-2")
      return {...file,range:{offset:1,length:2},body:"bc"};
    return {...file,body:"abcdef"};
  } } };
  const read = (headers, method="GET") => play(new Request("https://example.org/play/game.wasm", {headers,method}),env);
  return { read, opened };
}

test("a warm launch validates the right Wasm representation without opening its stream", async () => {
  const { read, opened } = fixture();
  for (const [accept,tag] of [["br",'"packed"'],["identity",'"raw"'],["gzip, br;q=0",'W/"raw"'],["br","*"]]) {
    const response = await read({"Accept-Encoding":accept,"If-None-Match":tag});
    assert.equal(response.status,304);
    assert.equal(response.body,null);
    assert.equal(response.headers.get("Vary"),"Accept-Encoding");
  }
  assert.deepEqual(opened,[]);
  const changed = await read({"Accept-Encoding":"br","If-None-Match":'"raw"'});
  assert.equal(changed.status,200);
  assert.equal(changed.headers.get("Content-Encoding"),"br");
  assert.equal(changed.headers.get("ETag"),'"packed"');
  assert.deepEqual(opened,["web/fixture/game.wasm.br"]);
});

test("byte ranges are raw, and a HEAD probe returns metadata alone", async () => {
  const { read, opened } = fixture();
  const probe = await read({"If-None-Match":'"old"'}, "HEAD");
  assert.equal(probe.status,200);
  assert.equal(probe.body,null);
  assert.equal(probe.headers.get("Content-Length"),"6");
  const part = await read({"Accept-Encoding":"br","Range":"bytes=1-2"});
  assert.equal(part.status,206);
  assert.equal(part.headers.get("Content-Range"),"bytes 1-2/6");
  assert.equal(part.headers.get("Content-Encoding"),null);
  assert.equal(await part.text(),"bc");
  assert.deepEqual(opened,["web/fixture/game.wasm"]);
});
