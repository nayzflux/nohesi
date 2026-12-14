"""Verify the correspondence between municipal meshes and their OSM fallback.

The source contains both additions and removals, sometimes on distinct
tiles. Keep the existing surveys intact. A municipal export can then be
refreshed without invalidating the independent OSM and CityGML caches.
"""
import gzip
import hashlib
import pickle
from typing import NamedTuple

from roof_source import WORK, block, footprint_key

OUT = WORK / 'municipal'


class Extension(NamedTuple):
    start: int
    skipped: set
    meshes: list
    stamp: bytes


def extension(key, municipal, tiles, models):
    version, start, removed, meshes = block(municipal,key)[:4]
    if version != 1 or start != len(block(models,key)):
        raise ValueError(f'Unexpected municipal model offset or version on {key}')
    shells = block(tiles,key)[3]
    skipped = set()
    for index, handle in removed:
        if not (0 <= index < len(shells)) or footprint_key(shells[index][3]) != handle:
            raise ValueError(f'Stale municipal replacement on {key}/{index}')
        skipped.add(handle)
    # Also invalidate a cache when the order of the new meshes changes.
    stamp = hashlib.sha256(municipal[key].encode('ascii')).digest()
    return Extension(start, skipped, meshes, stamp)


def cached(path, ext):
    if not ext.meshes:
        return {}
    if path.exists():
        stamp, observations = pickle.loads(gzip.decompress(path.read_bytes()))
        if stamp == ext.stamp:
            return observations


def additions(key, municipal, tiles, models, ready=False):
    ext = extension(key, municipal, tiles, models)
    records = cached(OUT / f'{key}.pkl.gz', ext)
    if records is None:
        if ready:
            return {}, set()
        raise ValueError(f'Run scripts/roof-survey.py --municipal for tile {key}')
    return records, ext.skipped
