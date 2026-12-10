"""V2/V3: repair sustained weak branches using independent optical support, no truth."""
from pathlib import Path
import argparse,json
import numpy as np,pandas as pd
from scipy.spatial.distance import cdist
from scipy.optimize import linear_sum_assignment
C=['x','y','z']
def dictionary(p,nframes=100):
 a=pd.read_csv(p/'MEAN_ARITH_ALL.csv');b=pd.read_csv(p/'TENEGRAD.csv');out={}
 for f in range(nframes):
  x=a[a.frame==f];y=b[b.frame==f];r=cdist(x[C],y[C]);i,j=linear_sum_assignment(np.where(r<=.85,r*r,1e9));v=r[i,j]<=.85;u=x.iloc[i[v]].copy();u['support']=2;u['quality']=np.sqrt(u.voxels.to_numpy()*y.iloc[j[v]].voxels.to_numpy());out[f]=u.reset_index(drop=True)
 return out

def repair(d,D,mode='viterbi'):
 out=d.copy();events=[];nextid=int(d.det_id.max())+1;S=np.array([.5,.5,1.]);
 for tid,g in d.groupby('trajectory'):
  g=g.sort_values('frame').reset_index(drop=True);opts=[];sus=[]
  for i,row in g.iterrows():
   f=int(row.frame);x=row[C].to_numpy(float);a=D[f];q=a[C].to_numpy(float);delta=q-x;dist=np.linalg.norm(delta,axis=1);oc=out[(out.frame==f)&(out.trajectory!=tid)][C].to_numpy(float)
   current=np.flatnonzero(dist<=.85);quality=float(a.quality.iloc[current].max()) if len(current) else 0.;choices=[dict(p=x,quality=quality,idx=-1,cost=0.)]
   isolated=not len(oc) or np.min(np.linalg.norm(oc-x,axis=1))>6.
   if isolated:
    eligible=(np.linalg.norm(delta[:,:2],axis=1)<=3.5)&(abs(delta[:,2])<=8)&(dist>.4)&(a.quality.to_numpy()>=350)&(a.quality.to_numpy()>=4*max(quality,50))
    if len(oc):eligible &= cdist(q,oc).min(axis=1)>2.
    for k in np.flatnonzero(eligible):choices.append(dict(p=q[k],quality=float(a.quality.iloc[k]),idx=int(k),cost=1.5-1.6*np.log(max(a.quality.iloc[k],1)/max(quality,80))))
   opts.append(choices);sus.append(len(choices)>1)
  # Sustained alternative branch, allowing one frame without a candidate.
  idx=np.flatnonzero(sus);runs=[]
  for k in idx:
   if not runs or k-runs[-1][-1]>2:runs.append([k])
   else:runs[-1].append(k)
  for rr in runs:
   if len(rr)<3:continue
   lo=max(0,rr[0]-1);hi=min(len(g)-1,rr[-1]+1);ls=opts[lo:hi+1];frames=g.frame.to_numpy(int)[lo:hi+1]
   if mode=='reverse':
    path=[0]*len(ls);nxt=ls[-1][0]['p'];v=np.zeros(3)
    if hi+1<len(g):v=g.loc[hi+1,C].to_numpy(float)-nxt
    for k in range(len(ls)-2,-1,-1):
     dt=max(1,frames[k+1]-frames[k]);pred=nxt-v*dt;cost=[a['cost']+.35*np.sum(((a['p']-pred)/S)**2) for a in ls[k]];j=int(np.argmin(cost));path[k]=j;v=(nxt-ls[k][j]['p'])/dt;nxt=ls[k][j]['p']
   else:
    beam=[(a['cost'],[i]) for i,a in enumerate(ls[0])]
    for k in range(1,len(ls)):
     best={}
     for score,path in beam:
      prev=ls[k-1][path[-1]]['p'];dt=max(1,frames[k]-frames[k-1]);vprev=(prev-ls[k-2][path[-2]]['p'])/max(1,frames[k-1]-frames[k-2]) if k>=2 else None
      for j,a in enumerate(ls[k]):
       v=(a['p']-prev)/dt;cost=score+a['cost']+.16*np.sum((v/S)**2)+(.4*np.sum(((v-vprev)/S)**2) if vprev is not None else 0);key=(path[-1],j)
       if key not in best or cost<best[key][0]:best[key]=(cost,path+[j])
     beam=sorted(best.values(),key=lambda x:x[0])[:50]
    path=min(beam,key=lambda x:x[0])[1]
   if sum(j!=0 for j in path)<3:continue
   for k,j in enumerate(path):
    if not j:continue
    row=g.iloc[lo+k];a=ls[k][j];f=int(row.frame);mask=(out.trajectory==tid)&(out.frame==f);out.loc[mask,C]=a['p'];out.loc[mask,'det_id']=nextid;nextid+=1;out.loc[mask,'source']='branch_'+mode;out.loc[mask,'estimated']=False;events.append(dict(trajectory=tid,frame=f,quality_before=ls[k][0]['quality'],quality_after=a['quality'],distance=float(np.linalg.norm(a['p']-row[C].to_numpy(float)))))
 assert out.det_id.is_unique and not out.duplicated(['trajectory','frame']).any()
 return out,events

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--tracks',required=True);ap.add_argument('--dicts',required=True);ap.add_argument('--out',required=True);a=ap.parse_args();d=pd.read_csv(a.tracks);d['estimated']=d.det_id<0;D=dictionary(Path(a.dicts));o=Path(a.out);o.mkdir(exist_ok=True,parents=True)
 for mode in ['reverse','viterbi']:
  q,e=repair(d,D,mode);q.to_csv(o/(mode+'.csv'),index=False);pd.DataFrame(e).to_csv(o/(mode+'_events.csv'),index=False);print(mode,len(e),flush=True)
if __name__=='__main__':main()
