import os,sys,time,json,argparse
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
from pathlib import Path
from focus_selection import add_focus,methods,dictionary_suffix,METHODS
from geometry import add_geometry,validate,spectral_grid,bmp_paths,film_info,norm_name,temporal_background,clean_hologram,optical_settings
import numpy as np,pandas as pd,cupy as cp
from PIL import Image
from cupyx.scipy import ndimage as ndi
O=Path(__file__).resolve().parent; parser=argparse.ArgumentParser();parser.add_argument('--film',choices=['film_bruit_fond_plat','film_ideal'],default='film_bruit_fond_plat');parser.add_argument('--threshold',choices=['adaptive','fixed'],default='adaptive');parser.add_argument('--profile',choices=['balanced','axial','strict'],default='balanced');parser.add_argument('--mad',type=int,default=25);parser.add_argument('--dataset',type=Path,required=True);parser.add_argument('--result-dir',type=Path,required=True);add_geometry(parser);add_focus(parser);parser.add_argument('--dictionary-modes',nargs='+',choices=METHODS,help='Internal subset of localisation criteria');args=parser.parse_args();validate(parser,args);selected=args.dictionary_modes or methods(args.focus);assert len(set(selected))==len(selected) and set(selected)<=set(methods(args.focus));A=args.dataset.resolve();paths=bmp_paths(A);nframes=len(paths);R=args.result_dir.resolve();R.mkdir(parents=True,exist_ok=True);P=R/('loc_'+args.film+'_'+norm_name(args)+('_adaptive_'+args.profile if args.threshold=='adaptive' else '')+('' if args.mad==25 else '_mad'+str(args.mad))+dictionary_suffix(args.focus,selected)); P.mkdir(exist_ok=True); BY=P/'by_frame';BY.mkdir(exist_ok=True); FIX=R/('loc_'+args.film+'_'+norm_name(args)+('' if args.mad==25 else '_mad'+str(args.mad))+dictionary_suffix(args.focus,selected));FBY=FIX/'by_frame';FBY.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(O/'historical')); import CCL3D as ccl,focus
from adaptive_ccl import adapt
NX=args.nx;NY=args.ny;NZ=args.nz;DX=args.dx;DZ=args.dz;W=9;K=float(args.mad); MODES=selected; COLS=['frame','particle','x','y','z','voxels']
def box(a):return ndi.uniform_filter(a,size=(1,W,W),mode='reflect')
def maps(a):
 need=set(MODES);combined=bool(need.intersection({'MEAN_ARITH_ALL','MEAN_GEO_ALL'}));d={}
 if combined or 'SUM_OF_VARIANCE' in need:d['SUM_OF_VARIANCE']=box((a-box(a))**2)
 if combined or need.intersection({'TENEGRAD','SUM_OF_GRADIENT'}):
  gx=ndi.correlate(a,cp.asarray([[[-1,0,1],[-2,0,2],[-1,0,1]]],dtype=cp.float32),mode='reflect');gy=ndi.correlate(a,cp.asarray([[[-1,-2,-1],[0,0,0],[1,2,1]]],dtype=cp.float32),mode='reflect');s=gx*gx+gy*gy
  if combined or 'TENEGRAD' in need:d['TENEGRAD']=box(cp.sqrt(s))
  if combined or 'SUM_OF_GRADIENT' in need:d['SUM_OF_GRADIENT']=box(s)
 if combined or 'SUM_OF_LAPLACIAN' in need:
  lap=ndi.correlate(a,cp.asarray([[[0,1,0],[1,-4,1],[0,1,0]]],dtype=cp.float32),mode='reflect');d['SUM_OF_LAPLACIAN']=box(lap**2)
 if combined or 'SUM_OF_INTENSITY' in need:d['SUM_OF_INTENSITY']=box(a*a)
 if combined:
  v,t,g,l,i=[d[m] for m in ['SUM_OF_VARIANCE','TENEGRAD','SUM_OF_GRADIENT','SUM_OF_LAPLACIAN','SUM_OF_INTENSITY']]
  if 'MEAN_ARITH_ALL' in need:d['MEAN_ARITH_ALL']=(v+t+g+l+i)/5
  if 'MEAN_GEO_ALL' in need:d['MEAN_GEO_ALL']=cp.exp((cp.log(v+1e-10)+cp.log(t+1e-10)+cp.log(g+1e-10)+cp.log(l+1e-10)+cp.log(i+1e-10))/5)
 return [d[m] for m in MODES]
def locate(vol):
 infos=ccl.mailles_fond_mad(vol,K); threshold,_=ccl.calc_threshold_local(vol,K,infos=infos);mask=vol>threshold;del threshold;labels,n=ndi.label(mask,ndi.generate_binary_structure(3,3));del mask
 if not n:return np.empty((0,5),np.float32)
 a=ccl.CCA_CUDA_float(labels,vol,n,0,NX,NY,NZ,DX*1e-6,DX*1e-6,DZ*1e-6);return a[np.isfinite(a).all(axis=1)]
