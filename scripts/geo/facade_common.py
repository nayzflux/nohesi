"""Settings shared by the facade survey (facade_index, facade_survey, facade_pack).

Everything heavy lives on the big drive: CityGML and texture sheets under
LYON_CITYGML, caches and contact sheets under LYON_FACADES.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CITYGML = Path(os.environ.get('LYON_CITYGML', 'F:/lyon-citygml'))
WORK = Path(os.environ.get('LYON_FACADES', 'F:/lyon-work/facades'))
sys.path.insert(0, str(WORK / 'lib'))

DISTRICTS = ['1ER', '2EME', '3EME', '4EME', '5EME', '6EME', '7EME', '8EME', '9EME']
SIZE = 240

_project = None


def local(east, north):
    """CC46 (EPSG:3946) to the game frame, as lyon_sources.local does."""
    global _project
    if _project is None:
        from pyproj import Transformer
        _project = Transformer.from_crs(3946, 4326, always_xy=True)
    lon, lat = _project.transform(east, north)
    return (lon - 4.83365) * 77800, (45.7578 - lat) * 111140
