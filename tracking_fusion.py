"""Fuse arithmetic and agreement trajectories using only measured coordinates and temporal continuity."""
from pathlib import Path
import argparse,json
import numpy as np,pandas as pd
from scipy.spatial.distance import cdist
from scipy.optimize import linear_sum_assignment
from tracking_simple import run,Params,complete,endpoint_diagnostics,match_optional,C

def align(a,b,gate=.8,min_votes=5,purity=.8):
    votes={};tot={}
    for f,g in a.groupby('frame'):
        h=b[b.frame==f];r=cdist(g[C],h[C]);i,j=linear_sum_assignment(np.where(r<=gate,r*r,1e9));v=r[i,j]<=gate
        for x,y in zip(i[v],j[v]):
            u=int(g.iloc[x].trajectory);w=int(h.iloc[y].trajectory);votes[u,w]=votes.get((u,w),0)+1;tot[u]=tot.get(u,0)+1
    mapping={};records=[]
    for u,n in tot.items():
        w,k=max(((w,k) for (v,w),k in votes.items() if v==u),key=lambda x:x[1]);ok=k>=min_votes and k/n>=purity
        records.append(dict(arith=u,accord=w,votes=k,total=n,purity=k/n,accepted=ok))
        if ok:mapping[u]=w
    return mapping,records

def fuse(a,b,p,gate=.8):
    mapping,records=align(a,b,gate);d=b.copy();d['source']='accord';d['estimated']=False;d['arith_id']=-1;d['accord_id']=d.det_id;d['det_id']=np.arange(len(d));events=[];nextid=len(d)
    # Use arithmetic fragments to fill agreement gaps, including truncated ends.
    candidates=a[a.trajectory.isin(mapping)].copy();candidates['target']=candidates.trajectory.map(mapping)
    for f,g in candidates.groupby('frame'):
        current=d[d.frame==f];g=g[~g.target.isin(current.trajectory)];
        if not len(g):continue
        # Never reuse a physical detection already represented in agreement.
        if len(current):g=g[cdist(g[C],current[C]).min(axis=1)>.55]
        for tid,h in g.groupby('target'):
            if len(h)!=1:continue
            row=h.iloc[0];current=d[d.frame==f]
            if len(current) and np.min(np.linalg.norm(current[C].to_numpy()-row[C].to_numpy(float),axis=1))<=.55:continue
            track=d[d.trajectory==tid].sort_values('frame');before=track[track.frame<f].tail(1);after=track[track.frame>f].head(1);ok=True
            for u in [before,after]:
                if len(u):
                    dt=abs(f-int(u.iloc[0].frame));dist=np.linalg.norm(row[C].to_numpy(float)-u.iloc[0][C].to_numpy(float));ok &= dist<=p.max_speed*dt+1
            if not ok:continue
            rec=dict(frame=int(f),trajectory=int(tid),det_id=nextid,source='arith_recovered',estimated=False,arith_id=int(row.det_id),accord_id=-1,**{k:float(row[k]) for k in C});nextid+=1;d=pd.concat([d,pd.DataFrame([rec])],ignore_index=True);events.append(dict(action='recover',trajectory=int(tid),frame=int(f)))
    assert not d.duplicated(['trajectory','frame']).any() and d.det_id.is_unique
    return d.sort_values(['trajectory','frame']).reset_index(drop=True),records,events

def predict(g,lo,hi,method):
    # Predictions use exclusively the two sides of the suspect interval.
    a=g[g.frame<lo].tail(5);b=g[g.frame>hi].head(5)
    if len(a)<2 or len(b)<2:return None
    t0=int(a.frame.iloc[-1]);t1=int(b.frame.iloc[0]);x0=a[C].iloc[-1].to_numpy(float);x1=b[C].iloc[0].to_numpy(float);t=np.arange(lo,hi+1);u=(t-t0)/(t1-t0);lin=x0[None,:]*(1-u[:,None])+x1[None,:]*u[:,None]
    if method=='linear':return lin
    from scipy.interpolate import CubicHermiteSpline
    def velocity(h):
        t=h.frame.to_numpy(float);x=h[C].to_numpy(float);u=t-t.mean();v=u@x/max(u@u,1e-12);return v*min(1,2.5/max(np.linalg.norm(v),1e-9))
    return CubicHermiteSpline([t0,t1],np.stack([x0,x1]),np.stack([velocity(a),velocity(b)]),axis=0)(t)

