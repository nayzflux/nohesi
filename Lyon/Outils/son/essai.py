"""Banc C++20 audio hors Unreal. Lancer avec Python et numpy."""
import argparse
import os
from pathlib import Path
import subprocess
import shutil
import wave
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / 'Cache/son'
BENCH = ROOT / 'Outils/son/essai.cpp'
HZ = 48000
PHYS = ROOT / 'Jeu/Source/Rives/Dynamique.cpp'


def compiler(source, conduite):
    cible = ART / ('essai.exe' if os.name == 'nt' else 'essai')
    if os.name == 'nt':
        recherche = Path(os.environ["ProgramFiles(x86)"]) / 'Microsoft Visual Studio/Installer/vswhere.exe'
        installation = subprocess.check_output(
            [recherche, '-latest', '-products', '*', '-requires', 'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
             '-property', 'installationPath'], text=True).strip()
        cfg = Path(installation) / 'VC/Auxiliary/Build/vcvars64.bat'
        assert cfg.is_file(), cfg
        # Ne conserve les variables de compilation que pour ce sous-processus.
        env = subprocess.check_output(f'call "{cfg}" >nul && set', shell=True)
        vc = dict(line.split('=', 1) for line in env.decode('mbcs', errors='replace').splitlines() if '=' in line and not line.startswith('='))
        cmd = [shutil.which("cl.exe", path=vc.get("Path", vc.get("PATH"))), '/nologo', '/W4', '/WX', '/utf-8',
               '/EHsc', '/O2', '/fp:precise', '/std:c++20', '/I' + str(source), '/Fe' + str(cible)]
        if conduite:
            cmd.extend(['/DLYON_SON_PHYSIQUE', '/I' + str(PHYS.parent)])
        cmd.append(str(BENCH))
        if conduite:
            cmd.append(str(PHYS))
        subprocess.run(cmd, check=True, cwd=ART, env=vc)
    else:
        subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O3',
                        '-pthread', '-I' + str(source), str(BENCH), '-o', str(cible)] +
                       (['-DLYON_SON_PHYSIQUE', '-I' + str(PHYS.parent), str(PHYS)] if conduite else []),
                       check=True, cwd=ART)
    return cible


def rejouer(cible, trace, fps=None, reference=None):
    """Produit une durée audio arrondie sur le temps cumulé, jamais image par image."""
    champs = 'dt,rpm,charge,vitesse,rapport,glisse,humide,fleuve,trafic,cockpit,klaxon,tunnel,impact'
    with trace.open('r', encoding='utf-8-sig') as f:
        premiere = f.readline().strip().lower().replace(' ', '')
        if premiere != champs:
            f.seek(0)
        lignes = np.loadtxt(f, delimiter=',', ndmin=2)
    if lignes.shape[0] == 0 or lignes.shape[1] != 13 or not np.isfinite(lignes).all():
        raise ValueError(f'Trace invalide. Colonnes attendues {champs}')
    if fps is not None:
        if not np.isfinite(fps) or not 1 <= fps <= 1000:
            raise ValueError('Cadence attendue entre 1 et 1 000 images par seconde')
        lignes[:, 0] = 1.0 / fps
    if np.any((lignes[:, 0] <= 0.) | (lignes[:, 0] > 10.)):
        raise ValueError('Durées attendues dans ]0, 10] secondes ou utiliser --fps')
    if np.any((lignes[:, 4] < -1) | (lignes[:, 4] > 99) | (lignes[:, 4] % 1 != 0)):
        raise ValueError('Rapport hors plage')
    if np.any(np.abs(lignes[:, 1:]) > 1.e6):
        raise ValueError('Grandeur hors échelle')
    instants = np.rint(HZ * np.cumsum(lignes[:, 0], dtype=np.float64)).astype(np.int64)
    nombre = int(instants[-1])
    if nombre >= (2**32-44)//4:
        raise ValueError('La trace dépasse la capacité du format WAV standard')
    lignes[:, 0] = np.diff(instants, prepend=0)
    if np.any(lignes[:, 0] < 1):
        raise ValueError('Chaque image doit durer au moins une période audio')
    lignes.astype('<f4').tofile(ART / 'rejeu.bin')
    subprocess.run([str(cible), '--rejeu'], cwd=ART, check=True)
    raw = ART / 'rejeu.f32'
    if raw.stat().st_size != nombre * 8:
        raise RuntimeError('Le rendu et la durée cumulée divergent')
    resultat = ART / 'rejeu.wav'
    with raw.open('rb') as entree, wave.open(str(resultat), 'wb') as f:
        f.setparams((2, 2, HZ, nombre, 'NONE', 'not compressed'))
        for _ in range(0, nombre, HZ):
            bloc = np.fromfile(entree, dtype='<f4', count=2*HZ)
            if not np.isfinite(bloc).all() or np.max(np.abs(bloc)) > .856:
                raise RuntimeError('Le signal de rejeu a dépassé la réserve de crête')
            f.writeframesraw(np.rint(bloc * 32767).astype('<i2').tobytes())
    if reference is not None:
        if resultat.read_bytes() != reference.read_bytes():
            raise AssertionError('Écart entre le signal de conduite et celui reconstruit par télémétrie')
        print('Rejeu de conduite identique échantillon par échantillon')
    print(f'{len(lignes)} images, {nombre} trames stéréo, {nombre/HZ:.6f} s', resultat)


