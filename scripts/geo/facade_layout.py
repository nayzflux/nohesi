"""Turn the readings of facade_detect into the regular grid the game draws.

Wall frame: u in metres from the left end, v in metres above the base.
A layout is: n columns of windows `ww` wide centred on first + i * pitch,
m rows `wh` tall whose sills are at sill + j * storey.
"""
import numpy as np

from facade_detect import SCALE

# Height kept for the ground floor under storeys nobody photographed.
GROUND = 3.1


def columns(d, width):
    bays = d.get('bays')
    if not bays or not bays['items']:
        return None
    centres = np.array([c for c, _ in bays['items']])
    ww = float(np.median([s for _, s in bays['items']]))
    if d.get('box'):
        # The glass alone is measured: add the frame around it.
        ww = d['box'][0] + 0.15
        centres = centres + d['box'][2]
    n, first, pitch = len(centres), float(centres[0]), bays['pitch']
    if n == 1:
        return {'n': 1, 'first': first, 'pitch': 0.0, 'ww': min(ww, width - 0.4)}
    if pitch:
        n = int(round((centres[-1] - centres[0]) / pitch)) + 1
    pitch = float(centres[-1] - centres[0]) / max(1, n - 1)
    if pitch < 1.1:
        return None
    ww = float(np.clip(ww, 0.6, max(0.6, pitch - 0.45)))
    if bays['pitch']:
        # The rhythm continues behind whatever hides the ends of the wall.
        left, right = d['span']
        last = first + (n - 1) * pitch
        while first - pitch - ww / 2 >= 0.3 and first - pitch < left + ww / 2:
            first -= pitch
            n += 1
        while last + pitch + ww / 2 <= width - 0.3 and last + pitch > right - ww / 2:
            last += pitch
            n += 1
    return {'n': n, 'first': first, 'pitch': pitch, 'ww': ww}


def rows(d, height, street, scale=SCALE):
    floors = d.get('floors')
    if not floors or not floors['items']:
        return None
    centres = height - np.array([c for c, _ in floors['items']])
    wh = float(np.median([s for _, s in floors['items']]))
    if d.get('box'):
        wh = d['box'][1] + 0.15
        centres = centres - d['box'][3]
    m, storey = len(centres), floors['pitch']
    if m == 1 or not storey:
        if m > 1:
            return None
        return {'m': 1, 'sill': float(centres[0] - wh / 2), 'storey': 0.0, 'wh': wh, 'hidden': False}
    m = int(round((centres[0] - centres[-1]) / storey)) + 1
    storey = float(centres[0] - centres[-1]) / (m - 1)
    if storey < 2.3:
        return None
    wh = float(np.clip(wh, 0.7, storey - 0.55))
    # Tall panes are half hidden by blinds: an opening is rarely less than
    # half a storey high in Lyon housing.
    wh = max(wh, 0.52 * storey)
    low = float(centres[-1])
    weight = d['row_weight']
    hidden = False
    # Storeys hidden by the roofs across the street repeat down to the shops.
    # Stop where the photograph shows bare wall instead.
    while low - storey - wh / 2 >= street + GROUND:
        a = int(np.clip((height - (low - storey + wh / 2)) * scale, 0, len(weight)))
        b = int(np.clip((height - (low - storey - wh / 2)) * scale, 0, len(weight)))
        if b > a and weight[a:b].mean() >= 0.6:
            break
        low -= storey
        m += 1
        hidden = True
    return {'m': m, 'sill': low - wh / 2, 'storey': storey, 'wh': wh, 'hidden': hidden}


def ground(d, height, street, sill, scale=SCALE):
    """Share of openings between the pavement and the first regular sill,
    or None when the photograph does not show it."""
    if 'opening' not in d:
        return None
    h = d['facade'].shape[0]
    top = int(np.clip((height - (sill - 0.4)) * scale, 0, h))
    bottom = int(np.clip((height - (street + 0.4)) * scale, 0, h))
    if bottom - top < 1.2 * scale:
        return None
    facade = d['facade'][top:bottom]
    if facade.mean() < 0.55:
        return None
    return float(d['opening'][top:bottom].sum() / max(1, facade.sum()))


def foliage(colour):
    """Trees in front of a wall: dark green."""
    return colour[1] < -4 and colour[2] > 4 and colour[0] < 62


def weighted_median(values, weights):
    order = np.argsort(values)
    values, weights = np.asarray(values)[order], np.asarray(weights)[order]
    return float(values[np.searchsorted(np.cumsum(weights), weights.sum() / 2)])


def consolidate(walls):
    """Shared traits of one building from its best walls. Each wall is a dict
    with the detection `d`, width, height, base, street, and its own layout."""
    walls = [w for w in walls if w['d'] is not None and not foliage(w['d']['colour'])]
    good = [w for w in walls if w['d']['quality'] >= 0.5 and w['d']['cover'] >= 0.35
            and w['d']['upright'] >= 0.58 and w['d'].get('dark', 0) >= 0.5]
    out = {}
    weight = lambda w: w['d']['quality'] * w['d']['area']
    tall = [w for w in good if w['rows'] and w['rows']['m'] >= 2]
    if tall:
        out['storey'] = weighted_median([w['rows']['storey'] for w in tall], [weight(w) for w in tall])
        out['wh'] = weighted_median([w['rows']['wh'] for w in tall], [weight(w) for w in tall])
        # Sills are level around a building: circular mean of their altitude.
        angle = sum(weight(w) * np.exp(2j * np.pi * (w['base'] + w['rows']['sill']) / out['storey'])
                    for w in tall if abs(w['rows']['storey'] - out['storey']) < 0.25)
        if angle:
            out['phase'] = float(np.angle(angle) / (2 * np.pi) % 1 * out['storey'])
            out['level'] = float(abs(angle) / sum(weight(w) for w in tall))
    wide = [w for w in good if w['columns'] and w['columns']['n'] >= 2]
    if wide:
        out['pitch'] = weighted_median([w['columns']['pitch'] for w in wide], [weight(w) for w in wide])
        out['ww'] = weighted_median([w['columns']['ww'] for w in wide], [weight(w) for w in wide])
    toned = [w for w in walls if w['d']['visible'] >= 0.3 and w['d']['area'] >= 12
             and (w['d']['upright'] >= 0.58 or w['d'].get('void', 1) < 0.05)]
    if toned:
        tones = np.array([w['d']['colour'] for w in toned])
        areas = np.array([w['d']['area'] * (0.2 + w['d']['quality']) for w in toned])
        out['colour'] = np.array([weighted_median(tones[:, i], areas) for i in range(3)])
    return out
