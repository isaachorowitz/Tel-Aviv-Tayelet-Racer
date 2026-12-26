import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const script = readFileSync(new URL("../project/Build/Wasm/Template/wasm-strings.js", import.meta.url), "utf8");
function loader(search, status = 200) {
  const buttons = [], timers = new Map(), links = [], calls = [];
  const node = () => ({
    dataset:{}, firstChild:{}, append(){}, removeAttribute(){}, parentElement:{prepend(){}},
    addEventListener(event, handler) { if (event === "click") buttons.push(handler); },
  });
  const document = { body:node(), head:node(), createElement:node, getElementById:node,
    querySelector:node, querySelectorAll:() => [node(),node()] };
  const location = new URL("https://example.test/play/" + search);
  runInNewContext(script, {
    document, location, URL, URLSearchParams, AbortSignal, performance,
    matchMedia:() => ({matches:false}), window:{addEventListener(){}},
    navigator:{clipboard:{writeText:url => links.push(url)}},
    fetch:async (url, options) => {
      calls.push({url,signal:options.signal});
      return Response.json({players:2},{status});
    },
    setInterval(fn, ms) { timers.set(fn,ms); return fn; },
    clearInterval(fn) { timers.delete(fn); },
  });
  return {buttons, timers, links, calls};
}

test("both retry screens share only playable race settings", async () => {
  for (const [query, path] of [
    ["?room=12345&nocount", "/r/12345"], ["?room=new", "/play/?room=new"],
    ["?challenge=abc&debug=1","/play/?challenge=abc"],
    ["?office=abc&course=9&items=0","/play/?office=abc&course=9&items=0"],
    ["?debug=1", "/"],
  ]) {
    const {buttons,links} = loader(query);
    for (const click of buttons) await click({stopPropagation(){}});
    assert.deepEqual(links, Array(2).fill("https://example.test" + path));
  }
});

test("a closed invitation stops polling and live invitations have a finite budget", async () => {
  for (const status of [404,200]) {
    const {calls,timers} = loader("?room=12345", status);
    await new Promise(resolve => setImmediate(resolve));
    for (let tick = 0; tick < 35; tick++)
      for (const [fn,ms] of timers) if (ms === 20000) fn();
    assert.equal(calls.length, status === 404 ? 1 : 30);
    assert.ok(calls.every(c => c.signal instanceof AbortSignal));
    assert.ok(![...timers.values()].includes(20000));
  }
});
