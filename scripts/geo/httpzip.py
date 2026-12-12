"""Read individual members of a remote ZIP archive with HTTP range requests,
so the photographic textures of the CityGML city model never get downloaded."""
import io
import time
import urllib.request
import zipfile


class HttpFile(io.RawIOBase):
    def __init__(self, url, block=1 << 20):
        self.url = url
        self.block = block
        self.pos = 0
        self.cache = {}
        request = urllib.request.Request(url, method='HEAD', headers={'User-Agent': 'lyon-map-pipeline'})
        with urllib.request.urlopen(request, timeout=60) as response:
            self.size = int(response.headers['Content-Length'])

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset if whence == 0 else self.pos + offset if whence == 1 else self.size + offset
        return self.pos

    def _fetch(self, start, end):
        for attempt in range(8):
            try:
                request = urllib.request.Request(self.url, headers={
                    'Range': f'bytes={start}-{end - 1}', 'User-Agent': 'lyon-map-pipeline'})
                with urllib.request.urlopen(request, timeout=120) as response:
                    return response.read()
            except Exception as error:  # transient network error
                if attempt == 7:
                    raise
                time.sleep(2 + attempt * 4)

    def read(self, n=-1):
        if n < 0:
            n = self.size - self.pos
        n = min(n, self.size - self.pos)
        if n <= 0:
            return b''
        if n >= self.block * 4:
            data = self._fetch(self.pos, self.pos + n)
            self.pos += len(data)
            return data
        out = bytearray()
        while n > 0:
            index = self.pos // self.block
            if index not in self.cache:
                if len(self.cache) > 24:
                    self.cache.pop(next(iter(self.cache)))
                start = index * self.block
                self.cache[index] = self._fetch(start, min(self.size, start + self.block))
            chunk = self.cache[index]
            offset = self.pos - index * self.block
            piece = chunk[offset:offset + n]
            out += piece
            self.pos += len(piece)
            n -= len(piece)
        return bytes(out)

    def readinto(self, buffer):
        data = self.read(len(buffer))
        buffer[:len(data)] = data
        return len(data)


def open_zip(url):
    return zipfile.ZipFile(io.BufferedReader(HttpFile(url), buffer_size=1 << 16))