def save(d,p):
 tmp=p.with_suffix('.tmp');d.to_csv(tmp,index=False);tmp.replace(p)
protocol=dict(methods=MODES,NX=NX,NY=NY,DX=DX,DZ=DZ,NZ=NZ,window=W,MAD=K,**optical_settings(args),nframes=nframes,files=film_info(paths),film=args.film,connectivity=26,truth_used_for_detection=False,threshold_mode=args.threshold,adaptive_profile=args.profile if args.threshold=="adaptive" else None,adaptive_levels=list(range(args.mad+5,101,5)) if args.threshold=="adaptive" else [])
if any(BY.glob('*.done')):
 old=json.loads((P/'protocol.json').read_text(encoding='utf-8-sig'));old.setdefault('NX',1024);old.setdefault('NY',1024)
 if old!=protocol:raise ValueError('Existing dictionaries use different parameters; choose a fresh result directory')
(P/'protocol.json').write_text(json.dumps(protocol,indent=2))
for path in paths:
 with Image.open(path) as im:
  if im.size!=(NX,NY) or im.mode!='L':raise ValueError(f'Expected {NX}x{NY} 8-bit grayscale BMP: {path}')
bg=temporal_background(paths,args)
print('INPUT',nframes,'BMP',optical_settings(args),flush=True)
from cuda_runtime import cuda_dll_context
with cuda_dll_context():
 phase,mask=spectral_grid(cp,NX,NY,DX,args.high_pass,args.low_pass,args.na)
 volumes=[cp.empty((NZ,NY,NX),cp.float32) for _ in MODES]
 for f in range(nframes):
  if (BY/f'{f:03d}.done').exists():continue
  path=paths[f]
  tm=time.perf_counter();raw=np.asarray(Image.open(path).convert('L'),dtype=np.float32);F=cp.fft.fft2(cp.asarray(clean_hologram(raw,bg,args),dtype=cp.float32))*mask
  for z0 in range(0,NZ,5):
   zz=cp.arange(z0,min(z0+5,NZ),dtype=cp.float32)*DZ;a=cp.abs(cp.fft.ifft2(F[None,:,:]*cp.exp(1j*zz[:,None,None]*phase),axes=(-2,-1)));vv=maps(a)
   if f==0 and z0==0:
    for m,computed in zip(MODES,vv):
     ref=cp.empty_like(a[:1]);focus.focus(a[:1],ref,W,focus.Focus_type[m]);rel=float(cp.linalg.norm(computed[:1]-ref)/cp.maximum(cp.linalg.norm(ref),1e-20));print('parity',m,rel,flush=True);assert rel<.001,(m,rel)
   for v,w in zip(volumes,vv):v[z0:z0+len(a)]=w
   del a,vv,w
  cp.cuda.Stream.null.synchronize();shared=time.perf_counter()-tm;cp.get_default_memory_pool().free_all_blocks();counts=[]
  for m,v in zip(MODES,volumes):
   if args.threshold=='adaptive':
    out,events=adapt(v,int(K),args.profile,DX,DZ);base=out['base'];save(pd.DataFrame([(f,j,x,y,z,n) for j,(x,y,z,n,k,parent) in enumerate(base)],columns=COLS),FBY/f'{f:03d}_{m}.csv');a=out[args.profile];data=[(f,j,x,y,z,n,k,parent) for j,(x,y,z,n,k,parent) in enumerate(a)];save(pd.DataFrame(data,columns=COLS+['MAD','parent']),BY/f'{f:03d}_{m}.csv');save(pd.DataFrame(events,columns=['config','parent','level','nchildren','parent_x','parent_y','parent_z','parent_voxels']),BY/f'{f:03d}_{m}_splits.csv')
   else:
    a=locate(v);data=[(f,j,float(q[1])*1e6,float(q[2])*1e6,float(q[3])*1e6,int(q[4])) for j,q in enumerate(a)];save(pd.DataFrame(data,columns=COLS),BY/f'{f:03d}_{m}.csv')
   counts.append(len(a));cp.get_default_memory_pool().free_all_blocks()
  if args.threshold=='adaptive':(FBY/f'{f:03d}.done').touch()
  (BY/f'{f:03d}.done').touch();print('frame',f,'counts',counts,'seconds',round(time.perf_counter()-tm,2),flush=True)
 for m in MODES:save(pd.concat([pd.read_csv(BY/f'{f:03d}_{m}.csv') for f in range(nframes)],ignore_index=True),P/(m+'.csv'))
 if args.threshold=='adaptive':
  for m in MODES:save(pd.concat([pd.read_csv(FBY/f'{f:03d}_{m}.csv') for f in range(nframes)],ignore_index=True),FIX/(m+'.csv'))
  (FIX/'protocol.json').write_text(json.dumps({**protocol,'threshold_mode':'fixed','adaptive_profile':None,'adaptive_levels':[]},indent=2))
print('LOCALISATION_COMPLETE',flush=True)
