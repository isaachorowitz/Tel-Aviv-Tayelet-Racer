// load.mjs <folder with index.html> <folder> [net=50mbit] [query]: a first and a return visit to one local build, in hidden Chrome with a throwaway profile.
// Prints seconds and megabytes on the wire until the button can be clicked, until the menu's own picture is drawn, and once every container has come in.
// The server writes a request down when it ends, so what had come by a moment is each request spread evenly over the time it took.
import { createRequire } from "node:module"; import { spawn } from "node:child_process"; import { mkdirSync, readFileSync, writeFileSync, rmSync } from "node:fs";
const pw=createRequire(process.env.PW+"/x.js")(process.env.PW), [root,out,net="50mbit",query="nocount=1"]=process.argv.slice(2), port=8820+Math.floor(Math.random()*60);
rmSync(out+"/profile",{recursive:true,force:true}); mkdirSync(out,{recursive:true}); const log=out+"/bytes.jsonl"; writeFileSync(log,"");
const s=spawn("python3",["-I","/Users/Shared/Epic Games/UE_5.9/Engine/Platforms/Wasm/Build/Tools/web/serve.py","--root",root,"--port",String(port),"--net",net,"--serve-any-file","--log-json",log],{stdio:"ignore"});
const sleep=ms=>new Promise(r=>setTimeout(r,ms)), now=()=>Date.now()/1000, sent=()=>readFileSync(log,"utf8").trim().split("\n").filter(Boolean).map(l=>JSON.parse(l));
const big=JSON.parse(readFileSync(root+"/wasm-manifest.json")).filter(f=>/\.(pak|ucas)$/.test(f.path)&&!f.tier).map(f=>"/"+f.url), rows=[];
const whole=()=>{const have=new Set(sent().filter(e=>!e.range).map(e=>e.path)); return big.filter(p=>!have.has(p))};
try{for(const n of ["first","return"]){
  const c=await pw.chromium.launchPersistentContext(out+"/profile",{channel:"chrome",headless:true,viewport:{width:1500,height:844},args:["--mute-audio"]}), p=await c.newPage(), lines=[], t0=now(), at=()=>(now()-t0).toFixed(1);
  p.on("console",m=>lines.push(at()+" "+m.text())); p.on("pageerror",e=>lines.push(at()+" PAGEERROR "+e));
  await p.goto(`http://127.0.0.1:${port}/?${query}`); const shots=setInterval(()=>p.screenshot({path:`${out}/${n}-${at().padStart(5,"0")}.jpg`,type:"jpeg",quality:70}).catch(()=>{}),n=="first"?10000:2000);
  await p.waitForFunction(()=>/click|lifted/.test(document.body.dataset.cover)||document.querySelector("#cover").classList.contains("click"),null,{timeout:400000}); clearInterval(shots);
  const button=now(); await p.locator("#cover").click({position:{x:700,y:20}}).catch(()=>{});
  // The menu is drawn once the right of the picture is more than a flat colour, which packs to almost nothing.
  let drawn=0; for(let i=0;i<120&&!drawn;i++){const b=await p.screenshot({type:"jpeg",quality:60,clip:{x:760,y:60,width:700,height:480}}); if(b.length>16000) drawn=now(); else await sleep(200)}
  await p.screenshot({path:`${out}/${n}-menu.jpg`,type:"jpeg",quality:90});
  if(n=="first") for(let i=0;i<600&&whole().length;i++) await sleep(1000);
  for(let last=-1,same=0;same<6;){await sleep(1000); const k=sent().length; same=k==last?same+1:0; last=k}
  const end=now(); await p.screenshot({path:`${out}/${n}-later.jpg`,type:"jpeg",quality:90}); writeFileSync(`${out}/${n}.txt`,lines.join("\n")); rows.push({n,t0,button,drawn,end,missing:whole()}); await c.close(); await sleep(1000);
}
const L=sent(), mb=(a,b)=>+(L.reduce((x,e)=>x+e.bytes*Math.max(0,Math.min(b,e.t1)-Math.max(a,e.t0))/Math.max(1e-6,e.t1-e.t0),0)/1e6).toFixed(1);
for(const r of rows){const last=Math.max(r.t0,...L.filter(e=>e.t0>=r.t0&&e.t0<r.end).map(e=>e.t1)); console.log(JSON.stringify({visit:r.n,button:+(r.button-r.t0).toFixed(1),buttonMB:mb(r.t0,r.button),menu:r.drawn?+(r.drawn-r.t0).toFixed(1):null,menuMB:r.drawn?mb(r.t0,r.drawn):null,all:+(last-r.t0).toFixed(1),allMB:mb(r.t0,last),again:L.filter(e=>e.range&&e.t0>=r.t0&&e.t0<r.end).length,missing:r.missing}))}
}finally{s.kill()}
