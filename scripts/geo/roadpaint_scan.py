"""Mask the native 5 cm COG on measured streets. No orthophoto in the game.

Run node scripts/roadpaint-corridors.mjs first. --fetch streams a single
contiguous CC46 range per row and discards all the JPEG bytes after decoding.
The two retained bits distinguish faint and strong white markings. The image
is sampled every 5 cm. The publisher quotes 10 cm horizontal accuracy.
"""
import argparse
import hashlib
import math
import os
from pathlib import Path
import struct
import sys
import time
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ortho
from ortho import cv, np, forward, reverse

ROOT = Path(os.environ.get("LYON_ROADPAINT", "F:/lyon-work/roadpaint"))
PIECES = 8  # JPEG blocks per working window
WIDTH = PIECES * 512
HALO = 20
VERSION = b"paint1"
BUDGET = 1_450_000_000


def corridors():
    return np.fromfile(ROOT/"corridors.bin", "<f4").reshape(-1, 12)


def digest():
    return hashlib.sha256(VERSION + (ROOT/"corridors.bin").read_bytes() +
                          ortho.ETAG.encode()).hexdigest()[:16]


def read_range(start, length, fetch, keep=False):
    # A COG range is keyed on the same strong ETag as the existing 10 cm overview.
    end = start+length-1
    cache = ROOT / f"{start}-{length}.index"
    if keep and cache.exists() and cache.stat().st_size == length:
        return cache.read_bytes()
    if not fetch:
        raise FileNotFoundError(cache)
    if start < 0 or end >= ortho.size or not 1 <= length <= 32_000_000:
        raise ValueError(f"Unbounded survey read {start}..{end}")
    for attempt in range(4):
        try:
            headers = dict(Range=f"bytes={start}-{end}")
            headers["If-Match"] = ortho.ETAG
            with ortho.session.get(ortho.URL, headers=headers, stream=True, timeout=(15, 75)) as response:
                response.raise_for_status()
                if (response.status_code != 206 or
                    response.headers.get("Content-Range") != f"bytes {start}-{end}/{ortho.size}" or
                    response.headers.get("ETag", ortho.ETAG) != ortho.ETAG):
                    raise ValueError("Orthophoto source or range changed")
                data = response.raw.read(length)
                if len(data) != length:
                    raise IOError("Truncated JPEG range")
                if keep:
                    cache.write_bytes(data)
                return data
        except (ortho.requests.RequestException, IOError):
            if attempt == 3:
                raise
            time.sleep(2**(attempt+1))


