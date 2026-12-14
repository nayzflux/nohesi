"""Verify the Tony-Bertrand local frame against the shared 2023 LiDAR.

Run python -B scripts/rhone-pool-survey.py with LYON_LIDAR pointing at the
existing CRAIG archive. No network, derived textures, point dumps or writes.
The measurements are a cross-check on the stylised profiles in src/map.

Sources: Métropole de Lyon / CRAIG, Licence Ouverte 2.0.
https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon
https://www.data.gouv.fr/datasets/orthophotographie-2023-de-la-metropole-de-lyon
Architecture and pool fittings, visual references only:
https://soho-archi.com/projet/centre-nautique-tony-bertrand/
https://www.archives-lyon.fr/pages/piscine_rhone
"""
import math
from lyon_survey import Transformer, laspy, np, raw, to_l93

# Reference at the centre of the canopy. Same local datum as the model.
X, Z, BEARING = 323., 460., .503
C, S = math.cos(BEARING), math.sin(BEARING)
reverse = Transformer.from_crs(2154, 4326, always_xy=True)


def samples():
    corners = [to_l93.transform(4.83365+(X+C*u-S*v)/77800,
                                45.7578-(Z+S*u+C*v)/111140)
               for u in (-32, 27) for v in (-224, 166)]
    east, north = zip(*corners)
    for i in range(math.floor(min(east)/500), math.floor(max(east)/500)+1):
        for j in range(math.floor(min(north)/500), math.floor(max(north)/500)+1):
            name = raw / f'{i*5}-{j*5+5}.laz'
            with laspy.open(name, laz_backend=laspy.LazBackend.Lazrs) as cloud:
                for p in cloud.chunk_iterator(1_000_000):
                    keep = ((p.x > min(east)) & (p.x < max(east)) &
                            (p.y > min(north)) & (p.y < max(north)))
                    if not keep.any():
                        continue
                    lon, lat = reverse.transform(np.asarray(p.x)[keep], np.asarray(p.y)[keep])
                    dx, dz = (lon-4.83365)*77800-X, (45.7578-lat)*111140-Z
                    u, v = C*dx+S*dz, C*dz-S*dx
                    inside = (u > -32) & (u < 27) & (v > -224) & (v < 166)
                    yield np.column_stack((u, v, np.asarray(p.z)[keep]))[inside]


def inspect():
    u, v, h = np.concatenate(list(samples())).T
    print(len(u), 'returns, metres NGF')
    # Quantiles suppress isolated returns at the rim. Take a thin slice
    # through the large circular roof, entirely above the trees on the quay.
    for centre in (-162, -59, 62, 137):
        around = (abs(u) < 11) & (abs(v-centre) < 10)
        crown = around & (h > 193.55) & (h < 194.9)
        a, b = np.percentile(u[crown], [1, 99])
        c, d = np.percentile(v[crown], [1, 99])
        flag = np.percentile(h[around & (h > 196)], 99)
        print('Lantern u=%6.2f v=%7.2f diameter=%5.2f flagstaff=%6.2f' %
              ((a+b)/2, (c+d)/2, (b-a+d-c)/2, flag))
    for y in (-206, -150, -92, 82, 116, 140):
        row = abs(v-y) < 1.5
        deck = np.median(h[row & (u > 12.5) & (u < 14.5)])
        bank = np.percentile(h[row & (u > 21) & (u < 23)], 5)
        print('Profile v=%4d deck=%6.2f bank=%6.2f' % (y, deck, bank))
    roof = (abs(v) < 18) & (u > -10.8) & (u < 8) & (h > 173) & (h < 178)
    slope, intercept = np.polyfit(u[roof], h[roof], 1)
    print('Gallery y=%.2f%+.3f*u' % (intercept, slope))


if __name__ == '__main__':
    inspect()
