"""Conservative terminal extension with recorded provenance and physical boundary stop."""
from pathlib import Path
import argparse,json
import numpy as np,pandas as pd
from scipy.spatial.distance import cdist
from scipy.optimize import linear_sum_assignment
from tracking_last_gaps import pool,MODES,C,B

def predict(g,side,span):
 h=g[~g.estimated].sort_values('frame');h=h.head(span) if side<0 else h.tail(span);t=h.frame.to_numpy(float);x=h[C].to_numpy(float)
 if len(t)<3:return None
 u=t-t.mean();v=u@x/max(u@u,1.e-12);origin=x.mean(0);res=x-origin-u[:,None]*v;err=np.sqrt(np.mean(np.sum(res*res,axis=1)));return t.mean(),origin,v,err

def extend(d,pools,max_gap=8,gate=1.25,allow_estimated=True,bounds=B):
 B=np.asarray(bounds);d=d.copy();events=[];nextid=int(max(0,d.det_id.max())+1);neg=int(min(0,d.det_id.min())-1)
 for tid,g in d.groupby('trajectory'):
  g=g.sort_values('frame');first,last=int(g.frame.min()),int(g.frame.max());
  for side,endpoint in [(-1,first),(1,last)]:
   if (side<0 and endpoint==0) or (side>0 and endpoint==max(pools)):continue
   model=predict(g,side,5);m2=predict(g,side,8)
   if model is None or m2 is None:continue
   t0,x0,v,e=model;t1,x1,v1,e1=m2
   if np.linalg.norm(v)>2.5 or e>1.3:continue
   lastx=g.iloc[0 if side<0 else -1][C].to_numpy(float);unmeasured=0;interior=bool(np.min(np.r_[lastx,B-lastx])>4.)
   for step in range(1,max_gap+1):
    f=endpoint+side*step
    if not 0<=f<=max(pools):break
    x=x0+(f-t0)*v;y=x1+(f-t1)*v1;spread=np.linalg.norm(x-y)
    if np.any(x<0) or np.any(x>=B) or spread>2.:break
    oc=d[d.frame==f][C].to_numpy(float);c=[]
    for a in pools[f]:
     q=a['p'];dist=np.linalg.norm(q-x)
     if dist>gate or np.linalg.norm(q-lastx)>2.8 or (len(oc) and np.linalg.norm(oc-q,axis=1).min()<.65):continue
     if a['support']<2 and dist>.65:continue
     c.append((dist-.15*a['support'],a))
    c.sort(key=lambda z:z[0]);candidate=c[0][1] if c and (len(c)==1 or c[1][0]-c[0][0]>.25) else None
    if candidate is not None:
     q=candidate['p'];src='end_measured_'+candidate['m'][0];did=nextid;nextid+=1;estimated=False;unmeasured=0
    else:
     # Allow a small, explicitly estimated extension only while both motion models agree.
     if not allow_estimated or not interior or spread>.9 or e>.65 or unmeasured>=2 or (len(oc) and np.linalg.norm(oc-x,axis=1).min()<1.):break
     q=x;src='end_extrapolated';did=neg;neg-=1;estimated=True;unmeasured+=1
    if not np.all((q>=0)&(q<B)):break
    d=pd.concat([d,pd.DataFrame([dict(frame=f,trajectory=tid,det_id=did,source=src,estimated=estimated,arith_id=-1,accord_id=-1,**dict(zip(C,q)))])],ignore_index=True);events.append(dict(trajectory=tid,frame=f,source=src,model_spread=spread,fit_rms=e));lastx=q
 assert not d.duplicated(['trajectory','frame']).any() and d.det_id.is_unique
 return d.sort_values(['trajectory','frame']),events

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--tracks',required=True);ap.add_argument('--dicts',required=True);ap.add_argument('--out',required=True);ap.add_argument('--no-extrapolation',action='store_true');a=ap.parse_args();d=pd.read_csv(a.tracks);d['estimated']=d.det_id<0;o=Path(a.out);o.mkdir(exist_ok=True,parents=True);q,e=extend(d,pool(Path(a.dicts),MODES),allow_estimated=not a.no_extrapolation);q.to_csv(o/'tracks.csv',index=False);pd.DataFrame(e).to_csv(o/'events.csv',index=False);print('added',len(e),'estimated',int(q.estimated.sum()))
if __name__=='__main__':main()
