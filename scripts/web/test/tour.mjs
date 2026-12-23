// tour.mjs <url> <folder> <seconds>: the self-driving tour to the finish screen, with a sound meter and the saved picture
import { createRequire } from "node:module"; import { mkdirSync, writeFileSync } from "node:fs";
const pw=createRequire(process.env.PW+"/x.js")(process.env.PW), [url,out,secs=200]=process.argv.slice(2); mkdirSync(out,{recursive:true});
const b=await pw.chromium.launch({channel:"chrome",headless:true,args:["--mute-audio"]}), c=await b.newContext({viewport:{width:1500,height:844},acceptDownloads:true});
await c.addInitScript(()=>{const k=AudioNode.prototype.connect; window.meters=[]; AudioNode.prototype.connect=function(d,...r){if(d instanceof AudioDestinationNode){const a=this.context.createAnalyser();a.fftSize=8192;k.call(this,a);window.meters.push(a)}return k.call(this,d,...r)};
 window.level=()=>meters.map(a=>{const f=new Float32Array(a.fftSize);a.getFloatTimeDomainData(f);let s=0,m=0;for(const v of f){s+=v*v;m=Math.max(m,Math.abs(v))}return a.context.state+" rms "+Math.sqrt(s/f.length).toFixed(4)+" peak "+m.toFixed(3)})});
const p=await c.newPage(), log=[]; const t0=Date.now(), at=()=>((Date.now()-t0)/1000).toFixed(0); let over=false;
p.on("console",m=>{log.push(at()+" "+m.text()); if(/RACE_RESULT/.test(m.text())){over=over||Date.now();console.log(at(),m.text().slice(0,300))}});
p.on("download",async d=>{await d.saveAs(out+"/"+d.suggestedFilename());console.log(at(),"DOWNLOAD",d.suggestedFilename())});
await p.goto(url); await p.waitForFunction(()=>document.querySelector("#cover").classList.contains("click"),null,{timeout:60000}); await p.mouse.click(900,300);
for(let i=0;Date.now()-t0<secs*1000&&!(over&&Date.now()-over>26000);i++){await p.waitForTimeout(over?1800:12000); await p.screenshot({path:`${out}/t${at().padStart(3,"0")}.jpg`,type:"jpeg",quality:80}); if(i%3==0)console.log(at(),"sound",await p.evaluate(()=>level()))}
writeFileSync(out+"/log.txt",log.join("\n")); await b.close();
