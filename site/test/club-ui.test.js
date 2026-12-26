import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { board, boardParams, boardSelection, challenge, courses, dashboard, office, playLink, profile, time } from "../public/club/views.js";
import { request, key } from "../public/club/api.js";
import { sampleAt } from "../public/club/ghost.js";

const id = "0123456789abcdef";
test("a shared standings link restores the rules and opens the right race", () => {
  const selection = boardSelection(new URLSearchParams("scope=week&course=4&items=0"));
  assert.deepEqual(selection, {course:4,items:false,scope:"week"});
  assert.equal(playLink(boardSelection(boardParams(selection))), "/play/?course=4&items=0");
  assert.deepEqual(boardSelection(new URLSearchParams("scope=constructor&course=42")), {course:0,items:true,scope:"all"});
});
const row = {id, name:'<img onerror="bad">', challenge:id, ms:60302, course:9, racer:13, items:false, ghost:[]};

test("satire drivers show their name and portrait on boards and challenges", () => {
  const faces = ["eisenkot","netanyahu","bennett","liberman","golan","bengvir"];
  for (const [index, label] of ["Eisenkot","Netanyahu","Bennett","Liberman","Golan","Ben Gvir"].entries()) {
    const run = {...row, racer: 16 + index};
    const html = board({scope:"all",course:9,items:false}, {rows:[run],teams:{}});
    assert.ok(html.includes(`<small>${label}</small>`));
    assert.ok(challenge(run).includes(` · ${label}</p>`));
    assert.ok(html.includes(`src="/racers/${faces[index]}.webp"`));
    assert.doesNotMatch(html, /undefined/);
  }
});

