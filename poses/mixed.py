"""Joint motion and registration together. Additional independent pose sample."""
import numpy as np,csv,json
from scipy.stats import qmc
from sweep import ROOT,readmesh,Test,configs,writecsv
from matched import diff,summarise
names=['mesh','review']
from sweep import collide,fcl
# Limit native collision objects retained in each worker.
BATCH_SIZE = 8
samples=[]
for j,p in enumerate(qmc.Sobol(7,scramble=True,seed=7007).random_base2(7)):
 r,b,a,l=p[:4]*np.array([120,110,70,120])+[-30,0,0,-30]
 samples.append(('joint_shift',j,r,b,a,l,tuple(p[4:]*40.-20.)))
def independent(m,s):
 # Translate only the wearer in the opposite direction, after the original
 # angle-only evaluation. The common change of coordinates preserves contact.
 shapehits=m.evaluate(s[:-1]+((0.,0.,0.),))[0]
 objs=list(m.objs)
 for g in [4,8]:objs[g]=m.cache[g,s[3]]
 for o in objs[:12]:o.setTranslation(o.getTranslation()-np.array(s[6]))
 return {p for p in shapehits if p[0]>12}|{(i+1,j+1) for i in range(12) for j in range(12,74) if collide(objs[i],objs[j])}
import sys,subprocess
def batch(n,start):
 m=Test(readmesh(ROOT/('../fit/'+n+'.npz')))
 m.baseline=m.evaluate(next(configs()))[0]
 out=[]
 for s in samples[start:start+BATCH_SIZE]:
  h=m.evaluate(s)[0];assert h==independent(m,s)
  out.append(sorted(h))
 return out
if len(sys.argv)>1:
 print(json.dumps(batch(sys.argv[1],int(sys.argv[2]))))
 sys.exit(0)
def get(n):
 out=[]
 for start in range(0,len(samples),BATCH_SIZE):
  part=json.loads(subprocess.check_output([sys.executable,str(__file__),n,str(start)]))
  out.extend(set(map(tuple,v)) for v in part)
  if start%128==0:print('Batch',n,start,flush=True)
 return out
base=get('mesh');stats={};rec=[]
for name in names[1:]:
 other=get(name)
 stats[name]={}
 for (family,num,r,b,a,l,shift),x,y in zip(samples,base,other):
  for k in ('wearer','equipment'):
   f,g=[{p for p in z if (p[0]<=12)==(k=='wearer')} for z in (x,y)]
   rec.append(dict(variant=name,kind=k,case=family,index=num,right_deg=r,left_deg=l,bend_deg=b,side_deg=a,x_mm=shift[0],y_mm=shift[1],z_mm=shift[2],**diff(f,g)))
 for k in ['wearer','equipment']:
  for family in ['joint_shift']:
   s=[v for v in rec if v['kind']==k and v['variant']==name and v['case']==family]
   assert len(s)==128
   stats[name][k+'_'+family]=summarise(s)
 print(name,[(k,v['introduced'],v['samples_with_introductions']) for k,v in stats[name].items()],flush=True)
writecsv(ROOT/'mixed.csv',rec,list(rec[0]))
(ROOT/'mixed.json').write_text(json.dumps(stats,indent=2))
