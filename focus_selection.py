"""Focus selection and truth-free comparison of measured track candidates."""
from itertools import combinations
from concurrent.futures import ProcessPoolExecutor
import os
import time
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.optimize import linear_sum_assignment
from tracking_simple import run_modes,tracking_directions,clean,C,endpoint_diagnostics
from tracking_fusion import fuse
from trackpy.linking.utils import SubnetOversizeException

METHODS=['SUM_OF_VARIANCE','TENEGRAD','SUM_OF_GRADIENT','SUM_OF_LAPLACIAN','SUM_OF_INTENSITY','MEAN_ARITH_ALL','MEAN_GEO_ALL']
ALIASES=dict(variance=METHODS[0],tenegrad=METHODS[1],gradient=METHODS[2],laplacian=METHODS[3],intensity=METHODS[4],arithmetic=METHODS[5],geometric=METHODS[6])
SHORT={v:k for k,v in ALIASES.items()}

def parse_focus(s):
    s=s.lower();return SHORT.get(s.upper(),s)

def add_focus(ap):
    ap.add_argument('--focus',type=parse_focus,choices=['all',*ALIASES],default='all',help='Localisation criteria; all computes seven dictionaries (default)')

def add_selection(ap):
    ap.add_argument('--selection',choices=['legacy','all'],default='legacy',help='legacy: arithmetic vs historical fusion (default); all: exhaustive selection')
    ap.add_argument('--workers',type=int,default=0,help='CPU processes: 0=automatic physical cores (default), 1=serial, N=up to N processes')

def resolve_workers(requested):
    if requested<0:raise ValueError('--workers must be >= 0')
    if requested:return requested
    try:
        import psutil
        physical=psutil.cpu_count(logical=False)
    except ImportError:physical=None
    return max(1,physical or os.cpu_count() or 1)

def methods(choice):return METHODS.copy() if choice=='all' else [ALIASES[choice]]
def suffix(choice):return '' if choice=='all' else '_focus_'+choice

def dictionary_suffix(choice,selected):
    base=suffix(choice)
    return base if set(selected)==set(methods(choice)) else base+'_subset_'+'_'.join(SHORT[m] for m in selected)

def support_score(d,pools):
    counts=np.zeros(8,dtype=int)
    for f,g in d.groupby('frame'):
        h=pools[int(f)];n=len(g)
        if not h:counts[0]+=n;continue
        rr=cdist(g[C],np.array([a['p'] for a in h]));i,j=linear_sum_assignment(np.where(rr<=1.,rr**2,1e9));v=rr[i,j]<=1.;counts[0]+=n-int(v.sum())
        for k in j[v]:counts[min(7,h[k]['support'])]+=1
    return dict(support0=int(counts[0]),support1=int(counts[1]),support2=int(counts[2]),support3plus=int(counts[3:].sum()),support_penalty=float(counts[0]+.75*counts[1]+.25*counts[2]))

def accord(a,b,nframes):
    rows=[]
    for f in range(nframes):
        x=a[a.frame==f][C].to_numpy();y=b[b.frame==f][C].to_numpy();r=cdist(x,y);i,j=linear_sum_assignment(np.where(r<=1.5,r*r,1e9));v=r[i,j]<=1.5;z=(x[i[v]]+y[j[v]])/2;rows.append(pd.DataFrame(dict(frame=f,particle=np.arange(len(z)),x=z[:,0],y=z[:,1],z=z[:,2])))
    return pd.concat(rows,ignore_index=True)

def score(d,p):
    g=d.groupby('trajectory').frame.agg(['min','max','count']);holes=int((g['max']-g['min']+1-g['count']).sum());ep=endpoint_diagnostics(d,p);interior=int(ep.classification.eq('interior_unresolved').sum());boundary=int(ep.classification.eq('boundary_possible').sum());measured=int((d.det_id>=0).sum());value=measured-12*interior-2*boundary-.5*holes
    return dict(score=float(value),measured=measured,tracks=len(g),interior_ends=interior,boundary_ends=boundary,internal_holes=holes)

