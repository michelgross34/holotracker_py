"""Conservative three-fragment reconnection based on vector velocity, no truth.
Two free interior endpoints plus a suspect link are required. No coordinates added/removed.
"""
from dataclasses import dataclass,asdict
import numpy as np,pandas as pd
C=['x','y','z']
@dataclass(frozen=True)
class VelocityParams:
 span:int=5
 max_gap:int=5
 endpoint_window:int=3
 min_side:int=5
 boundary:float=4.
 min_speed:float=.6
 min_angle:float=60.
 max_join_angle:float=40.
 max_join_cost:float=3.0
 min_gain:float=2.0
 ambiguity_margin:float=.75
 max_speed:float=4.5

def fit(g,head,p):
 h=g.head(p.span) if head else g.tail(p.span);t=h.frame.to_numpy(float);x=h[C].to_numpy(float);u=t-t.mean();v=u@x/max(u@u,1.e-12);k=0 if head else -1;return t[k],x[k],v,float(np.sqrt(np.mean(np.sum((x-x.mean(0)-u[:,None]*v)**2,axis=1))))
def angle(a,b):
 return float(np.degrees(np.arccos(np.clip(a@b/max(np.linalg.norm(a)*np.linalg.norm(b),1e-12),-1,1))))
def join(a,b,p):
 ta,xa,va,ea=a;tb,xb,vb,eb=b;dt=tb-ta
 if not 1<=dt<=p.max_gap+1:return None
 dist=xb-xa;v=dist/dt;sp=np.linalg.norm(v);ang=angle(va,vb)
 scale=.55+.35*dt+ea+eb
 cost=(np.linalg.norm(dist-dt*va)+np.linalg.norm(dist-dt*vb))/(2*scale)+.6*np.linalg.norm(va-vb)+ang/90.
 return dict(cost=float(cost),angle=ang,speed=float(sp),forward=float(np.linalg.norm(dist-dt*va)),backward=float(np.linalg.norm(dist-dt*vb)),gap=int(dt-1))
def repair_velocity(d,params=VelocityParams(),bounds=(179.2,179.2,100.),first=0,last=99):
 p=params;d=d.copy();events=[];candidates_log=[];bounds=np.asarray(bounds);seen=set()
 for iteration in range(10):
  groups={int(i):g.sort_values('frame').copy() for i,g in d.groupby('trajectory')};ends={i:fit(g,False,p) for i,g in groups.items() if len(g)>=p.min_side};heads={i:fit(g,True,p) for i,g in groups.items() if len(g)>=p.min_side}
  interior=lambda x:np.min(np.r_[x,bounds-x])>p.boundary
  ends={i:h for i,h in ends.items() if h[0]<last and interior(h[1])};heads={i:h for i,h in heads.items() if h[0]>first and interior(h[1])}
  cand=[]
  for b,g in groups.items():
   t=g.frame.to_numpy(int)
   for k in range(p.min_side,len(g)-p.min_side+1):
    if t[k]-t[k-1]>p.max_gap+1:continue
    aa=[i for i,h in ends.items() if i!=b and 1<=t[k]-h[0]<=p.max_gap+1 and abs(h[0]-t[k-1])<=p.endpoint_window];cc=[i for i,h in heads.items() if i!=b and 1<=h[0]-t[k-1]<=p.max_gap+1 and abs(h[0]-t[k])<=p.endpoint_window]
    if not aa or not cc:continue
    left=g.iloc[:k];right=g.iloc[k:];l=fit(left,False,p);r=fit(right,True,p);old=join(l,r,p)
    if old is None or min(np.linalg.norm(l[2]),np.linalg.norm(r[2]))<p.min_speed or old['angle']<p.min_angle:continue
    for a in aa:
     for c in cc:
      if a==c:continue
      j1=join(ends[a],r,p);j2=join(l,heads[c],p)
      if j1 is None or j2 is None:continue
      gain=old['cost']-(j1['cost']+j2['cost']);rec=dict(a=a,b=b,c=c,left_frame=int(t[k-1]),right_frame=int(t[k]),old_cost=old['cost'],old_angle=old['angle'],new_cost1=j1['cost'],new_cost2=j2['cost'],new_angle1=j1['angle'],new_angle2=j2['angle'],gain=gain,old_forward=old['forward'],old_backward=old['backward'],new_forward1=j1['forward'],new_backward1=j1['backward'],new_forward2=j2['forward'],new_backward2=j2['backward']);valid=(max(j1['angle'],j2['angle'])<=p.max_join_angle and max(j1['cost'],j2['cost'])<=p.max_join_cost and max(j1['speed'],j2['speed'])<=p.max_speed and gain>=p.min_gain)
      rec['eligible']=valid;candidates_log.append(rec.copy())
      if valid:cand.append(rec)
  if not cand:break
  cand.sort(key=lambda q:q['gain'],reverse=True);best=None
  for q in cand:
   ids={q['a'],q['b'],q['c']};comp=[v for v in cand if v is not q and ids.intersection({v['a'],v['b'],v['c']})]
   if comp and q['gain']-max(v['gain'] for v in comp)<p.ambiguity_margin:continue
   best=q;break
  if best is None:break
  q=best;a,b,c=q['a'],q['b'],q['c'];cut=q['right_frame'];mask=d.trajectory==b;d.loc[mask&(d.frame>=cut),'trajectory']=a;d.loc[mask&(d.frame<cut),'trajectory']=c
  assert not d.duplicated(['trajectory','frame']).any() and d.det_id.is_unique
  events.append(q)
 assert len(d)==sum(len(g) for _,g in d.groupby('trajectory'))
 return d.sort_values(['trajectory','frame']),events,candidates_log
