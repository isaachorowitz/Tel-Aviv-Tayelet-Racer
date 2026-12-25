// play.mjs <url> <folder> [w h]: plays the browser game like a visitor, in hidden Chrome with a throwaway profile
import { createRequire } from "node:module"; import { mkdirSync, writeFileSync } from "node:fs";
const pw=createRequire(process.env.PW+"/x.js")(process.env.PW), [url,out,w=1600,h=900]=process.argv.slice(2); mkdirSync(out,{recursive:true});
const b=await pw.chromium.launch({channel:"chrome",headless:true,args:["--autoplay-policy=user-gesture-required","--mute-audio"]});
const c=await b.newContext({viewport:{width:+w,height:+h},acceptDownloads:true}), p=await c.newPage(), log=[]; const t0=Date.now(), at=()=>((Date.now()-t0)/1000).toFixed(1);
p.on("console",m=>log.push(at()+" "+m.type()+" "+m.text())); p.on("pageerror",e=>log.push(at()+" PAGEERROR "+e)); p.on("requestfailed",r=>log.push(at()+" REQFAIL "+r.url()+" "+r.failure()?.errorText));
const beats=[]; p.on("request",r=>{if(r.url().includes("/api/beat"))beats.push(at()+" "+r.postData())});
const shot=async n=>{await p.screenshot({path:`${out}/${n}.jpg`,type:"jpeg",quality:85}); console.log(at(),n)}, wait=ms=>p.waitForTimeout(ms), hold=async(k,ms)=>{await p.keyboard.down(k);await wait(ms);await p.keyboard.up(k)};
const steps=(process.env.STEPS||"cover,menu,race,pause").split(",");
try{
  await p.goto(url); await wait(2500); await shot("01-cover");
  await p.waitForFunction(()=>document.querySelector("#cover").classList.contains("click"),null,{timeout:+(process.env.READY||120)*1000});
  await shot("02-ready"); console.log((await p.innerText("#cover").catch(()=>"")).replace(/\s+/g," ").slice(0,300));
  await p.mouse.click(w/2,h/2); await wait(3500); await shot("03-menu");
  const at2=(x,y)=>p.mouse.click(x/1500*w,y/844*h);
  if(steps.includes("sunset")){await at2(434,770);await wait(2500);await shot("04-sunset")}
  if(steps.includes("mixed")){await at2(480,202);await wait(1500)} else if(steps.includes("boardwalk")){await at2(132,202);await wait(1500)}
  if(steps.includes("racer")){await at2(317,445);await wait(1500);await shot("05-racer")}
  if(steps.includes("race")){
    await at2(1063,716); await wait(4000); await shot("06-grid"); await p.keyboard.down("w"); await wait(9000); await shot("07-drive"); await hold("d",350); await wait(1500); await hold("a",350); await p.keyboard.press("e"); await wait(400); await shot("08-item"); await p.keyboard.press("c"); await wait(900); await shot("09-camera"); await p.keyboard.press("h"); await p.keyboard.up("w");}
  if(steps.includes("pause")){await p.keyboard.press("p"); await wait(900); await shot("10-pause")}
  console.log("audio",await p.evaluate(()=>JSON.stringify({lock:!!document.pointerLockElement,iso:crossOriginIsolated})));
}catch(e){console.log("FAILED",String(e).slice(0,400));await shot("99-failed")}
writeFileSync(out+"/log.txt",log.join("\n")); console.log("beats",beats); console.log(log.filter(l=>/error|PAGEERROR|REQFAIL|Fatal/i.test(l)).slice(0,8).map(l=>l.slice(0,260)).join("\n")); await b.close();
