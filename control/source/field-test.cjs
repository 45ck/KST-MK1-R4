'use strict';
const m=require('./field.js'),S=require('../../viewer/render.js'),assert=require('node:assert/strict');
const model=require('./camera-bounds.json');
const frame=(t,d=0)=>m.shot(t,d);
function check(f){
 assert.equal(f(0).lift,1);assert.equal(f(350).lift,0);
 assert.equal(f(350).level,0);
 assert.equal(f(650).level,1);assert.equal(f(650).lift,0);
 assert.equal(f(1200).lift,1);assert.equal(f(1200).level,0,'Veil must disappear at return');
}
assert.throws(()=>check(t=>({...frame(t),level:t===1200?1:frame(t).level})),/disappear/);check(frame);
let samples=0,dots=0,maximum=0;
for (let t=0;t<=1200;t++){
 const r=frame(t,t*.3-180),cam=S.camera(model,r,346,399,12,18);
 assert.equal(cam.active.length,74);
 cam.offsets.forEach((o,i)=>{if(model.parts[i].layer!=='helmet')assert(o.length===3&&o.every(x=>x===0));else assert.equal(o[2],455*r.lift)});
 if(t>0)maximum=Math.max(maximum,Math.abs(frame(t).level-frame(t-1).level));
 if(t%30===0&&r.level>0){
  const pt=(x,y)=>{assert(Number.isFinite(x)&&Number.isFinite(y));dots++};
  m.lines({beginPath(){},moveTo:pt,lineTo:pt,stroke(){},save(){},restore(){},fillRect:pt},cam,r)
 }
 samples++
}
assert(maximum<.02);assert(dots>1e4);console.log(JSON.stringify({samples,level_step:maximum,finite_path_points:dots,retained_field_mutant_rejected:true,pilot_stationary:true,scope:'Camera, curve generation and transforms only. No protective simulation.'},null,2))
