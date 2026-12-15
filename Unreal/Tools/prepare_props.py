"""Merge the selected glTF variant and bake node transforms before UE import."""
import json
from pathlib import Path
import numpy as np
from download_city import root, models


def prepare(name):
    folder = root / name
    data = json.loads((folder / (name + '.gltf')).read_bytes())
    raw = (folder / data['buffers'][0]['uri']).read_bytes()
    parts = []
    indices = []
    offset = 0

    def read(index, width):
        acc = data['accessors'][index]
        view = data['bufferViews'][acc['bufferView']]
        start = view.get('byteOffset', 0) + acc.get('byteOffset', 0)
        dtype = {5126: '<f4', 5125: '<u4', 5123: '<u2', 5121: 'u1'}[acc['componentType']]
        stride = view.get('byteStride', width * np.dtype(dtype).itemsize)
        return np.ndarray((acc['count'], width), dtype, raw, start,
                          strides=(stride, np.dtype(dtype).itemsize))

    for node in data['nodes']:
        if 'mesh' not in node or 'aged' in node['name'] or 'rust' in node['name']:
            continue
        x, y, z, w = node.get('rotation', [0, 0, 0, 1])
        rotation = np.array([
            [1-2*y*y-2*z*z, 2*x*y-2*z*w, 2*x*z+2*y*w],
            [2*x*y+2*z*w, 1-2*x*x-2*z*z, 2*y*z-2*x*w],
            [2*x*z-2*y*w, 2*y*z+2*x*w, 1-2*x*x-2*y*y]
        ])
        for primitive in data['meshes'][node['mesh']]['primitives']:
            attrs = primitive['attributes']
            vertices = read(attrs['POSITION'], 3) * node.get('scale', [1, 1, 1])
            vertices = vertices @ rotation.T + node.get('translation', [0, 0, 0])
            normals = read(attrs['NORMAL'], 3) @ rotation.T
            uv = read(attrs['TEXCOORD_0'], 2)
            parts.append(np.hstack((vertices, normals, uv)))
            indices.append(read(primitive['indices'], 1).astype('uint32') + offset)
            offset += len(vertices)

    vertices = np.vstack(parts)
    center = (vertices[:, :3].min(axis=0) + vertices[:, :3].max(axis=0)) / 2
    center[1] = vertices[:, 1].min()
    vertices[:, :3] -= center
    print(name, np.ptp(vertices[:, :3], axis=0), len(vertices))
    views = []
    accessors = []
    output = bytearray()
    for array, kind in [(vertices[:, :3], 'VEC3'), (vertices[:, 3:6], 'VEC3'),
                        (vertices[:, 6:], 'VEC2'), (np.vstack(indices), 'SCALAR')]:
        integer = kind == 'SCALAR'
        array = array.astype('<u4' if integer else '<f4')
        accessors.append(dict(bufferView=len(views), componentType=5125 if integer else 5126,
                              count=len(array), type=kind, min=array.min(axis=0).tolist(),
                              max=array.max(axis=0).tolist()))
        views.append(dict(buffer=0, byteLength=array.nbytes, byteOffset=len(output)))
        output.extend(array.tobytes())

    mesh = dict(name=name, primitives=[dict(attributes={'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2},
                                           indices=3)])
    merged = dict(asset={'version': '2.0'}, scene=0, scenes=[{'nodes': [0]}],
                  nodes=[dict(name=name, mesh=0)], meshes=[mesh], accessors=accessors,
                  bufferViews=views, buffers=[dict(uri='Merged.bin', byteLength=len(output))])
    (folder / 'Merged.bin').write_bytes(output)
    (folder / ('SM_' + name + '.gltf')).write_text(json.dumps(merged))


for model in models:
    prepare(model)
