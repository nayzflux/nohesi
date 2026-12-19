"""Rejoue le lot sans dalles, WFS, accès réseau ou chemins de machine enregistrés."""
from pathlib import Path
import tempfile,sys,subprocess,shutil,json
import numpy as np
from acquire import CACHE,ROOT

def test():
    source=ROOT/'Outils/pont'
    with tempfile.TemporaryDirectory(prefix='verification-',dir=CACHE) as sandbox:
        base=Path(sandbox).resolve()
        assert base.parent==CACHE.resolve() and base.name.startswith('verification-')
        copy=base/'Outils/pont'
        copy.mkdir(parents=True)
        for file in source.iterdir():
            if file.suffix in ('.py','.json'):shutil.copyfile(file,copy/file.name)
        for name in ['build.py','audit.py']:
            result=subprocess.run([sys.executable,'-B',str(copy/name)],cwd=base,capture_output=True)
            if result.returncode:
                raise RuntimeError(result.stderr.decode(errors='replace')[-1600:])
        generated=base/'Cache/pont'
        def list_meshes(root):
            return sorted(path.name for path in (root/'meshes').glob('guillotiere*.npz'))
        names=list_meshes(CACHE)
        assert names==list_meshes(generated) and len(names)==9
        for name in names:
            ref=CACHE/'meshes'/name
            output=generated/'meshes'/name
            with np.load(ref,allow_pickle=False) as a, np.load(output,allow_pickle=False) as b:
                assert a.files==b.files
                for field in a.files:
                    assert a[field].dtype==b[field].dtype
                    assert np.array_equal(a[field],b[field]),(name,field)
        files=['route.json','route_inverse.json','raccords.json','luminaires.json','masque.geojson','bilan.json']
        for name in files:
            assert json.loads((CACHE/name).read_bytes())==json.loads((generated/name).read_bytes()),name
        print('Reproduction exacte sans dalles ni WFS.',len(names),'maillages et',len(files),'fichiers auxiliaires.')
    assert not base.exists()
if __name__=='__main__':test()

