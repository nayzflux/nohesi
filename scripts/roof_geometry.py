"""Reconcile measured slopes with the mesh used by the game."""
import math
from collections import defaultdict

from roof_source import Patch, cv, np


def bearing(dx, dz):
    return round(math.atan2(dz, dx) * (256 / math.tau)) % 256


def orientation(points):
    (_, _), (w, h), degrees = cv.minAreaRect(points.astype('f'))
    a = math.radians(degrees) + (math.pi / 2 if w < h else 0)
    return bearing(math.cos(a), math.sin(a)) % 128


def basis(angle):
    a = angle * math.tau / 256
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, s], [-s, c]])


def plan(patch, points, indices):
    """Topmost roof triangles, slope groups and convex ridges.

    The centre has the actual CityGML roof. Retain every original index,
    including holes around courtyards. Do not treat a floor or the underside
    of an oriel as a roof. Small errors in normals come from 10 cm vertices.
    """
    triangles = points[indices]
    cross = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    area = np.abs(cross[:, 1]) / 2
    faces = np.flatnonzero((area > .015) &
                           (np.abs(cross[:, 1]) > .38 * np.hypot(cross[:, 0], cross[:, 2])) &
                           (triangles[:, :, 1].min(1) > points[:, 1].min() + 1.15))
    if not len(faces):
        return
    xy = points[:, [0, 2]]
    pixels = patch.pixel(xy)
    canvas = np.zeros(patch.shape, 'i')
    edges = defaultdict(list)
    # Draw lower parts first. Slab backs with reversed normals are included
    # only if they actually face the sky in the measured elevation image.
    for i in faces[np.argsort(triangles[faces, :, 1].mean(1), kind='stable')]:
        i = int(i)
        tri = indices[i]
        cv.fillConvexPoly(canvas, pixels[tri], i + 1)
        for j in range(3):
            a, b = int(tri[j]), int(tri[(j+1) % 3])
            edges[min(a, b), max(a, b)].append((i, j, int(tri[(j+2) % 3])))
    normal = np.zeros_like(cross)
    normal[faces] = cross[faces] / cross[faces, 1, None]
    grad = -normal[:, [0, 2]]
    normal[faces] /= np.linalg.norm(normal[faces], axis=1, keepdims=True)
    parent = {int(i): int(i) for i in faces}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    ridges = []
    for (a, b), link in edges.items():
        if len(link) != 2:
            continue
        (i, j, left), (k, _, right) = link
        agreement = normal[i] @ normal[k]
        if agreement > .986:
            parent[find(i)] = find(k)
            continue
        if agreement > .96:
            continue
        line = xy[b] - xy[a]
        length = math.hypot(*line)
        if length < 1.25 or abs(points[b, 1] - points[a, 1]) > .86 * length:
            continue
        side = np.array([-line[1], line[0]]) / length
        if (xy[left] - xy[a]) @ side < 0:
            side = -side
        # Both *interiors* descend from the join. Valleys, eaves, sloping
        # walls and the diagonal dividing a rectangular pan are left alone.
        if ((xy[right] - xy[a]) @ side >= 0 or grad[i] @ side > -.09 or grad[k] @ side < .09):
            continue
        if min(area[i], area[k]) < length * .18:
            continue
        mid = np.rint((pixels[a] + pixels[b]) * .5).astype(int)
        if canvas[mid[1], mid[0]] not in (i + 1, k + 1):
            continue
        ridges.append((round(length, 2), i * 3 + j))
    groups = defaultdict(list)
    for i in faces:
        groups[find(int(i))].append(int(i))
    # Group zero is the background, including interior courtyards.
    lookup = np.zeros(len(indices) + 1, 'i')
    planes = [None]
    for members in groups.values():
        ids = np.asarray(members)
        g = np.average(grad[ids], axis=0, weights=area[ids])
        slope = math.hypot(*g)
        if slope > .085:
            angle = bearing(g[1], -g[0])
        else:
            angle = orientation(xy[indices[ids].ravel()])
        lookup[ids + 1] = len(planes)
        planes.append((angle, slope, members))
    yy, xx = np.nonzero(canvas)
    ids = canvas[yy, xx] - 1
    start = triangles[ids, 0]
    plane = np.zeros(patch.shape, 'f')
    plane[yy, xx] = (start[:, 1] + grad[ids, 0] * (patch.x + xx * patch.step - start[:, 0]) +
                    grad[ids, 1] * (patch.z + yy * patch.step - start[:, 2]))
    return planes, plane, lookup[canvas], canvas, ridges


