const fs=require('node:fs'),assert=require('node:assert/strict'),vm=require('node:vm');
const code=fs.readFileSync(__dirname+'/energy.js','utf8'),page=fs.readFileSync(__dirname+'/reality.html','utf8');
const balance=require(__dirname+'/energy.js');
const b={mass:8,density:180,demand:800,eff:80,reserve:20,time:60};
function testEfficiencyPenalty(f){
  const r=f(b);
  assert.equal(r.input,1000,'An 800 W shaft at 80% efficiency must draw 1000 W');
  assert.equal(r.waste,200);assert.equal(r.margin,152);assert.equal(r.work,800);
  assert.equal(r.heat,200);assert(Math.abs(r.minutes-69.12)<1e-8);
}
const bad={module:{}};vm.runInNewContext(code.replace('demand/(eff/100)','demand*(eff/100)'),bad);
assert.throws(()=>testEfficiencyPenalty(bad.module.exports),/must draw 1000 W/);
testEfficiencyPenalty(balance);
function near(a,b){assert(Math.abs(a-b)<1e-6,Math.abs(a-b)+' above tolerance')}
// Independent flow model accumulates joules in discrete one-minute intervals.
// Split the last interval when remaining energy reaches the reserve.
let count=0;
for(const mass of [1,8,20])for(const density of [60,180,280])for(const demand of [100,800,2500])for(const eff of [40,80,100])for(const reserve of [0,20,50])for(const time of [0,5,60,240]){
 const r=balance({mass,density,demand,eff,reserve,time});
 const budget=mass*density*3600,held=budget*reserve/100;
 const lossRate=demand*(100-eff)/eff;
 let remain=budget,shaft=0,heat=0,seconds=0;
 while(remain-held>1e-5){
   const step=Math.min(60,(remain-held)/(demand+lossRate));
   if(seconds<time*60){shaft+=demand*step;heat+=lossRate*step}
   remain-=(demand+lossRate)*step;seconds+=step;
   assert(seconds<210000);
 }
 near(seconds/60,r.minutes);near(heat/3600,r.heat);near(shaft/3600,r.work);near((heat+shaft)/3600,r.draw);
 near(r.capacity,r.held+r.work+r.heat+Math.max(0,r.margin));
 count++;
}
for(const p of [{mass:0},{density:NaN},{demand:0},{eff:0},{eff:101},{reserve:100},{time:-1}])assert.throws(()=>balance({...b,...p}),RangeError);
const el={};for(const [_,id] of page.matchAll(/ id="([^"]+)"/g))el[id]={style:{}};
for(const [_,id,value] of page.matchAll(/<input .*?id="(.*?)".*?value="(.*?)"/g))el[id].value=el[id].defaultValue=value;
vm.runInNewContext(code,{document:{getElementById:k=>el[k]}});assert.equal(el.heat.textContent,'200 W');
el.eff.value=60;el.eff.oninput();assert(el.result.textContent.includes('short'));
el.reset.onclick();assert(el.result.textContent.includes('152 Wh'));
const notEqual=balance({...b,eff:60});assert(notEqual.waste>2*balance(b).waste);
console.log(JSON.stringify({test:'testEfficiencyPenalty',mutantRejected:true,independentCases:count,invalidInputsRejected:7,uiWithMockControls:'changed efficiency, shortfall, reset passed',baseline:balance(b)},null,2));
