"""Read the layout of a facade from its rectified photograph.

The oblique survey shows the upper storeys of most walls; the lower ones are
often hidden by the roofs across the street or by trees. The detector finds
the render colour, keeps the part of the raster that looks like this wall,
measures the rhythm of the openings there (bay pitch, storey height, window
size) and says how far it can be trusted.
"""
import cv2
import numpy as np

SCALE = 10


def lab(image):
    out = cv2.cvtColor(image, cv2.COLOR_BGR2LAB).astype(np.float32)
    out[..., 0] *= 100 / 255
    out[..., 1:] -= 128
    return out


def lab_to_rgb(colour):
    pixel = np.array([[[colour[0] * 255 / 100, colour[1] + 128, colour[2] + 128]]], np.float32)
    bgr = cv2.cvtColor(np.clip(pixel, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)[0, 0]
    return int(bgr[2]), int(bgr[1]), int(bgr[0])


def distance(pixels, colour):
    """Perceptual distance, tolerant of shading on the same render."""
    d = pixels - colour
    return np.sqrt((0.55 * d[..., 0]) ** 2 + d[..., 1] ** 2 + d[..., 2] ** 2)


def dominant(pixels):
    """Mode of a set of Lab pixels: densest cell, refined by a few mean shifts."""
    if len(pixels) < 30:
        return None
    cells = np.floor(pixels / [5, 4, 4]).astype(np.int32)
    keys = (cells[:, 0] + 2) * 10000 + (cells[:, 1] + 50) * 100 + cells[:, 2] + 50
    values, counts = np.unique(keys, return_counts=True)
    centre = pixels[keys == values[counts.argmax()]].mean(axis=0)
    for _ in range(4):
        near = pixels[distance(pixels, centre) < 7]
        if len(near) < 10:
            break
        centre = near.mean(axis=0)
    share = (distance(pixels, centre) < 9).mean()
    return centre, share


def fold(signal, weight, period, offset, bins):
    phase = ((np.arange(len(signal)) - offset) / period) % 1
    index = np.minimum((phase * bins).astype(int), bins - 1)
    total = np.bincount(index, weight, bins)
    return np.bincount(index, signal * weight, bins) / np.maximum(total, 1e-6), total


def rhythm(signal, weight, low, high, step=0.5, bins=12):
    """Period (in samples) that best explains a weighted signal once folded.

    Unlike a single Fourier component this uses every harmonic, so narrow
    windows between wide piers are found as well as wide ones. Returns
    (period, strength 0..1) or None."""
    total = weight.sum()
    if total < 4 or high <= low + step:
        return None
    mean = (signal * weight).sum() / total
    variance = ((signal - mean) ** 2 * weight).sum()
    if variance / total < 2e-4:
        return None
    periods = np.arange(low, high, step)
    scores = np.zeros(len(periods))
    for i, period in enumerate(periods):
        folded, mass = fold(signal, weight, period, 0, bins)
        explained = (mass * (folded - mean) ** 2).sum() / variance
        # A smoothed signal has about one independent sample per three pixels.
        scores[i] = explained - 3 * (bins - 1) / total
    best = scores.max()
    if best <= 0:
        return None
    # Twice the true period explains as much: keep the shortest good one.
    for i in range(1, len(periods) - 1):
        if scores[i] >= 0.8 * best and scores[i] >= scores[i - 1] and scores[i] >= scores[i + 1]:
            return periods[i], float(scores[i])
    i = int(scores.argmax())
    return periods[i], float(scores[i])


def pulse(signal, weight, period, bins=32):
    """Position and width of the opening within one period: (centre, width, contrast)."""
    folded, _ = fold(signal, weight, period, 0, bins)
    level = (folded.max() + folded.min()) / 2
    inside = folded > level
    if inside.all() or not inside.any():
        return None
    # Longest circular run above the mid level.
    doubled = np.concatenate([inside, inside])
    best, start, run = (0, 0), None, 0
    for i, flag in enumerate(doubled):
        if flag:
            if start is None:
                start = i
            run = i - start + 1
            if run > best[0]:
                best = (run, start)
        else:
            start = None
    length, start = min(best[0], bins), best[1]
    centre = ((start + length / 2) / bins * period) % period
    return centre, length / bins * period, float(folded.max() - folded.min())


def runs(flags):
    """Start and end (exclusive) of each run of true values."""
    padded = np.concatenate([[0], flags.astype(np.int8), [0]])
    change = np.flatnonzero(np.diff(padded))
    return list(zip(change[::2], change[1::2]))


def series(profile, weight, scale, smallest, pitches):
    """Openings along one axis of the facade: their runs, the usual spacing
    and how regular they are. Positions in metres."""
    seen = weight > 0
    values = profile[seen]
    out = {'items': [], 'pitch': None, 'regular': 0.0, 'contrast': 0.0}
    if len(values) < scale:
        return out
    high, low = np.percentile(values, 92), np.percentile(values, 12)
    out['contrast'] = float(high - low)
    if high - low < 0.14:
        return out
    level = (high + low) / 2
    found = [(a, b) for a, b in runs((profile > level) & seen) if b - a >= smallest * scale]
    items = [((a + b) / 2 / scale, (b - a) / scale) for a, b in found]
    out['items'] = items
    if len(items) < 2:
        out['regular'] = 1.0 if items else 0.0
        return out
    centres = np.array([c for c, _ in items])
    gaps = np.diff(centres)
    usual = gaps[(gaps >= pitches[0]) & (gaps <= pitches[1])]
    if not len(usual):
        return out
    pitch = float(np.median(usual))
    # Gaps of two or three pitches are openings hidden by a tree or a roof.
    steps = np.maximum(1, np.round(gaps / pitch))
    fit = np.abs(gaps - steps * pitch) < 0.22 * pitch
    pitch = float((gaps[fit].sum() / steps[fit].sum())) if fit.any() else pitch
    out['pitch'] = pitch
    out['regular'] = float(fit.mean())
    return out


def storeys(row, weight, scale):
    """Rows of windows. Storeys repeat exactly, so the folded rhythm is tried
    first; the runs of the profile serve for walls showing one or two floors."""
    tall = weight.sum() / scale
    found = rhythm(row, weight, 2.5 * scale, min(4.7, tall / 1.8) * scale) if tall >= 5 else None
    shape = pulse(row, weight, found[0]) if found and found[1] > 0.25 else None
    if not shape or shape[2] < 0.15:
        out = series(row, weight, scale, 0.6, (2.4, 5.6))
        sizes = np.array([size for _, size in out['items']])
        if len(sizes) > 1 and sizes.max() > 2.2 * sizes.min():
            out.update(items=[], pitch=None, regular=0.0)
        return out
    period, (centre, size, contrast) = found[0], shape
    level = contrast / 2
    items = []
    position = centre
    while position < len(row):
        a, b = int(max(0, position - size / 2)), int(min(len(row), position + size / 2 + 1))
        # Keep the storeys that are both in view and actually pierced.
        if b - a > 0.5 * size and weight[a:b].mean() >= 0.5 and row[a:b].mean() - row.min() > 0.6 * level:
            items.append((position / scale, size / scale))
        position += period
    return {'items': items, 'pitch': period / scale, 'regular': float(min(1, found[1] / 0.55)), 'contrast': contrast}


def window(opening, facade, columns, rows, pitch, storey, scale):
    """Average every cell of the grid to measure one typical window:
    (width, height, offset right, offset down) in metres, or None."""
    half_w, half_h = int(min(pitch, 4.4) / 2 * scale), int(min(storey, 4.6) / 2 * scale)
    h, w = opening.shape
    total = np.zeros((2 * half_h + 1, 2 * half_w + 1), np.float32)
    count = np.zeros_like(total)
    for cx in columns:
        for cy in rows:
            x, y = int(round(cx * scale)), int(round(cy * scale))
            x0, x1, y0, y1 = max(0, x - half_w), min(w, x + half_w + 1), max(0, y - half_h), min(h, y + half_h + 1)
            if x1 <= x0 or y1 <= y0:
                continue
            target = (slice(y0 - y + half_h, y1 - y + half_h), slice(x0 - x + half_w, x1 - x + half_w))
            total[target] += opening[y0:y1, x0:x1]
            count[target] += facade[y0:y1, x0:x1]
    if count.max() < 1:
        return None
    mean = np.where(count >= 0.3 * count.max(), total / np.maximum(count, 1), 0)
    peak = float(mean[half_h - 2:half_h + 3, half_w - 2:half_w + 3].max())
    if peak < 0.3:
        return None
    parts = cv2.connectedComponents((mean > 0.45 * peak).astype(np.uint8))[1]
    patch = parts[half_h - 2:half_h + 3, half_w - 2:half_w + 3]
    inside = patch[patch > 0]
    if not len(inside):
        return None
    ys, xs = np.nonzero(parts == np.bincount(inside).argmax())
    return ((xs.max() - xs.min() + 1) / scale, (ys.max() - ys.min() + 1) / scale,
            ((xs.max() + xs.min()) / 2 - half_w) / scale, ((ys.max() + ys.min()) / 2 - half_h) / scale)


def analyse(image, mask, scale=SCALE, tone=None):
    """Returns a dict describing the wall, or None when nothing can be read.

    tone: Lab colour to use instead of the mode of this raster (second pass,
    once the other walls of the building have voted)."""
    h, w = mask.shape
    pixels = lab(cv2.GaussianBlur(image, (3, 3), 0))
    valid = mask > 0
    if valid.mean() < 0.12 or h < 2 * scale or w < 1.5 * scale:
        return None
    grey = pixels[..., 0]
    gx = cv2.Sobel(grey, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(grey, cv2.CV_32F, 0, 1, ksize=3)
    smooth = valid & (np.abs(gx) + np.abs(gy) < 22)
    if tone is None:
        # Render colour: mode of the smooth pixels in the upper part of the
        # wall, where the view is rarely obstructed.
        upper = min(h, max(int(7 * scale), int(h * 0.55)))
        zone = np.zeros_like(valid)
        zone[int(0.3 * scale):upper] = True
        found = dominant(pixels[smooth & zone])
        if found is None:
            return None
        colour, share = found
    else:
        colour, share = np.asarray(tone, np.float32), 0.0
    # Contrast shrinks in the shade: scale the tolerances with the lightness.
    near = float(np.clip(11 * colour[0] / 72, 5.5, 12))
    delta = distance(pixels, colour)
    wallish = valid & (delta < near)
    # Keep the regions where this render is locally common: the facade itself,
    # as opposed to roofs, trees and neighbours standing in front of it.
    kx, ky = int(3.2 * scale) | 1, int(3.4 * scale) | 1
    local = cv2.boxFilter(wallish.astype(np.float32), -1, (kx, ky), normalize=True, borderType=cv2.BORDER_REFLECT)
    cover = cv2.boxFilter(valid.astype(np.float32), -1, (kx, ky), normalize=True, borderType=cv2.BORDER_REFLECT)
    facade = valid & (local > 0.3 * np.maximum(cover, 0.3))
    kernel = np.ones((int(1.2 * scale) | 1, int(1.2 * scale) | 1), np.uint8)
    facade = cv2.morphologyEx(facade.astype(np.uint8), cv2.MORPH_OPEN, kernel) > 0
    visible = facade.sum() / max(1, valid.sum())
    # Windows, cornices and piers are upright or level. The ridges and tile
    # rows of a roof seen at an angle are not.
    strong = facade & (np.hypot(gx, gy) > 40)
    slant = np.abs(np.abs(np.arctan2(gy[strong], gx[strong])) % (np.pi / 2) - np.pi / 4)
    upright = float((slant > np.pi / 4 - 0.26).mean()) if strong.sum() > 40 else 0.0
    busy = float(strong.sum() / max(1, facade.sum()))
    result = {'colour': colour, 'share': float(share), 'visible': float(visible), 'facade': facade, 'upright': upright, 'busy': busy,
              'quality': 0.0, 'area': float(facade.sum()) / scale ** 2, 'cover': float(valid.mean())}
    if facade.sum() < (2.2 * scale) ** 2:
        return result
    wall = facade & (delta < near)
    if wall.sum() > 50 and tone is None:
        colour = np.median(pixels[wall], axis=0)
        result['colour'] = colour
        delta = distance(pixels, colour)
    opening = facade & (delta > 1.35 * near)
    opening = cv2.morphologyEx(opening.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
    if opening.sum() < 0.07 * facade.sum() and busy > 0.05:
        # White shutters closed on a white wall: the render is even enough
        # for a finer tolerance to pick up the frames.
        opening = facade & (delta > 0.7 * near)
        opening = cv2.morphologyEx(opening.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
        result['faint'] = True
    result['opening'] = opening
    result['void'] = float(opening.sum() / facade.sum())
    # Glass reads darker than the render. Balcony rails, awnings and blinds do not.
    dark = opening & (pixels[..., 0] < colour[0] - (0.5 if result.get('faint') else 1.1) * near)
    result['dark'] = float(dark.sum() / max(1, opening.sum()))

    # Bays: share of openings in each column of the visible facade.
    depth = facade.sum(axis=0).astype(np.float32)
    column = opening.sum(axis=0) / np.maximum(depth, 1)
    weight = np.clip(depth / (2.5 * scale), 0, 1)
    weight[depth < 1.5 * scale] = 0
    span = np.flatnonzero(weight > 0)
    if len(span) < 1.5 * scale:
        return result
    left, right = span[0], span[-1] + 1
    column = cv2.GaussianBlur(column[None, :], (5, 1), 0)[0]
    result['span'] = (left / scale, right / scale)
    bays = series(column, weight, scale, 0.45, (1.5, 6.6))
    result['bays'] = bays
    centres = [c for c, _ in bays['items']]
    cols = np.zeros(w, bool)
    for centre, size in bays['items']:
        cols[max(0, int((centre - size / 2) * scale)):int((centre + size / 2) * scale) + 1] = True
    if not cols.any():
        return result

    # Storeys: openings per row in the window columns, less what the piers
    # show on the same row (cornice shadows, balconies, string courses).
    piers = ~cols
    reach = (facade & cols[None, :]).sum(axis=1).astype(np.float32)
    row = (opening & cols[None, :]).sum(axis=1) / np.maximum(reach, 1)
    if piers.sum() > 0.2 * w:
        plain = (opening & piers[None, :]).sum(axis=1) / np.maximum((facade & piers[None, :]).sum(axis=1), 1)
        row = np.clip(row - plain, 0, 1)
    row_weight = np.clip(reach / max(1, 0.5 * cols.sum()), 0, 1)
    row_weight[reach < min(0.4 * scale, 0.5 * cols.sum())] = 0
    row = cv2.GaussianBlur(row[:, None], (1, 5), 0)[:, 0]
    result['row_weight'] = row_weight
    result['rows'] = row
    floors = storeys(row, row_weight, scale)
    result['floors'] = floors
    if floors['items']:
        result['box'] = window(dark if result['dark'] > 0.35 else opening, facade, centres, [c for c, _ in floors['items']],
                               bays['pitch'] or 3.0, floors['pitch'] or 3.4, scale)
    quality = 0.5 * bays['regular'] * min(1, len(bays['items']) / 3) if len(centres) > 1 else 0.2 * len(centres)
    quality += 0.5 * floors['regular'] * min(1, len(floors['items']) / 3) if len(floors['items']) > 1 else 0.15 * len(floors['items'])
    result['quality'] = float(quality * min(1, visible / 0.3))
    return result