def db(amplitude):
    return float(20 * np.log10(max(amplitude, 1.e-10)))


def rms(x):
    return np.sqrt(np.mean(np.square(x.astype(np.float64))))


def observe(nom):
    son = np.fromfile(ART / (nom + '.f32'), dtype='<f4').reshape(-1, 2)
    assert son.shape == (30 * HZ, 2) and np.isfinite(son).all()
    pic, fond = db(np.abs(son).max()), db(rms(son))
    biais = db(np.abs(son.mean(axis=0)).max())
    print(f'{nom:>11s}   crête {pic:5.1f} dBFS   RMS {fond:5.1f} dBFS   moyenne {biais:5.1f} dBFS')
    assert pic < -1.3 and -40 < fond < -4 and biais < -68
    if nom in ('trajet', 'conduite'):
        with wave.open(str(ART / (nom + '.wav')), 'wb') as f:
            f.setparams((2, 2, HZ, len(son), 'NONE', 'not compressed'))
            f.writeframes(np.rint(son * 32767).astype('<i2').tobytes())
    if nom == 'trajet':
        indices = [(.3, 1.8), (2.8, 4.65), (8.5, 10.96), (12.7, 14.6), (15.2, 16.25),
                   (16.4, 16.61), (19.5, 20), (20.6, 21.3), (23.19, 23.45), (26.5, 27.3)]
        print('  RMS des situations, dBFS', [round(db(rms(son[int(a*HZ):int(b*HZ)])), 1) for a, b in indices])
    if nom == 'regimes':
        for i, regime in enumerate((800, 1600, 2800, 4200, 6400)):
            segments = [son[(i*6 + k)*HZ:(i*6 + k + 2)*HZ].mean(axis=1) for k in (1, 4)]
            exterieur, interieur = segments
            spectres = [abs(np.fft.rfft(x * np.hanning(len(x)))) for x in segments]
            freqs = np.fft.rfftfreq(len(exterieur), 1/HZ)
            # La fondamentale du V6 à quatre temps comporte trois combustions par tour.
            feu = regime / 20
            bande = np.abs(freqs - feu) < feu * .04
            voisinage = freqs[bande][np.argmax(spectres[0][bande])]
            niveau = db(max(spectres[0][bande]) / max(spectres[0]))
            haut = freqs > 3200
            delta = db(rms(spectres[1][haut]) / rms(spectres[0][haut]))
            print(f'  {regime:4d} tr/min   feu {voisinage:6.1f}/{feu:.1f} Hz   relatif {niveau:5.1f} dB'
                  f'   habitacle {db(rms(interieur)/rms(exterieur)):5.1f} dB, au-dessus de 3,2 kHz {delta:5.1f} dB')
            assert abs(voisinage/feu - 1) < .02 and niveau > -18
            assert -13 < db(rms(interieur)/rms(exterieur)) < -1 and delta < -8
    if nom == 'couches':
        tranches = [son[(i*3+1)*HZ:(i*3+3)*HZ] for i in range(10)]
        niveaux = [round(db(rms(x)), 1) for x in tranches]
        print('  sec, pluie, tunnel, glisse, Rhône, glisse mouillée, klaxon, trafic, habitacle, choc', niveaux)
        assert niveaux[1] > niveaux[0] and niveaux[3] > niveaux[5] > niveaux[0] and niveaux[8] < niveaux[0]
        assert niveaux[6] > niveaux[0] and niveaux[9] > niveaux[0]
    return son


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, default=ROOT / 'Jeu/Source/Rives')
    p.add_argument('--mesure-seule', action='store_true')
    p.add_argument('--conduite', action='store_true', help='Ajoute le test intégré avec Dynamique.cpp')
    p.add_argument('--trace', type=Path, help='Rejoue une télémétrie CSV dans Cache/son/rejeu.wav')
    p.add_argument('--fps', type=float, help='Une ligne de trace par image à cette cadence, remplace dt')
    args = p.parse_args()
    if args.fps is not None and not args.trace:
        p.error('--fps nécessite --trace')
    if args.trace and (args.mesure_seule or args.conduite):
        p.error('Le rejeu et les essais automatisés sont deux opérations distinctes')
    ART.mkdir(exist_ok=True, parents=True)
    if not args.mesure_seule:
        exe = compiler(args.source.resolve(), args.conduite)
        if args.trace:
            rejouer(exe, args.trace.resolve(), args.fps)
            raise SystemExit(0)
        subprocess.run([str(exe)], check=True, cwd=ART, timeout=90)
    for test in ('trajet', 'regimes', 'saturation', 'couches'):
        observe(test)
    if args.conduite:
        observe('conduite')
        if not args.mesure_seule:
            rejouer(exe, ART / 'conduite.csv', reference=ART / 'conduite.wav')
    print('Contrôles réussis, écoute locale', ART / 'trajet.wav')

