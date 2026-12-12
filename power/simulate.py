"""Dimensioned off-body energy balance. Run with Python 3.10+ and Node.js 18+."""
import csv, hashlib, itertools, json, math, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = dict(delivery=1., shaft_W=800, duty=1., efficiency=.8, aux_W=50, C_J_K=6000, G_W_K=8)
GRID = dict(delivery=[.8,.9,1.],shaft_W=[400,600,800],duty=[.25,.5,1.],efficiency=[.6,.7,.8],aux_W=[0,50,100],C_J_K=[3000,6000,12000],G_W_K=[4,8,16])
PACK_WH=8*180
RESERVE=.2
def validate(p):
    if set(p) != set(BASE) or not all(map(math.isfinite,p.values())): raise ValueError('invalid input')
    if not all(0<p[k]<=1 for k in ('efficiency','delivery','duty')): raise ValueError('invalid fraction')
    if p['shaft_W']<=0 or p['aux_W']<0 or min(p['C_J_K'],p['G_W_K'])<=0: raise ValueError('invalid magnitude')

def step(rise, C, G, loss, dt):
    return rise + (loss/G-rise)*(-math.expm1(-G*dt/C))

def run(p, *, omit_aux=False, emit=None):
    """Step through each phase of an active-first 60-second cycle. Stop at reserve."""
    validate(p)
    C,G=p['C_J_K'],p['G_W_K']
    aux=0 if omit_aux else p['aux_W']
    s=p['shaft_W']
    draw=s/p['efficiency']
    phases=[(60*p['duty'],s,draw+aux),(60*(1-p['duty']),0,aux)]
    usable=PACK_WH*(1-RESERVE)*p['delivery']
    left=usable*3600
    rise=t=work=lost=peak=0.
    # Capture at one hour or reserve. Keep runtime independent of the one-hour horizon.
    snapshot=None
    while left>1e-6:
        for length,output,load in phases:
            if length==0: continue
            dt=min(length,left/load) if load else length
            loss=load-output
            rise=step(rise,C,G,loss,dt)
            lost+=dt*loss
            peak=max(peak,rise)
            work+=dt*output
            t+=dt
            left-=load*dt
            if snapshot is None and (t>=3600-1e-8 or left<=1e-6):
                snapshot=dict(ledger_min=t/60,draw_Wh=usable-left/3600,shaft_Wh=work/3600,
                    loss_Wh=lost/3600,stored_heat_Wh=C*rise/3600,room_heat_Wh=(lost-C*rise)/3600,
                    peak_rise_K=peak,end_rise_K=rise,remaining_Wh=left/3600)
            if emit is not None and t<=3600:
                emit.append([t,load,output,left/3600,rise])
            if left<=1e-6:break
    return dict(available_Wh=usable,mean_bus_W=draw*p['duty']+aux,peak_bus_W=draw+aux,
                one_hour_margin_Wh=usable-draw*p['duty']-aux,runtime_min=t/60,**snapshot)

def oracle(p):
    """Independent runtime from complete cycles plus any partial cycle. Ignore thermal state."""
    on=60*p['duty']
    bus=p['shaft_W']/p['efficiency']+p['aux_W']
    per_cycle=on*bus+(60-on)*p['aux_W']
    budget=PACK_WH*(1-RESERVE)*p['delivery']*3600
    # Exclude the final cycle, which may end with a zero-load pause.
    n=math.ceil(budget/per_cycle-1e-10)-1
    last=budget-n*per_cycle
    return n+(min(on,last/bus)+max(0,last-on*bus)/p['aux_W'] if p['aux_W'] else min(on,last/bus))/60

def independent_thermal(p):
    """One-second RK4. Only for example profiles that complete a full hour."""
    if oracle(p)<60:raise ValueError('incomplete profile')
    T=Q=peak=0.
    for t in range(3600):
        loss=p['aux_W']+(p['shaft_W']*(1/p['efficiency']-1) if t%60<p['duty']*60 else 0)
        def f(z):return (loss-p['G_W_K']*z)/p['C_J_K']
        a=f(T);b=f(T+.5*a);c=f(T+.5*b);d=f(T+c)
        Q+=p['G_W_K']*(T+(a+b+c)/6)
        T+=(a+2*b+2*c+d)/6
        peak=max(peak,T)
    return T,peak,Q/3600

