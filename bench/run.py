"""Kestrel FA-01. Nonlinear energy quadrature with dry pivot resistance.
Python 3.10+ with NumPy. Run python run.py from any directory.
"""
from pathlib import Path
from itertools import product
from functools import lru_cache
from math import radians,sin,sqrt,asin,hypot,pi,cos
import json,csv,hashlib,sys
import numpy as np
BASE=Path(__file__).resolve().parent
def read(name,digest):
    data=(BASE/name).read_bytes()
    if hashlib.sha256(data).hexdigest()!=digest: raise ValueError(name+' does not match v2')
    return json.loads(data)
parts=read('design.json','3d9b425fae2d84bdd8cc67128def4ca08b395962b50f8553a5ac1a625b222bd6')['parts']
ref=read('reference.json','6fdb9cf3a64c2351f7c7e1f87f7ae9d3e28970586579de1e4bfe429c490958f6')
def props(side=1,cover=1,seam=3):
    m={k:(seam if k=='seams' else v*(side if k.startswith('side') else cover)) for k,v in ref['nominal_g'].items()}
    first=lambda key:sum(v*parts[k][key] for k,v in m.items())*1e-6
    I=sum(v*parts[k]['r2'] for k,v in m.items())*1e-9
    K=hypot(first('y'),first('z'))*9.80665
    return I,K
@lru_cache(None)
def nodes(n): return np.polynomial.legendre.leggauss(n)
def turn(a,r):
    # s is angular distance travelled from rest. The next rest is where
    # [cos(a-s)-cos(a)] / s equals the resistance ratio tau/K.
    if r==0:return 2*a
    if r>=sin(a):return 0.
    l,h=0.,2*a
    for _ in range(53):
        t=(l+h)*.5
        if sin(t*.5)/(t*.5)*sin(a-t*.5)>r:l=t
        else:h=t
    return (l+h)*.5
def travel(a,r,smax,target,scale,n):
    # Time integral dt = sqrt(I/(2K)) ds / sqrt(cos(a-s)-cos(a)-r*s).
    # s = smax*sin(u)^2 regularises both endpoint singularities.
    x,w=nodes(n)
    end=asin(sqrt(target/smax))
    u=(x+1)*(.5*end)
    s=smax*np.sin(u)**2
    energy=2*np.sin(s*.5)*np.sin(a-.5*s)-r*s
    if np.min(energy)<=0:raise ArithmeticError('nonpositive kinetic energy')
    return float(scale*.5*end*(w@(smax*np.sin(2*u)/np.sqrt(energy))))
def times(I,K,deg,tau,n=24):
    if not(0<deg<90 and min(I,K)>0 and tau>=0):raise ValueError('invalid inputs')
    a=radians(deg);r=tau*.001/K;scale=sqrt(I/(2*K))
    elapsed=0.; out=[]
    while elapsed<6:
        s=turn(a,r)
        if s<=a:break
        t=elapsed+travel(a,r,s,a,scale,n)
        if t>6:break
        out.append(t)
        elapsed+=travel(a,r,s,s,scale,n);a=s-a
    return out
def period(t,n):
    if n<1:raise ValueError('cycles must be positive')
    return (t[n*2]-t[0])/n if len(t)>2*n else None
def criterion(estimate,ideal,cycles,fps):
    if estimate is None:return 'short'
    return 'inside' if abs(estimate-ideal)+2/(cycles*fps)<=.05*ideal else 'outside'
def threshold(I,K,deg):
    lo,hi=0.,K*1000*sin(radians(deg))
    for _ in range(48):
        mid=(lo+hi)/2
        if len(times(I,K,deg,mid))>=7:lo=mid
        else:hi=mid
    return lo
def require(flag,msg):
    if not flag:raise AssertionError(msg)
