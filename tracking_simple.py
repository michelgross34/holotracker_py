"""Simplified bidirectional TrackPy + physical fragment reconnection. Coordinates in micrometres."""
from dataclasses import dataclass,asdict
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.optimize import linear_sum_assignment
import trackpy as tp
from scipy.interpolate import CubicHermiteSpline
C=['x','y','z']
@dataclass
class Params:
    bounds:tuple=(179.2,179.2,100.)
    first:int=0
    last:int=99
    edge:float=.7
    pixel_size:float=.175
    boundary:float=4.
    rx:float=5.
    rz:float=5.
    memory:int=3
    span:int=5
    predictor:int=0
    min_fragment:int=3
    min_track:int=30
    max_gap:int=20
    max_speed:float=2.5
    join_reward:float=3.0
    max_fill_gap:int=20
    tracking:str="both"
    adaptive_stop:float|None=None
    adaptive_step:float=.95
    link_strategy:str="auto"

def boundary_distance(x,p):
    return float(np.min(np.r_[x,np.asarray(p.bounds)-x]))

def clean(d,p):
    d=d.copy();d=d[np.isfinite(d[C]).all(axis=1)&d.frame.between(p.first,p.last)];b=np.asarray(p.bounds);d=d[((d[C]>=0)&(d[C]<b)).all(axis=1)];d=d[(d.x>=p.edge)&(d.y>=p.edge)&(d.x<=b[0]-p.pixel_size-p.edge)&(d.y<=b[1]-p.pixel_size-p.edge)]
    return d.sort_values(['frame','particle'] if 'particle' in d else ['frame']).reset_index(drop=True)

def match_optional(cost,limit):
    """One-to-one association, with separate unmatched option for each row."""
    n,m=cost.shape
    if not n or not m:return []
    a=np.full((n,m+n),1e9);a[:,:m]=np.where(np.isfinite(cost),cost,1e9);a[np.arange(n),m+np.arange(n)]=limit
    i,j=linear_sum_assignment(a);return [(int(u),int(v)) for u,v in zip(i,j) if v<m and a[u,v]<limit]

class Predictor:
    def __init__(self,span):self.span=span;self.history={}
    def __call__(self,t,particles):
        ans=[]
        for p in particles:
            h=self.history.setdefault(p.track.id,[])
            if not h or h[-1][0]!=p.t:h.append((p.t,np.array(p.pos,copy=True)));del h[:-self.span]
            a=np.asarray(p.pos);v=np.zeros(3)
            if len(h)>1:
                x=np.array([v[0] for v in h]);y=np.array([v[1] for v in h]);u=x-x.mean();v=u@y/max(u@u,1e-12)
            ans.append(a+(t-p.t)*v)
        return np.asarray(ans).reshape(-1,3)

def tracking_directions(mode):
    return ('both','forward','backward') if mode=='all' else (mode,)

def add_trackpy_options(ap):
    ap.add_argument('--tracking','--tracking-mode',choices=['forward','backward','both','all'],default='both',help='TrackPy temporal direction; both=consensus (default); all compares three modes')
    ap.add_argument('--rx','--search-range-xy',type=float,default=5.,help='TrackPy XY search range in um (default 5)')
    ap.add_argument('--rz','--search-range-z',type=float,default=5.,help='TrackPy Z search range in um (default 5)')
    ap.add_argument('--memory',type=int,default=3,help='Maximum missing frames retained by TrackPy (default 3)')
    ap.add_argument('--min-track',type=int,default=30,help='Minimum measured points after fragment joins (default 30; capped at film length)')
    group=ap.add_mutually_exclusive_group()
    group.add_argument('--predictor',dest='predictor',type=int,choices=[0,1],default=0,help='TrackPy velocity prediction: 0=off (default), 1=on')
    group.add_argument('--no-predictor',dest='predictor',action='store_const',const=0,help='Alias for --predictor 0')
    ap.add_argument('--span',type=int,default=5,help='Number of positions for velocity fits in initial tracking/joins (default 5)')
    ap.add_argument('--adaptive-stop',type=float,default=0.,help='TrackPy adaptive search minimum in um; 0 disables (default)')
    ap.add_argument('--adaptive-step',type=float,default=.95,help='TrackPy search shrink factor for oversize subnets (default .95)')
    ap.add_argument('--link-strategy',choices=['auto','recursive','nonrecursive','numba','hybrid','drop'],default='auto',help='TrackPy subnet solver (default auto)')