def candidate_stats(d,p,pools,penalty):
    if d is None or d.empty:return dict(status='empty_or_unavailable')
    q=score(d,p);sup=support_score(d,pools) if penalty else dict(support_penalty=0.)
    return dict(status='ok',**q,**sup,selection_score=q['score']-sup['support_penalty'])

def _init_worker(p,pools,penalty):
    global _P,_POOLS,_PENALTY
    _P,_POOLS,_PENALTY=p,pools,penalty

def _links(d,p):
    if d.empty or clean(d,p).empty:return {}
    try:return {k:r[0] for k,r in run_modes(d,p,directions=tracking_directions(p.tracking)).items()}
    except SubnetOversizeException:return {}

def _single_job(job):
    m,d=job;start=time.perf_counter();result={}
    for direction,x in _links(d,_P).items():
        x=x.copy();x['source']='primary' if m==ALIASES['arithmetic'] else 'primary_'+SHORT[m]
        result[direction]=(x,candidate_stats(x,_P,_POOLS,_PENALTY))
    print('TRACK JOB',m,'seconds',round(time.perf_counter()-start,2),flush=True)
    return result

def _agreement_job(job):
    m,n,a,b,legacy=job
    # Historical order was TENEGRAD then arithmetic; preserve tie/order effects.
    d=accord(b,a,_P.last-_P.first+1) if legacy else accord(a,b,_P.last-_P.first+1)
    historic=(m,n)==(ALIASES['arithmetic'],ALIASES['tenegrad']);pair=SHORT[m]+'_'+SHORT[n];links={}
    for direction,x in _links(d,_P).items():
        x=x.copy();x['source']='primary' if historic else 'agreement_'+pair
        links[direction]=(x,candidate_stats(x,_P,_POOLS,_PENALTY) if not legacy else {})
    return d,links

def _initial_job(job):
    kind,args=job
    return _single_job(args) if kind=='single' else _agreement_job(args)

def _fusion_one(m,n,d,source,donor):
    if d is None or d.empty or source is None or source.empty:return None,dict(status='empty_or_unavailable'),None
    historic=(m,n)==(ALIASES['arithmetic'],ALIASES['tenegrad']);pair=SHORT[m]+'_'+SHORT[n]
    fu,mapping,events=fuse(source,d,_P)
    if not historic:fu['source']=fu.source.map({'accord':'agreement_'+pair,'arith_recovered':'recovered_'+SHORT[donor]}).fillna(fu.source)
    return fu,candidate_stats(fu,_P,_POOLS,_PENALTY),dict(mapping=mapping,events=events,donor=donor)

def _pair_job(job):
    m,n,a,b,sources=job;start=time.perf_counter()
    agreement,links=_agreement_job((m,n,a,b,False));result={}
    for direction in tracking_directions(_P.tracking):
        d,q=links.get(direction,(None,dict(status='empty_or_unavailable')))
        source,donor=sources[direction]
        result[direction]=(d,q,*_fusion_one(m,n,d,source,donor))
    print('PAIR JOB',SHORT[m],SHORT[n],'seconds',round(time.perf_counter()-start,2),flush=True)
    return agreement,result

