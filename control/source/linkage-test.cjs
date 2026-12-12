const fs=require('node:fs'),assert=require('node:assert/strict'),vm=require('node:vm');
const elbow=require('./linkage.js'),text=fs.readFileSync(__dirname+'/linkage.js','utf8');
const near=(a,b,e=1e-8)=>assert(Math.abs(a-b)<e,[a,b,e]);
function deadCentre(f){
 const r=f(0,4);assert.equal(r.force,.4);assert.equal(r.torque,0,'A force through the pivot cannot produce torque');
}
const mutant={module:{}};vm.runInNewContext(text.replace('torque=force*lever','torque=force*40'),mutant);
assert.throws(()=>deadCentre(mutant.module.exports),/through the pivot/);deadCentre(elbow);
let tests=0,maxError=0;
for(let pi=0;pi<=16;pi++){
 const p=pi/2;
 let integral=0,prior=elbow(120,p);
 for(let n=1200;n>=0;n--){
   const r=elbow(n/10,p);
   const vx=(r.bx-174)/2.7,vy=(r.by-104)/2.7;
   const L=Math.hypot(vx,vy),fx=p*.1*vx/L,fy=p*.1*vy/L;
   near(L,r.length);near(vx*fy-(vy-60)*fx,r.torque);
   near(Math.hypot(174-r.x,266-r.y)/2.7,r.lever);
   near((r.x-174)*vx+(r.y-266)*vy,0);near(r.work,r.force*r.travel);
   if(n<1200)integral+=(prior.torque+r.torque)/2*Math.PI/1800;
   maxError=Math.max(maxError,Math.abs(integral-r.work));near(integral,r.work,0.00003);
   // Legend at the lower left ends at x = 114. Moving pin B and the lower link stay right of it.
   assert(r.bx-17>114&&r.by-17>80&&r.bx+17<462&&r.by+17<490);
   assert(174-23>15+135&&104-17>64);
   assert(174-20.5>114&&174-25>83);
   const marker=168-3*r.torque;assert(marker>=48&&marker+8<=176);
   prior=r;tests++;
 }
}
for(const pair of [[-1,4],[121,4],[90,-1],[90,9],[NaN,0]])assert.throws(()=>elbow(...pair),RangeError);
const html=fs.readFileSync(__dirname+'/linkage.html','utf8');
const els=Object.fromEntries([...html.matchAll(/ id="([^"]+)"/g)].map(([,k])=>[k,{setAttribute(key,val){this[key]=val}}]));
els.bend.value=90;els.pressure.value=4;
let tick,now=0;
vm.runInNewContext(text,{document:{getElementById:k=>els[k],addEventListener(){}},performance:{now:()=>now},requestAnimationFrame:f=>{tick=f;return 9},cancelAnimationFrame:()=>{tick=null}});
els.play.onclick();now=2200;tick(now);assert.equal(els.bend.value,50);els.play.onclick();assert.equal(tick,null);
els.play.onclick();now=6000;tick(now);assert.equal(els.torque.textContent,'0 mN·m');
els.reset.onclick();assert.equal(els.bend.value,90);els.pressure.value=0;els.pressure.oninput();assert.equal(els.push.visibility,'hidden');
console.log(JSON.stringify({tests,mutant:'Constant arm rejected by deadCentre',dataChecks:'Force cross product, perpendicular projection, angular work integral',maxWorkError_mJ:maxError,layout:'Diagram margins and graph marker bounds checked',mockControls:'Play, pause, resume, complete, reset, zero pressure',baseline:elbow(90,4)},null,2));