class Grid:
    def __init__(self, overview=False):
        self.overview = overview
        self.scale = 10 if overview else 20
        self.e, self.n = 1831000., 5195000.
        self.folder = ROOT / ("10cm" if overview else "5cm")

    def project(self, x, z):
        e, n = forward.transform(4.83365+x/77800, 45.7578-z/111140)
        return (e-self.e)*self.scale, (self.n-n)*self.scale

    def unproject(self, u, v):
        lon, lat = reverse.transform(self.e+u/self.scale, self.n-v/self.scale)
        return (lon-4.83365)*77800, (45.7578-lat)*111140

    def pixel_roads(self):
        rows = corridors()
        a, b = rows[:, :4].astype("d").reshape(-1, 2).T
        x, y = self.project(a, b)
        half = np.maximum(rows[:, 4], rows[:, 5])+.52
        coords = np.column_stack((x, y)).reshape(-1, 4)
        return np.rint(np.column_stack((coords-.5, 2*half*self.scale))).astype("i")

    def own(self, row):
        return self.folder/f"{row:04d}.mask"

    def jobs(self):
        lines = self.pixel_roads()
        lo = np.minimum(lines[:, 1], lines[:, 3])-lines[:, 4]//2
        hi = np.maximum(lines[:, 1], lines[:, 3])+lines[:, 4]//2
        jobs = {}
        for r in range(int(lo.min()//512), int(hi.max()//512)+1):
            ix = (lo <= (r+1)*512) & (hi >= r*512)
            if not np.any(ix):
                continue
            local = lines[ix]
            x0 = np.minimum(local[:, 0], local[:, 2])-local[:, 4]//2
            x1 = np.maximum(local[:, 0], local[:, 2])+local[:, 4]//2
            left, right = int(x0.min()//512), int(x1.max()//512)
            jobs[r] = left, right, local, x0, x1
        return jobs


class Source:
    def __init__(self, grid, fetch=False):
        self.fetch = fetch
        self.grid = grid
        if grid.overview:
            # Offline use of the existing overview cache only.
            self.low = ortho.Survey(False)
            self.table, self.offset, self.length = self.low.table, self.low.offset, self.low.length
            return
        try:
            h = ortho.chunk(0, 32768, False)
        except FileNotFoundError:
            h = read_range(0, 32768, fetch, True)
        if h[:4] != b'II+\x00':
            raise ValueError("Expected BigTIFF, little endian")
        p = struct.unpack_from("<Q", h, 8)[0]
        count = struct.unpack_from("<Q", h, p)[0]
        tags = {k: (n, v) for k, t, n, v in struct.iter_unpack("<HHQQ", h[p+8:p+8+20*count])}
        step = struct.unpack_from("<dd", h, tags[33550][1])
        corner = struct.unpack_from("<dd", h, tags[33922][1]+24)
        if step != (.05, .05) or corner != (grid.e, grid.n):
            raise ValueError("Unexpected 5 cm CC46 transform")
        if tags[322][1] != 512 or tags[323][1] != 512 or tags[259][1] != 7:
            raise ValueError("Not a 512 px JPEG COG")
        columns = math.ceil(tags[256][1]/512)
        n, start = tags[347]
        self.table = h[start:start+n-2]
        n, start = tags[324]
        self.offset = np.frombuffer(read_range(start, n*8, fetch, True), "<u8").reshape(-1, columns)
        self.length = np.frombuffer(read_range(tags[325][1], n*4, fetch, True), "<u4").reshape(-1, columns)

    def range(self, row, left, right):
        start = int(self.offset[row, left])
        return start, int(self.offset[row, right])+int(self.length[row, right])-start

    def read(self, row, left, right):
        if self.grid.overview:
            if row not in self.low.rows:
                raise ValueError("Outside cached overview")
            return self.low.region(row)[0], self.low.read(row)
        start, length = self.range(row, left, right)
        return start, read_range(start, length, self.fetch)

    def image(self, row, col, src):
        start, strip = src
        p = int(self.offset[row, col])-start
        n = int(self.length[row, col])
        if p < 0 or p+n > len(strip):
            return
        raw = self.table + strip[p+2:p+n]
        image = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_GRAYSCALE)
        if image is None or image.shape != (512, 512):
            raise ValueError(f"Bad JPEG in {row},{col}")
        return image


def contrast(image, mask, scale):
    # A narrow, bright stroke on much darker pavement. Local intensity
    # compensates for cast shadows. Reject single light/dark steps (walls,
    # shadows or kerbs) unless a darker background also crosses the stroke.
    k = (scale*3//2)|1
    bg = cv.blur(image, (k, k))
    local = cv.subtract(image, bg)
    opening = cv.morphologyEx(image, cv.MORPH_TOPHAT, np.ones((scale, scale), "u1"))
    bright = cv.compare(local, 27, cv.CMP_GT) & cv.compare(opening, 28, cv.CMP_GT)
    any_ink = cv.compare(local, 15, cv.CMP_GT) & cv.compare(opening, 16, cv.CMP_GT)
    if scale == 20:
        # Keep dash corners centred. 2x2 opening by itself adds a +1px shift.
        any_ink = cv.morphologyEx(any_ink, cv.MORPH_OPEN, np.ones((2, 2), "u1"))
        any_ink[:-1, :-1] = any_ink[1:, 1:]
    any_ink &= mask
    bright &= any_ink
    return any_ink, bright


def scan_row(survey, slots, jobs, row):
    left, right, local, x0, x1 = jobs[row]
    result = []
    for group in range(left//PIECES, right//PIECES+1):
        col = group*PIECES
        x, y = col*512-HALO, row*512-HALO
        mask = np.zeros((512+2*HALO, WIDTH+2*HALO), np.uint8)
        draw = local[(x0 <= x+WIDTH+HALO) & (x1 >= x+HALO)]
        for a,b,c,d,w in draw.tolist():
            cv.line(mask, (a-x,b-y), (c-x,d-y), 255, w)
        if not cv.countNonZero(mask):
            continue
        pixels = np.zeros_like(mask)
        for i in (-1, 0, 1):
            if row+i not in slots: continue
            for j in range(-1, PIECES+1):
                u, v = HALO+j*512, HALO+i*512
                xmin, ymin = max(0,u), max(0,v)
                out = pixels[ymin:v+512, xmin:u+512]
                h, w = out.shape
                if not cv.countNonZero(mask[max(0,ymin-HALO):v+512+HALO,max(0,xmin-HALO):u+512+HALO]):
                    continue
                block = survey.image(row+i, col+j, slots[row+i])
                if block is not None:
                    out[:] = block[ymin-v:ymin+h-v, xmin-u:xmin+w-u]
        parts = contrast(pixels, mask, survey.grid.scale)
        data = b"".join(np.packbits(part[HALO:-HALO,HALO:-HALO]).tobytes() for part in parts)
        compressed = zlib.compress(data, 3)
        result.append(struct.pack("<HI", group, len(compressed))+compressed)
    return b"".join(result)


def scan(args):
    cv.setNumThreads(1)
    grid = Grid(args.overview)
    grid.folder.mkdir(parents=True, exist_ok=True)
    tag = grid.folder/"survey.tag"
    if tag.exists() and tag.read_text() != digest():
        raise ValueError("Stale road mask. Use a fresh LYON_ROADPAINT working directory.")
    tag.write_text(digest())
    survey = Source(grid, args.fetch)
    jobs = grid.jobs()
    center = int(grid.project(0.,0.)[1]//512)
    rows = sorted(jobs)
    if args.rows:
        rows = sorted(sorted(rows, key=lambda row: abs(center-row))[:args.rows])
    size = sum(survey.range(r, *jobs[r][:2])[1] for r in rows)
    print("image", grid.scale, "px/m", len(rows), "rows", min(rows), max(rows), "bytes", size, flush=True)
    if not args.fetch and not args.overview:
        return
    used = sum(p.stat().st_size for p in ROOT.rglob('*') if p.is_file())
    t0 = time.monotonic()
    slots = {}
    received = written = done = 0
    for i, row in enumerate(rows):
        if grid.own(row).exists():
            continue
        for stale in list(slots):
            if stale < row-1: del slots[stale]
        for j in (row-1, row, row+1):
            if j in jobs and j not in slots:
                left, right = jobs[j][:2]
                # Include one neighbour JPEG on each side so every block
                # has a full filter halo, including along range boundaries.
                slots[j] = survey.read(j, left-1, right+1)
                received += len(slots[j][1])
        mask = scan_row(survey, slots, jobs, row)
        written += len(mask)
        if used+written > BUDGET:
            raise ValueError("Survey mask would exceed the 1.45 GB scratch budget")
        tmp = grid.own(row).with_suffix(".tmp")
        tmp.write_bytes(mask)
        tmp.replace(grid.own(row))
        done += 1
        if done < 4 or done%10 == 0:
            print(i+1, row, f"{received/1e6:.1f} MB streamed, {written/1e6:.1f} MB retained",
                  round(time.monotonic()-t0,1), flush=True)
    print("rows completed", done, "received", received, "saved", written, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--overview", action="store_true", help="Diagnostic run on the 10 cm local cache only")
    p.add_argument("--rows", type=int, help="Short calibration run nearest the city centre")
    scan(p.parse_args())
