"""Vary the damping law on the off-body pivot. Requires SciPy and NumPy."""
from run import BASE,props,period,times,radians,sin,sqrt,json,require,criterion
import scipy
from scipy.integrate import solve_ivp
import csv
I,K=props()
def simulate(tau_mNm,zeta,max_step):
    tau=tau_mNm*.001; c=2*zeta*sqrt(K*I)
    theta=radians(5);start=0.;crossings=[]
    def center(t,y):return y[0]
    def turn(t,y):return y[1]
    turn.terminal=True
    while start<6 and abs(K*sin(theta))>tau+1e-14:
        sign=1 if theta>0 else -1
        turn.direction=sign
        center.direction=-sign
        def rate(t,y):return [y[1],(-K*sin(y[0])+sign*tau-c*y[1])/I]
        s=solve_ivp(rate,(start,6.),[theta,0.],events=[center,turn],method='DOP853',
                    rtol=1e-10,atol=1e-13,max_step=max_step)
        require(s.success and s.t[-1]>start,'solver stalled')
        crossings.extend(float(t) for t in s.t_events[0])
        start=float(s.t[-1]);theta=float(s.y[0,-1])
        if len(s.t_events[1])==0:break
    return crossings
def main():
    rows=[];errors=[];baseerror=[]
    T=period(times(I,K,5,0),1)
    for torque in (0,.1,.2,.3,.35,.4,.45,.5):
        for ratio in (0,.01,.025,.05,.075):
            t=simulate(torque,ratio,.055);fine=simulate(torque,ratio,.025)
            require(len(t)==len(fine),'crossing count changed on refinement')
            errors.extend(abs(x-y) for x,y in zip(t,fine))
            if ratio==0:
                expected=times(I,K,5,torque)
                require(len(t)==len(expected),'constant resistance mismatch')
                baseerror.extend(abs(x-y) for x,y in zip(t,expected))
            rows.append(dict(dry_mNm=torque,viscous_ratio=ratio,viscous_Nms_per_rad=2*ratio*sqrt(I*K),crossings=len(fine),period_3_s=period(fine,3),timing_60fps=criterion(period(fine,3),T,3,60)))
    require(max(baseerror)<1e-7 and max(errors)<1e-7,'time tolerance')
    require(all(a['crossings']>=b['crossings'] for a,b in zip(rows,rows[1:]) if b['viscous_ratio']>0),'damping sweep')
    with (BASE/'drag.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print('SciPy',scipy.__version__,'max errors',max(errors),max(baseerror))
    for p in rows[15:20]:print(p)
if __name__=='__main__':main()