test("boards preserve course and rules and expose only available challenges", () => {
  assert.equal(courses.length,10);
  const data = {rows:[row,{...row,challenge:null}], teams:{tlv:3,jerusalem:8}};
  const weekly = board({scope:"week",course:9,items:false},data);
  assert.match(weekly,/Weekly Championship/);
  assert.match(weekly,/href="\/play\/\?course=9&amp;items=0">Race Tel Aviv to Jerusalem/);
  assert.match(weekly,/value="9" selected>Tel Aviv to Jerusalem/);
  assert.match(weekly,/value="0" selected>Simulation/);
  assert.match(weekly,/Electric Wheelchair/);
  assert.equal(weekly.match(/href="\/club\/\?challenge=/g).length,1);
  assert.doesNotMatch(weekly,/<img onerror/);
  assert.match(weekly,/1:00\.302/);
  const ranked = board({scope:"ranked"},{...data,rows:[{id,name:"רות",rating:1028,ranked:1}]});
  assert.match(ranked,/1,028 pts/);
  assert.doesNotMatch(ranked,/select|NaN/);
  const signedOut = board({scope:"friends"},null,true);
  assert.match(signedOut,/Link This Device/);
  assert.doesNotMatch(signedOut,/Loading|No times/);
});

test("office links use membership IDs, never invite codes, and profiles isolate user text", () => {
  const event = {id,course:0,items:true,name:"Team",rows:[],code:"private"};
  assert.equal(playLink(event),"/play/?office=" + id + "&course=0&items=1");
  assert.doesNotMatch(office(event,event.code), /href="[^"]*private/);
  const html = profile({...row,rating:1000,races:1,ranked:0,xp:75,friends:[],bests:[row],team:"tlv"});
  assert.match(html,/value="tlv" selected/);
  assert.match(html,/Get Device Code/);
  assert.doesNotMatch(html,/<img onerror|value="<img/);
});

test("challenge links, timing boundaries and ghost interpolation use the recorded clock", () => {
  assert.ok(challenge(row).includes('href="/play/?challenge=' + id + '"'));
  assert.match(challenge(row), /No recording/);
  assert.equal(time(600000),"10:00.000");
  const samples = [[200,0,1],[2000,40,-1],[2180,36,-2]];
  assert.deepEqual(sampleAt(samples,0),samples[0]);
  assert.deepEqual(sampleAt(samples,1100),[1100,20,0]);
  assert.deepEqual(sampleAt(samples,2090),[2090,38,-1.5]);
  assert.deepEqual(sampleAt(samples,2200),samples[2]);
});

test("private requests keep the bearer out of URLs, public endpoints and sponsor requests", async t => {
  const storage = Object.getOwnPropertyDescriptor(globalThis,"localStorage");
  const fixture = "f".repeat(64);
  Object.defineProperty(globalThis,"localStorage",{configurable:true,value:{getItem:k => k === key ? fixture : null}});
  t.after(() => {
    if (storage) Object.defineProperty(globalThis,"localStorage",storage);
    else delete globalThis.localStorage;
  });
  const calls = [];
  t.mock.method(globalThis,"fetch",async (path,options) => {
    calls.push({path,...options});
    return path === "/stats/club" ? new Response("Sign in",{status:403}) : Response.json({});
  });
  await request("join",{auth:true,body:{code:"private"}});
  await request("claim",{body:{code:"pair"}});
  await request("challenge/" + id);
  await assert.rejects(request("stats"),/Sign in/);
  assert.equal(calls[0].headers.Authorization,"Bearer " + fixture);
  assert.equal(calls[0].body,JSON.stringify({code:"private"}));
  for (const call of calls.slice(1)) assert.equal(call.headers.Authorization,undefined);
  for (const call of calls) {
    assert.doesNotMatch(call.path,/private|pair|f{64}/);
    assert.equal(call.redirect,"manual");
    assert.equal(call.cache,"no-store");
  }
  assert.match(dashboard({courses:[{course:4,starts:6,finishes:3,visibleMs:4500,visibleRuns:2}],
    passes:[{course:4,runs:1},{course:9,runs:4}]}), /Matched Runs<\/dt><dd>1<\/dd>/);
  assert.match(dashboard({courses:[{course:4,starts:6,finishes:3,visibleMs:4500,visibleRuns:2}]}),/4.5 s/);
});

test("a computer that cannot run the game copies its link and is never sent to the phone demo", async () => {
  const app = readFileSync(new URL("../public/app.js",import.meta.url),"utf8");
  for (const room of [undefined,"12345"]) {
    let click, copied, needs;
    const go = {addEventListener:(_,fn) => click = fn};
    const play = {querySelector:s => s === ".needs" ? {replaceChildren(node){ needs = node; }} : go};
    const document = {
      documentElement:{dataset:{room}},createElement:()=>({}),
      querySelectorAll:s => s === ".way.play" ? [play] : [],
    };
    runInNewContext(app,{document,navigator:{clipboard:{writeText:value => copied = value}}});
    await click({preventDefault(){}});
    assert.equal(copied,"https://tayelet.ziplyne.agency/" + (room ? "r/12345" : ""));
    assert.match(needs.textContent,/Chrome or Edge/);
    assert.equal(go.href,room ? "/r/12345" : "/");
  }
});

test("the phone page sends the computer the same link the phone was given", async () => {
  const source = readFileSync(new URL("../public/phone/phone.js",import.meta.url),"utf8");
  for (const [room,pathname,search,link] of [[undefined,"/","","/"],["12345","/r/12345","","/r/12345"],[undefined,"/play/","?challenge=abc","/play/?challenge=abc"]]) {
    let click, shared;
    const send = {addEventListener:(_,fn) => click = fn};
    runInNewContext(source,{location:{pathname,search},navigator:{share:async ({url}) => { shared = url; }},
      document:{documentElement:{dataset:{room}},getElementById:()=>send,querySelector:()=>({addEventListener(){}})}});
    await click();
    assert.equal(shared,"https://tayelet.ziplyne.agency" + link);
  }
});

test("a touch screen that calls itself a computer is remembered as a phone, a laptop is not", () => {
  const source = readFileSync(new URL("../public/device.js",import.meta.url),"utf8");
  const mac = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Safari/605", windows = "Mozilla/5.0 (Windows NT 10.0) Chrome/143", android = "Mozilla/5.0 (X11; Linux x86_64) Chrome/143", iphone = "Mozilla/5.0 (iPhone) Mobile";
  for (const [userAgent,maxTouchPoints,coarse,small,reloads] of [[mac,5,true,true,1],[mac,0,false,false,0],[windows,10,true,false,0],[android,5,true,true,1],[android,0,false,false,0],[iphone,5,true,true,0]]) {
    let count = 0; const document = {cookie:"",documentElement:{dataset:{}}};
    const open = () => runInNewContext(source,{document,navigator:{userAgent,maxTouchPoints},location:{reload:()=>count++},matchMedia:q => ({matches:q.includes("coarse") && coarse})});
    open(); open();
    assert.equal("phone" in document.documentElement.dataset,small,userAgent); assert.equal(count,reloads,userAgent);
  }
});