def select_candidates(D,p,pools,score_fn,accord_fn,save,out,selection='legacy',workers=1):
    """Run independent CPU jobs concurrently, then commit results in historical order."""
    records=[];singles={};ranking={};best=None;best_score=-np.inf;best_name=None;best_direction=None;best_meta=None
    directions=tracking_directions(p.tracking);multiple=len(directions)>1;multi=len(D)>1
    legacy=selection=='legacy' and multi;penalty=selection=='all' and multi
    ar,ten=ALIASES['arithmetic'],ALIASES['tenegrad']
    order=[m for m in [ar,ten,*[m for m in METHODS if m not in (ar,ten)]] if m in D]
    initial=[('single',(m,D[m])) for m in ([ar] if legacy else order)]
    if legacy:initial.append(('agreement',(ar,ten,D[ar],D[ten],True)))
    pairs=[] if legacy else list(combinations(order,2))
    limit=min(workers,max(1,len(initial),len(pairs)),61 if os.name=='nt' else workers)
    print('SELECTION',selection,'directions',directions,'workers',workers,'pool_limit',limit,flush=True)
    start=time.perf_counter()
    def evaluate(name,d,kind,modes,direction,q,meta=None):
        nonlocal best,best_score,best_name,best_direction,best_meta
        candidate=name+'_'+direction if multiple else name
        records.append(dict(candidate=candidate,kind=kind,criteria='+'.join(modes),direction=direction,**q))
        value=q.get('selection_score',-np.inf)
        if d is not None and not d.empty:print('CANDIDATE',candidate,len(d),d.trajectory.nunique(),round(value,3),flush=True)
        if value>best_score:best_score=value;best=d.copy();best_name=candidate;best_direction=direction;best_meta=meta
        return value
    def save_single(m,links):
        for direction in directions:
            d,q=links.get(direction,(None,dict(status='empty_or_unavailable')))
            if m==ar and d is not None and not d.empty:d=save('arith_'+('bidirectional' if direction=='both' else direction),d)
            singles[m,direction]=d
            ranking[m,direction]=evaluate('arith' if m==ar else SHORT[m],d,'single',[m],direction,q)
    def save_pair(m,n,agreement,results):
        historic=(m,n)==(ar,ten);pair=SHORT[m]+'_'+SHORT[n]
        if historic:agreement.to_csv(out/'accord.csv',index=False)
        for direction in directions:
            d,q,fu,fq,meta=results[direction]
            if historic and d is not None and not d.empty:save('accord_'+('bidirectional' if direction=='both' else direction),d)
            if not legacy:evaluate('agree_'+pair,d,'agreement',[m,n],direction,q)
            if historic and fu is not None:
                sfx='' if direction=='both' else '_'+direction
                fu=save('fusion_candidate'+sfx,fu,meta['events']);pd.DataFrame(meta['mapping']).to_csv(out/('fusion_mapping'+sfx+'.csv'),index=False)
            evaluate('fusion' if historic else 'fusion_'+pair,fu,'fusion',[m,n],direction,fq,meta)
    # Prevent nested BLAS/OpenMP oversubscription in spawned processes.
    for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[var]='1'
    _init_worker(p,pools,penalty)
    executor=ProcessPoolExecutor(max_workers=limit,initializer=_init_worker,initargs=(p,pools,penalty)) if limit>1 else None
    def ordered(fn,jobs):return executor.map(fn,jobs) if executor else map(fn,jobs)
    try:
        first=list(ordered(_initial_job,initial))
        for m,links in zip(([ar] if legacy else order),first):save_single(m,links)
        if legacy:
            agreement,links=first[-1];result={}
            for direction in directions:
                d,q=links.get(direction,(None,{}));source=singles[ar,direction]
                result[direction]=(d,q,*_fusion_one(ar,ten,d,source,ar))
            save_pair(ar,ten,agreement,result)
        else:
            jobs=[]
            for m,n in pairs:
                sources={}
                for direction in directions:
                    donor=m if (m,n)==(ar,ten) or ranking[m,direction]>=ranking[n,direction] else n
                    sources[direction]=(singles[donor,direction],donor)
                jobs.append((m,n,D[m],D[n],sources))
            for (m,n),(agreement,result) in zip(pairs,ordered(_pair_job,jobs)):save_pair(m,n,agreement,result)
    finally:
        if executor:executor.shutdown(wait=True,cancel_futures=True)
    table=pd.DataFrame(records);table['selected']=table.candidate.eq(best_name);table.to_csv(out/'selection.csv',index=False)
    if best is None:raise ValueError('No valid trajectory candidate for selected focus/tracking options')
    for name in ('selected_fusion_mapping.csv','selected_fusion_events.csv'):(out/name).unlink(missing_ok=True)
    if best_meta is not None:
        pd.DataFrame(best_meta['mapping']).to_csv(out/'selected_fusion_mapping.csv',index=False);pd.DataFrame(best_meta['events']).to_csv(out/'selected_fusion_events.csv',index=False)
    print('SELECT',best_name,best_direction,best_score,'seconds',round(time.perf_counter()-start,2),flush=True)
    return best,best_name,best_direction
