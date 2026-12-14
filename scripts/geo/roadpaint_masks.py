"""Indexed access to temporary road-ink rasters. Never reads the network."""
from functools import lru_cache
import struct
import zlib
from roadpaint_scan import Grid, WIDTH, np, digest


class Masks(Grid):
    def __init__(self, overview=False):
        super().__init__(overview)
        if (self.folder/"survey.tag").read_text() != digest():
            raise ValueError("Corridor and image runs differ")

    @lru_cache(maxsize=12)
    def row(self, n):
        if not self.own(n).exists():
            return {}
        data = self.own(n).read_bytes()
        chunks = {}
        p = 0
        while p < len(data):
            k, size = struct.unpack_from("<HI", data, p)
            p += 6
            chunks[k] = data[p:p+size]
            p += size
        if p != len(data):
            raise ValueError("Invalid row index")
        return chunks

    @lru_cache(maxsize=38)
    def decode(self, row, group):
        part = self.row(row).get(group)
        if part is None:
            return
        data = np.frombuffer(zlib.decompress(part), "u1")
        faint, strong = np.unpackbits(data).reshape(2, 512, WIDTH)
        return faint+strong

    def crop(self, x, y, w, h):
        canvas = np.zeros((h, w), "u1")
        for r in range(y//512, (y+h-1)//512+1):
            for c in range(x//WIDTH, (x+w-1)//WIDTH+1):
                cell = self.decode(r, c)
                if cell is not None:
                    u, v = c*WIDTH-x, r*512-y
                    left, top = max(u, 0), max(v, 0)
                    view = canvas[top:v+512, left:u+WIDTH]
                    H, W = view.shape
                    view[:] = cell[top-v:top-v+H, left-u:left-u+W]
        return canvas

    def pieces(self, first, last, halo=120):
        # Keep a rolling raster of adjacent rows (never the whole city).
        # A feature on a window boundary is owned by its centre.
        for r in range(first, last+1, 3):
            groups = sorted(set().union(*(self.row(k) for k in range(r,r+3))))
            for group in groups:
                x, y = group*WIDTH-halo, r*512-halo
                yield x, y, self.crop(x, y, WIDTH+2*halo, 1536+2*halo)
