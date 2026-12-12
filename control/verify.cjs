'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),cp=require('node:child_process'),crypto=require('node:crypto'),vm=require('node:vm');
process.chdir(__dirname);
const Scene=require('./scene.js'),elbow=require('./source/linkage.js'),veil=require('./source/field.js');
const baseline={},sha256={};
for(const name of fs.readdirSync('source').sort())sha256[name]=crypto.createHash('sha256').update(fs.readFileSync('source/'+name)).digest('hex');
for(const name of ['scene.js','../viewer/render.js','../power/original/energy-test.cjs','../power/original/energy.js','../power/original/reality.html'])
  sha256[name]=crypto.createHash('sha256').update(fs.readFileSync(name)).digest('hex');
for(const test of ['linkage','energy','field']){
  const base=test==='energy'?'../power/original/':'source/';
  baseline[test]=JSON.parse(cp.execFileSync(process.execPath,[base+test+'-test.cjs'],{encoding:'utf8'}));
}

// An independent SI-coordinate calculation, with torque from the virtual
// displacement at the driven end. It does not use the sketch's scalar formula.
const rad=Math.PI/180;
function oracle(angle,kPa){
  const t=angle*rad;
  const along=.040*Math.sin(t),down=.060+.040*Math.cos(t);
  const m=Math.hypot(along,down);
  const m0=Math.hypot(.040*Math.sin(120*rad),.060+.040*Math.cos(120*rad));
  const area=.0001, N=kPa*1000*area;
  const fx=N*along/m,fy=N*down/m;
  const Nm=fy*along-fx*(down-.060);
  return {length:m*1000,force:N,torque:Nm*1000,travel:(m-m0)*1000,volume:(m-m0)*area*1e6,work:(m-m0)*N*1000}
}
function sweep(fn){
 let max={},pairs=0,maxIdeal=0;
 for(let p=0;p<=16;p++)for(let step=0;step<=2400;step++){
   let a=step/20,k=p/2,expected=oracle(a,k),observed=fn(a,k);
   for(const key in expected){
     const err=Math.abs(expected[key]-observed[key]);
     assert.ok(err<1e-9,'SI mismatch '+key+' at '+a+' and '+k);
     max[key]=Math.max(max[key]||0,err);
   }
   maxIdeal=Math.max(maxIdeal,observed.torque);pairs++;
 }
 return {pairs,maxAbsoluteErrors:max,maxIdeal_mNm:maxIdeal,angleStep_deg:.05,pressureStep_kPa:.5};
}
const fault={module:{}};vm.runInNewContext(fs.readFileSync('source/linkage.js','utf8').replace('force=pressure/10','force=pressure/100'),fault);
assert.throws(()=>sweep(fault.module.exports),/SI mismatch force/);
const linkage=sweep(elbow);
function trace(){
 let work=0,slow=0,last=elbow(120,2),data=['time_s,bend_deg,setting_kPa,length_mm,torque_mNm,integrated_mJ,constant_setting_mJ,visual_opacity'];
 for(let f=0;f<=1200;f++){
  const event=Scene.sample(f),now=elbow(event.angle,event.demoKPa);
  if(f){
   const k=Scene.sample(f-1).demoKPa;
   work+=(now.travel-last.travel)*k*.1;
   slow+=(elbow(event.angle,k).torque+last.torque)*rad*.05;
  }
  const phase=veil.shot(f,0);
  assert(phase.level>=0&&phase.level<=1&&phase.lift>=0&&phase.lift<=1);
  if(f===0||f===1200)assert.equal(phase.level,0);
  if(f>=590&&f<=890)assert.equal(phase.level,1);
  data.push([f/100,event.angle,event.demoKPa,now.length,now.torque,work,now.work,phase.level].map(x=>x.toFixed(7)).join(','));
  last=now;
 }
 fs.writeFileSync('trace.csv',data.join('\n')+'\n');
 const expected=oracle(60,2).work+oracle(0,6).work-oracle(60,6).work;
 assert(Math.abs(work-expected)<1e-9);
 assert(Math.abs(work-slow)<.00001);
 // First demonstrate the failure of interpreting the current setting as a history.
 const historyEquals=x=>assert(Math.abs(x-expected)<1e-8,'Changing setting lost its history');
 assert.throws(()=>historyEquals(last.work),/lost its history/);historyEquals(work);
 return {frames:data.length-1,setting_kPa:[2,6],switchTime_s:6,work_mJ:work,angularIntegral_mJ:slow,constant6_mJ:last.work,overstatement_pct:(last.work/work-1)*100};
}
const history=trace();
// Abstract event classes. Each event supplies an actual sample to the
// implementation. The reference uses only the class and the expected state.
const cases={
 play:{type:'play'},pause:{type:'pause'},reset:{type:'reset'},
 start:{type:'seek',frame:0},middle:{type:'seek',frame:600},
 end:{type:'seek',frame:1200},badSeek:{type:'seek',frame:1201},
 fractional:{type:'seek',frame:1.5},
 good:{},limit:{ageMs:100},atAngleLimit:{angle:120,demoKPa:8},
 stale:{ageMs:101},future:{ageMs:-1},missingClock:{ageMs:NaN},
 missingAngle:{angle:null},outOfRange:{angle:120.01},negativeAngle:{angle:-.1},
 missingSetting:{demoKPa:Infinity},overSetting:{demoKPa:8.01},negativeSetting:{demoKPa:-.01},
 replay:{frame:0},skip:{frame:1202}
};
function input(k,f){const q=cases[k];return q.type?q:{...Scene.sample(f+1),...q}}
const graph={paused:['playing','paused'],playing:['playing','paused'],complete:['complete','complete']};
function reference(state,k){
 let [mode,f]=state;
 if(k==='reset')return ['paused',0];
 if(mode==='fault')return state;
 if(k==='play'||k==='pause')return [graph[mode][Number(k==='pause')],f];
 if(k==='start')return ['paused',0];
 if(k==='middle')return ['paused',600];
 if(k==='end')return ['complete',1200];
 if(k==='badSeek'||k==='fractional')return ['fault',f];
 if(mode!=='playing')return state;
 if(['good','limit','atAngleLimit'].includes(k))return [f===1199?'complete':'playing',f+1];
 return ['fault',f];
}
function check(controller){
 let queue=[{m:['paused',0],actual:controller.initial(),via:[],n:0}],seen=new Set(['paused,0']),edges=0;
 for(let pos=0;pos<queue.length;pos++){
  const q=queue[pos];
  for(let k in cases){
   const m=reference(q.m,k),s=controller.next(q.actual,input(k,q.m[1]));edges++;
   if(m[0]!==s.mode||m[1]!==s.frame){
    let path=[k];for(let z=q;z.parent!==undefined;z=queue[z.parent])path.push(z.key);
    return {counterexample:path.reverse(),expected:m,observed:s}
   }
   if(!seen.has(m.join(','))){seen.add(m.join(','));queue.push({m,actual:s,parent:pos,key:k})}
  }
 }
 for(const q of queue)assert.deepEqual(controller.next(q.actual,cases.reset),controller.initial());
 return {states:seen.size,events:Object.keys(cases).length,edges,resetEdges:queue.length};
}
const broken={module:{}};
vm.runInNewContext(fs.readFileSync('scene.js','utf8').replace('e.ageMs>100','e.ageMs>1000'),broken);
const negative=check(broken.module.exports);
assert.deepEqual(negative.counterexample,['play','stale']);
const checked=check(Scene);
assert.equal(checked.states,3602);assert.equal(checked.edges,checked.events*checked.states);
let s=Scene.next(Scene.initial(),cases.play);
for(let f=1;f<=1200;f++)s=Scene.next(s,Scene.sample(f));
assert.deepEqual(s,{mode:'complete',frame:1200});
let results={scope:'Off-body teaching diagram and fictional animation timeline only. No physical or protective performance is simulated.',run:process.version,baseline,linkage,history,controller:checked,negativeControls:{factorOfTen:true,constantSettingAsHistory:true,stalenessMutation:negative},sha256};
fs.writeFileSync('results.json',JSON.stringify(results,null,2)+'\n');console.log({linkage,history,checked,negative});
const data=fs.readFileSync('trace.csv','utf8').trim().split('\n').slice(1).map(row=>row.split(',').map(Number));
const page=fs.readFileSync('timeline.template','utf8').replace('/*SCENE*/',fs.readFileSync('scene.js','utf8')).replace('/*TRACE*/',JSON.stringify(data));
fs.writeFileSync('timeline.html',page);
