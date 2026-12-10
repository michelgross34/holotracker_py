"""Local optical recovery at terminal gaps, using measured trajectory anchors only."""
from pathlib import Path
from geometry import add_geometry,validate,bounds,spectral_grid,bmp_paths,norm_name,temporal_background,clean_hologram
import sys,os,time,argparse
import numpy as np,pandas as pd,cupy as cp
from scipy import ndimage as sn
from PIL import Image
O=Path(__file__).parent;ap=argparse.ArgumentParser();ap.add_argument('--dataset',type=Path,required=True);ap.add_argument('--tracks',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);add_geometry(ap);args=ap.parse_args();validate(ap,args);A=args.dataset;paths=bmp_paths(A);nframes=len(paths);out=args.out;out.mkdir(exist_ok=True,parents=True);sys.path.insert(0,str(O))
from tracking_terminal_gaps import predict
C=['x','y','z'];d=pd.read_csv(args.tracks);d['estimated']=d.det_id<0;DX=args.dx;NX=args.nx;NY=args.ny;B=np.array(bounds(args));bg=temporal_background(paths,args);events=[];peaks=[];nextid=int(d.det_id.max())+1
from cuda_runtime import cuda_dll_context
with cuda_dll_context():
 phase,mask=spectral_grid(cp,NX,NY,DX,args.high_pass,args.low_pass,args.na)
 for tid in d.trajectory.unique():
  for side in [-1,1]:
   for step in range(8):
    g=d[d.trajectory==tid].sort_values('frame');h=g.iloc[0 if side<0 else -1];f=int(h.frame)+side
    if not 0<=f<nframes:break
    if min(h.x,h.y,B[0]-h.x,B[1]-h.y)>4.:break
    m=predict(g,side,5);m2=predict(g,side,8)
    if m is None or m2 is None:break
    t,x,v,e=m;t2,x2,v2,e2=m2;q=x+(f-t)*v;r=x2+(f-t2)*v2;pred=(q+r)/2
    if np.any(pred<0) or np.any(pred>=B) or np.linalg.norm(q-r)>1.5 or e>1.3:break
    # No false wrapping of ROIs at the image boundary.
    xx=int(round(pred[0]/DX));yy=int(round(pred[1]/DX));x0=max(0,xx-25);x1=min(NX,xx+26);y0=max(0,yy-25);y1=min(NY,yy+26);Y,X=np.mgrid[y0:y1,x0:x1];disk=((X*DX-pred[0])**2+(Y*DX-pred[1])**2)<=.8**2;Z=np.arange(max(0,pred[2]-5),min((args.nz-1)*args.dz,pred[2]+5)+.001,.1)
    if not disk.any() or len(Z)<3:break
    raw=np.asarray(Image.open(paths[f]).convert('L'),dtype=np.float32);F=cp.fft.fft2(cp.asarray(clean_hologram(raw,bg,args),dtype=cp.float32))*mask;parts=[]
    for z0 in range(0,len(Z),8):
     zz=cp.asarray(Z[z0:z0+8],dtype=cp.float32);a=cp.fft.ifft2(F[None,:,:]*cp.exp(1j*zz[:,None,None]*phase),axes=(-2,-1));parts.append(cp.asnumpy(cp.abs(a[:,y0:y1,x0:x1])));del a
    a=np.concatenate(parts);candidates=[]
    for w in [5,9]:
     box=lambda a:sn.uniform_filter(a,size=(1,w,w),mode='reflect');gx=sn.sobel(a,axis=2,mode='reflect');gy=sn.sobel(a,axis=1,mode='reflect');v=box((a-box(a))**2);ten=box(np.sqrt(gx*gx+gy*gy));inten=box(a*a);grad=box(gx*gx+gy*gy);lap=box(sn.convolve(a,np.array([[[0,1,0],[1,-4,1],[0,1,0]]],np.float32),mode='reflect')**2);arith=(v+ten+inten+grad+lap)/5
     for method,m in [('arith',arith),('ten',ten),('variance',v),('gradient',grad),('lap',lap),('intensity',inten)]:
      prof=m[:,disk].max(1);k=int(np.argmax(prof));j=np.argmax(np.where(disk,m[k],-np.inf));iy,ix=np.unravel_index(j,disk.shape);p=np.array([(ix+x0)*DX,(iy+y0)*DX,Z[k]]);contrast=float((prof[k]-np.median(prof))/max(prof[k],1e-20));rec=dict(trajectory=tid,frame=f,window=w,method=method,x=p[0],y=p[1],z=p[2],relative_contrast=contrast,pred_x=pred[0],pred_y=pred[1],pred_z=pred[2],interior_peak=0<k<len(Z)-1);peaks.append(rec)
      if w==5 and method in ['arith','ten','variance','gradient','lap'] and 0<k<len(Z)-1 and contrast>.08:candidates.append((method,p,contrast))
    print('FRAME',f,'pred',pred,'peaks',[(m,p.round(3).tolist(),round(c,3)) for m,p,c in candidates],flush=True)
    # Require agreement among at least three distinct metrics, including arith or ten.
    good=[]
    for m,p,c in candidates:
     support=[(n,q) for n,q,_ in candidates if np.linalg.norm(q-p)<1.0];names={n for n,_ in support}
     if len(names)>=3 and names.intersection({'arith','ten'}):good.append((len(names),m,p))
    if not good:break
    n,m,p=max(good,key=lambda a:(a[0],a[1]=='arith',a[1]=='ten'))
    oc=d[d.frame==f][C].to_numpy(float)
    if np.linalg.norm(p-pred)>2.8 or (len(oc) and np.linalg.norm(oc-p,axis=1).min()<2.) or np.linalg.norm(p-h[C].to_numpy(float))>2.8:break
    d=pd.concat([d,pd.DataFrame([dict(frame=f,trajectory=tid,det_id=nextid,source='edge_refocus_'+m,estimated=False,arith_id=-1,accord_id=-1,**dict(zip(C,p)))])],ignore_index=True);nextid+=1;events.append(dict(trajectory=tid,frame=f,method=m,support=n,prediction_distance=float(np.linalg.norm(p-pred))))
assert d.det_id.is_unique and not d.duplicated(['trajectory','frame']).any();d.sort_values(['trajectory','frame']).to_csv(out/'tracks.csv',index=False);pd.DataFrame(peaks).to_csv(out/'peaks.csv',index=False);pd.DataFrame(events).to_csv(out/'events.csv',index=False);print('added',len(events),flush=True)
