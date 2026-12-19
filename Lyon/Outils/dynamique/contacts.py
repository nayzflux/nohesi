"""Vérification géométrique des traces de conduite sur les triangles source.
Lancer avec l'environnement géospatial après le banc MSVC.
"""
from pathlib import Path
import argparse
import json
import numpy as np
import shapely

CACHE = Path(__file__).resolve().parents[2] / "Cache"
SORTIE = CACHE / "dynamique"
TRACES = {
    "Gambetta-Bellecour": CACHE / "voirie/route.json",
    "Guillotiere-Ouest": CACHE / "pont/route_inverse.json",
    "Guillotiere-Est": CACHE / "pont/route.json",
}


def lire(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def triangles():
    lots = {"road": [], "barrier": []}
    for zone in ("voirie", "pont"):
        for fichier in sorted((CACHE / zone / "meshes").glob("*.npz")):
            with np.load(fichier, allow_pickle=False) as m:
                role = str(m["role"])
                if role in lots:
                    lots[role].append(m["vertices"][m["faces"]])
    if not all(lots.values()):
        raise RuntimeError("Maillages de route et de bordures requis.")
    return [np.concatenate(lots[role]).astype(np.float64) for role in ("road", "barrier")]


def aire(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def altitude(sol, index, xy, cote):
    """Intersection verticale avec le triangle routier le plus proche de la cote attendue."""
    i, j = index.query(shapely.points(xy), predicate="intersects")
    a, b, c = sol[j].transpose(1, 0, 2)
    denom = aire(b - a, c - a)
    ok = np.abs(denom) > 1e-10
    i, a, b, c, denom = i[ok], a[ok], b[ok], c[ok], denom[ok]
    q = xy[i] - a[:, :2]
    u = aire(q, c - a) / denom
    v = aire(b - a, q) / denom
    z = a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2])
    ecart = np.abs(z - cote[i])
    ordre = np.argsort(ecart)
    premiers = ordre[np.unique(i[ordre], return_index=True)[1]]
    val = np.full(len(xy), np.nan)
    val[i[premiers]] = z[premiers]
    return val


def premier(points, distances, masque):
    if not masque.any():
        return None
    i = np.flatnonzero(masque)[0]
    return {"station_m": float(distances[i]), "est": float(points[i, 0]), "nord": float(points[i, 1])}


def controler(segments, ligne, auto, contexte, pas):
    sol, arbre, murs, obstacles = contexte
    s0 = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(ligne[:, :2], axis=0), axis=1))]
    stations = np.arange(2.5, min(s0[-1], segments["station_m"][-1]) - 2.5, pas)
    if not len(stations):
        raise RuntimeError("Trajectoire de mesure trop courte.")
    cote = np.interp(stations, s0, ligne[:, 2])
    est, nord, cap = [np.interp(stations, segments["station_m"], segments[c]) for c in ("est", "nord", "cap_rad")]
    xy = np.column_stack((est, nord))
    avant = np.column_stack((np.cos(cap), -np.sin(cap)))
    gauche = np.column_stack((np.sin(cap), np.cos(cap)))
    pivots = [auto["pivots"]["wheel" + p] for p in ("FL", "FR", "RL", "RR")]
    roues = [xy + avant * dx + gauche * dy for dx, dy, _ in pivots]
    cotes = [p + gauche * (signe * 0.5 * auto["wheel_width"]) for p in roues for signe in (-1, 1)]
    lieux = [xy] + roues + cotes
    appuis = altitude(sol, arbre, np.vstack(lieux), np.tile(cote, len(lieux))).reshape(len(lieux), -1)
    z = appuis[:5]
    centre, ag, ad, rg, rd = z
    pente = ((ag + ad) - (rg + rd)) / (2 * auto["wheelbase"])
    devers = ((ad + rd) - (ag + rg)) / (2 * auto["track"])
    torsion = ag + rd - ad - rg
    saut = np.nanmax(np.abs(np.diff(z, axis=1)), axis=0, initial=0.0)
    # Test conservateur par rectangle englobant, puis intervalle vertical.
    longueur = 0.5 * float(auto["length"]) + 0.045
    largeur = 0.5 * float(auto["width"])
    angles = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    cadre = np.stack([xy + avant * (i * longueur) + gauche * (j * largeur) for i, j in angles], axis=1)
    i, j = obstacles.query(shapely.polygons(cadre), predicate="intersects")
    bas, haut = murs[j, :, 2].min(axis=1), murs[j, :, 2].max(axis=1)
    obstacle = np.zeros(len(stations), dtype=bool)
    obstacle[i[(haut > cote[i] + 0.065) & (bas < cote[i] + float(auto["height"]))]] = True
    manquant = np.isnan(appuis).any(axis=0)
    return {
        "stations": len(stations),
        "appuis_roues": int(np.isfinite(z[1:]).sum()),
        "appuis_absents": int(np.isnan(z[1:]).sum()),
        "bords_pneus": int(np.isfinite(appuis[5:]).sum()),
        "bords_absents": int(np.isnan(appuis[5:]).sum()),
        "centres_absents": int(np.isnan(centre).sum()),
        "obstacles_potentiels": int(obstacle.sum()),
        "premier_manque": premier(xy, stations, manquant),
        "premier_obstacle": premier(xy, stations, obstacle),
        "ecart_z_centre_max_m": float(np.nanmax(np.abs(centre - cote))),
        "saut_max_m": float(saut.max()),
        "saut_station_m": float(stations[saut.argmax()]),
        "pente_max_pct": float(np.nanmax(np.abs(pente)) * 100),
        "devers_max_pct": float(np.nanmax(np.abs(devers)) * 100),
        "torsion_max_m": float(np.nanmax(np.abs(torsion))),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pas", type=float, default=0.20, help="Distance entre stations en mètres")
    parser.add_argument("--strict", action="store_true", help="Signaler par code de retour les écarts détectés")
    options = parser.parse_args()
    if not 0.05 <= options.pas <= 1.0:
        parser.error("Le pas doit être compris entre 0,05 et 1 m.")
    auto = lire(CACHE / "auto/auto.json")
    traces = np.genfromtxt(SORTIE / "trajectoires.csv", delimiter=",", names=True, dtype=None, encoding="utf-8-sig")
    sol, murs = triangles()
    index = shapely.STRtree(shapely.polygons(sol[:, :, :2]))
    obstacles = shapely.STRtree(shapely.convex_hull(shapely.polygons(murs[:, :, :2])))
    resultats = []
    for nom, fichier in TRACES.items():
        for humide in (0, 1):
            segments = traces[(traces["route"] == nom) & (traces["humide"] == humide)]
            if not len(segments):
                continue
            bilan = controler(segments, np.asarray(lire(fichier)), auto, (sol, index, murs, obstacles), options.pas)
            print(nom, humide, bilan)
            resultats.append(dict(route=nom, humide=humide, **bilan))
    if not resultats:
        raise RuntimeError("Aucune trajectoire compatible.")
    ok = all(not (r["appuis_absents"] or r["bords_absents"] or r["centres_absents"] or r["obstacles_potentiels"])
             and r["ecart_z_centre_max_m"] < 0.025 and r["saut_max_m"] < 0.015 + 0.08 * options.pas
             for r in resultats)
    compte_rendu = dict(pas_m=options.pas, succes=ok, parcours=resultats)
    (SORTIE / "contacts.json").write_text(json.dumps(compte_rendu, indent=2, allow_nan=False), encoding="utf-8")
    if options.strict and not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
