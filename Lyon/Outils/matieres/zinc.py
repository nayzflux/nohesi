"""Build or verify the local original galvanized material using Node and FFmpeg."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import zipfile
import cv2

sys.path.insert(0,str(Path(__file__).resolve().parent))
from preparer import build
from sources import SOURCE, write, sha, validate

CODE = Path(__file__).with_suffix('.mjs')
MASTER = SOURCE/"Zinc10_2K-PNG.zip"
META = MASTER.with_suffix(".json")
COUNT = 2048**2

def png(raw,fmt):
    return subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-f','rawvideo',
        '-pix_fmt',fmt,'-s','2048x2048','-i','pipe:0','-frames:v','1','-c:v','png',
        '-threads','2','-f','image2pipe','pipe:1'],input=raw,capture_output=True,check=True,timeout=60).stdout

def generate():
    data = subprocess.run(['node',str(CODE)],stdout=subprocess.PIPE,check=True,timeout=180).stdout
    if len(data)!=COUNT*16:
        raise ValueError(f"Bad byte count {len(data)}")
    part=MASTER.with_suffix('.zip.part')
    with zipfile.ZipFile(part,'w') as archive:
        for name,fmt,start,end in (('Color','rgb24',0,3),('Roughness','gray',3,4),
                                ('NormalDX','rgb48be',4,10),('NormalGL','rgb48be',10,16)):
            source=png(data[COUNT*start:COUNT*end],fmt)
            archive.writestr(zipfile.ZipInfo(f'Zinc10_2K_{name}.png'),source)
    desc=dict(id="Zinc10",source="Outils/matieres/zinc.mjs",bytes=part.stat().st_size,
              width_cm=64,height_cm=64,scale_source="designed",resolution="2K",
              technique="original-procedural",generator_sha256=sha(CODE),
              license="project-original",license_source=None,
              reference="https://www.galvinfo.com/wp-content/uploads/sites/8/2017/05/GalvInfoNote_2_6.pdf")
    desc['sha256']=validate(part,desc)
    part.replace(MASTER)
    write(META,desc)
    return desc

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true",help="Validate files offline, without rebuilding.")
    args=parser.parse_args()
    cv2.setNumThreads(2)
    if args.verify:
        desc=json.loads(META.read_bytes())
        if desc['generator_sha256']!=sha(CODE):
            raise ValueError("Generator changed")
    else:
        SOURCE.mkdir(parents=True,exist_ok=True)
        desc=generate()
    result=build("zinc",desc,args.verify)
    print("zinc",result["srgb"],result["roughness_mean"],result["quality"])

if __name__=="__main__":
    main()
