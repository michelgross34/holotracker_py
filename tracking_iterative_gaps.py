"""Iterative terminal extension and conservative isolated-point repair; truth-free."""
from pathlib import Path
import argparse
import numpy as np,pandas as pd
from tracking_last_gaps import pool,MODES,C,B
from tracking_terminal_gaps import predict

def extend(d,pools,bounds=B):
 B=np.asarray(bounds);d=d.copy();events=[];nextid=int(d.det_id.max())+1
 for tid,g0 in d.groupby('trajectory'):
  for side in [-1,1]:
   while True:
    g=d[d.trajectory==tid].sort_values('frame');h=g.iloc[0 if side<0 else -1];f=int(h.frame)+side
    if not 0<=f<=max(pools):break
    m=predict(g,side,5);m2=predict(g,side,8)
    if m is None or m2 is None:break
    t,x,v,e=m;t2,x2,v2,e2=m2;q=x+(f-t)*v;r=x2+(f-t2)*v2;spread=np.linalg.norm(q-r)
    if np.any(q<0) or np.any(q>=B) or spread>1.5 or e>1.3 or np.linalg.norm(v)>2.5:break
    occ=d[d.frame==f][C].to_numpy(float);cand=[]
    for a in pools[f]:
     z=a['p'];dist=np.linalg.norm(z-q)
     if a['support']<2 or dist>1.25 or np.linalg.norm(z-h[C].to_numpy(float))>2.8 or (len(occ) and np.linalg.norm(occ-z,axis=1).min()<.65):continue
     cand.append((dist-.15*a['support'],a))
    cand.sort(key=lambda z:z[0]);
    if not cand or (len(cand)>1 and cand[1][0]-cand[0][0]<.25):break
    a=cand[0][1];z=a['p'];d=pd.concat([d,pd.DataFrame([dict(frame=f,trajectory=tid,det_id=nextid,source='iterative_'+a['m'][0],estimated=False,arith_id=-1,accord_id=-1,**dict(zip(C,z)))])],ignore_index=True);nextid+=1;events.append(dict(trajectory=tid,frame=f,source=a['m'][0],support=a['support'],prediction_distance=float(np.linalg.norm(q-z)),spread=spread))
 return d.sort_values(['trajectory','frame']),events

def repair_isolated(d,folder):
 d=d.copy();events=[];nextid=int(d.det_id.max())+1;D={m:pd.read_csv(folder/(m+'.csv')) for m in ['MEAN_ARITH_ALL','MEAN_GEO_ALL','SUM_OF_GRADIENT','SUM_OF_VARIANCE','SUM_OF_INTENSITY']};S=np.array([.25,.25,.5]);
 for tid,g in d.groupby('trajectory'):
  g=g.sort_values('frame');r=g[C].to_numpy(float);f=g.frame.to_numpy(int)
  for k in range(2,len(g)-2):
   if f[k+2]-f[k-2]!=4:continue
   x=r[k];pred=(r[k-1]+r[k+1])/2;res=x-pred
   if abs(res[2])<.6 or np.linalg.norm(res[:2])>.5:continue
   # Candidate must be a measured point supported by a different focus criterion.
   frame=f[k];a=D['MEAN_ARITH_ALL'];a=a[a.frame==frame];dist=np.linalg.norm(a[C].to_numpy()-x,axis=1);base=float(a.iloc[dist.argmin()].voxels) if len(a) and dist.min()<.15 else 0
   if base<=0:continue
   c=[]
   for m in ['MEAN_GEO_ALL','SUM_OF_GRADIENT','SUM_OF_VARIANCE','SUM_OF_INTENSITY']:
    h=D[m];h=h[h.frame==frame];dr=h[C].to_numpy()-x;ok=(np.linalg.norm(dr[:,:2],axis=1)<.45)&(abs(dr[:,2])<2)&(h.voxels.to_numpy()>3*base)
    for row in h[ok].itertuples():c.append((m,np.array([row.x,row.y,row.z]),row.voxels))
   if len(c)<3:continue
   # Require several criteria to agree on a displacement that improves local continuity.
   cand=[]
   for m,q,n in c:
    agree=[a for a in c if np.linalg.norm(a[1]-q)<.65];support=len(set(a[0] for a in agree));cost=np.sum(((q-pred)/S)**2);old=np.sum((res/S)**2)
    if support>=3 and cost<.65*old and np.sign(q[2]-x[2])==np.sign(-res[2]):cand.append((cost-.12*support,m,q,support))
   if not cand:continue
   _,m,q,support=min(cand,key=lambda a:a[0]);oc=d[(d.frame==frame)&(d.trajectory!=tid)][C].to_numpy(float)
   if len(oc) and np.linalg.norm(oc-q,axis=1).min()<2.:continue
   # Preserve original measured XY when the alternative mainly corrects focus.
   mask=(d.trajectory==tid)&(d.frame==frame);d.loc[mask,C]=q;d.loc[mask,'det_id']=nextid;nextid+=1;d.loc[mask,'source']='isolated_'+m;d.loc[mask,'estimated']=False;events.append(dict(trajectory=tid,frame=frame,source=m,support=support,old_z=x[2],new_z=q[2],old_voxels=base))
 return d.sort_values(['trajectory','frame']),events
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--tracks',required=True);ap.add_argument('--dicts',required=True);ap.add_argument('--out',required=True);a=ap.parse_args();o=Path(a.out);o.mkdir(exist_ok=True,parents=True);p=Path(a.dicts);d=pd.read_csv(a.tracks);d['estimated']=d.det_id<0;q,e=extend(d,pool(p,MODES));q.to_csv(o/'iterative.csv',index=False);pd.DataFrame(e).to_csv(o/'iterative_events.csv',index=False);print('ITERATIVE',len(e),flush=True);q,e=repair_isolated(q,p);q.to_csv(o/'tracks.csv',index=False);pd.DataFrame(e).to_csv(o/'isolated_events.csv',index=False);print('ISOLATED',len(e),flush=True)
