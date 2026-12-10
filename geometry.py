"""Shared acquisition geometry, in micrometres."""
import math,re,hashlib
from pathlib import Path

def mean_mode(value):
    return {'division':'divide','subtraction':'subtract','substract':'subtract'}.get(value,value)

def add_geometry(ap):
    ap.add_argument('--nx',type=int,default=1024,help='Image width in pixels (default 1024)')
    ap.add_argument('--ny',type=int,default=1024,help='Image height in pixels (default 1024)')
    ap.add_argument('--dx',type=float,default=.175,help='XY pixel pitch in um (default 0.175)')
    ap.add_argument('--dz',type=float,default=.5,help='Z reconstruction step in um (default 0.5)')
    ap.add_argument('--nz',type=int,default=200,help='Number of Z planes (default 200)')

    group=ap.add_mutually_exclusive_group()
    group.add_argument('--remove-mean',dest='remove_mean',action='store_true',help='Remove temporal mean (default on)')
    group.add_argument('--no-remove-mean',dest='remove_mean',action='store_false',help='Disable temporal mean removal')
    ap.set_defaults(remove_mean=True)
    ap.add_argument('--mean-mode',type=mean_mode,choices=['divide','subtract'],default='divide',help='Method used with --remove-mean')
    ap.add_argument('--high-pass','--radius-off',dest='high_pass',type=float,default=15.,help='Reject central FFT radius in bins (0 disables)')
    ap.add_argument('--low-pass',type=float,default=0.,help='Outer FFT radius in bins (0 disables)')
    ap.add_argument('--na',type=float,default=1.33,help='Reconstruction numerical aperture (default 1.33; propagating waves)')

def validate(ap,a):
    if min(a.nx,a.ny)<64 or a.nz<25 or not all(math.isfinite(x) and x>0 for x in (a.dx,a.dz)):
        ap.error('nx,ny >= 64; nz >= 25; dx,dz positive and finite')
    if a.nx*a.ny*a.nz>=2**31:
        ap.error('Volume exceeds 32-bit CUDA indexing')
    if not all(math.isfinite(x) for x in (a.high_pass,a.low_pass,a.na)) or min(a.high_pass,a.low_pass)<0 or not 0<a.na<=1.33 or (a.low_pass and a.low_pass<=a.high_pass):ap.error('Require nonnegative FFT radii, low-pass=0 or > high-pass, 0 < NA <= 1.33')
    if hasattr(a,'mad') and not 1<=a.mad<=100:ap.error('mad must be in [1,100]')

def arguments(a):
    return ['--nx',a.nx,'--ny',a.ny,'--dx',a.dx,'--dz',a.dz,'--nz',a.nz,'--high-pass',a.high_pass,'--low-pass',a.low_pass,'--na',a.na,'--mean-mode',a.mean_mode]+(['--remove-mean'] if a.remove_mean else ['--no-remove-mean'])

def bounds(a):return (a.nx*a.dx,a.ny*a.dx,a.nz*a.dz)

def spectral_grid(cp,nx,ny,dx,high_pass=15.,low_pass=0.,na=1.33):
    fx=cp.fft.fftfreq(nx,dx).astype(cp.float32);fy=cp.fft.fftfreq(ny,dx).astype(cp.float32)
    r2=fy[:,None]**2+fx[None,:]**2
    r=cp.sqrt(r2)*nx*dx if nx==ny else cp.sqrt((fy[:,None]*ny*dx)**2+(fx[None,:]*nx*dx)**2)
    lam=.66/1.33;phase=(2*cp.pi/lam)*cp.sqrt(cp.maximum(1-lam*lam*r2,0));mask=(r>=high_pass)&(lam*lam*r2<1)
    if low_pass:mask &= r<=low_pass
    if na<1.33:mask &= r2<=(na/.66)**2
    if not bool(mask.any()):raise ValueError('Empty Fourier passband: adjust filter radii/NA')
    return phase,mask


def bmp_paths(folder):
    """Natural filename order, zero-based frame number independent of filename."""
    def key(p):return tuple((0,int(x)) if x.isdigit() else (1,x.casefold()) for x in re.split(r'(\d+)',p.name))+( (2,p.name), )
    files=sorted((p for p in Path(folder).iterdir() if p.is_file() and p.suffix.lower()=='.bmp'),key=key)
    if not files:raise ValueError(f'No BMP files directly in {folder}')
    return files

def film_info(paths):
    return [{'frame':i,'filename':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for i,p in enumerate(paths)]

def norm_name(a):return ('mean' if a.mean_mode=='divide' else 'subtract') if a.remove_mean else 'raw'

def temporal_background(paths,a):
    import numpy as np
    from PIL import Image
    if not a.remove_mean:return None
    acc=np.zeros((a.ny,a.nx),np.float64)
    for path in paths:
        with Image.open(path) as im:acc+=np.asarray(im,dtype=np.float32)
    bg=(acc/len(paths)).astype(np.float32)
    if not np.isfinite(bg).all() or (a.mean_mode=='divide' and np.any(bg<=0)):raise ValueError('Invalid temporal mean for chosen cleaning method')
    return bg

def clean_hologram(raw,bg,a):
    if not a.remove_mean:return raw
    if a.mean_mode=='divide':return raw/bg
    h=raw-bg;return h-h.min()

def optical_settings(a):return dict(high_pass=a.high_pass,low_pass=a.low_pass,na=a.na,normalization=norm_name(a))