def trackpy_settings(ap,a,nframes):
    if not np.isfinite([a.rx,a.rz,a.adaptive_stop,a.adaptive_step]).all() or min(a.rx,a.rz)<=0 or a.memory<0 or min(a.min_track,a.span)<1 or a.adaptive_stop<0 or a.adaptive_stop>=min(a.rx,a.rz) or not 0<a.adaptive_step<1:ap.error('Invalid TrackPy options: positive radii, memory >= 0, min-track/span >= 1, 0 <= adaptive-stop < min(rx,rz), 0 < adaptive-step < 1')
    return dict(tracking=a.tracking,rx=a.rx,rz=a.rz,memory=a.memory,min_track=min(a.min_track,nframes),predictor=a.predictor,span=a.span,adaptive_stop=a.adaptive_stop or None,adaptive_step=a.adaptive_step,link_strategy=a.link_strategy)

def link_trackpy(primary,p,direction='forward'):
    d=clean(primary,p);d['det_id']=np.arange(len(d));d['source']='primary'
    if direction=='backward':d.frame=p.first+p.last-d.frame;d=d.sort_values(['frame','det_id'])
    kw=dict(search_range=(p.rx,p.rx,p.rz),memory=p.memory,pos_columns=C,t_column='frame',adaptive_stop=p.adaptive_stop,adaptive_step=p.adaptive_step,link_strategy=p.link_strategy)
    if p.predictor:kw['predictor']=Predictor(p.span)
    tp.quiet();out=tp.link(d[['frame','det_id']+C],**kw).rename(columns={'particle':'trajectory'});out['source']='primary'
    if direction=='backward':out.frame=p.first+p.last-out.frame
    return out

def fit(g,head,p):
    a=g.head(p.span) if head else g.tail(p.span);t=a.frame.to_numpy(float);x=a[C].to_numpy(float);dt=t-t.mean();v=dt@x/max(dt@dt,1e-12);f=t[0] if head else t[-1];pos=x[0] if head else x[-1];return f,pos,v

def join_fragments(d,p):
    """Global DAG matching of nonoverlapping fragments. Strong but soft interior endpoint penalty."""
    d=d.copy();events=[]
    for _ in range(3):
        g={int(i):a.sort_values('frame') for i,a in d.groupby('trajectory') if len(a)>=p.min_fragment};ids=list(g);n=len(ids);cost=np.full((n,n),np.inf);heads=[fit(g[i],True,p) for i in ids];tails=[fit(g[i],False,p) for i in ids]
        for i,(ta,xa,va) in enumerate(tails):
            if ta>=p.last:continue
            for j,(tb,xb,vb) in enumerate(heads):
                dt=tb-ta
                if i==j or not 1<=dt<=p.max_gap+1:continue
                if np.linalg.norm(xb-xa)>p.max_speed*dt+1:continue
                ba=boundary_distance(xa,p);bb=boundary_distance(xb,p)
                # Penalize unresolved interior ends; boundary-to-boundary joins have no reward.
                scale=np.array([.30,.30,.55])+dt*np.array([.13,.13,.16]);delta=xb-xa
                ef=np.linalg.norm((delta-va*dt)/scale);eb=np.linalg.norm((delta-vb*dt)/scale)
                if min(ef,eb)>4.5 or max(ef,eb)>9:continue
                dv=np.linalg.norm(va-vb);reward=p.join_reward*(int(ba>p.boundary)+int(bb>p.boundary))/2
                # The unmatched alternative has zero net gain; negative cost is a preferred join.
                cost[i,j]=.22*(ef+eb)+.65*dv+.035*(dt-1)+(.6 if min(len(g[ids[i]]),len(g[ids[j]]))<6 else 0)-reward
        pairs=match_optional(cost,0.)
        if not pairs:break
        parent={ids[j]:ids[i] for i,j in pairs};mapping={}
        for i in ids:
            k=i
            while k in parent:k=parent[k]
            mapping[i]=k
        for i,j in pairs:events.append(dict(action='join',left=ids[i],right=ids[j],frame_left=int(tails[i][0]),frame_right=int(heads[j][0]),cost=float(cost[i,j])))
        d['trajectory']=d.trajectory.map(lambda i:mapping.get(i,i))
        assert not d.duplicated(['trajectory','frame']).any()
    return d,events

