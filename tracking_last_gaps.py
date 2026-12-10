"""Final trajectory repair: measured alternatives and conservative endpoint recovery.
All coordinates are in micrometres. No truth is read by this module.
"""
from pathlib import Path
import argparse,json
import numpy as np,pandas as pd
from scipy.spatial.distance import cdist
from scipy.optimize import linear_sum_assignment
C=['x','y','z'];MODES=['MEAN_ARITH_ALL','TENEGRAD','MEAN_GEO_ALL','SUM_OF_LAPLACIAN','SUM_OF_GRADIENT','SUM_OF_INTENSITY','SUM_OF_VARIANCE']
B=np.array([179.2,179.2,100.]);S=np.array([.45,.45,1.05])
def pool(folder,modes,nframes=100):
    ds={m:pd.read_csv(folder/(m+'.csv')) for m in modes};out={}
    for f in range(nframes):
        clusters=[]
        for m in modes:
            a=ds[m];q=a[a.frame==f][C].to_numpy(float)
            if not len(q):continue
            if clusters:
                c=np.array([x['p'] for x in clusters]);dist=cdist(c,q);i,j=linear_sum_assignment(np.where(dist<=.85,dist**2,1e9));used=set()
                for u,v in zip(i,j):
                    if dist[u,v]>.85:continue
                    clusters[u]['pts'].append(q[v]);clusters[u]['m'].append(m);used.add(v)
                for v in set(range(len(q)))-used:clusters.append(dict(p=q[v],pts=[q[v]],m=[m]))
            else:clusters=[dict(p=x,pts=[x],m=[m]) for x in q]
        for a in clusters:
            # Keep the actual arithmetic or TENEGRAD measurement when available, otherwise first measurement.
            a['p']=a['pts'][0];a['support']=len(a['m']);a['primary']=int(any(m in MODES[:2] for m in a['m']))
        out[f]=clusters
    return out

def ref(g,f):
    t=g.frame.to_numpy(float);x=g[C].to_numpy(float)
    if f<t[0] or f>t[-1]:
        h=g.head(5) if f<t[0] else g.tail(5);tt=h.frame.to_numpy(float);xx=h[C].to_numpy(float);u=tt-tt.mean();v=u@xx/max(u@u,1e-12);v*=min(1,2.5/max(np.linalg.norm(v),1e-9));return (x[0]+v*(f-t[0])) if f<t[0] else (x[-1]+v*(f-t[-1]))
    return np.array([np.interp(f,t,x[:,i]) for i in range(3)])

def candidate_lists(g,others,pools,lo,hi,locked,par):
    frames=g.set_index('frame');out=[]
    for f in range(lo,hi+1):
        orig=frames.loc[f] if f in frames.index else None;pred=ref(g,f);oc=others.get(f,np.empty((0,3)));c=[]
        def free(x):return not len(oc) or np.min(np.linalg.norm(oc-x,axis=1))>.62
        if orig is not None:
            pos=orig[C].to_numpy(float);n=max([a['support'] for a in pools[f] if np.linalg.norm(a['p']-pos)<=.85]+[0]);c.append(dict(p=pos,cost=0.,source='original',support=n,row=orig))
        if f in locked:out.append(c);continue
        for a in pools[f]:
            x=a['p'];delta=x-pred
            if np.linalg.norm(delta[:2])>par['xy'] or abs(delta[2])>par['z'] or not free(x):continue
            if not np.all((x>=0)&(x<B)):continue
            if orig is not None and np.linalg.norm(x-orig[C].to_numpy(float))<.12:continue
            # Support from distinct criteria; no ground-truth information.
            if a['support']<par['minsupport'] and not (a['primary'] and a['support']>=1):continue
            score=par['change']-par['support']*a['support']-.18*a['primary']+.035*np.sum((delta/S)**2)
            if orig is not None:score+=par['support']*c[0]['support']
            else:score-=.45
            c.append(dict(p=x,cost=score,source='lastgap_'+a['m'][0],support=a['support'],row=None))
        # For absent positions allow a skipped hypothesis represented by a prediction; no optical measurement claimed.
        if orig is None:c.append(dict(p=pred,cost=par['missing'],source='skip',support=0,row=None))
        if not c:raise RuntimeError('No candidate')
        out.append(c)
    return out

def solve(lists,par):
    # Beam over second-order states: penalise velocity and acceleration; anchors stay fixed.
    beam=[(a['cost'],[i]) for i,a in enumerate(lists[0])];beam=sorted(beam)[:par['beam']]
    for k in range(1,len(lists)):
        best={}
        for score,path in beam:
            a=lists[k-1][path[-1]];u=a['p'];v=lists[k-2][path[-2]]['p'] if k>=2 else None
            for j,b in enumerate(lists[k]):
                x=b['p'];delta=x-u;speed=np.linalg.norm(delta);cost=score+b['cost']+par['vel']*np.sum((delta/S)**2)
                if v is not None:cost+=par['acc']*np.sum(((x-2*u+v)/S)**2)
                if speed>4:cost+=2*(speed-4)**2
                key=(path[-1],j)
                if key not in best or cost<best[key][0]:best[key]=(cost,path+[j])
        beam=sorted(best.values(),key=lambda z:z[0])[:par['beam']]
    return min(beam,key=lambda z:z[0])[1]

