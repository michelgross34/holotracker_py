"""One fixed, truth-free hologram tracking pipeline for both benchmark films.
The candidate selection criterion is a heuristic on the measured tracks only.
"""
from pathlib import Path
from focus_selection import add_focus,add_selection,resolve_workers,methods,dictionary_suffix,select_candidates
from geometry import add_geometry,validate,arguments,bounds,bmp_paths,film_info,norm_name,optical_settings
from dataclasses import asdict
import argparse,sys,subprocess,json,time,hashlib,os,datetime
import numpy as np,pandas as pd
from scipy.spatial.distance import cdist
from scipy.optimize import linear_sum_assignment
from tracking_simple import Params,complete,endpoint_diagnostics,add_trackpy_options,trackpy_settings
from tracking_fusion import fuse,resolve
from tracking_last_gaps import pool,MODES,C
from tracking_terminal_gaps import extend as terminal
from tracking_branch_repair import repair as branch,dictionary
from tracking_iterative_gaps import extend as iterative,repair_isolated
from tracking_refocus_apply import repair as apply_refocus
from tracking_velocity import repair_velocity,VelocityParams
O=Path(__file__).resolve().parent

def check(d,nframes):
 d=d.copy().sort_values(['trajectory','frame']);d['estimated']=d.det_id<0
 assert not d.duplicated(['trajectory','frame']).any() and d.det_id.is_unique
 assert np.isfinite(d[C]).all().all() and d.frame.between(0,nframes-1).all()
 return d

def accord(a,b,nframes):
 rows=[]
 for f in range(nframes):
  x=a[a.frame==f][C].to_numpy();y=b[b.frame==f][C].to_numpy();r=cdist(x,y);i,j=linear_sum_assignment(np.where(r<=1.5,r*r,1e9));v=r[i,j]<=1.5;z=(x[i[v]]+y[j[v]])/2;rows.append(pd.DataFrame(dict(frame=f,particle=np.arange(len(z)),x=z[:,0],y=z[:,1],z=z[:,2])))
 return pd.concat(rows,ignore_index=True)

def score(d,p):
 g=d.groupby('trajectory').frame.agg(['min','max','count']);holes=int((g['max']-g['min']+1-g['count']).sum());ep=endpoint_diagnostics(d,p);interior=int(ep.classification.eq('interior_unresolved').sum());boundary=int(ep.classification.eq('boundary_possible').sum());measured=int((d.det_id>=0).sum());value=measured-12*interior-2*boundary-.5*holes
 return dict(score=float(value),measured=measured,tracks=len(g),interior_ends=interior,boundary_ends=boundary,internal_holes=holes)

POST_STEPS=[
 ('velocity-correction','velocity_continuity','Repair inconsistent vector-velocity joins',False),
 ('crossing-correction','crossings','Resolve ambiguous crossings',False),
 ('interpolation','hermite','Fill internal gaps by Hermite interpolation',False),
 ('terminal-recovery','terminal','Recover terminal positions',False),
 ('branch-repair','reverse','Repair persistent optical branches',True),
 ('low-refocus','low_refocus','Fine refocusing at low Z',True),
 ('iterative-recovery','iterative','Iterative measured terminal recovery',True),
 ('isolated-correction','isolated','Correct isolated localisation outliers',True),
 ('edge-refocus','edge_refocus','Optical recovery at XY boundaries',True),
]

def add_post_options(ap):
 group=ap.add_argument_group('Post-TrackPy corrections (0=off, 1=on)')
 group.add_argument('--postprocess',type=int,choices=[0,1],default=1,help='Master switch for all post-TrackPy corrections (default 1)')
 for opt,stage,helptext,multi in POST_STEPS:
  group.add_argument('--'+opt,type=int,choices=[0,1],default=1,help=helptext+' (default 1)'+('; requires --focus all' if multi else ''))

def post_status(a,opt,multi=False):
 if not a.postprocess or not getattr(a,opt.replace('-','_')):return 'disabled'
 if multi and a.focus!='all':return 'requires_focus_all'
 return 'executed'