def filter_tracks(d,n):return d[d.trajectory.map(d.groupby('trajectory').size())>=n].copy()

def endpoint_diagnostics(d,p):
    rows=[]
    for id,g in d.groupby('trajectory'):
        g=g.sort_values('frame')
        for head in [True,False]:
            a=g.iloc[0 if head else -1];f=int(a.frame);bd=boundary_distance(a[C].to_numpy(float),p);time_edge=(f==p.first if head else f==p.last)
            rows.append(dict(trajectory=id,endpoint='start' if head else 'end',frame=f,edge_distance=bd,classification='film_end' if time_edge else ('boundary_possible' if bd<=p.boundary else 'interior_unresolved'),x=a.x,y=a.y,z=a.z))
    return pd.DataFrame(rows,columns=['trajectory','endpoint','frame','edge_distance','classification','x','y','z'])

def edges(d):
 return {(int(a),int(b)) for _,g in d.sort_values('frame').groupby('trajectory') for a,b in zip(g.det_id.to_numpy()[:-1],g.det_id.to_numpy()[1:])}
def consensus(f,b):
 e=edges(f)&edges(b);parent={v:u for u,v in e};roots={}
 for i in f.det_id:
  j=i
  while j in parent:j=parent[j]
  roots[i]=j
 d=f.copy();d['trajectory']=d.det_id.map(roots);return d,e

def endpoint_velocity(t,x,at,span=5):
 t=t[:span] if at=='start' else t[-span:];x=x[:span] if at=='start' else x[-span:];u=t-t.mean();return u@x/max(u@u,1e-12)
def rts(t,x,frames,q=.15):
 # Constant velocity state, independent axes, white acceleration noise.
 # Measurement noise standard deviation in micrometres; fixed a priori.
 F=np.array([[1.,1.],[0.,1.]]);H=np.array([1.,0.]);Q=q*q*np.array([[.25,.5],[.5,1.]]);obs=dict(zip(t,x));n=len(frames);out=np.empty((n,3));sd=np.empty((n,3))
 for j,sigma in enumerate([.075,.075,.25]):
  m=np.array([x[0,j],endpoint_velocity(t,x,'start')[j]]);P=np.diag([sigma*sigma,1.]);mf=[];pf=[];mp=[];pp=[]
  for k,f in enumerate(frames):
   if k:m=F@m;P=F@P@F.T+Q
   mp.append(m.copy());pp.append(P.copy())
   if f in obs:
    K=P@H/(H@P@H+sigma*sigma);m=m+K*(obs[f][j]-H@m);P=(np.eye(2)-np.outer(K,H))@P
   mf.append(m.copy());pf.append(P.copy())
  for k in range(n-2,-1,-1):
   G=pf[k]@F.T@np.linalg.pinv(pp[k+1]);mf[k]=mf[k]+G@(mf[k+1]-mp[k+1]);pf[k]=pf[k]+G@(pf[k+1]-pp[k+1])@G.T
  out[:,j]=[m[0] for m in mf];sd[:,j]=np.sqrt(np.maximum(0,[P[0,0] for P in pf]))
 return out,sd

