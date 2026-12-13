"""Pack the facade survey into src/map/facades.js.

One deflated binary record per tile (read by src/survey.js):
  u16 models, u16 footprints
  models:     u16 id,  u16 walls, roof, flags, storey, window width, window height, era
  footprints: u24 key, u16 walls, roof, flags, storey, window width, window height, era
  then ten planes of one byte per wall: bays, bay pitch, first bay, lowest
  sill, storeys, render colour, ground floor / provenance, own storey height,
  measured window width and height (zero uses the building median).
Render and roof colours are indices into two palettes shared by the city.
"""
import base64
import json
import math
import pickle
import sys
import zlib
from collections import Counter

import cv2
import numpy as np
from scipy.spatial import cKDTree

from facade_common import ROOT, WORK
from facade_detect import lab_to_rgb

NONE = 255


def azimuth(wall):
    dx, dz = wall['direction']
    return math.atan2(-dz * wall['facing'], -dx * wall['facing'])


def render(colour, wall, light):
    """Albedo of a render from its photographed colour: walls in the shade are
    lifted by the average loss measured for their orientation, then the range
    is brought to the bright, slightly saturated tones of the game."""
    l, a, b = (float(v) for v in colour)
    shade, cast = light(azimuth(wall))
    l += shade
    b += cast
    l = 60 + (l - 48) * 0.62 if l < 80 else 79.84 + (l - 80) * 0.75
    # The survey is hazy and cool: warm it slightly and deepen the tints.
    return np.array([min(max(l, 56), 94), a * 1.5 + 1, b * 1.5 + 5])


def covering(colour):
    l, a, b = (float(v) for v in colour)
    warm = a > 6 and b > 6
    gain = 1.55 if warm else 1.1
    return np.array([min(max(l + (6 if warm else 3), 30), 88), a * gain + (3 if warm else 0), b * gain + (4 if warm else 0)])


def illumination(samples):
    """Mean lightness and yellowness of the seen walls by orientation, as the
    offsets that bring every orientation to the best lit one."""
    angles, colours = samples[:, 0], samples[:, 1:4]
    basis = np.stack([np.ones_like(angles), np.cos(angles), np.sin(angles)], axis=1)
    fit_l = np.linalg.lstsq(basis, colours[:, 0], rcond=None)[0]
    fit_b = np.linalg.lstsq(basis, colours[:, 2], rcond=None)[0]
    top_l = fit_l[0] + math.hypot(fit_l[1], fit_l[2])
    top_b = fit_b[0] + math.hypot(fit_b[1], fit_b[2])
    print('lightness by orientation: mean %.1f, swing %.1f; yellow swing %.1f' % (
        fit_l[0], math.hypot(fit_l[1], fit_l[2]), math.hypot(fit_b[1], fit_b[2])))

    def light(angle):
        vector = np.array([1, math.cos(angle), math.sin(angle)])
        return 0.8 * (top_l - vector @ fit_l), 0.6 * (top_b - vector @ fit_b)
    return light


def palette(colours, size):
    data = np.asarray(colours, np.float32)
    if len(data) > 150000:
        data = data[np.random.default_rng(7).choice(len(data), 150000, replace=False)]
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.2)
    _, _, centres = cv2.kmeans(data, size, None, criteria, 2, cv2.KMEANS_PP_CENTERS)
    return centres


def style_of(common, pitch):
    year = common.get('year', 0)
    ww, wh, storey = common['ww'], common['wh'], common['storey']
    tall = wh / ww >= 1.45
    if pitch and ww / pitch >= 0.72 and wh / storey >= 0.6:
        return 4
    if year >= 1975:
        return 3
    if year >= 1920:
        return 2
    if year > 0 or tall:
        return 1 if storey >= 3.7 and tall else 0
    return 2 if ww < 1.8 else 3


def byte(value, step, low=0.0):
    return int(min(254, max(0, round((value - low) / step))))


