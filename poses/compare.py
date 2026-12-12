"""Compare two sweeps at the same absolute pose parameters."""
import csv,json,statistics,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def read(folder):
    with (folder/'states.csv').open() as f:
        rows=list(csv.DictReader(f))
    with (folder/'pairs.csv').open() as f:
        pairs=list(csv.DictReader(f))
    base={(int(a['group_a']),int(a['group_b'])) for a in pairs if a['action']=='rest'}
    sets={}
    for row in rows:
        key=row['pose']
        assert key not in sets
        s=base.copy()
        for delta in pairs:
            if delta['pose']!=key or delta['action']=='rest':continue
            v=int(delta['group_a']),int(delta['group_b'])
            assert 1<=v[0]<v[1]<=74 and 13<=v[1]
            if delta['action']=='added':
                assert v not in s
                s.add(v)
            else:
                assert delta['action']=='cleared'
                s.remove(v)
        sets[key]=s
        assert len([p for p in s if p[0]<=12])==int(row['wearer_pairs'])
        assert len([p for p in s if p[0]>12])==int(row['equipment_pairs'])
        assert int(row['fcl_queries'])+int(row['reused_unchanged_pairs'])==2635
    return json.loads((folder/'results.json').read_text())['sha256'],rows,sets

def compare(original,revised):
    a,rows,old=read(original)
    b,rows2,new=read(revised)
    assert len(rows)==len(rows2)==112
    categories={'all':[],'neutral':[],'motion':[],'registration':[]}
    for r,r2 in zip(rows,rows2):
        assert list(r.items())[:10]==list(r2.items())[:10]
        k,f=r['pose'],r['family']
        categories['all'].append(k)
        categories['neutral' if f=='rest' else 'registration' if f.startswith('registration_') else 'motion'].append(k)
    pairs={}
    report={'original_sha256':a,'candidate_sha256':b}
    changes=[]
    for title,predicate in [('wearer',lambda x:x[0]<=12),('equipment',lambda x:x[0]>12)]:
        report[title]={}
        for cat,keys in categories.items():
            o=[set(filter(predicate,old[k])) for k in keys]
            n=[set(filter(predicate,new[k])) for k in keys]
            xo=list(map(len,o));xn=list(map(len,n))
            ao,an=set.union(*o),set.union(*n)
            report[title][cat]=dict(states=len(keys),median_before=statistics.median(xo),median_after=statistics.median(xn),max_before=max(xo),max_after=max(xn),fewer=sum(j<i for i,j in zip(xo,xn)),equal=sum(j==i for i,j in zip(xo,xn)),more=sum(j>i for i,j in zip(xo,xn)),nonzero_before=sum(i>0 for i in xo),nonzero_after=sum(i>0 for i in xn),pair_states_before=sum(xo),pair_states_after=sum(xn),distinct_before=len(ao),distinct_after=len(an),absent_from_every_candidate_state=len(ao-an),introduced_only_in_candidate=len(an-ao))
            if cat=='all':
                for pair in sorted(ao|an):
                    oldn=sum(pair in s for s in o);newn=sum(pair in s for s in n)
                    changes.append([title,*pair,oldn,newn,newn-oldn])
    (revised/'comparison.json').write_text(json.dumps(report,indent=2)+'\n')
    with (revised/'comparison.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['kind','group_a','group_b','original_poses','candidate_poses','difference']);w.writerows(changes)
    print(report['wearer']['all']);print(report['equipment']['all'])
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--original',type=Path,default=ROOT/'original')
    p.add_argument('--revised',type=Path,default=ROOT/'large')
    a=p.parse_args();compare(a.original,a.revised)
