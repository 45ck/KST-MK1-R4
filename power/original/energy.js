'use strict';
function balance({mass,density,demand,eff,reserve,time}){
  if(![mass,density,demand,eff,reserve,time].every(Number.isFinite)||mass<=0||density<=0||demand<=0||eff<=0||eff>100||reserve<0||reserve>=100||time<0)throw new RangeError('Check the bench inputs');
  const capacity=mass*density,held=capacity*reserve/100,available=capacity-held;
  const input=demand/(eff/100),waste=input-demand,minutes=60*available/input;
  const period=Math.min(time,minutes)/60,draw=input*period,required=input*time/60;
  return {capacity,held,available,input,waste,minutes,draw,required,work:demand*period,heat:waste*period,margin:available-required};
}
if(typeof module!=='undefined')module.exports=balance;
if(typeof document!=='undefined'){
  const $=key=>document.getElementById(key),write=(k,v)=>$(k).textContent=v;
  const units={mass:' kg',density:' Wh/kg',demand:' W',eff:'%',reserve:'%',time:' min'};
  const f=n=>Number(n.toFixed(1)).toLocaleString('en-AU');
  function update(){
    const params={};for(const [k,u] of Object.entries(units)){params[k]=Number($(k).value);write(k+'Value',params[k]+u)}
    const m=balance(params);
    write('run',f(m.minutes)+' min');write('heat',f(m.waste)+' W');write('in',f(m.input)+' W');
    const bars={work:m.work,loss:m.heat,idle:Math.max(0,m.available-m.draw),held:m.held};
    for(const [k,v] of Object.entries(bars)){$(k+'Bar').style.width=100*v/m.capacity+'%';write(k,f(v)+' Wh')}
    write('total',f(m.capacity)+' Wh');
    write('span',f(Math.min(params.time,m.minutes))+' min modelled');
    const gap=Math.abs(m.margin)<1e-8?'The selected interval reaches the reserve exactly.':m.margin>0?f(m.margin)+' Wh left above reserve.':f(-m.margin)+' Wh short of the selected interval. The calculation stops at the reserve.';
    write('result',gap);
    write('needed','A '+params.time+' min run would draw '+f(m.required)+' Wh. The pack has '+f(m.available)+' Wh above reserve.');
    $('result').style.color=m.margin< -1e-8?'var(--hot)':'var(--cold)';
  }
  for(const k in units)$(k).oninput=update;
  $('reset').onclick=()=>{for(const k in units)$(k).value=$(k).defaultValue;update()};update();
}