def main():
    original=ROOT/'original'
    control=json.loads(subprocess.check_output(['node','energy-test.cjs'],cwd=original))
    assert control==json.loads((original/'energy-results.json').read_text())
    example={'archive':dict(aux_W=0),'continuous':{},'delivery_90pct':dict(delivery=.9),
        'efficiency_60pct':dict(efficiency=.6),'half_pulsed':dict(duty=.5),
        'steady_400W':dict(shaft_W=400),'no_extra_heat':dict(aux_W=0,efficiency=1.)}
    cases={};traces=[];thermal_error=[];room_error=[]
    for label,overrides in example.items():
        p={**BASE,**overrides}
        trace=[];r=run(p,emit=trace)
        cases[label]=dict(inputs=p,output=r)
        traces.extend([[label]+row for row in trace])
        if r['runtime_min']>=60:
            end,peak,room=independent_thermal(p)
            thermal_error.extend([abs(end-r['end_rise_K']),abs(peak-r['peak_rise_K'])])
            room_error.append(abs(room-r['room_heat_Wh']))
    assert max(thermal_error)<1e-6 and max(room_error)<1e-6
    assert cases['no_extra_heat']['output']['peak_rise_K']==0
    r=cases['archive']['output']
    for k,old in {'runtime_min':'minutes','draw_Wh':'draw','shaft_Wh':'work','loss_Wh':'heat','one_hour_margin_Wh':'margin','available_Wh':'available'}.items():
        assert abs(r[k]-control['baseline'][old])<1e-8
    def reserve_test(drop):
        result=run({**BASE,'delivery':.9},omit_aux=drop)
        assert result['runtime_min']<60,'unexpected completion with 50 W auxiliary load'
        assert result['remaining_Wh']<1e-6
    try: reserve_test(True)
    except AssertionError as e: assert 'unexpected completion' in str(e)
    else: raise AssertionError('missing auxiliary load escaped')
    reserve_test(False)
    invalid=[('duty',1.01),('efficiency',0),('efficiency',1.1),('delivery',-.4),('shaft_W',float('nan')),('aux_W',-1),('G_W_K',0),('C_J_K',0)]
    for k,v in invalid:
        try:run({**BASE,k:v})
        except ValueError:pass
        else:raise AssertionError('invalid '+k)
    rows=[];elapsed=[];energy=[]
    for v in itertools.product(*GRID.values()):
        p=dict(zip(GRID,v));r=run(p)
        elapsed.append(abs(oracle(p)-r['runtime_min']))
        residual=r['available_Wh']-r['shaft_Wh']-r['remaining_Wh']-r['room_heat_Wh']-r['stored_heat_Wh']
        energy.append(abs(residual))
        assert min(r['remaining_Wh'],r['room_heat_Wh'],r['stored_heat_Wh'])>=-1e-7
        assert (r['runtime_min']>=60-1e-9)==(r['one_hour_margin_Wh']>=-1e-9)
        rows.append({**p,**r})
    assert len(rows)==2187 and max(elapsed)<1e-7 and max(energy)<1e-7
    def envelope(k):return [min(x[k] for x in rows),max(x[k] for x in rows)]
    stats=dict(cases=len(rows),completed_hour=sum(r['runtime_min']>=60-1e-9 for r in rows),
        runtime_min_range=envelope('runtime_min'),peak_rise_K_range=envelope('peak_rise_K'))
    # Exclude repeated thermal combinations when counting distinct electrical cases.
    electrical={}
    for r in rows:
        key=tuple(r[k] for k in ('delivery','shaft_W','duty','efficiency','aux_W'))
        assert r['runtime_min']==electrical.setdefault(key,r['runtime_min'])
    failed=[k for k,t in electrical.items() if t<60-1e-9]
    stats.update(distinct_load_cases=len(electrical),missed_hour=len(failed),
        misses_at_continuous_duty=sum(k[2]==1 for k in failed),
        misses_by_output_W={str(s):sum(k[1]==s for k in failed) for s in GRID['shaft_W']},
        continuous_base_min_delivery_fraction=(BASE['shaft_W']/BASE['efficiency']+BASE['aux_W'])/(PACK_WH*(1-RESERVE)))
    assert (len(electrical),len(failed))==(243,28)
    tests=dict(original_replay=control,missing_auxiliary_load_rejected=True,corrected_reserve_test=True,invalid_inputs_rejected=len(invalid),
        max_runtime_error_min=max(elapsed),max_balance_error_Wh=max(energy),max_RK4_error_K=max(thermal_error),
        max_RK4_room_error_Wh=max(room_error),RK4_profiles=len(room_error))
    meta=dict(scope='Off-body illustrative model. No measured data or human safety claims.',nominal_Wh=PACK_WH,reserve_fraction=RESERVE,
        source='original/energy.js',source_sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(original.iterdir())},
        grid=GRID,grid_summary=stats,examples=cases,tests=tests)
    with (ROOT/'sweep.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    with (ROOT/'traces.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['scenario','end_s','preceding_bus_W','preceding_shaft_W','remaining_Wh','end_rise_K']);w.writerows(traces)
    (ROOT/'results.json').write_text(json.dumps(meta,indent=2)+'\n')
    for label,d in cases.items():
        print(label,*(round(d['output'][k],4) for k in ('runtime_min','one_hour_margin_Wh','peak_rise_K','stored_heat_Wh','room_heat_Wh','loss_Wh','mean_bus_W','peak_bus_W')))
    print(stats);print(tests)
if __name__=='__main__':main()
