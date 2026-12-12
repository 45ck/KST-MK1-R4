'use strict';
const Studio=(()=>{
const clamp=(x,a,b)=>Math.max(a,Math.min(x,b));
function load(model){
 const b64=atob(model.packed),u8=new Uint8Array(b64.length);for(let i=0;i<b64.length;i++)u8[i]=b64.charCodeAt(i);
 const full=model.encoding==='xyzrgb32', stride=full?40:20;
 if(b64.length!==stride*model.total)throw Error('Incorrect triangle count');
 const b=new DataView(u8.buffer);let t=0;
 const groups=model.parts.map(part=>{
   const v=new Float32Array(part.count*9),n=new Float32Array(v.length),c=new Float32Array(v.length);
   for(let j=0;j<v.length;j+=9){
     const colour=model.palette[full?b.getFloat32(t+36,true):b.getUint16(t+18,true)];
     for(let k=0;k<9;k++){v[j+k]=full?b.getFloat32(t+4*k,true):b.getInt16(t+2*k,true)/20+part.origin[k%3];c[j+k]=colour[k%3]/255}
     const ax=v[j+3]-v[j],ay=v[j+4]-v[j+1],az=v[j+5]-v[j+2],bx=v[j+6]-v[j],by=v[j+7]-v[j+1],bz=v[j+8]-v[j+2];
     const nx=ay*bz-az*by,ny=az*bx-ax*bz,nz=ax*by-ay*bx,norm=Math.hypot(nx,ny,nz)||1;
     for(let k=j;k<j+9;k+=3){n[k]=nx/norm;n[k+1]=ny/norm;n[k+2]=nz/norm}
     t+=stride;
   }
   return {v,n,c,id:part.id};
 });
 if(t!==u8.length)throw Error('The part index is incomplete');
 return groups;
}
const dot=(v,x,y,z)=>x*v[0]+y*v[1]+z*v[2];
const middle=p=>p.bounds.slice(0,3).map((v,k)=>(v+p.bounds[k+3])/2);
function camera(model,s,w,h,padX=28,padY=50){
 const cx=Math.cos(s.az),sx=Math.sin(s.az),cy=Math.cos(s.el),sy=Math.sin(s.el);
 const rt=[cx,sx,0],up=[-sx*sy,cx*sy,cy],eye=[sx*cy,-cx*cy,sy];
 const visible=part=>s.layer==='wearer'?part.layer==='wearer':s.layer==='frame'?['wearer','frame'].includes(part.layer):true;
 const active=s.subset?s.subset:s.solo?[s.selected]:model.parts.filter(visible).map(p=>p.id);
 const offsets=model.parts.map((p,i)=>{
   const u=s.solo||p.layer==="wearer"?0:s.peel?(p.layer==="helmet"?s.lift:0):s.offsets?s.offsets[i]:s.spread+(i===s.selected?s.pull:0);
   if(s.peel&&p.layer==="helmet"&&!s.solo)return [0,-60*u,455*u];
   return p.shift.map(x=>x*u);
 });
 let x0=Infinity,x1=-Infinity,y0=Infinity,y1=-Infinity;
 for(const i of active){
   const b=model.parts[i].bounds,o=offsets[i];
   for(let k=0;k<8;k++){
     const x=b[k&1?3:0]+o[0],y=b[k&2?4:1]+o[1],z=b[k&4?5:2]+o[2];
     const r=dot(rt,x,y,z),v=dot(up,x,y,z);
     x0=Math.min(x0,r);x1=Math.max(x1,r);y0=Math.min(y0,v);y1=Math.max(y1,v);
   }
 }
 const sc=s.zoom*Math.min((w-padX*2)/Math.max(x1-x0,10),(h-padY*2)/Math.max(y1-y0,10));
 let ox=.5*(x1+x0),oy=.5*(y1+y0);
 if(s.zoom>1&&!s.solo&&(s.mark||s.peel)){
   const pos=middle(model.parts[s.selected]).map((x,k)=>x+offsets[s.selected][k]);
   if(s.peel){pos[0]=0;pos[1]=0;pos[2]=1815+225*s.lift}
   const q=clamp((s.zoom-1)*.78,0,1);
   ox+=(dot(rt,...pos)-ox)*q;oy+=(dot(up,...pos)-oy)*q;
 }
 const world=(x,y,z)=>[(dot(rt,x,y,z)-ox)*sc+w*.5,h*.5-(dot(up,x,y,z)-oy)*sc];
 const project=(i,p=middle(model.parts[i]))=>world(...p.map((u,k)=>u+offsets[i][k]));
 const cap=s.solo?model.parts[s.selected].bounds:model.bounds;
 const plane=s.cut?cap[1]+(cap[4]-cap[1])*s.plane:-10000;
 return {rt,up,eye,w,h,ox,oy,scale:sc,plane,offsets,active,world,project,tone:i=>s.solo||!s.mark?0:i===s.selected?1:-1};
}
function webgl(gl,groups){
 const program=gl.createProgram();
 const vertex='attribute vec3 v,n,c;uniform vec3 rt,up,eye,shift;uniform vec2 scale,centre;varying vec3 N,C;varying float Y;void main(){vec3 p=v+shift;gl_Position=vec4((vec2(dot(rt,p),dot(up,p))-centre)*scale,-dot(eye,p)/12000.,1.);N=vec3(dot(rt,n),dot(up,n),dot(eye,n));C=c;Y=p.y;}';
 const pixel='precision mediump float;varying vec3 N,C;varying float Y;uniform float plane,tone;void main(){if(Y<plane)discard;vec3 n=normalize(N);if(n.z<0.)n=-n;float k=0.48+.63*max(dot(n,vec3(-.52,.56,.64)),0.)+.29*max(dot(n,vec3(.9,.24,.36)),0.);float l=.18*pow(max(0.,1.-n.z),3.)+.23*pow(max(0.,dot(n,vec3(-.27,.37,.889))),28.);vec3 b=C*k+vec3(.68,.9,1.)*l;if(tone<-.5)b*=.65;if(tone>.5)b=b*1.12+vec3(.12,.064,.02);if(Y<plane+2.2)b=vec3(1.,.6,.22);gl_FragColor=vec4(b,1.);}';
 for(const [ty,code] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,pixel]]){
   const sh=gl.createShader(ty);gl.shaderSource(sh,code);gl.compileShader(sh);
   if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));
   gl.attachShader(program,sh);
 }
 gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
 gl.useProgram(program);gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);
 const U={},L={};for(const k of ['rt','up','eye','scale','centre','shift','plane','tone'])U[k]=gl.getUniformLocation(program,k);
 for(const k of ['v','n','c']){L[k]=gl.getAttribLocation(program,k);gl.enableVertexAttribArray(L[k])}
 // Keep all three attributes in one allocation. Only the lab's rebuild
 // changes these arrays. Orbit and resize change uniforms alone.
 const first=[];
 let size=0;
 for(const group of groups){first.push(size/3);size+=group.v.length}
 const packed=new Float32Array(3*size);
 const buffer=gl.createBuffer();
 if(!buffer)throw Error('No WebGL buffer');
 gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
 const fields=['v','n','c'];
 for(const [index,key] of fields.entries()){
   gl.vertexAttribPointer(L[key],3,gl.FLOAT,false,0,index*size*packed.BYTES_PER_ELEMENT);
 }
 let uploaded=null;
 return function draw(canvas,m,version){
   if(uploaded!==version){
     let offset=0;
     for(const key of fields)for(const group of groups){
       packed.set(group[key],offset);
       offset+=group[key].length;
     }
     gl.bufferData(gl.ARRAY_BUFFER,packed,gl.DYNAMIC_DRAW);
     if(gl.getError()!==gl.NO_ERROR)throw Error('Failed to refresh WebGL mesh');
     uploaded=version;
   }
   gl.viewport(0,0,canvas.width,canvas.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
   for(const k of ['rt','up','eye'])gl.uniform3fv(U[k],m[k]);
   gl.uniform2f(U.centre,m.ox,m.oy);gl.uniform2f(U.scale,2*m.scale/m.w,2*m.scale/m.h);gl.uniform1f(U.plane,m.plane);
   for(const i of m.active){
     const g=groups[i];
     gl.uniform3fv(U.shift,m.offsets[i]);gl.uniform1f(U.tone,m.tone(i));
     gl.drawArrays(gl.TRIANGLES,first[i],g.v.length/3);
   }
 };
}
// A single CPU rasterizer powers the fallback, orthographic previews and hit-test.
function cpu(ctx,groups){
 let bitmap,depth;const P=new Float32Array(9);
 return function draw(canvas,m,point=null){
   const w=canvas.width,h=canvas.height,scx=w*m.scale/m.w,scy=h*m.scale/m.h;
   if(!point){
     if(!bitmap||bitmap.width!==w||bitmap.height!==h){bitmap=ctx.createImageData(w,h);depth=new Float32Array(w*h)}
     depth.fill(-1e9);bitmap.data.fill(0);
   }
   let near=-1e9,found=-1;
   const out=point?null:bitmap.data;
   const px=point?point[0]*w/m.w-.5:0,py=point?point[1]*h/m.h-.5:0;
   for(const i of m.active){
     const g=groups[i],v=g.v,n=g.n,col=g.c,sh=m.offsets[i],tone=m.tone(i);
     const lum=tone<0?.65:tone>0?1.12:1,glow=+(tone>0);
     const ox=.5*w+scx*(dot(m.rt,...sh)-m.ox),oy=.5*h-scy*(dot(m.up,...sh)-m.oy),oz=dot(m.eye,...sh);
     const plane=m.plane-sh[1];
     for(let j=0;j<v.length;j+=9){
       if(v[j+1]<plane&&v[j+4]<plane&&v[j+7]<plane)continue;
       for(let p=0;p<9;p+=3){
         const a=v[j+p],b=v[j+p+1],c=v[j+p+2];
         P[p]=ox+scx*dot(m.rt,a,b,c);P[p+1]=oy-scy*dot(m.up,a,b,c);P[p+2]=oz+dot(m.eye,a,b,c);
       }
       const x=P[0],y=P[1],z=P[2],a=P[3],b=P[4],c=P[5],u=P[6],l=P[7],t=P[8];
       const det=(a-x)*(l-y)-(u-x)*(b-y);if(Math.abs(det)<.0001)continue;
       if(point){
         const X=px+.5-x,Y=py+.5-y,A=(X*(l-y)-Y*(u-x))/det,B=(Y*(a-x)-X*(b-y))/det,C=1-A-B;
         if(A<0||B<0||C<0||C*v[j+1]+A*v[j+4]+B*v[j+7]<plane)continue;
         const D=C*z+A*c+B*t;if(D>=near){near=D;found=i}continue;
       }
       const minX=Math.max(0,Math.floor(Math.min(x,a,u))),maxX=Math.min(w-1,Math.ceil(Math.max(x,a,u)));
       const minY=Math.max(0,Math.floor(Math.min(y,b,l))),maxY=Math.min(h-1,Math.ceil(Math.max(y,b,l)));
       if(minX>maxX||minY>maxY)continue;
       const nx=n[j],ny=n[j+1],nz=n[j+2],f=dot(m.eye,nx,ny,nz),r=f<0?-1:1;
       const X=r*dot(m.rt,nx,ny,nz),Y=r*dot(m.up,nx,ny,nz),Z=r*f;
       const k=.48+.63*Math.max(0,-.52*X+.56*Y+.64*Z)+.29*Math.max(0,.9*X+.24*Y+.36*Z);
       const q=.18*Math.pow(Math.max(0,1-Z),3)+.23*Math.pow(Math.max(0,-.27*X+.37*Y+.889*Z),28);
       const red=255*(lum*(col[j]*k+q*.68)+glow*.12),green=255*(lum*(col[j+1]*k+q*.9)+glow*.064),blue=255*(lum*(col[j+2]*k+q)+glow*.02);
       for(let sy=minY;sy<=maxY;sy++)for(let sx=minX;sx<=maxX;sx++){
          const fx=sx+.5-x,fy=sy+.5-y,A=(fx*(l-y)-fy*(u-x))/det,B=(fy*(a-x)-fx*(b-y))/det,C=1-A-B;
          if(A<0||B<0||C<0)continue;
          const idx=sy*w+sx,D=C*z+A*c+B*t;if(D<depth[idx])continue;
          const syy=plane<-1000?0:C*v[j+1]+A*v[j+4]+B*v[j+7];
          if(syy<plane)continue;
          depth[idx]=D;const o=4*idx,edge=syy<plane+2.2;
          out[o]=edge?255:red;out[o+1]=edge?153:green;out[o+2]=edge?55:blue;out[o+3]=255;
       }
     }
   }
   if(point)return found;
   ctx.putImageData(bitmap,0,0);
 };
}
function create(canvas,groups){
 // Keep the original 2D canvas and event handlers even if the driver fails.
 const ctx=canvas.getContext('2d'),fallback=cpu(ctx,groups),pick=cpu(null,groups);
 const mode=typeof location==='undefined'?'0':new URLSearchParams(location.search).get('gpu');
 let layer=null,gl=null,renderGL=null,version=0,lastCamera=null;
 function useCpu(){
   renderGL=null;gl=null;layer=null;
   canvas.dataset.renderer='cpu';
   if(lastCamera)fallback(canvas,lastCamera);
 }
 canvas.dataset.renderer='cpu';
 if(mode!=='0'){
   try{
     layer=canvas.ownerDocument.createElement('canvas');
     gl=layer.getContext('webgl',{alpha:true,antialias:true,failIfMajorPerformanceCaveat:mode!=='1'});
     if(gl){
       layer.addEventListener('webglcontextlost',useCpu,{once:true});
       renderGL=webgl(gl,groups);
       canvas.dataset.renderer='webgl';
     }else useCpu();
   }catch(_){useCpu()}
 }
 function draw(cv,cam){
   lastCamera=cam;
   if(!renderGL)return fallback(cv,cam);
   try{
     if(layer.width!==cv.width)layer.width=cv.width;
     if(layer.height!==cv.height)layer.height=cv.height;
     renderGL(layer,cam,version);
     if(gl.isContextLost())return useCpu();
     ctx.clearRect(0,0,cv.width,cv.height);
     ctx.drawImage(layer,0,0);
   }catch(_){useCpu()}
 }
 return {canvas,groups,draw,render:draw,pick,get gpu(){return !!renderGL},
   update(parts,key){this.parts=parts;version=key}
 };
}
return {clamp,camera,create,cpu,load,middle};
})();
if(typeof module!=='undefined')module.exports=Studio;
