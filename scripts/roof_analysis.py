"""Use orthophoto colour, texture and laser heights as independent observations."""
from roof_geometry import basis
from roof_source import cv, np


def swatches(image, labels, planes, supported=None):
    """Dominant chromatic cluster per facet. Lamps, foliage, bright parapets
    and shadows should not determine a roof's finish. Preserve dark slate
    roofs and the different fired clay colours of neighbouring buildings.
    """
    h, w = labels.shape
    pixels = cv.resize(image, (w, h), interpolation=cv.INTER_AREA)
    valid = cv.erode((labels > 0).astype('B'), np.ones((5, 5), 'B')) != 0
    b, g, r = pixels.astype('i').transpose(2, 0, 1)
    y = (r + 2*g + b) // 4
    sample = valid & (y > 36) & (y < 248)
    valid = sample & (g < r + 12) & (2*g < r + b + 24)
    if valid.sum()<15 and supported is not None:
        # Cyan sheet roofing can fail the foliage exclusion. Only recover
        # that colour if the survey also follows the actual roof planes.
        cyan = sample & (b>=g) & (b>r+24)
        laser, surface = supported
        consistent = cyan & (np.abs(laser*.01-surface)<.35)
        if consistent.sum()>=max(48,sample.sum()*.70):
            valid = consistent
    if valid.sum() < 15:
        return None, {}
    yy, xx = np.nonzero(valid)
    rgb = pixels[yy, xx, ::-1].astype('f')
    # Separate warm tiles, dark and light metal, white concrete and cool
    # metallic or glazed roofing *before* estimating their centre colour.
    lum = y[yy, xx]
    warm = (rgb[:, 0] - rgb[:, 1] > 11) & (rgb[:, 1] > rgb[:, 2] + 2)
    cool = rgb[:, 2] > rgb[:, 0] + 13
    cluster = np.where(warm, 1, np.where(cool, 2, np.where(lum > 164, 3, 0)))
    # Measured 25 cm surface roughness differentiates tiles and gravel from
    # smooth or ribbed metal. A broad seam should not become a whole material.
    grey = cv.cvtColor(pixels, cv.COLOR_BGR2GRAY)
    rough = cv.absdiff(grey, cv.blur(grey, (5, 5)))[yy, xx]
    ids = labels[yy, xx]
    order = np.argsort(ids, kind='stable')
    ends = np.cumsum(np.bincount(ids, minlength=len(planes)))
    median_light = float(np.median(lum))

    def measure(index, slope):
        counts = np.bincount(cluster[index], minlength=4)
        main = counts.argmax()
        take = index[cluster[index] == main]
        if len(take) < 12:
            return None
        # A clipped mean is more stable than the colour of a single pixel.
        c = rgb[take].mean(0)
        light = float(c @ [.25, .5, .25])
        noise = float(rough[take].mean())
        clay = main == 1 and c[0] - c[2] > 18
        if clay:
            family = 1  # terracotta, corrugated or flat laid
        elif slope > .125 and light < 136 and noise > 3.5:
            family = 2  # slate scale
        elif slope > .115 or main == 2:
            family = 3  # zinc or metal seams
        else:
            family = 0  # terrace or gravel
        # Estimate unlit tones. Bring a shaded pan partway toward the median
        # of its own building and leave the direction of light to the game.
        l = light + min(26, max(-10, (median_light-light) * .52))
        l = max(72, min(218, l * .81 + 33))
        rgb8 = np.clip(np.rint(l + (c - light) * (1.29 if clay else .95)), 0, 255).astype(int)
        r, g, b = map(int, rgb8)
        colour = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
        texture = min(7, max(0, round((noise - 1.8) * .73)))
        return colour, family | (texture << 2)

    dominant = measure(order, planes[1][1]) if len(planes) == 2 else measure(order, 0)
    groups = {}
    for i in range(1, len(planes)):
        if ends[i] - ends[i-1] < 28:
            continue
        value = measure(order[ends[i-1]:ends[i]], planes[i][1])
        if value is not None:
            groups[i] = value
    return dominant, groups


