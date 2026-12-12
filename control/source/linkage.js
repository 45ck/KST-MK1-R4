'use strict';
function elbow(angle,pressure){
 if(!Number.isFinite(angle)||angle<0||angle>120||!Number.isFinite(pressure)||pressure<0||pressure>8)throw RangeError('Angle or pressure outside the diagram range');
 const t=angle*Math.PI/180,s=Math.sin(t),c=Math.cos(t);
 const length=Math.sqrt(5200+4800*c),lever=2400*s/length,travel=length-Math.sqrt(2800);
 const volume=travel/10,force=pressure/10,torque=force*lever,work=volume*pressure;
 const dx=108*s,dy=162+108*c,proj=162*dy/(dx*dx+dy*dy);
 return {length,lever,travel,volume,force,torque,work,bx:174+dx,by:104+dy,x:174+proj*dx,y:104+proj*dy,rotation:Math.atan2(dy,dx)*180/Math.PI};
}
if(typeof module!=='undefined')module.exports=elbow;
if(typeof document!=='undefined'){
 const $=id=>document.getElementById(id),show=(id,text)=>$(id).textContent=text,set=(id,k,v)=>$(id).setAttribute(k,v);
 const fmt=x=>Number(x.toFixed(2));
 let frame=null,start=0,origin=120,profile=-1;
 function paint(){
   const a=+$('bend').value,p=+$('pressure').value,r=elbow(a,p);
   show('bendVal',a+'°');show('pVal',p+' kPa');
   for(const [id,v,u] of [['force',r.force,'N'],['torque',r.torque,'mN·m'],['length',r.length,'mm'],['travel',r.travel,'mm'],['volume',r.volume,'mL'],['leverVal',r.lever,'mm'],['work',r.work,'mJ']])show(id,fmt(v)+' '+u);
   set('target','transform','translate('+r.bx+' '+r.by+')');
   set('lever','transform','rotate('+(-a)+' 174 266)');
   set('cylinder','transform','translate(174 104) rotate('+r.rotation+')');
   set('rod','d','M117 0H'+r.length*2.7);
   set('push','visibility',p===0?'hidden':'visible');
   set('arm','d','M174 266L'+r.x+' '+r.y);
   set('figure','aria-label',a+' degrees of bend. Piston force '+fmt(r.force)+' newtons. Lever arm '+fmt(r.lever)+' millimetres.');
   if(profile!==p){
     profile=p;set('line','d',Array.from({length:121},(_,i)=>(i?'L':'M')+(49+i*387/120)+' '+(168-3*elbow(i,p).torque)).join(''));
   }
   set('point','cx',49+a*387/120);set('point','cy',168-3*r.torque);
   set('curve','aria-label','From zero to 120 degrees of bend, torque rises from zero to '+fmt(elbow(120,p).torque)+' millinewton metres at '+p+' kilopascals.');
   show('note',p===0?'With no pressure difference the drive does no work. The animation imposes the motion.':a===0?'The line of force now crosses the pivot. The cylinder still pushes, but it cannot turn the joint.':'At '+a+'° the force acts '+fmt(r.lever)+' mm from the pivot. Straightening the arm reduces this distance.');
 }
 function stop(){cancelAnimationFrame(frame);frame=null;show('play','Play extension')}
 function tick(t){
   const f=Math.min(1,(t-start)/(origin*55));
   $('bend').value=Math.round(origin*(1-f));paint();
   if(f>=1){stop();show('play','Replay extension')}else frame=requestAnimationFrame(tick);
 }
 $('play').onclick=()=>{
   if(frame!==null){stop();show('play','Resume');return}
   origin=+$('bend').value||120;start=performance.now();show('play','Pause');frame=requestAnimationFrame(tick);
 };
 $('bend').oninput=()=>{stop();paint()};$('pressure').oninput=paint;
 $('reset').onclick=()=>{stop();$('bend').value=90;$('pressure').value=4;paint()};
 document.addEventListener('visibilitychange',()=>{if(document.hidden&&frame!==null){stop();show('play','Resume')}});
 paint();
}
