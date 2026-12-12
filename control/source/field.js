'use strict';
const Veil=(()=>{
 const tau=Math.PI*2;
 function ramp(t,a,b){const f=Math.max(0,Math.min(1,(t-a)/(b-a)));return f*f*(3-2*f)}
 function shot(time,extra){
   const t=time/100,lift=1-ramp(t,.8,3.4)+ramp(t,10.1,11.8);
   return {t,lift,level:ramp(t,3.7,5.9)*(1-ramp(t,8.9,10)),az:-.3+.53*Math.sin(t*tau/12)+extra*Math.PI/180,el:.052+.098*Math.sin((t+3)*tau/12),zoom:.82,spread:0,peel:true,solo:false,cut:false,layer:'closed',mark:false,selected:10};
 }
 function filament(phi,angle,t,s){
   const a=angle+.26*Math.cos(phi*4+t*.95)+s*.04;
   const k=Math.pow(Math.max(0,Math.cos(phi)),.78)*(1+.028*Math.cos(8*a+4*phi-3*t)+.023*Math.sin(7*phi-t*5+s));
   return [745*k*Math.sin(a),-646*k*Math.cos(a)+12,996+1270*Math.sin(phi)];
 }
 function lines(q,m,s){
   const tau2=tau,near=Math.sin(s.az),front=-Math.cos(s.az),R=m.scale;
   function curve(n,fn,col,width){
    q.strokeStyle=col;q.lineWidth=width;q.beginPath();let pen=false;
    for(let k=0;k<=n;k++){
     const [x,y,z]=fn(k/n),w=(x*near+(y-12)*front)/680;
     if(w<-.055){pen=false;continue}
     const a=m.world(x,y,z);if(pen)q.lineTo(...a);else q.moveTo(...a);pen=true
    }q.stroke();
   }
   q.save();q.globalCompositeOperation='lighter';
   for(let i=0;i<34;i++){
    const az=tau2*i/34+.14*s.t, colour=i%5===0?'255,167,87':'78,211,255';
    q.globalAlpha=s.level*.105;
    curve(66,r=>filament((r-.5)*Math.PI,az,s.t,0),'rgb('+colour+')',1.25);
   }
   for(let i=0;i<46;i++){
    const f=((i/46+.036*s.t)%1-.5)*Math.PI;
    const high=Math.pow(Math.max(0,Math.cos(3.5*f-s.t*3.5)),12);
    q.globalAlpha=s.level*(.16+.53*high);
    curve(76,r=>filament(f,r*tau2,s.t,1),'#49d9f7',.64+high*1.2);
   }
   for(let i=0;i<9;i++){
    const az=s.az+(i%2?1:-1)*(1.34+.022*i)+.09*Math.sin(i+s.t);
    const f=r=>filament((r-.5)*Math.PI,az,s.t,i*.28);
    q.globalAlpha=.026*s.level;curve(96,f,'#42cbe8',Math.max(6,110*R));
    q.globalAlpha=(.21+.145*Math.sin(i+s.t))*s.level;curve(96,f,'#8ef9fe',1.45);
   }
   for(let k=0;k<342;k++){
    const f=((k*.61803399+.055*s.t)%1-.5)*Math.PI;
    const [x,y,z]=filament(f,k*.2153+s.t*.225,s.t,k%3);
    if(x*near+(y-12)*front<0)continue;
    const a=m.world(x,y,z),r=.6+1.28*Math.pow(.5+.5*Math.cos(k*79+s.t*4),2);
    q.globalAlpha=s.level*.75;q.fillStyle=k%5===0?'#ffba6f':'#bdf8ff';q.fillRect(a[0],a[1],r,r)
   }
   q.restore();
 }
 return {shot,filament,lines};
})();
if(typeof module!=='undefined')module.exports=Veil;
