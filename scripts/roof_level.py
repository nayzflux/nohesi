"""Read game roof peaks from Python. No rendering or GIS dependencies."""
import base64
import json
from pathlib import Path
import struct

TABLE = Path(__file__).resolve().parents[1]/'src/map/roof-level.js'


def checksum(rings):
    h = 2166136261
    for n in rings[0]:
        h = ((h ^ (n & 65535)) * 16777619) & 0xffffffff
    v = ((h>>28)<<4) | (h&15)
    for hole in rings[1:]:
        for n in (len(hole),*hole):
            v = ((v^n)*16777619)&255
    return v


def encode(records):
    raw = bytearray()
    for handle,(top,check) in sorted(records.items()):
        raw.extend(struct.pack('<3sHB',handle.to_bytes(3,'little'),round(top*10),check))
    return base64.b64encode(raw).decode('ascii')


def roof_levels():
    """Return {integer tile ID: {integer footprintKey: absolute metres NGF}}."""
    data = TABLE.read_text('ascii')
    packed = json.loads(data[data.index('{'):data.rindex('}')+1])
    return {int(key):{int.from_bytes(i,'little'):h/10 for i,h,_ in
                      struct.iter_unpack('<3sHB',base64.b64decode(value))}
            for key,value in packed.items()}
