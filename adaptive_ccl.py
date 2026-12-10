"""Adaptive connected component subdivision, validated on simulated holograms.
No tracking or truth required. Coordinates in micrometres.
"""
import numpy as np,cupy as cp
from scipy import ndimage as sn
from cupyx.scipy import ndimage as ndi
from scipy.spatial.distance import cdist
from scipy.optimize import linear_sum_assignment
import CCL3D as ccl
PROFILES={'balanced':(.28,1.12,18,2.0,.8),'strict':(.40,1.20,30,2.5,1.0),'axial':(.28,1.12,18,2.5,999.)}
levels=[];configs={}
bbox=cp.RawKernel(r'''extern "C" __global__ void bbox(const int* a,int* b,int n,int nx,int ny,int nz){int i=blockDim.x*blockIdx.x+threadIdx.x;if(i>=nx*ny*nz)return;int l=a[i]-1;if(l<0||l>=n)return;int x=i%nx,y=(i/nx)%ny,z=i/(nx*ny);atomicMin(b+6*l,x);atomicMin(b+6*l+1,y);atomicMin(b+6*l+2,z);atomicMax(b+6*l+3,x);atomicMax(b+6*l+4,y);atomicMax(b+6*l+5,z);}''','bbox')
def split_candidates(vol,labels,i,bb,med,sig,DX,DZ):
 x,y,z,X,Y,Z=bb;sl=np.s_[z:Z+1,y:Y+1,x:X+1];v=cp.asnumpy(vol[sl]);m=cp.asnumpy(labels[sl])==i+1
 zz,yy,xx=np.meshgrid(np.arange(z,Z+1),np.arange(y,Y+1),np.arange(x,X+1),indexing='ij');coord=np.array([(zz+.5)/25-.5,(yy+.5)/64-.5,(xx+.5)/64-.5]);b=sn.map_coordinates(med,coord,order=1,mode='nearest');sigma=sn.map_coordinates(sig,coord,order=1,mode='nearest');r=(v-b)/np.maximum(sigma,1e-20);r[~m]=0;parent_peak=r.max();out=[]
 for k in levels:
  if k>=parent_peak:break
  lab,n=sn.label(r>k,structure=np.ones((3,3,3)));children=[]
  if n<2:continue
  for l,obj in enumerate(sn.find_objects(lab),1):
   if obj is None:continue
   mask=lab[obj]==l;nv=int(mask.sum())
   if nv<10:continue
   w=v[obj]*mask;total=w.sum();iz,iy,ix=np.indices(w.shape);q=np.array([(np.sum(w*ix)/total+obj[2].start+x)*DX,(np.sum(w*iy)/total+obj[1].start+y)*DX,(np.sum(w*iz)/total+obj[0].start+z)*DZ]);peak=float(r[obj][mask].max());children.append((q,nv,peak))
  if len(children)>=2:out.append((k,children,parent_peak))
 return out

def choose(cands,config):
 rel,prom,minvox,dz,dxy=config
 for k,ch,pk in cands:
  good=[(q,n,p) for q,n,p in ch if n>=minvox and p>=max(rel*pk,prom*k)]
  if not 2<=len(good)<=4:continue
  q=np.array([a[0] for a in good]);d=q[:,None,:]-q[None,:,:];dist=np.sqrt((d[:,:,0]**2+d[:,:,1]**2)/dxy**2+d[:,:,2]**2/dz**2);np.fill_diagonal(dist,np.inf)
  if dist.min()<1:continue
  # Demand persistence at a higher level (at least one matched core per child).
  for kk,cc,_ in cands:
   if kk!=k+5:continue
   other=np.array([x[0] for x in cc if x[1]>=max(10,minvox//2) and x[2]>=kk]);
   if len(other)<len(good):continue
   dd=cdist(q,other);i,j=linear_sum_assignment(dd)
   if len(i)==len(good) and np.max(dd[i,j])<=1.:return k,good
 return None

def adapt(vol, base_mad=25, profile="balanced", DX=.175, DZ=.5):
 NZ,NY,NX=vol.shape
 global levels,configs
 levels=list(range(base_mad+5,101,5));configs={profile:PROFILES[profile]}
 info=ccl.mailles_fond_mad(vol,base_mad);threshold,_=ccl.calc_threshold_local(vol,base_mad,infos=info);lab,n=ndi.label(vol>threshold,ndi.generate_binary_structure(3,3));del threshold;lab=lab.astype(cp.int32,copy=False);
 if not n:return {"base":[],profile:[]},[]
 a=ccl.CCA_CUDA_float(lab,vol,n,0,NX,NY,NZ,DX*1e-6,DX*1e-6,DZ*1e-6);b=cp.tile(cp.array([NX,NY,NZ,-1,-1,-1],dtype=cp.int32),(n,1));bbox(((lab.size+255)//256,),(256,),(lab,b,np.int32(n),np.int32(NX),np.int32(NY),np.int32(NZ)));bb=cp.asnumpy(b);med=cp.asnumpy(info['fond']);sig=cp.asnumpy(info['sigma']);out={k:[] for k in ['base',*configs]};events=[]
 for i,q in enumerate(a):
  if not np.isfinite(q).all():continue
  original=(float(q[1])*1e6,float(q[2])*1e6,float(q[3])*1e6,int(q[4]),base_mad,i);out['base'].append(original)
  x,y,z,X,Y,Z=bb[i];cands=[]
  if q[4]>=50 and ((Z-z)*DZ>=2. or max(X-x,Y-y)*DX>=.8):cands=split_candidates(vol,lab,i,bb[i],med,sig,DX,DZ)
  for name,conf in configs.items():
   chosen=choose(cands,conf)
   if chosen is None:out[name].append(original);continue
   k,ch=chosen;out[name].extend((float(q[0]),float(q[1]),float(q[2]),n,k,i) for q,n,p in ch);events.append(dict(config=name,parent=i,level=k,nchildren=len(ch),parent_x=original[0],parent_y=original[1],parent_z=original[2],parent_voxels=original[3]))
 return out,events