def families(xy, extent):
    """Unit-height roof templates. The renderer cuts the triangles by these
    same planes, so a concave outline or well is never bridged by the fit."""
    u, v = xy.T
    x, z = np.minimum(u, 1-u), np.minimum(v, 1-v)
    short = min(extent)
    hip = np.minimum(x * extent[0], z * extent[1]) * (2 / short)
    return np.column_stack([
        2*z, 2*x, hip, np.minimum(2*x, 2*z),
        v, 1-v, u, 1-u,
        np.minimum(v/.38, (1-v)/.62), np.minimum(v/.62, (1-v)/.38),
        np.minimum(x * extent[0] * (4 / short), 2*z),
    ])


def fit(patch, rings, laser, mask, angle):
    """Fit the *shape*, not the survey's absolute datum, to a footprint.

    Trim chimneys, setback edges and outlying returns. Accept a sloped roof
    only if it explains significantly more variation than a flat one.
    """
    y, x = np.nonzero((laser > 0) & (mask > 0))
    if len(x) < 70:
        return None
    axis = basis(angle)
    p = rings[0] @ axis.T
    box = np.ptp(p, 0)
    if min(box) < 2.4:
        return None
    # Bound time and memory on factories, without biasing to a single edge.
    if len(x) > 1550:
        take = np.linspace(0, len(x)-1, 1550, dtype=int)
        y, x = y[take], x[take]
    xy = ((np.column_stack([x, y]) * patch.step + patch.start) @ axis.T - p.min(0)) / box
    if np.min(np.ptp(xy, 0)) < .57:
        return None
    values = laser[y, x] * .01
    flat = np.median(values)
    flat_error = np.median(np.abs(values - flat))
    if flat_error < .115:
        return 0, 0., flat, float(flat_error)
    templates = families(xy, box)
    # Robust least squares in parallel over oriented gable, hip, pavilion,
    # mono-pitch and asymmetrical templates.
    data = values[:, None]
    select = np.abs(data - flat) < 7
    for scale in (2.6, 2.2, 1.9):
        n = np.maximum(1, select.sum(0))
        mean = (templates * select).sum(0) / n
        centred = (templates - mean) * select
        slope = ((data - flat) * centred).sum(0) / np.maximum((centred**2).sum(0), .00001)
        base = np.median(data - slope * templates, 0)
        residual = np.abs(data - base - slope * templates)
        errors = np.median(residual, 0)
        select = residual < np.maximum(.25, errors * scale)
    errors[(slope < .55) | (slope > min(8, .68 * box.min()))] = np.inf
    # A median alone will ignore the two short hips of a long building:
    # its central gable can explain more than half of all returns exactly.
    # Keep a bounded contribution from the ends without fitting chimney tops.
    score = errors + .35 * np.minimum(residual,.75).mean(0)
    choice = int(np.argmin(score + [0, 0, 0, .01, .01, .01, .01, .01, .023, .023, .014]))
    err = errors[choice]
    height = slope[choice]
    support = np.mean(residual[:, choice] < max(.43, .22 * height))
    if err < .6 * flat_error and err < min(.47, height * .18) and support >= .75:
        return choice + 1, round(float(height)*10) / 10, float(base[choice]), float(err)
    if flat_error < .2:
        return 0, 0., flat, float(flat_error)
    return None


def fitted_height(points, rings, angle, result):
    kind, rise, eave, _ = result
    if kind == 0:
        return np.full(len(points), eave)
    axis = basis(angle)
    p = rings[0] @ axis.T
    extent = np.ptp(p, 0)
    xy = (points @ axis.T - p.min(0)) / extent
    return eave + rise * families(xy, extent)[:, kind-1]