def complete(d,method,p):
 rows=[];nextid=-1
 for tid,g in d.groupby('trajectory'):
  g=g.sort_values('frame');t=g.frame.to_numpy(int);x=g[C].to_numpy(float);frames=np.arange(t[0],t[-1]+1);observed=set(t)
  if method=='rts':pred,sd=rts(t,x,frames)
  for k,dt in enumerate(np.diff(t)):
   if not 2<=dt<=p.max_fill_gap+1:continue
   v0=endpoint_velocity(t[:k+1],x[:k+1],'end');v1=endpoint_velocity(t[k+1:],x[k+1:],'start');chord=(x[k+1]-x[k])/dt
   if k==0:v0=chord
   if k+1==len(t)-1:v1=chord
   # Limit overshoot and extrapolated slopes, independent of truth.
   for v in [v0,v1]:v*=min(1,p.max_speed/max(np.linalg.norm(v),1e-12))
   for f in range(t[k]+1,t[k+1]):
    a=(f-t[k])/dt;lin=(1-a)*x[k]+a*x[k+1];unc=np.full(3,np.nan)
    if method=='linear':y=lin
    elif method=='hermite':y=CubicHermiteSpline(t[k:k+2],x[k:k+2],np.stack([v0,v1]),axis=0)(f)
    else:y=pred[f-frames[0]];unc=sd[f-frames[0]]
    if np.any(y<0) or np.any(y>=np.asarray(p.bounds)):continue
    rows.append(dict(frame=f,trajectory=tid,det_id=nextid,source='interpolated_'+method,x=y[0],y=y[1],z=y[2],sigma_x=unc[0],sigma_y=unc[1],sigma_z=unc[2]));nextid-=1
 out=pd.concat([d,pd.DataFrame(rows)],ignore_index=True).sort_values(['trajectory','frame']);assert not out.duplicated(['trajectory','frame']).any();return out


def continuity_score(d,p):
    if d.empty:return -np.inf
    g=d.groupby('trajectory').frame.agg(['min','max','count']);holes=int((g['max']-g['min']+1-g['count']).sum());ep=endpoint_diagnostics(d,p)
    return len(d)-12*int(ep.classification.eq('interior_unresolved').sum())-2*int(ep.classification.eq('boundary_possible').sum())-.5*holes

def run_modes(primary,p,interpolation='none',directions=None):
    """Share raw forward/backward links across the three direction candidates."""
    if interpolation not in ('none','linear','hermite','rts'):raise ValueError(interpolation)
    if len(primary)==0:raise ValueError('Empty localisation dictionary')
    if not set(['frame']+C)<=set(primary):raise ValueError('Required columns: frame, x, y, z')
    if not np.all(np.isfinite(primary.frame)) or not np.all(primary.frame==np.floor(primary.frame)):raise ValueError('Frame numbers must be integers')
    if len(clean(primary,p))==0:raise ValueError('No valid detections after exclusion')
    from trackpy.linking.utils import SubnetOversizeException
    directions=tuple(directions or tracking_directions(p.tracking));raw={};errors={}
    for name in ('forward','backward'):
        if name in directions or 'both' in directions:
            try:raw[name]=link_trackpy(primary,p,name)
            except SubnetOversizeException as exc:errors[name]=exc
    if 'both' in directions and all(k in raw for k in ('forward','backward')):raw['consensus'],common=consensus(raw['forward'],raw['backward'])
    else:common=set()
    results={}
    for direction in directions:
        name='consensus' if direction=='both' else direction
        if name not in raw:continue
        c=raw[name];j,events=join_fragments(c,p);d=filter_tracks(j,p.min_track).sort_values(['trajectory','frame']).reset_index(drop=True)
        assert d.det_id.is_unique and not d.duplicated(['trajectory','frame']).any()
        stats=dict(direction=direction,detections_input=len(primary),detections_after_border=len(c),forward_tracks=int(raw['forward'].trajectory.nunique()) if 'forward' in raw else None,backward_tracks=int(raw['backward'].trajectory.nunique()) if 'backward' in raw else None,forward_edges=len(edges(raw['forward'])) if 'forward' in raw else None,backward_edges=len(edges(raw['backward'])) if 'backward' in raw else None,common_edges=len(common) if 'consensus' in raw else None,consensus_fragments=int(c.trajectory.nunique()),joins=len(events),tracks_retained=int(d.trajectory.nunique()),detected_points=len(d))
        d['estimated']=False;final=complete(d,interpolation,p) if interpolation!='none' and len(d) else d.copy();final['estimated']=final.det_id<0
        stats['interpolated_points']=int(final.estimated.sum());stats['unresolved_interior_endpoints']=int(endpoint_diagnostics(d,p).classification.eq('interior_unresolved').sum())
        results[direction]=(d,final,stats,events,raw)
    if not results and errors:raise next(iter(errors.values()))
    return results

