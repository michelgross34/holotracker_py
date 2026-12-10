"""Fine axial refocusing for low-depth track points; no truth used in candidate generation."""
import os,sys,time,argparse
from pathlib import Path
from geometry import add_geometry,validate,bounds,spectral_grid,bmp_paths,norm_name,temporal_background,clean_hologram
import numpy as np,pandas as pd,cupy as cp
from PIL import Image
from scipy import ndimage as sn
from scipy.signal import find_peaks
ap=argparse.ArgumentParser();ap.add_argument('--dataset',type=Path,required=True);ap.add_argument('--tracks',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);add_geometry(ap);args=ap.parse_args();validate(ap,args);A=args.dataset;paths=bmp_paths(A);nframes=len(paths);out=args.out;out.mkdir(exist_ok=True,parents=True);d=pd.read_csv(args.tracks);C=['x','y','z'];DX=args.dx;NX=args.nx;NY=args.ny;B=np.array(bounds(args));Z=np.arange(0.,min(15.,(args.nz-1)*args.dz)+.001,.1);targets=[]
for tid,g in d.groupby('trajectory'):
 g=g.sort_values('frame');
 for q in g[(g.z<9)&(g.z<=Z[-1])].itertuples():targets.append(dict(trajectory=tid,frame=q.frame,x=q.x,y=q.y,z=q.z,existing=True))
 for side,h in [(-1,g.head(5)),(1,g.tail(5))]:
  q=h.iloc[0 if side<0 else -1];t=h.frame.to_numpy(float);x=h[C].to_numpy(float);v=(t-t.mean())@x/max(np.sum((t-t.mean())**2),1.e-12)
  if q.z>12 or np.linalg.norm(v)>2.5:continue
  for k in range(1,9):
   f=int(q.frame+side*k);pred=q[C].to_numpy(float)+side*k*v
   if not 0<=f<nframes or np.any(pred<0) or np.any(pred>=B) or pred[2]>min(12,Z[-1]):break
   targets.append(dict(trajectory=tid,frame=f,x=pred[0],y=pred[1],z=pred[2],existing=False))
if not targets:
 print('NO_REFOCUS_TARGETS');sys.exit(0)
targets=pd.DataFrame(targets).sort_values(['frame','trajectory']);targets.to_csv(out/'targets.csv',index=False);bg=temporal_background(paths,args);rows=[];peaks=[]
from cuda_runtime import cuda_dll_context
with cuda_dll_context():
 phase,mask=spectral_grid(cp,NX,NY,DX,args.high_pass,args.low_pass,args.na)
 for f,g in targets.groupby('frame'):
  raw=np.asarray(Image.open(paths[int(f)]).convert('L'),dtype=np.float32);tm=time.perf_counter()
  for norm in [norm_name(args)]:
   F=cp.fft.fft2(cp.asarray(clean_hologram(raw,bg,args),dtype=cp.float32))*mask;rois=[];spec=[]
   for q in g.itertuples():
    x=int(round(q.x/DX));y=int(round(q.y/DX));x0=max(0,x-12);x1=min(NX,x+13);y0=max(0,y-12);y1=min(NY,y+13);rois.append([]);spec.append((x0,x1,y0,y1,x,y))
   for z0 in range(0,len(Z),8):
    zz=cp.asarray(Z[z0:z0+8],dtype=cp.float32);a=cp.fft.ifft2(F[None,:,:]*cp.exp(1j*zz[:,None,None]*phase),axes=(-2,-1))
    for i,(x0,x1,y0,y1,x,y) in enumerate(spec):rois[i].append(cp.asnumpy(a[:,y0:y1,x0:x1]))
    del a
   for q,sp,parts in zip(g.itertuples(),spec,rois):
    a=np.concatenate(parts);x0,x1,y0,y1,x,y=sp;v=np.abs(a);Y,X=np.mgrid[y0:y1,x0:x1];disk=((X*DX-q.x)**2+(Y*DX-q.y)**2)<=.5**2
    if not disk.any():continue
    for w in [5,9]:
     box=lambda x:sn.uniform_filter(x,size=(1,w,w),mode='reflect');gx=sn.sobel(v,axis=2,mode='reflect');gy=sn.sobel(v,axis=1,mode='reflect');lap=sn.convolve(v,np.array([[[0,1,0],[1,-4,1],[0,1,0]]],np.float32),mode='reflect');var=box((v-box(v))**2);ten=box(np.sqrt(gx*gx+gy*gy));inten=box(v*v);lap=box(lap**2);grad=box(gx*gx+gy*gy);arith=(var+ten+inten+lap+grad)/5
     for method,m in [('intensity',inten),('ten',ten),('arith',arith),('lap',lap),('var',var)]:
      profile=m[:,disk].max(1);mmax=profile.max();ids,_=find_peaks(profile,prominence=.015*mmax);ids=np.unique(np.r_[ids,np.argmax(profile)]);rows.extend(dict(trajectory=q.trajectory,frame=f,norm=norm,window=w,method=method,z=z,focus=float(v/mmax)) for z,v in zip(Z,profile))
      for k in ids:
       j=np.argmax(np.where(disk,m[k],-np.inf));iy,ix=np.unravel_index(j,disk.shape);peaks.append(dict(trajectory=q.trajectory,frame=f,norm=norm,window=w,method=method,z=Z[k],x=(ix+x0)*DX,y=(iy+y0)*DX,relative=float(profile[k]/mmax),global_max=bool(k==np.argmax(profile)),existing=q.existing,prior_z=q.z,prior_x=q.x,prior_y=q.y))
  print('frame',f,'targets',len(g),'sec',round(time.perf_counter()-tm,2),flush=True)
pd.DataFrame(rows).to_csv(out/'profiles.csv',index=False);pd.DataFrame(peaks).to_csv(out/'peaks.csv',index=False);print('DONE targets',len(targets),flush=True)