# Stable headers also for empty event logs, so pandas can read every stage.
EVENT_COLS={
 'velocity_continuity':['a','b','c','left_frame','right_frame','old_cost','old_angle','new_cost1','new_cost2','new_angle1','new_angle2','gain','old_forward','old_backward','new_forward1','new_backward1','new_forward2','new_backward2','eligible'],
 'crossings':['action','left','right','first','last','removed','mode','method'],
 'hermite':['trajectory','frame','det_id','x','y','z','source','estimated'],
 'terminal':['trajectory','frame','source','model_spread','fit_rms'],
 'reverse':['trajectory','frame','quality_before','quality_after','distance'],
 'low_refocus':['trajectory','frame','action','prior_z','new_z'],
 'iterative':['trajectory','frame','source','support','prediction_distance','spread'],
 'isolated':['trajectory','frame','source','support','old_z','new_z','old_voxels'],
 'edge_refocus':['trajectory','frame','method','support','prediction_distance']}

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--dataset',type=Path,required=True,help='Directory directly containing BMP frames (natural filename order)');ap.add_argument('--out',type=Path,required=True);ap.add_argument('--mad',type=int,default=25);mad_group=ap.add_mutually_exclusive_group();mad_group.add_argument('--adaptive-mad',dest='adaptive_mad',action='store_true',help='Enable adaptive MAD subdivision (default on)');mad_group.add_argument('--no-adaptive-mad',dest='adaptive_mad',action='store_false',help='Disable adaptive MAD subdivision; use fixed local MAD multiplier');ap.set_defaults(adaptive_mad=True);ap.add_argument('--reuse-dicts',action='store_true');ap.add_argument('--dicts',type=Path,help='Existing dictionary directory matching the selected MAD mode; requires --reuse-dicts');add_geometry(ap);add_focus(ap);add_selection(ap);add_trackpy_options(ap);add_post_options(ap);a=ap.parse_args();validate(ap,a);dataset=a.dataset.resolve()
 if a.workers<0:ap.error('--workers must be >= 0')
 workers=resolve_workers(a.workers);selected_methods=methods(a.focus)
 if a.focus=='all' and a.selection=='legacy':
  needed={'MEAN_ARITH_ALL','TENEGRAD'}
  if a.postprocess and (a.terminal_recovery or a.iterative_recovery):needed.update(MODES)
  if a.postprocess and a.isolated_correction:needed.update(['MEAN_GEO_ALL','SUM_OF_GRADIENT','SUM_OF_VARIANCE','SUM_OF_INTENSITY'])
  selected_methods=[m for m in selected_methods if m in needed]
 print('OPTIONS',vars(a),'resolved_workers',workers,'dictionaries',selected_methods,flush=True)
 try:paths=bmp_paths(dataset)
 except (ValueError,OSError) as exc:ap.error(str(exc))
 nframes=len(paths);files=film_info(paths);print('INPUT',nframes,'BMP',optical_settings(a),flush=True)
 out=a.out.resolve();out.mkdir(exist_ok=True,parents=True);p=Params(bounds=bounds(a),pixel_size=a.dx,edge=4*a.dx,last=nframes-1,**trackpy_settings(ap,a,nframes));tm=time.perf_counter();threshold='adaptive' if a.adaptive_mad else 'fixed';profile='balanced' if a.adaptive_mad else None;P=out/('loc_film_bruit_fond_plat_'+norm_name(a)+('_adaptive_balanced' if a.adaptive_mad else '')+('' if a.mad==25 else '_mad'+str(a.mad))+dictionary_suffix(a.focus,selected_methods))
 if a.dicts is not None:
  if not a.reuse_dicts:ap.error('--dicts requires --reuse-dicts')
  P=a.dicts.resolve()
 def call(script,*args):subprocess.run([sys.executable,str(script),*map(str,args)],check=True)
 if not a.reuse_dicts:call(O/'reconstruct_common.py','--dataset',dataset,'--result-dir',out,'--mad',a.mad,'--threshold',threshold,'--profile','balanced','--focus',a.focus,'--dictionary-modes',*selected_methods,*arguments(a))
 proto=json.loads((P/'protocol.json').read_text(encoding='utf-8-sig'));assert proto['MAD']==a.mad and proto['threshold_mode']==threshold and proto['adaptive_profile']==profile and proto.get('NX',1024)==a.nx and proto.get('NY',1024)==a.ny and proto['DX']==a.dx and proto['DZ']==a.dz and proto['window']==9 and proto['normalization']==norm_name(a) and proto['NZ']==a.nz and proto['high_pass']==a.high_pass and proto['low_pass']==a.low_pass and proto.get('na')==a.na and proto.get('nframes')==nframes and proto.get('files')==files
 assert {x.name for x in (P/'by_frame').glob('*.done')}=={f'{f:03d}.done' for f in range(nframes)};assert set(selected_methods)<=set(proto['methods']),'Dictionary criteria do not match --focus';D={m:pd.read_csv(P/(m+'.csv')) for m in selected_methods};assert all(x.frame.between(0,nframes-1).all() for x in D.values());(out/'localisation_protocol.json').write_text(json.dumps(proto,indent=2));pd.DataFrame(files).to_csv(out/'frames.csv',index=False);stages=[]
 def save(name,d,events=None,status="executed"):
  d=check(d,nframes);d.to_csv(out/(name+'.csv'),index=False);stages.append(dict(stage=name,status=status,**score(d,p),positions=len(d),estimated=int(d.estimated.sum()),events=len(events) if events is not None else None));print('STAGE',name,len(d),d.trajectory.nunique(),int(d.estimated.sum()),flush=True)
  if events is not None:
   ev=pd.DataFrame(events)
   if ev.empty and name in EVENT_COLS:ev=pd.DataFrame(columns=EVENT_COLS[name])
   ev.to_csv(out/(name+'_events.csv'),index=False)
  return d
 pools=pool(P,[m for m in MODES if m in selected_methods],nframes)
 selection_start=time.perf_counter();d,chosen,chosen_direction=select_candidates(D,p,pools,score,accord,save,out,selection=a.selection,workers=workers);selection_seconds=time.perf_counter()-selection_start
 if d.empty:raise ValueError('No tracks retained for selected focus/tracking options')
 d=save('selected_tracking',d)
 # Historical filename only when the selected candidate is genuinely bidirectional.
 if chosen_direction=='both':d.to_csv(out/'selected_bidirectional.csv',index=False)
 else:(out/'selected_bidirectional.csv').unlink(missing_ok=True)
 # Each stage consumes the previous snapshot, even when a correction is disabled.
 post=[]
 for order,(opt,stage,description,multi) in enumerate(POST_STEPS,1):
  status=post_status(a,opt,multi);e=[];before=len(d);before_est=int(d.estimated.sum())
  if stage=='velocity_continuity':
   vlog=[]
   if status=='executed':d,e,vlog=repair_velocity(d,VelocityParams(),p.bounds,p.first,p.last)
   pd.DataFrame(vlog,columns=EVENT_COLS[stage]).to_csv(out/'velocity_candidates.csv',index=False)
  elif stage=='crossings' and status=='executed':d,e=resolve(d,p)
  elif stage=='hermite' and status=='executed':
   keys=set(zip(d.trajectory,d.frame));d=complete(d,'hermite',p);d['estimated']=d.det_id<0;d.loc[d.estimated,'det_id']=-np.arange(1,d.estimated.sum()+1)
   e=d.loc[[(t,f) not in keys for t,f in zip(d.trajectory,d.frame)],EVENT_COLS['hermite']].to_dict('records')
  elif stage=='terminal' and status=='executed':d,e=terminal(d,pools,allow_estimated=True,bounds=p.bounds)
  elif stage=='reverse' and status=='executed':d,e=branch(d,dictionary(P,nframes),'reverse')
  elif stage=='low_refocus':
   low=out/'low_refocus'
   for name in ['peaks.csv','profiles.csv','targets.csv']:(low/name).unlink(missing_ok=True)
   if status=='executed':
    call(O/'refocus_low_common.py','--dataset',dataset,'--tracks',out/'reverse.csv','--out',low,*arguments(a))
    if (low/'peaks.csv').exists() and (low/'peaks.csv').stat().st_size>2:d,e=apply_refocus(d,pd.read_csv(low/'peaks.csv'),zmax=min(15.,(a.nz-1)*a.dz),norm=norm_name(a))
  elif stage=='iterative' and status=='executed':d,e=iterative(d,pools,bounds=p.bounds)
  elif stage=='isolated' and status=='executed':d,e=repair_isolated(d,P)
  elif stage=='edge_refocus':
   edge=out/'edge_refocus'
   for name in ['tracks.csv','peaks.csv','events.csv']:(edge/name).unlink(missing_ok=True)
   if status=='executed':
    call(O/'refocus_edge_common.py','--dataset',dataset,'--tracks',out/'isolated.csv','--out',edge,*arguments(a));d=pd.read_csv(edge/'tracks.csv')
    if (edge/'events.csv').stat().st_size>2:e=pd.read_csv(edge/'events.csv').to_dict('records')
  d=save(stage,d,e,status=status)
  post.append(dict(order=order,option='--'+opt,requested=getattr(a,opt.replace('-','_')),master=a.postprocess,status=status,positions_before=before,positions_after=len(d),estimated_before=before_est,estimated_after=int(d.estimated.sum()),events=len(e),output=stage+'.csv'))
  if status!='executed':print('SKIP',stage,status,flush=True)
 pd.DataFrame(post).to_csv(out/'postprocess.csv',index=False)
 d=save('tracks',d)
 endpoint_diagnostics(d,p).to_csv(out/'endpoints.csv',index=False);pd.DataFrame(stages).to_csv(out/'stages.csv',index=False)
 hashes={str(x.name):hashlib.sha256(x.read_bytes()).hexdigest() for x in [Path(__file__),Path(__file__).with_name('tracking_simple.py'),Path(__file__).with_name('tracking_fusion.py'),Path(__file__).with_name('tracking_terminal_gaps.py'),Path(__file__).with_name('tracking_branch_repair.py'),Path(__file__).with_name('tracking_iterative_gaps.py'),O/'reconstruct_common.py',O/'refocus_low_common.py',O/'refocus_edge_common.py',O/'adaptive_ccl.py',O/'geometry.py',O/'focus_selection.py',Path(__file__).with_name('tracking_refocus_apply.py'),Path(__file__).with_name('tracking_last_gaps.py'),Path(__file__).with_name('tracking_velocity.py')]};(out/'run.json').write_text(json.dumps(dict(dataset=str(dataset),mad=a.mad,adaptive_mad=a.adaptive_mad,focus=a.focus,focus_methods=selected_methods,threshold_mode=threshold,nframes=nframes,optical=optical_settings(a),geometry=dict(nx=a.nx,ny=a.ny,dx=a.dx,dz=a.dz,nz=a.nz),params=asdict(p),velocity_params=asdict(VelocityParams()),candidate=chosen,selection=a.selection,workers_requested=a.workers,workers_resolved=workers,selection_seconds=selection_seconds,tracking=a.tracking,selected_direction=chosen_direction,score_formula='measured-12*interior_ends-2*boundary_ends-0.5*internal_holes'+('-support0-0.75*support1-0.25*support2' if a.focus=='all' and a.selection=='all' else ''),postprocess=a.postprocess,postprocess_options={opt:getattr(a,opt.replace('-','_')) for opt,_,_,_ in POST_STEPS},postprocess_status={r['option']:r['status'] for r in post},skipped_multicriterion=a.focus!='all',reused_dicts=a.reuse_dicts,seconds=time.perf_counter()-tm,source_sha256=hashes,truth_used=False),indent=2));print('PIPELINE COMPLETE',out,flush=True)
