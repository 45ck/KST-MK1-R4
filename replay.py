"""Run on an extracted working copy. Use --all for the longer optimisation and pose studies."""
from pathlib import Path
import os,sys,subprocess,json
if not __debug__: raise RuntimeError('Run with Python assertions enabled.')
ROOT=Path(__file__).resolve().parent
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
def run(where,*args):
 print('Running',where,*args,flush=True)
 subprocess.run(([sys.executable] if args[0]!='node' else [])+list(args),cwd=ROOT/where,check=True)
def poses(name,fine=True):
 out='original' if name=='mesh' else name
 for cmd in (['sweep','refine'] if fine else ['sweep']):
  run('poses',cmd+'.py','--mesh','../fit/'+name+'.npz','--out',out)
 if name!='mesh':
  run('poses','compare.py','--revised',out)
  if fine:run('poses','matched.py',name)
def full():
 run('fit','reshape.py')
 run('fit','affine.py')
 run('fit','-c',"import affine; [affine.run_aff(n,d,k,l) for n,d,k,l in [('loose',5.5,500,1.35),('tight',.8,220,1.1),('slide',1.8,50,1.0)]]")
 run('fit','retain.py')
 run('fit','test_variants.py')
 poses('mesh')
 for v in ('small','balanced','revision','uniform'):poses(v,False)
 poses('large');poses('linked')
 run('fit','stable.py')
 poses('stable')
 run('poses','challenge.py')
 run('fit','recheck.py')
 poses('review')
 run('poses','holdout.py')
 run('poses','mixed.py')
def core():
 run('fit','intersections.py')
 assert json.loads((ROOT/'fit/reference.json').read_text())==json.loads((ROOT/'fit/intersections.json').read_text())
 run('fit','-c',"from test_variants import inspect; assert [inspect(i)['strict_pairs'] for i in ('mesh','large','linked','stable','review')]==[59,25,55,32,36]")
 run('poses','test_matched.py')
 run('poses','wrist_test.py')
 run('aperture','test_aperture.py')
 run('bench','run.py');run('bench','drag.py')
 run('control','node','verify.cjs')
 run('power','simulate.py')
 run('glb','check_r4.py')
 run('.','verify.py')
if __name__=='__main__':
 if '--all' in sys.argv:full()
 core()