def crossing_windows(d,p,near=3.,maxgap=12):
    groups={i:g.sort_values('frame') for i,g in d.groupby('trajectory')};out=[]
    for i,g in groups.items():
        f=g.frame.to_numpy(int)
        for l,r in zip(f[:-1],f[1:]):
            if not 2<=r-l-1<=maxgap:continue
            lo,hi=l+1,r-1;pred=predict(g,lo,hi,'linear')
            if pred is None:continue
            for j,h in groups.items():
                if i==j:continue
                q=h[h.frame.between(lo,hi)];
                if len(q)<max(2,(hi-lo+1)//2):continue
                other=predict(h,lo,hi,'linear')
                if other is None:continue
                dist=np.linalg.norm(q[C].to_numpy()-pred[q.frame.to_numpy(int)-lo],axis=1)
                if (dist<near).sum()<max(2,len(q)//2):continue
                # Reject isolated chance approaches. Both tracks must be close across the interval.
                if np.median(np.linalg.norm(pred-other,axis=1))>near+1:continue
                out.append((int(i),int(j),int(lo),int(hi)))
    return out

def resolve(d,p,mode='conservative',method='linear'):
    d=d.copy();events=[];windows=crossing_windows(d,p);occupied=set();nextid=-1
    for i,j,lo,hi in windows:
        if any((u,f) in occupied for u in (i,j) for f in range(lo,hi+1)):continue
        a=d[d.trajectory==i].sort_values('frame');b=d[d.trajectory==j].sort_values('frame');pred=[predict(g,lo,hi,method) for g in [a,b]]
        if any(x is None for x in pred):continue
        if any(np.any(x<0) or np.any(x>=np.asarray(p.bounds)) for x in pred):continue
        old=d[d.trajectory.isin([i,j])&d.frame.between(lo,hi)].copy();d=d.drop(old.index)
        for f in range(lo,hi+1):
            x=np.stack([q[f-lo] for q in pred]);h=old[old.frame==f];r=cdist(x,h[C]);pairs={}
            if mode!='mask':
                for u,v in match_optional(r,1.0):
                    # Reject uncertain assignment when competing predictions are close in distance.
                    if abs(r[0,v]-r[1,v])>=.55 and r[u,v]<=.85:pairs[u]=v
            for u,tid in enumerate([i,j]):
                if u in pairs:
                    rec=h.iloc[pairs[u]].to_dict();rec['trajectory']=tid;rec['source']='crossing_reassigned_'+str(rec['source'])
                else:
                    rec=dict(frame=f,trajectory=tid,det_id=nextid,source='crossing_'+method,estimated=True,arith_id=-1,accord_id=-1,**dict(zip(C,x[u])));nextid-=1
                d=pd.concat([d,pd.DataFrame([rec])],ignore_index=True)
                occupied.add((tid,f))
        events.append(dict(action='crossing',left=i,right=j,first=lo,last=hi,removed=len(old),mode=mode,method=method))
    assert not d.duplicated(['trajectory','frame']).any() and d.det_id.is_unique
    return d.sort_values(['trajectory','frame']),events

def run_fusion(arith,accord,p,mode='conservative',method='linear',fill='hermite'):
    a,_,_,_,_=run(arith,p);b,_,_,_,_=run(accord,p);d,m,e=fuse(a,b,p);q,ev=resolve(d,p,mode,method) if mode!='none' else (d,[])
    # complete() assigns negative IDs from -1; renumber estimates to keep identifiers unique.
    f=complete(q,fill,p) if fill!='none' else q.copy();f['estimated']=f.det_id<0;f.loc[f.estimated,'det_id']=-np.arange(1,f.estimated.sum()+1);assert f.det_id.is_unique and not f.duplicated(['trajectory','frame']).any()
    return d,q,f,m,e,ev

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--arith',required=True);ap.add_argument('--accord',required=True);ap.add_argument('--out',required=True);ap.add_argument('--crossing',choices=['none','conservative','mask'],default='conservative');ap.add_argument('--prediction',choices=['linear','hermite'],default='linear');ap.add_argument('--fill',choices=['none','linear','hermite','rts'],default='hermite');ap.add_argument('--dicts',help='Directory of raw localization dictionaries for terminal recovery');ap.add_argument('--last-gaps',choices=['none','measured','interior'],default='interior');ap.add_argument('--first',type=int,default=0);ap.add_argument('--last',type=int,default=99);a=ap.parse_args();p=Params(first=a.first,last=a.last);o=Path(a.out);o.mkdir(parents=True,exist_ok=True);d,q,f,m,e,ev=run_fusion(pd.read_csv(a.arith),pd.read_csv(a.accord),p,a.crossing,a.prediction,a.fill)
    if a.dicts and a.last_gaps!='none':
        if a.first!=0 or a.last!=99:ap.error('Terminal recovery currently requires frames 0 through 99')
        from tracking_terminal_gaps import extend
        from tracking_last_gaps import pool,MODES
        f.to_csv(o/'tracks_before_terminal.csv',index=False)
        f,terminal_events=extend(f,pool(Path(a.dicts),MODES),allow_estimated=a.last_gaps=='interior')
        pd.DataFrame(terminal_events).to_csv(o/'terminal_events.csv',index=False)
    d.to_csv(o/'fused_measured.csv',index=False);q.to_csv(o/'crossing_corrected.csv',index=False);f.to_csv(o/'tracks.csv',index=False);pd.DataFrame(m).to_csv(o/'mapping.csv',index=False);pd.DataFrame(e+ev).to_csv(o/'events.csv',index=False);endpoint_diagnostics(f,p).to_csv(o/'endpoints.csv',index=False);print('tracks',f.trajectory.nunique(),'measured',int((~f.estimated).sum()),'estimated',int(f.estimated.sum()),'crossings',ev)
if __name__=='__main__':main()
