"""Build the portable texture cache from local ambientCG archives. No network."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import sys
import subprocess
import zipfile
import cv2
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sources import SOURCE, CACHE, MANIFEST, CHOICES, EXTRA, HD, write, validate

TITLES={
 "asphalt":"Enrobé granuleux", "concrete":"Béton brut", "stone":"Calcaire blond appareillé",
 "metal":"Fer mat", "brick":"Brique rouge", "wood":"Bois veiné", "roof":"Terre cuite patinée",
 "bark":"Écorce rugueuse", "grass":"Gazon urbain", "earth":"Sol de berge",
 "ardoise":"Ardoise à pureau droit", "zinc":"Acier galvanisé", "paving":"Pavés en arcs", "smoothroad":"Enrobé lisse", "planebark":"Écorce claire lisse",
}
# Indicative, for the sources without a publisher measurement.
FALLBACK={"ardoise":1.44, "metal":1.0, "planebark":0.85}
NORMAL_STRENGTH={
 "ardoise":.65, "zinc":1.0, "asphalt":.46, "concrete":.70, "stone":1., "metal":.72, "brick":.85, "wood":.75,
 "roof":1., "bark":.90, "grass":.74, "earth":.81, "paving":.92, "smoothroad":.62, "planebark":.8
}
FILES=('color.jpg','normal.png','roughness.png')

def hash_bytes(blob):
    return hashlib.sha256(blob).hexdigest()

def array(blob):
    a=cv2.imdecode(np.frombuffer(blob,np.uint8),cv2.IMREAD_UNCHANGED)
    if a is None:
        raise ValueError("Unreadable map")
    if a.ndim==2:
        return a
    return cv2.cvtColor(a,cv2.COLOR_BGRA2RGB if a.shape[2]==4 else cv2.COLOR_BGR2RGB)

def convert(png, normal):
    if normal:
        args=['-vf','format=gbrp16le,zscale=dither=ordered,format=gbrp,format=rgb24','-c:v','png']
    else:
        args=['-vf','format=gbrp,zscale=matrix=470bg:range=full:dither=ordered,format=yuvj444p',
              '-c:v','mjpeg','-q:v','1']
    return subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-filter_threads','2',
            '-i','pipe:0','-frames:v','1',*args,'-threads','2','-f','image2pipe','pipe:1'],
            input=png,capture_output=True,check=True,timeout=90).stdout

def scalar(v):
    return round(float(v),6)

def means(x):
    return [scalar(v) for v in x.mean(axis=(0,1), dtype=np.float64)]

def continuity(data):
    # Compare edge transition and a spread of ordinary adjacent texels.
    # A perfect periodic texture need not have identical pixels along its edges.
    values=[]
    for a in (data,data.swapaxes(0,1)):
        edge=np.abs(a[0].astype(np.float32)-a[-1]).mean()
        interior=np.abs(a[1::8].astype(np.float32)-a[::8]).mean()
        values.append(scalar(edge/max(interior,.01)))
    return values

def read_map(zfile, label):
    keys=[key for key in zfile.namelist() if key.endswith('_'+label+'.png')]
    if len(keys)!=1 or zfile.getinfo(keys[0]).file_size>160_000_000:
        raise ValueError(f"Bad {label}")
    return zfile.read(keys[0])

def inspect(maps,zfile,side):
    color,norm,rough=[array(x) for x in maps]
    if color.shape!=(side,side,3) or norm.shape!=color.shape or rough.shape!=color.shape[:2]:
        raise ValueError((color.shape,norm.shape,rough.shape))
    if any(v.dtype!=np.uint8 for v in (color,norm,rough)):
        raise ValueError("Expected 8 bit cache")
    # IEC 61966-2-1. Avoid evaluating the power function per texel.
    lut=np.linspace(0,1,256,dtype=np.float32)
    lut=np.where(lut<=.04045,lut/12.92,((lut+.055)/1.055)**2.4)
    average=means(color)
    linear=means(lut[color])
    length=np.linalg.norm(norm.astype(np.float32)/127.5-1,axis=2)
    dx=array(read_map(zfile,"NormalDX"))
    gl=array(read_map(zfile,"NormalGL"))
    if dx.dtype != np.uint16 or gl.dtype != np.uint16:
        raise ValueError("Expected 16-bit normals")
    dx_error=scalar(np.max(np.abs(norm.astype(np.float32)-dx.astype(np.float32)/257)))
    gl_error=scalar(np.mean(np.abs(dx[:,:,1].astype(np.float32)+gl[:,:,1]-65535))/257)
    if dx_error>1.01 or gl_error>.30:
        raise ValueError(f"Normal mismatch {dx_error} {gl_error}")
    del dx,gl
    original=array(read_map(zfile,'Color'))
    error=(color.astype(np.float32)-original)
    error_mae=scalar(np.mean(np.abs(error)))
    if error_mae > 4.5:
        raise ValueError(f"Unexpected JPEG color drift {error_mae}")
    normal_z=float(np.mean(norm[:,:,2]))
    if normal_z<140 or min(linear)<.0001:
        raise ValueError("Unexpected color or normal range")
    return dict(srgb=[int(round(x)) for x in average],
                srgb_mean=average, linear=linear, roughness_mean=scalar(rough.mean()/255),
                quality=dict(
                    srgb_mae=error_mae,
                    normal_dx_max_error_8bit=dx_error,
                    normal_gl_green_mae_8bit=gl_error,
                    normal_unit_mae=scalar(np.mean(np.abs(length-1.0))),
                    seam_to_interior_yx={n:continuity(a) for n,a in zip(FILES,(color,norm,rough))},
                ))

def build(key, desc, verify=False):
    base=key.removesuffix('4k')
    folder=CACHE/key
    zip_path=SOURCE/(desc["id"]+"_"+desc["resolution"]+"-PNG.zip")
    validate(zip_path,desc)
    if not desc.get('sha256'):
        raise ValueError("Manifest is not locked")
    width=desc["width_cm"]
    if width and width!=desc["height_cm"]:
        raise ValueError(f"Non-square texture {key}")
    scale=width/100 if width else FALLBACK[base]
    side=int(desc['resolution'][0])*1024
    with zipfile.ZipFile(zip_path) as zfile:
        if verify:
            data=[(folder/k).read_bytes() for k in FILES]
        else:
            data=[convert(read_map(zfile,"Color"),False),convert(read_map(zfile,"NormalDX"),True),read_map(zfile,"Roughness")]
        if data[2]!=read_map(zfile,"Roughness"):
            raise ValueError("Modified roughness map")
        stats=inspect(data,zfile,side)
    result=dict(name=key,title=TITLES[base],scale=scale,
        scale_source=desc.get("scale_source","ambientCG" if width else "estimated"),
        resolution=side,normal_strength=NORMAL_STRENGTH[base],
        normal_convention="DirectX", roughness_space="linear", color_space="sRGB",
        source=desc["source"], asset=desc["id"], acquisition=desc["technique"],
        license=desc["license"], license_url=desc["license_source"], archive_sha256=desc['sha256'],
        sha256={k:hash_bytes(v) for k,v in zip(FILES,data)},**stats)
    if verify:
        cached=json.loads((folder/"meta.json").read_bytes())
        for field in ("sha256","scale","scale_source","resolution","normal_convention","srgb","asset","archive_sha256", "license", "license_url", "source", "acquisition", "normal_strength", "roughness_space", "color_space"):
            if result[field]!=cached[field]:
                raise ValueError(f"Cache changed {key} {field}")
        for field in ("linear","roughness_mean"):
            if not np.allclose(result[field],cached[field],atol=2e-6):
                raise ValueError(f"Statistics changed {key} {field}")
    else:
        folder.mkdir(parents=True,exist_ok=True)
        for k,v in zip(FILES,data):
            part=folder/(k+'.part')
            part.write_bytes(v)
            part.replace(folder/k)
        write(folder/'meta.json',result)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true",help="Validate cache without rewriting it.")
    parser.add_argument("--extras",action="store_true",help="Include the four complementary surfaces.")
    parser.add_argument("--hd",action="store_true",help="Include the 4096 px road and slate textures.")
    parser.add_argument("--only",nargs="+",choices=tuple(CHOICES)+tuple(EXTRA)+tuple(HD))
    args=parser.parse_args()
    if not args.verify and not shutil.which("ffmpeg"):
        raise SystemExit("Install FFmpeg with zscale support.")
    cv2.setNumThreads(2)
    manifest=json.loads(MANIFEST.read_bytes())
    selection=args.only or [*CHOICES,*(EXTRA if args.extras else {}),*(HD if args.hd else {})]
    failed=[]
    for key in selection:
        try:
            stats=build(key,manifest[key],args.verify)
            print(key,stats["srgb"],stats["linear"],stats["roughness_mean"],stats['quality']['seam_to_interior_yx'],flush=True)
        except Exception as exc:
            print(key,repr(exc),(getattr(exc,'stderr',None) or b'')[:250],flush=True)
            failed.append(key)
    if failed:
        raise SystemExit('Failed '+', '.join(failed))

if __name__=='__main__':
    main()