def repair(base,pools,par):
    d=base.copy();events=[];nextid=int(max(0,d.det_id.max())+1)
    for tid,g in base.groupby('trajectory'):
        g=g.sort_values('frame');first,last=int(g.frame.min()),int(g.frame.max());lo=max(0,first-par['extension']);hi=min(max(pools),last+par['extension']);fset=set(g.frame)
        # No arbitrary extrapolation: extend only if raw measured candidates exist; trim unsupported prefixes/suffixes.
        others={f:h[C].to_numpy(float) for f,h in d[d.trajectory!=tid].groupby('frame')}
        # Restrict modifications to ends and to locally irregular or estimated points.
        targets=set(range(lo,min(first+par['endwindow'],hi+1)))|set(range(max(lo,last-par['endwindow']+1),hi+1))|set(range(first,last+1))-fset
        for row in g.itertuples():
            if row.estimated:targets.add(row.frame)
        q=g[C].to_numpy();ft=g.frame.to_numpy(int)
        for k in range(1,len(q)-1):
            if ft[k+1]-ft[k-1]==2 and np.linalg.norm((q[k+1]-2*q[k]+q[k-1])/S)>3.5:targets.update(range(max(first,ft[k]-3),min(last,ft[k]+3)+1))
        locked=set(range(lo,hi+1))-targets
        ls=candidate_lists(g,others,pools,lo,hi,locked,par);path=solve(ls,par);selected=[ls[k][j] for k,j in enumerate(path)];old=g.set_index('frame');new=[]
        # Endpoint recovery only contiguous from the observed track; at most one skipped frame to reach a measured candidate.
        keep=set(range(first,last+1))
        for rng in [range(first-1,lo-1,-1),range(last+1,hi+1)]:
            skipped=0;pending=[]
            for f in rng:
                a=selected[f-lo]
                if a['source']=='skip':
                    skipped+=1;pending.append(f)
                    if skipped>1:break
                else:
                    keep.add(f);skipped=0;pending=[]
        for f in sorted(keep):
            a=selected[f-lo];src=a['source'];x=a['p']
            if src=='skip':continue
            if src=='original':r=old.loc[f].to_dict();r['frame']=f;new.append(r);continue
            prior=old.loc[f] if f in old.index else None
            r=dict(frame=f,trajectory=tid,det_id=nextid,source=src,estimated=False,arith_id=-1,accord_id=-1,**dict(zip(C,x)));nextid+=1;new.append(r);events.append(dict(trajectory=tid,frame=f,action='replace' if prior is not None else 'extend_or_fill',source=src,support=a['support'],distance=float(np.linalg.norm(x-prior[C].to_numpy(float))) if prior is not None else np.nan))
        d=pd.concat([d[d.trajectory!=tid],pd.DataFrame(new)],ignore_index=True)
    assert not d.duplicated(['trajectory','frame']).any() and d.det_id.is_unique
    return d.sort_values(['trajectory','frame']),events

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--tracks',required=True);ap.add_argument('--dicts',required=True);ap.add_argument('--out',required=True);ap.add_argument('--criteria',choices=['two','seven'],default='seven');ap.add_argument('--profile',choices=['conservative','balanced','strong'],default='balanced');a=ap.parse_args();d=pd.read_csv(a.tracks);d['estimated']=d.det_id<0;o=Path(a.out);o.mkdir(exist_ok=True,parents=True);pools=pool(Path(a.dicts),MODES[:2] if a.criteria=='two' else MODES)
    pars=dict(xy=3.0,z=8.,minsupport=2,change=1.,support=.65,missing=2.0,vel=.12,acc=.35,beam=50,extension=12,endwindow=16)
    if a.profile=='conservative':pars.update(change=1.8,support=.55,acc=.3,extension=8)
    if a.profile=='strong':pars.update(change=.4,support=.85,acc=.45,xy=3.5,z=9.)
    q,e=repair(d,pools,pars);q.to_csv(o/'tracks.csv',index=False);pd.DataFrame(e).to_csv(o/'events.csv',index=False);(o/'params.json').write_text(json.dumps(dict(criteria=a.criteria,profile=a.profile,**pars),indent=2));print('positions',len(q),'events',len(e),'estimated',int(q.estimated.sum()),flush=True)
if __name__=='__main__':main()
