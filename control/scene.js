'use strict';
// This controller animates simulated samples only. It makes no hardware calls.
const Scene = (() => {
  const initial = () => ({mode:'paused',frame:0});
  function next(s,e){
    if(e.type==='reset')return initial();
    if(s.mode==='fault')return s;
    const out={...s};
    if(e.type==='play' && s.frame<1200)out.mode='playing';
    if(e.type==='pause' && s.mode==='playing')out.mode='paused';
    if(e.type==='seek'){
      if(!Number.isInteger(e.frame)||e.frame<0||e.frame>1200)out.mode='fault';
      else {out.frame=e.frame;out.mode=e.frame===1200?'complete':'paused'}
    }
    if(e.type==='sample' && s.mode==='playing'){
      if(!Number.isFinite(e.ageMs)||e.ageMs<0||e.ageMs>100||
         !Number.isFinite(e.angle)||e.angle<0||e.angle>120||
         !Number.isFinite(e.demoKPa)||e.demoKPa<0||e.demoKPa>8||
         e.frame!==s.frame+1)out.mode='fault';
      else {out.frame=e.frame;if(out.frame===1200)out.mode='complete'}
    }
    return out
  }
  function sample(f){
    return {type:'sample',frame:f,ageMs:0,angle:(1200-f)/10,demoKPa:f<600?2:6}
  }
  return {initial,next,sample}
})();
if(typeof module!=='undefined')module.exports=Scene;
