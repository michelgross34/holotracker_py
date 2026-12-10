"""Apply local optical maxima, retaining original transverse coordinates for existing measurements."""
from pathlib import Path
import argparse,numpy as np,pandas as pd
C=['x','y','z']
def repair(d,peaks,zmax=15.,norm='mean'):
 out=d.copy();events=[];nextid=int(out.det_id.max())+1
 a=peaks[(peaks.norm==norm)&(peaks.window==5)&peaks.global_max].copy()
 for (tid,f),g in a.groupby(['trajectory','frame']):
  g=g.set_index('method');p=g.loc['arith'];z=float(p.z);x=p[C].to_numpy(float);zalt=g.loc[['ten','var','lap'],'z'].to_numpy(float)
  if np.max(np.abs(zalt-z))>1.3 or z<=.1 or z>=zmax-.1:continue
  cur=out[(out.trajectory==tid)&(out.frame==f)];other=out[(out.trajectory!=tid)&(out.frame==f)];track=out[out.trajectory==tid].sort_values('frame');
  if len(other) and np.min(np.linalg.norm(other[C].to_numpy()-x,axis=1))<2.:continue
  if len(cur):
   orig=cur.iloc[0];delta=z-orig.z
   # Accept major axial deviations only near the camera, with agreement between independent metrics.
   if abs(delta)<.8 or abs(delta)>5:continue
   x[:2]=orig[C[:2]].to_numpy(float)
  else:
   if abs(z-p.prior_z)>4. or np.linalg.norm(x[:2]-p[['prior_x','prior_y']].to_numpy(float))>.65:continue
  prev=track[track.frame<f].tail(1);nxt=track[track.frame>f].head(1);ok=True
  for h in [prev,nxt]:
   if len(h) and np.linalg.norm(h[C].iloc[0].to_numpy(float)-x)>2.8*abs(int(h.frame.iloc[0])-f)+.6:ok=False
  if not ok:continue
  row=dict(frame=f,trajectory=tid,det_id=nextid,source='refocus5_arith',estimated=False,arith_id=-1,accord_id=-1,**dict(zip(C,x)));nextid+=1
  if len(cur):out=out.drop(cur.index)
  out=pd.concat([out,pd.DataFrame([row])],ignore_index=True);events.append(dict(trajectory=tid,frame=f,action='replace' if len(cur) else 'add',prior_z=float(p.prior_z),new_z=z))
 assert out.det_id.is_unique and not out.duplicated(['trajectory','frame']).any()
 return out.sort_values(['trajectory','frame']),pd.DataFrame(events)
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--tracks',required=True);ap.add_argument('--peaks',required=True);ap.add_argument('--out',required=True);a=ap.parse_args();o=Path(a.out);o.mkdir(exist_ok=True,parents=True);q,e=repair(pd.read_csv(a.tracks),pd.read_csv(a.peaks));q.to_csv(o/'tracks.csv',index=False);e.to_csv(o/'events.csv',index=False);print(e.to_string(index=False))
