"""Transfert local des ressources UE et du territoire, sans les caches de travail."""
import argparse
import hashlib
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CONTENU = ROOT / 'Jeu/Content'
ARCHIVE = ROOT / 'Cache/Transfert/Lyon-Contenu.zip'

def fichiers():
    for nom in ('Rives', 'Territoire'):
        base = CONTENU / nom
        if not base.is_dir() or base.is_junction() or base.is_symlink():
            raise SystemExit(f'Dossier local attendu dans {base}')
        for p in sorted(base.rglob('*')):
            if p.is_symlink() or p.is_junction() or not p.resolve().is_relative_to(base.resolve()):
                raise SystemExit(f'Lien externe refusé dans le contenu → {p}')
            if p.is_file():
                yield p, p.relative_to(ROOT).as_posix()

def verifier(archive):
    with zipfile.ZipFile(archive) as z:
        noms = set(z.namelist())
        assert len(noms) == len(z.infolist())
        for nom in ('Rives/M_Retroviseur.uasset','Territoire/parcours.json','Territoire/plan.pln',
                    'Territoire/guidage.nav','Territoire/communes.json','Territoire/berline.json'):
            if 'Jeu/Content/'+nom not in noms:
                raise RuntimeError(f'Ressource absente → {nom}')
        erreur = z.testzip()
        if erreur:
            raise RuntimeError(f'Fichier illisible → {erreur}')
        print(f'{len(noms)} fichiers vérifiés, {archive.stat().st_size} octets',flush=True)

def reunir(archive):
    archive.parent.mkdir(parents=True,exist_ok=True)
    provisoire = archive.with_suffix('.partial')
    if archive.exists() or provisoire.exists():
        raise SystemExit('Une archive existe déjà. Choisir un autre nom avec --sortie.')
    taille = 0
    with zipfile.ZipFile(provisoire,'x',allowZip64=True) as z:
        for i,(p,nom) in enumerate(fichiers(),1):
            # Les photographies et les textures importées ont déjà été comprimées.
            brut = '/photo/' in nom or '/Textures/' in nom
            z.write(p,nom,compress_type=zipfile.ZIP_STORED if brut else zipfile.ZIP_DEFLATED,compresslevel=1)
            taille += p.stat().st_size
            if i%5000 == 0:
                print(i, taille, nom, flush=True)
    print('Vérification intégrale',flush=True)
    verifier(provisoire)
    with provisoire.open('rb') as f:
        somme = hashlib.file_digest(f,'sha256').hexdigest()
    provisoire.rename(archive)
    archive.with_suffix('.sha256').write_text(f'{somme}  {archive.name}\n',encoding='ascii')
    print(somme,archive)

if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('--sortie',type=Path,default=ARCHIVE)
    a.add_argument('--verifier',action='store_true')
    args=a.parse_args()
    (verifier if args.verifier else reunir)(args.sortie.resolve())