def run_with_log():
 # The parent tees the entire child process tree, including CUDA subprocesses
 # and spawned CPU workers. Binary streams preserve the original console bytes.
 parser=argparse.ArgumentParser(add_help=False)
 parser.add_argument('--out',type=Path)
 opts,_=parser.parse_known_args()
 if opts.out is None or any(x in sys.argv[1:] for x in ('-h','--help')):
  main();return 0
 out=opts.out.resolve();out.mkdir(parents=True,exist_ok=True)
 env=os.environ.copy();env['HOLOTRACKER_LOG_CHILD']='1';env['PYTHONUNBUFFERED']='1';env['PYTHONIOENCODING']='utf-8'
 cmd=[sys.executable,'-u',str(Path(__file__).resolve()),*sys.argv[1:]]
 logpath=out/'pipeline.log'
 with logpath.open('ab',buffering=0) as log:
  def emit(data):
   log.write(data)
   if hasattr(sys.stdout,'buffer'):sys.stdout.buffer.write(data);sys.stdout.buffer.flush()
   else:sys.stdout.write(data.decode('utf-8',errors='replace'));sys.stdout.flush()
  emit(('\nSTART '+datetime.datetime.now().isoformat(timespec='seconds')+'\nCOMMAND '+subprocess.list2cmdline(cmd)+'\n').encode('utf-8'))
  proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
  try:
   for line in iter(proc.stdout.readline,b''):emit(line)
   code=proc.wait()
  except KeyboardInterrupt:
   if proc.poll() is None:proc.terminate()
   code=proc.wait();emit(b'\nINTERRUPTED\n')
  finally:proc.stdout.close()
  emit(('END '+datetime.datetime.now().isoformat(timespec='seconds')+' exit_code='+str(code)+'\n').encode('utf-8'))
 return code

if __name__=='__main__':
 if os.environ.get('HOLOTRACKER_LOG_CHILD')=='1':main()
 else:sys.exit(run_with_log())
