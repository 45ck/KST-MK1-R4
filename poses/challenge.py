"""Additional samples withheld from variant selection. Each is independent from rest.
Half are arm configurations, half are offsets. The two are never combined."""
import numpy as np,csv,json
from scipy.stats import qmc
from sweep import ROOT,readmesh,Test,configs,writecsv
from matched import diff,summarise
names=['mesh','large','linked','stable']
samples=[]
for j,p in enumerate(qmc.Sobol(4,scramble=True,seed=303).random_base2(7)):
 r,b,a,l=p*np.array([120,110,70,120])+[-30,0,0,-30]
 samples.append(('combined',j,r,b,a,l,(0.,0.,0.)))
for j,p in enumerate(qmc.Sobol(3,scramble=True,seed=405).random_base2(7)):
 samples.append(('offset',j,0.,0.,0.,0.,tuple(p*40.-20)))
import sys,subprocess
def batch(n,start):
 m=Test(readmesh(ROOT/('../fit/'+n+'.npz')))
 m.baseline=m.evaluate(next(configs()))[0]
 return [sorted(m.evaluate(s)[0]) for s in samples[start:start+32]]
if len(sys.argv)>1:
 print(json.dumps(batch(sys.argv[1],int(sys.argv[2]))))
 sys.exit(0)
def get(n):
 out=[]
 for start in range(0,len(samples),32):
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
  for family in ['combined','offset']:
   s=[v for v in rec if v['kind']==k and v['variant']==name and v['case']==family]
   assert len(s)==128
   stats[name][k+'_'+family]=summarise(s)
 print(name,[(k,v['introduced'],v['samples_with_introductions']) for k,v in stats[name].items()],flush=True)
writecsv(ROOT/'challenge.csv',rec,list(rec[0]))
(ROOT/'challenge.json').write_text(json.dumps(stats,indent=2))
