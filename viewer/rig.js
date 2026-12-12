(() => {
  'use strict';
  const names = {nominal:'Normal',limited:'Low energy',outage:'Power cut'};
  const scenes = {
    nominal:'Both arms share one source. Compare their angles with the dashed targets.',
    limited:'The same movement starts with less energy. Watch for a gap between target and motion.',
    outage:'The supply goes offline from 4 to 7 seconds. Watch the arms move during the cut and recovery.'
  };
  const modeName = {idle:'Idle',tracking:'Tracking',limited:'Low energy',outage:'Supply off'};
  const arms = [[4,5,18,19,20,21,48,49,50,51],[8,9,26,27,28,29,52,53,54,55]];
  const cv = $('rigCanvas');
  const visible = () => !$('rigPanel').hidden;
  const viewNames = {Full:'Full display',Frame:'Exposed frame',Body:'Wearer',Colour:'Contact groups'};
  const layerNames = {Full:'natural',Frame:'frame',Body:'wearer',Colour:'natural'};
  const sceneButton = name => 'rig'+name[0].toUpperCase()+name.slice(1);
  const text = (id,v) => {$(id).textContent=v};
  const fmt = (x,n=1) => (Math.abs(x)<0.5*10**(-n)?0:x).toFixed(n);
  let loaded=false, mesh, traces, onset, rawRig, display, chartMin, chartMax;
  let scenario='nominal', index=0, layer='Full', selected=0, yaw=-.78, pitch=.03;
  let playing=false, raf=0, epoch=0, drag=null, previousKeys='';
  const frame=()=>traces[scenario][index];

  function init(){
    if(loaded)return;
    const payload=JSON.parse($('rigInput').textContent);
    mesh=payload.mesh;
    onset=payload.onset;
    traces=payload.traces;
    rawRig=Studio.load(mesh);
    const groups=rawRig.map(g=>({id:g.id,v:g.v.slice(),n:g.n.slice(),c:g.c.slice()}));
    display=Studio.create(cv,groups);
    const angles=Object.values(traces).flatMap(rows=>rows.flatMap(r=>[r.left_deg,r.right_deg,r.target_right_deg,r.target_left_deg]));
    chartMin=10*Math.floor(Math.min(...angles)/10);
    chartMax=10*Math.ceil(Math.max(...angles)/10);
    loaded=true;
  }

  // Rigid shoulder rotations about the same horizontal axis as poses/sweep.py.
  // Start from the unposed data at every sample. No accumulated rotation drift.
  function poseArm(indices,deg){
    const theta=-deg*Math.PI/180, c=Math.cos(theta), s=Math.sin(theta);
    for(const i of indices){
      const initial=rawRig[i], g=display.groups[i];
      for(let j=0;j<g.v.length;j+=3){
        const y=initial.v[j+1], z=initial.v[j+2]-1588;
        g.v[j+1]=c*y-s*z; g.v[j+2]=s*y+c*z+1588;
        const ny=initial.n[j+1], nz=initial.n[j+2];
        g.n[j+1]=c*ny-s*nz; g.n[j+2]=s*ny+c*nz;
      }
    }
  }

  function draw(){
    if(!visible())return;
    const w=cv.clientWidth, h=cv.clientHeight;
    if(!w||!h)return;
    const ratio=Math.min(1.65,Math.max(1.5,window.devicePixelRatio || 1));
    const dw=Math.round(w*ratio), dh=Math.round(h*ratio);
    if(cv.width!==dw || cv.height!==dh){cv.width=dw;cv.height=dh}
    // Keep the complete display centred on the torso, even if an arm moves.
    const subset=selected?pairids(selected):null;
    let model=mesh;
    if(subset){
      const parts=mesh.parts.slice();
      for(const i of subset){
        const v=display.groups[i].v, lo=[Infinity,Infinity,Infinity], hi=[-Infinity,-Infinity,-Infinity];
        for(let p=0;p<v.length;p+=3)for(let k=0;k<3;k++){
          lo[k]=Math.min(lo[k],v[p+k]);hi[k]=Math.max(hi[k],v[p+k]);
        }
        parts[i]={...parts[i],bounds:lo.concat(hi)};
      }
      model={parts,bounds:mesh.bounds};
    }
    const cam=Studio.camera(model,{az:yaw,el:pitch,zoom:1,layer:layerNames[layer],subset,spread:0,selected:-1},w,h,24,42);
    display.draw(cv,cam);
  }

  function geometry(){
    const row=frame();
    poseArm(arms[0],row.right_deg);poseArm(arms[1],row.left_deg);
    const keySet=selected?[selected]:layer==='Colour'?row.wearer_pairs.concat(row.added_equipment):[];
    const cool=new Set(), warm=new Set();
    for(const k of keySet){
      const [first,second]=pairids(k);
      cool.add(first); warm.add(second);
    }
    for(const g of display.groups){
      if(!keySet.length){g.c.set(rawRig[g.id].c);continue}
      const rgb=warm.has(g.id)?[1,.53,.16]:cool.has(g.id)?[.36,.81,.92]:[.31,.38,.43];
      for(let j=0;j<g.c.length;j+=3){g.c[j]=rgb[0];g.c[j+1]=rgb[1];g.c[j+2]=rgb[2]}
    }
    display.update(mesh.parts,[scenario,index,layer,selected].join('/'));
    cv.dataset.sample=index;
    cv.dataset.scenario=scenario;
    draw();
  }

  function graph(){
    const rows=traces[scenario];
    const series={RightPlan:'target_right_deg',LeftPlan:'target_left_deg',RightPath:'right_deg',LeftPath:'left_deg'};
    for(const [id,key] of Object.entries(series)){
      const points=rows.map((row,k)=>(k?'L':'M')+3*k+' '+(92-88*(row[key]-chartMin)/(chartMax-chartMin)).toFixed(4));
      $('rig'+id).setAttribute('d',points.join(' '));
    }
    const svg=$('rigPlot').querySelector('svg');
    svg.setAttribute('aria-label','Shoulder angles from '+chartMin+' to '+chartMax+' degrees over twelve seconds. Dashed lines are the targets.');
    text('rigPrompt',scenes[scenario]);
    const error=r=>Math.max(Math.abs(r.right_deg-r.target_right_deg),Math.abs(r.left_deg-r.target_left_deg));
    const largest=rows.reduce((imax,s,i)=>error(s)>error(rows[imax])?i:imax,0);
    text('rigWorst','Largest error · '+fmt(error(rows[largest]))+'° at '+fmt(largest/10)+' s');
    on('rigWorst',()=>seek(largest));
    const first=rows.findIndex(row=>row.wearer_count||row.added_equipment.length);
    const hit=onset[scenario==='limited'?'limited':'nominal'].wearer;
    text('rigFine','At 1 ms intervals, pair '+hit.pairs[0].join('/')+' first touches at '+(hit.first_hit_ms/1000).toFixed(3)+' s. Playback steps by 0.1 s.');
    $('rigProblem').disabled=first<0;
    text('rigProblem', first<0?'No contact to inspect':'First flagged sample · '+fmt(first/10)+' s');
  }

  function contacts(row){
    const keys=row.wearer_pairs.concat(row.added_equipment), focus=$('rigFocus');
    if(!keys.includes(selected)) selected=0;
    if(previousKeys!==keys.join('/')||!focus.options.length){
      previousKeys=keys.join('/');
      focus.length=0;
      focus.add(new Option(keys.length?'Inspect a pair':'No flagged pairs',0));
      for(const id of keys){
        const [a,b]=pairids(id);
        focus.add(new Option((a+1)+'/'+(b+1)+'  '+mesh.parts[a].name.replace(/^Pilot • /,'')+' × '+mesh.parts[b].name,id));
      }
      focus.disabled=keys.length===0;
    }
    focus.value=String(selected);
    text('rigWearerCount',row.wearer_count);
    text('rigEquipmentCount',row.added_equipment.length+' of '+row.equipment_count);
    text('rigPairTag',keys.length?keys.length+' flagged '+(keys.length===1?'pair':'pairs'):'');
    text('rigLayer',selected?'Isolated pair':viewNames[layer]);
    text('rigEvent',selected?focus.selectedOptions[0].text:keys.length?'A flagged pair can touch or cross. Select a pair to isolate both groups.':'No wearer contacts or new equipment pairs in this sample. Check other positions too.');
    text('rigLegend',selected || layer==='Colour'?'Blue and orange mark the two sides of flagged pairs. Drag to turn the view.':'Drag to turn the display. Step through the recorded motion with + and −.');
    for(const k of Object.keys(viewNames))$('rig'+k).setAttribute('aria-pressed',k===layer&&!selected);
  }

  function show(i){
    index=Math.max(0,Math.min(120,i));
    const row=frame();
    $('rigTime').value=row.time_s;
    text('rigClock',fmt(row.time_s)+' s');
    $('rigPrev').disabled=index===0;
    $('rigNext').disabled=index===120;
    text('rigPlay',playing?'Pause':index===120?'Replay':'Play');
    text('rigMode',modeName[row.mode]||row.mode);
    $('rigMode').classList.toggle('off',row.mode==='outage'||row.mode==='limited');
    text('rigRightGoal',fmt(row.target_right_deg)+'°');
    text('rigLeftGoal',fmt(row.target_left_deg)+'°');
    text('rigRight',fmt(row.right_deg)+'°');
    text('rigLeft',fmt(row.left_deg)+'°');
    $('rigCursor').setAttribute('d','M'+index*3+' 0V96');
    text('rigSupply',fmt(row.bus_V,2)+' V');
    const startJ=traces[scenario][0].remaining_J;
    $('rigFill').style.width=Studio.clamp(100*row.remaining_J/startJ,0,100)+'%';
    text('rigAvailable',fmt(row.remaining_J,row.remaining_J<.01?5:2)+' / '+fmt(startJ,1)+' J');
    text('rigWatts',index?fmt((row.drawn_J-traces[scenario][index-1].drawn_J)*10,2)+' W':'—');
    text('rigRise',fmt(row.right_rise_K,2)+' / '+fmt(row.left_rise_K,2)+' K');
    contacts(row);
    geometry();
  }

  function stop(){
    playing=false;
    cancelAnimationFrame(raf);
    text('rigPlay',index===120?'Replay':'Play');
  }
  function seek(i){stop();selected=0;show(i)}
  function advance(now){
    if(!playing)return;
    const t=Math.max(index,Math.floor((now-epoch)/100));
    if(t>=120){stop();show(120);return}
    if(t!==index)show(t);
    raf=requestAnimationFrame(advance);
  }
  function togglePlay(){
    if(playing)return stop();
    selected=0;playing=true;
    show(index===120?0:index);
    epoch=performance.now()-100*index;
    raf=requestAnimationFrame(advance);
  }
  function view(name){layer=name;selected=0;show(index)}
  function selectScenario(name){
    scenario=name;
    for(const key of Object.keys(names))$(sceneButton(key)).setAttribute('aria-pressed',key===name);
    graph();seek(index);
  }
  on('rigTab',()=>{
    // Stop the independent motor chart through its existing tab handler.
    $('motionTab').click();
    for(const key of ['motion','motor','rig']){
      $(key+'Tab').setAttribute('aria-pressed',key==='rig');
      $(key+'Panel').hidden=key!=='rig';
    }
    init();graph();show(index);
  });
  for(const id of ['motionTab','motorTab'])$(id).addEventListener('click',()=>{
    stop();$('rigPanel').hidden=true;$('rigTab').setAttribute('aria-pressed','false');
  });
  for(const key of Object.keys(names))on(sceneButton(key),()=>selectScenario(key));
  for(const key of Object.keys(viewNames))on('rig'+key,()=>view(key));
  on('rigPlay',togglePlay);
  on('rigPrev',()=>seek(index-1));
  on('rigNext',()=>seek(index+1));
  on('rigReset',()=>{yaw=-.78;pitch=.03;view('Full')});
  on('rigProblem',()=>{
    const i=traces[scenario].findIndex(r=>r.wearer_count||r.added_equipment.length);
    if(i>=0){
      const [a,b]=onset[scenario==='limited'?'limited':'nominal'].wearer.pairs[0];
      layer='Colour';stop();selected=100*a+b;show(i);
    }
  });
  $('rigTime').oninput=e=>seek(Math.round(10*Number(e.target.value)));
  $('rigFocus').onchange=e=>{stop();selected=Number(e.target.value);show(index)};
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()});
  window.addEventListener('resize',draw);
  if(location.hash==='#rig')$('rigTab').click();
  cv.onpointerdown=e=>{drag=[e.clientX,e.clientY];cv.setPointerCapture(e.pointerId)};
  cv.onlostpointercapture=()=>drag=null;
  cv.onpointermove=e=>{
    if(!drag)return;
    yaw+=(e.clientX-drag[0])*.012;
    pitch=Studio.clamp(pitch+(e.clientY-drag[1])*.009,-1.1,1.1);
    drag=[e.clientX,e.clientY];draw();
  };
  cv.onkeydown=e=>{
    if(!e.key.startsWith('Arrow'))return;
    e.preventDefault();
    yaw+=e.key==='ArrowLeft'?-.22:e.key==='ArrowRight'?.22:0;
    pitch=Studio.clamp(pitch+(e.key==='ArrowUp'?.15:e.key==='ArrowDown'?-.15:0),-1.1,1.1);
    draw();
  };
})();
