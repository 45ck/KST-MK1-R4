(() => {
  const data = __MOTOR_DATA__;
  const names = {load:'More load', brake:'Brake', steady:'Steady'};
  const copy = {
    load:['The load increases', 'The motor still receives 6 V. The coefficient for the external load triples. Compare the current before and after the switch.',
          'Slower and hotter', 'The extra load draws more current. The winding loses more energy as heat, even though the rotor slows down.'],
    brake:['The supply falls to zero', 'The simulated motor stays in a closed circuit. The spinning rotor briefly reverses the current as it slows down.',
           'Stopped, still warm', 'The motor nearly stops. Cooling takes longer than the change in speed.'],
    steady:['The inputs stay fixed', 'The supply stays at 6 V and the load stays the same. This is the dashed reference on the other plots.',
            'The motor is still warming', 'The speed has nearly settled. Winding resistance continues to change as the temperature rises.']
  };
  // Fixed axes across scenarios. Each path preserves every sample, including the startup peak.
  const series = [
    ['Angular speed', 'rad/s', 0, 80],
    ['Current', 'A', -2, 3],
    ['Temperature rise', 'K', 0, 10]
  ];
  const rows = series.map(([label, unit, low, high], index) => {
    const el = document.createElement('figure');
    const y = value => 98 - 96*(value-low)/(high-low);
    const path = trace => trace.map((v,i) => (i ? 'L':'M') + i/2 + ' ' + y(v[index]).toFixed(4)).join(' ');
    el.innerHTML = '<figcaption>' + label + '<output></output></figcaption>' +
      '<svg role="img" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-label="'+label+' from '+low+' to '+high+' '+unit+' over 20 seconds">' +
      '<path class="guide" d="M0 2H1000M0 50H1000M0 98H1000M250 2V98M500 2V98M750 2V98"/>' +
      '<path class="reference"/><path class="series"/><line class="needle" y1="0" y2="100"/></svg>';
    const graph = document.createElement('div');
    graph.className = 'traceGraph';
    graph.innerHTML = '<span class="tick top">'+high+'</span><span class="tick bottom">'+low+'</span>' +
      (low < 0 ? '<span class="tick zero">0</span>' : '');
    graph.append(el.querySelector('svg'));
    el.append(graph);
    $('plotRows').append(el);
    if (low < 0) el.querySelector('.guide').setAttribute('d', el.querySelector('.guide').getAttribute('d')+'M0 '+y(0)+'H1000');
    el.querySelector('.reference').setAttribute('d',path(data.steady));
    return {unit,path,curve:el.querySelector('.series'),value:el.querySelector('output'),needle:el.querySelector('.needle')};
  });
  let scenario='load', at=2000, playing=false, start=0, nextFrame=0;
  function show(i) {
    at=Math.max(0,Math.min(i,2000));
    $('traceTime').value=at/100;
    $('traceClock').textContent=(at/100).toFixed(2)+' s';
    $('playTrace').textContent=playing?'Pause':at===2000?'Replay':'Play';
    rows.forEach((r,k) => {
      const val=data[scenario][at][k];
      r.value.textContent=(Math.abs(val)<0.005?0:val).toFixed(2)+' '+r.unit;
      r.needle.setAttribute('x1',at/2);
      r.needle.setAttribute('x2',at/2);
    });
  }
  function stop(i=at) {
    playing=false;
    cancelAnimationFrame(nextFrame);
    show(i);
  }
  function draw(now){
    if(!playing) return;
    const i=Math.round((now-start)/10);
    if(i>=2000) return stop(2000);
    show(i);
    nextFrame=requestAnimationFrame(draw);
  }
  function choose(key){
    scenario=key;
    $('scenario').textContent=names[key];
    $('baseline').hidden=key==='steady';
    ['switchTitle','switchNote','conclusion','explanation'].forEach((id,j)=>$(id).textContent=copy[key][j]);
    const [, , t]=data[key][2000];
    $('explanation').textContent+=' Rise at 20 s is '+t.toFixed(2)+' K.'+(key==='steady'?'':' The steady case reaches '+data.steady[2000][2].toFixed(2)+' K.');
    $('traceCommand').textContent='cargo run --release --locked -- motor '+key+' --csv';
    for(const id of Object.keys(names)) $(id).setAttribute('aria-pressed',id===key);
    rows.forEach(r=>r.curve.setAttribute('d',r.path(data[key])));
    stop();
  }
  function panel(motor){
    stop();
    $('motorTab').setAttribute('aria-pressed',motor);
    $('motionTab').setAttribute('aria-pressed',!motor);
    $('motorPanel').hidden=!motor;
    $('motionPanel').hidden=motor;
    if(!motor) later();
  }
  on('playTrace',()=>{
    if(playing) return stop();
    playing=true;
    show(at===2000?0:at);
    start=performance.now()-at*10;
    nextFrame=requestAnimationFrame(draw);
  });
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()});
  $('traceTime').oninput=e=>stop(Math.round(100*Number(e.target.value)));
  on('changeTime',()=>stop(1000));
  on('endTime',()=>stop(2000));
  on('motorTab',()=>panel(true));
  on('motionTab',()=>panel(false));
  for(const k of Object.keys(names)) on(k,()=>choose(k));
  choose('load');
})();