def excess(surface, roof, laser, groups):
    """Residual to the 3D plane, compensating for survey-to-survey offsets."""
    valid = (laser > 0) & roof
    error = laser.astype('f') * .01 - surface
    selected = valid & (np.abs(error) < 1.25)
    if selected.sum() < 42:
        return np.full(surface.shape, np.nan, 'f')
    global_shift = np.median(error[selected])
    idx = groups[selected]
    n = np.bincount(idx, minlength=groups.max()+1)
    sums = np.bincount(idx, weights=np.clip(error[selected], global_shift-.35, global_shift+.35),
                       minlength=len(n))
    shifts = (sums + 30*global_shift) / (n + 30)
    return np.where(valid, error - shifts[groups], np.nan).astype('f')


def features(patch, image, planes, groups, surface, laser, face, colours):
    """Small stacks and lights, never placed by an unobserved district rule.

    A stack must rise above a *local* roof plane and be surrounded by returns
    on that plane. A roof light needs a regular aperture, local contrast and
    a bright rim, but no such projection. Units are metres in the game frame.
    """
    mask = groups > 0
    if mask.sum() < 240:
        return []
    root = cv.erode(mask.astype('B'), np.ones((3, 3), 'B'))
    delta = excess(surface, mask, laser, groups)
    seen = np.isfinite(delta)
    out = []
    axes = {}

    def accept(x, z, width, depth, height, angle, kind, score):
        # Quantise the anchor *before* testing it. Require the exact roof to
        # bear the whole projected footprint, not just its centre pixel.
        centre = np.rint((patch.start + [x*patch.step, z*patch.step])*10) / 10
        pos = (centre - patch.start) / patch.step
        axis = axes.setdefault(angle, basis(angle))
        width = max(.4, round(width * 10) / 10)
        depth = max(.4, round(depth * 10) / 10)
        u, v = axis * np.array([[width*.5/patch.step], [depth*.5/patch.step]])
        pts = pos + [u, v, -u, -v, u+v, u-v, -u+v, -u-v, np.zeros(2)]
        i, j = np.rint(pts).astype(int).T
        if min(i) < 0 or min(j) < 0 or max(i) >= patch.w or max(j) >= patch.h:
            return
        if not root[j, i].all():
            return
        ids = groups[j, i]
        if np.any(ids != ids[-1]):
            return
        h = surface[j, i]
        if max(h) - min(h) > 1.65 or abs(h[4:8].mean() - h[-1]) > .12:
            return
        if kind != 2 and max(h) - h[-1] > height - .21:
            return
        out.append((round(score, 2), int(face[j[-1], i[-1]])-1,
                    float(centre[0]), float(centre[1]), width, depth, round(float(height), 2),
                    angle, kind))

    # A rise confined to a narrow chimney or roof-mounted technical unit.
    peaks = np.uint8((delta > .53) & (delta < 3.4) & (root != 0))
    closed = cv.morphologyEx(peaks, cv.MORPH_CLOSE, np.ones((3, 3), 'B'))
    n, labels, bounds, _ = cv.connectedComponentsWithStats(closed)
    for k in range(1, n):
        x, y, w, h, area = bounds[k]
        if not (5 <= area <= 82 and max(w, h) <= 16 and area > .27*w*h):
            continue
        sy, sx = np.s_[max(y-4, 0):y+h+4, max(x-4, 0):x+w+4]
        footprint = labels[sy, sx] == k
        ring = cv.dilate(footprint.astype('B'), np.ones((7, 7), 'B')).astype(bool)
        ring &= ~footprint & seen[sy, sx]
        if ring.sum() < 22 or np.mean(np.abs(delta[sy, sx][ring]) < .34) < .68:
            continue
        j, i = np.nonzero(footprint & (peaks[sy, sx] != 0))
        i, j = i + sx.start, j + sy.start
        if len(i) < .72*area:
            continue
        height = np.median(delta[j, i])
        if height < .67 or np.median(abs(delta[j, i] - height)) > .34:
            continue
        group = int(groups[round(j.mean()), round(i.mean())])
        if not group or group not in colours:
            continue
        angle, slope, _ = planes[group]
        axis = basis(angle)
        uv = np.column_stack([i, j]) @ axis.T
        lo, hi = uv.min(0), uv.max(0)
        cx, cy = ((lo + hi) / 2) @ axis
        width, depth = (hi - lo + 1) * patch.step
        if min(width, depth) < .44 or max(width, depth) > 3.2 or max(width, depth) > 3*min(width, depth):
            continue
        if len(i) * patch.step**2 < .46 * width * depth:
            continue
        # Only label the geometry as a stack where the projection is compact.
        # Larger, lower silhouettes get a simple equipment hood and grille.
        kind = int(slope < .12 or width * depth > 1.9)
        accept(cx, cy, width*.85, depth*.85, height, angle, kind, 4 + height + min(len(i), 26)/10)

    # The colour grid is twice as fine as the height grid. A window has a
    # straight, predominantly cool dark pane in a brighter surround.
    grey = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
    dark = cv.subtract(cv.blur(grey, (17, 17)), grey)
    holes = np.uint8(dark > 24)
    holes &= cv.resize(root, (grey.shape[1], grey.shape[0]), interpolation=cv.INTER_NEAREST)
    holes = cv.morphologyEx(holes, cv.MORPH_CLOSE, np.ones((3, 3), 'B'))
    contours, _ = cv.findContours(holes, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        area = cv.contourArea(contour)
        if not 12 <= area <= 159:
            continue
        (x, y), (a, b), degrees = cv.minAreaRect(contour)
        if not (3.4 <= min(a, b) and max(a, b) <= 17 and max(a, b) < 2.45*min(a, b) and area > .68*a*b):
            continue
        i, j = round(x*.5), round(y*.5)
        group = int(groups[j, i])
        if not group or group not in colours:
            continue
        angle, slope, _ = planes[group]
        if slope < .13 or slope > 1.1:
            continue
        diff = (degrees - angle * 360 / 256) % 180
        if min(diff % 90, 90 - diff % 90) > 13:
            continue
        width, depth = (b, a) if 45 < diff < 135 else (a, b)
        axis = basis(angle)
        samples = np.linspace(-.75, .75, 4)
        cross = np.column_stack([samples, np.ones(4)])
        outer = np.vstack([cross, -cross, cross[:, ::-1], -cross[:, ::-1]])
        outer = np.rint([x, y] + (outer * [width*.5+1.6, depth*.5+1.6]) @ axis).astype(int)
        u, v = outer.T
        if min(u) < 0 or min(v) < 0 or max(u) >= grey.shape[1] or max(v) >= grey.shape[0]:
            continue
        mid = grey[round(y)-1:round(y)+2, round(x)-1:round(x)+2].mean()
        edge = grey[v, u].reshape(4, 4).mean(axis=1)
        contrast = edge.mean() - mid
        if contrast < 36 or np.count_nonzero(edge > mid + 25) < 3:
            continue
        bgr = image[round(y)-1:round(y)+2, round(x)-1:round(x)+2].mean(axis=(0, 1))
        if bgr[0]+10 < bgr[2] or bgr[1] > bgr[0]+12:
            continue
        area = delta[j-2:j+3, i-2:i+3]
        if np.isfinite(area).sum() < 12 or np.nanmedian(abs(area)) > .26 or np.nanmax(area) > .67:
            continue
        accept(x/2, y/2, (width+2)/8, (depth+2)/8, .075, angle, 2, 4 + contrast/32)

    selected = []
    for hit in sorted(out, reverse=True):
        _, _, x, z, w, d, *_ = hit
        if any((x-q[2])**2 + (z-q[3])**2 < (.58*(max(w,d)+max(q[4],q[5])))**2 for q in selected):
            continue
        selected.append(hit)
        if len(selected) >= min(18, 1 + int(mask.sum() // 650)):
            break
    return selected