def main():
    cv2.setRNGSeed(7)
    tiles = [pickle.loads(p.read_bytes()) for p in sorted((WORK / 'survey').glob('*.pkl'))]
    seen, every, tops = [], [], []
    for tile in tiles:
        for group in ('models', 'footprints'):
            for b in tile[group]:
                if 'roof' in b['common']:
                    tops.append(covering(b['common']['roof']))
                for w in b['walls']:
                    r = w.get('record')
                    if r and r['state'] == 'seen' and r.get('q', 0) >= 0.6:
                        seen.append((azimuth(w), *r['colour']))
    light = illumination(np.array(seen))
    for tile in tiles:
        for group in ('models', 'footprints'):
            for b in tile[group]:
                for w in b['walls']:
                    if w.get('record'):
                        w['record']['render'] = render(w['record']['colour'], w, light)
                        every.append(w['record']['render'])
    renders = palette(every, 255)
    coverings = palette(tops, 64)
    render_index, covering_index = cKDTree(renders), cKDTree(coverings)

    stats = Counter()
    fits = []
    packed = {}
    for tile in tiles:
        head_models, head_footprints, planes = [], [], [[] for _ in range(10)]
        for group in ('models', 'footprints'):
            for b in tile[group]:
                common, walls = b['common'], b['walls']
                records = [w.get('record') for w in walls]
                stats[group] += 1
                stats[group + ' walls'] += len(walls)
                if common.get('photographed'):
                    stats[group + ' photographed'] += 1
                    stats[group + ' photographed walls'] += sum(w['width'] >= 2 for w in walls)
                if not any(records):
                    continue
                stats[group + ' surveyed'] += 1
                stats[group + ' buildings borrowing dimensions'] += bool(common.get('borrowed'))
                for r in records:
                    if r and r.get('fit'):
                        fits.append(r['fit'])
                drawn = [r for r in records if r and r['n']]
                storey = common.get('storey') or next((r['storey'] for r in drawn if r['storey']), 3.2)
                ww = common.get('ww') or (float(np.median([r['ww'] for r in drawn])) if drawn else 1.1)
                wh = common.get('wh') or (float(np.median([r['wh'] for r in drawn])) if drawn else 1.6)
                wh = min(wh, storey - 0.5)
                pitches = [r['pitch'] for r in drawn if r['pitch']]
                style = style_of({**common, 'storey': storey, 'ww': ww, 'wh': wh},
                                 float(np.median(pitches)) if pitches else 0)
                shops = common.get('shops', 0) > 0
                flags = style | (8 if common.get('pitched', 1) > 0.4 else 0) | (16 if shops else 0)
                top = int(covering_index.query(covering(common['roof']))[1]) if 'roof' in common else NONE
                year = common.get('year', 0)
                era = 0 if year <= 0 else 1 + sum(year >= v for v in (1789, 1850, 1920, 1948, 1975, 2000))
                fields = [top, flags, byte(storey, 0.02, 2.2), byte(ww, 0.05), byte(wh, 0.05), era]
                if group == 'models':
                    head_models.append([b['id'] & 255, b['id'] >> 8, len(walls) & 255, len(walls) >> 8, *fields])
                else:
                    key = b['key']
                    head_footprints.append([key & 255, key >> 8 & 255, key >> 16, len(walls) & 255, len(walls) >> 8, *fields])
                for w, r in zip(walls, records):
                    if not r:
                        values = [NONE, 0, 0, 0, 0, 0, 0, 0]
                        stats[group + ' none'] += 1
                    else:
                        stats[group + ' ' + r['state']] += 1
                        tone = int(render_index.query(r['render'])[1])
                        if not r['n']:
                            values = [0, 0, 0, 0, 0, tone, 0, 0]
                        else:
                            street = w['street'] - w['base']
                            zone = r['sill'] - street - 0.42
                            void = r.get('void')
                            if zone < 2.3:
                                kind = 0
                            elif void is not None:
                                kind = 2 if void >= 0.38 else 0 if void < 0.08 else 1
                            else:
                                kind = 3 if shops else 1
                            own = r['storey'] if r['storey'] and abs(r['storey'] - storey) > 0.03 else 0
                            values = [min(r['n'], 250), byte(r['pitch'], 0.05), byte(r['first'], 0.1),
                                      byte(max(0, r['sill']), 0.1), min(r['m'], 250), tone, kind,
                                      byte(own, 0.02, 2.2) + 1 if own else 0]
                    own_w = own_h = 0
                    if r and r['n']:
                        values[6] |= {'seen': 4, 'guess': 8, 'lent': 12}[r['state']]
                        if r['state'] == 'seen':
                            own_w = byte(r['ww'], .05)
                            if w['rows']:
                                own_h = byte(r['wh'], .05)
                    values.extend([own_w, own_h])
                    for plane, value in zip(planes, values):
                        plane.append(value)
        if not head_models and not head_footprints:
            continue
        blob = bytes([len(head_models) & 255, len(head_models) >> 8, len(head_footprints) & 255, len(head_footprints) >> 8])
        blob += bytes(v for row in head_models for v in row) + bytes(v for row in head_footprints for v in row)
        blob += b''.join(bytes(plane) for plane in planes)
        packed[tile['key']] = base64.b64encode(zlib.compress(blob, 9)).decode()

    def hexes(colours):
        return '[' + ','.join('0x%02x%02x%02x' % lab_to_rgb(c) for c in colours) + ']'
    text = ('// Generated by scripts/geo/facade_pack.py from the 2018 city model of the\n'
            '// Métropole de Lyon (Licence Ouverte). See public/licences/lyon.txt\n'
            'export const wallFields = 10\n'
            'export const renders = ' + hexes(renders) + '\n'
            'export const coverings = ' + hexes(coverings) + '\n'
            'export default ' + json.dumps(packed, separators=(',\n', ':')) + '\n')
    target = ROOT / 'src' / 'map' / 'facades.js' if len(sys.argv) < 2 else ROOT / sys.argv[1]
    target.write_text(text, encoding='utf8', newline='\n')
    print(dict(stats))
    fits = np.array(fits)
    print('seen walls: %d, drawn glass that is an opening in the photograph: median %.2f, '
          'openings covered by drawn glass: median %.2f' % (len(fits), *np.median(fits, axis=0)))
    print(len(packed), 'tiles,', target.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