def run(primary,p,interpolation='none'):
    results=run_modes(primary,p,interpolation)
    if not results:raise ValueError('No tracking direction available')
    return max(results.values(),key=lambda x:continuity_score(x[0],p))

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--input',required=True);ap.add_argument('--out',required=True);ap.add_argument('--interpolation',choices=['none','linear','hermite','rts'],default='none');ap.add_argument('--first',type=int);ap.add_argument('--last',type=int)
    add_trackpy_options(ap);ap.add_argument('--min-fragment',type=int,default=3);ap.add_argument('--max-gap',type=int,default=20);ap.add_argument('--max-fill-gap',type=int,default=20);ap.add_argument('--max-speed',type=float,default=2.5);ap.add_argument('--boundary',type=float,default=4.);ap.add_argument('--edge',type=float,default=.7);ap.add_argument('--pixel-size',type=float,default=.175);ap.add_argument('--join-reward',type=float,default=3.);ap.add_argument('--bounds',type=float,nargs=3,default=[179.2,179.2,100.]);ap.add_argument('--diagnostics',action='store_true');a=ap.parse_args()
    t=pd.read_csv(a.input);first=int(t.frame.min()) if a.first is None else a.first;last=int(t.frame.max()) if a.last is None else a.last
    p=Params(first=first,last=last,min_fragment=a.min_fragment,max_gap=a.max_gap,max_fill_gap=a.max_fill_gap,max_speed=a.max_speed,boundary=a.boundary,edge=a.edge,pixel_size=a.pixel_size,join_reward=a.join_reward,bounds=a.bounds,**trackpy_settings(ap,a,last-first+1))
    if p.first>p.last or min(p.bounds)<=0 or min(p.pixel_size,p.max_speed)<=0 or min(p.edge,p.boundary,p.max_gap,p.max_fill_gap)<0 or p.min_fragment<1:ap.error('Invalid parameters')
    d,f,s,e,raw=run(t,p,a.interpolation);o=Path(a.out);o.mkdir(parents=True,exist_ok=True);d.to_csv(o/'detected_tracks.csv',index=False);f.to_csv(o/'tracks.csv',index=False);endpoint_diagnostics(d,p).to_csv(o/'endpoints.csv',index=False);pd.DataFrame(e,columns=['action','left','right','frame_left','frame_right','cost']).to_csv(o/'joins.csv',index=False);(o/'summary.json').write_text(json.dumps(s,indent=2));(o/'params.json').write_text(json.dumps(dict(**asdict(p),interpolation=a.interpolation),indent=2))
    if a.diagnostics:
        for n,g in raw.items():g.to_csv(o/(n+'.csv'),index=False)
    print(json.dumps(s,indent=2),flush=True)
if __name__=='__main__':main()