def main():
    I,K=props()
    sims={};maxerr=0
    for case in ref['cases']:
        tau=case['torque_mNm'];t=times(I,K,5,tau)
        require(len(t)==case['crossings'],'crossing count')
        maxerr=max(maxerr,max([abs(b-c) for b,c in zip(t,case['crossing_s'])]+[0]))
        sims[tau]={'crossings':len(t),'cycles':max(0,(len(t)-1)//2),'period_3_s':period(t,3)}
    require(maxerr<1e-7,'v2 integration mismatch')
    lim=threshold(I,K,5);ideal=period(times(I,K,5,0),1)
    require(abs(lim-ref['strict_crossing_limits_mNm']['7'])<1e-8,'crossing boundary')
    require(abs(ideal-ref['ideal_period_s'])<1e-8,'ideal period')
    require(len(times(I,K,5,lim-.000001))>=7 and len(times(I,K,5,lim+.000001))<7,'boundary bracket')
    # Regression. A defective estimator counts alternate directions as cycles.
    def test_three_cycles(fn):
        require(fn(times(I,K,5,.5),3) is None,'five crossings cannot give three cycles')
    try:test_three_cycles(lambda t,n:(t[n]-t[0])/n if len(t)>n else None)
    except AssertionError as exc:detected=str(exc)
    else:raise AssertionError('missed defect')
    test_three_cycles(period)
    require(criterion(ideal,ideal,1,30)=='outside' and criterion(ideal,ideal,3,30)=='inside','resolution')
    require(criterion(None,ideal,3,120)=='short','missing sample')
    rows=[];limits=[];convergence=0.;T0s=[]
    torques=[0,.1,.2,.3,.35,.4,.42,.45,.5,.6]
    for side,cover,seam,angle in product([.9,1.,1.1],[.9,1.,1.1],[2.,3.,4.],[4.,5.,6.]):
        I2,K2=props(side,cover,seam)
        T0=period(times(I2,K2,angle,0),1);T0s.append(T0)
        limits.append(threshold(I2,K2,angle))
        for tau in torques:
            series=times(I2,K2,angle,tau)
            refined=times(I2,K2,angle,tau,48)
            require(len(series)==len(refined),'refinement changed crossing count')
            convergence=max(convergence,max([abs(x-y) for x,y in zip(series,refined)]+[0]))
            row=dict(side_factor=side,cover_factor=cover,seams_g=seam,angle_deg=angle,torque_mNm=tau,ideal_s=T0,crossings=len(series),period_1_s=period(series,1),period_3_s=period(series,3))
            for n,fps in product([1,3],[30,60,120]):row[f'cycles{n}_fps{fps}']=criterion(period(series,n),T0,n,fps)
            rows.append(row)
    require(convergence<1e-7,'quadrature convergence')
    require(all(a['crossings']>=b['crossings'] for a,b in zip(rows,rows[1:]) if b['torque_mNm']>0),'crossings increased with torque')
    with (BASE/'sweep.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    scores={k:{code:sum(x[k]==code for x in rows) for code in ['inside','short','outside']} for k in rows[0] if 'fps' in k}
    out=dict(scope='Off-body desk pivot. Deterministic stress cases only. No measured inputs or physical validation.',source_sha256={n:hashlib.sha256((BASE/n).read_bytes()).hexdigest() for n in ('design.json','reference.json')},nominal_inertia_kgm2=I,nominal_gravity_coefficient_Nm=K,nominal_period_s=ideal,nominal_seven_crossings_threshold_mNm=lim,nominal_no_start_mNm=K*1000*sin(radians(5)),reference_cases=sims,largest_reference_crossing_difference_s=maxerr,largest_24_vs_48_node_difference_s=convergence,grid_size=len(rows),ideal_period_span_s=[min(T0s),max(T0s)],seven_crossing_threshold_span_mNm=[min(limits),max(limits)],seven_crossings_by_torque_mNm={t:sum(r['crossings']>=7 for r in rows if r['torque_mNm']==t) for t in torques},scenario_count_per_torque=81,timing_only=scores,regression_rejected=detected,corrected_result='inconclusive',python=sys.version.split()[0],numpy=np.__version__)
    (BASE/'results.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
