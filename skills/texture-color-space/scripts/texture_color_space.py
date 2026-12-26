"""Join core glTF 2.0 texture uses to per-slot RGBA8 decode observations."""

import json
import math
import sys
from pathlib import Path


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('duplicate JSON field')
    return result


def number(token):
    value = float(token)
    if not math.isfinite(value):
        raise ValueError('expected finite numbers')
    return value


def load(path):
    if not path.is_file():
        raise ValueError('expected a regular file')
    with path.open('rb') as stream:
        raw = stream.read(2_097_153)
    if len(raw) > 2_097_152:
        raise ValueError('input exceeds 2 MiB')
    return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique,
                      parse_float=number, parse_constant=number)


def exact(row, *fields):
    if not isinstance(row, dict) or row.keys() != set(fields):
        raise ValueError(f"expected exactly {', '.join(fields)}")


def items(rows, field, limit, minimum=0):
    if not isinstance(rows, list) or not minimum <= len(rows) <= limit:
        raise ValueError(f'{field}: expected a list of {minimum} to {limit} items')
    return rows


def uint(value, field, maximum=2**32 - 1):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(f'{field}: expected integer from 0 to {maximum}')
    return value


def flag(value, field):
    if type(value) is not bool:
        raise ValueError(f'{field}: expected a boolean')
    return value


SLOTS = ('baseColorTexture', 'metallicRoughnessTexture', 'normalTexture',
         'occlusionTexture', 'emissiveTexture')
COLOR = {'baseColorTexture', 'emissiveTexture'}
FORMATS = ('VK_FORMAT_R8G8B8A8_UNORM', 'VK_FORMAT_R8G8B8A8_SRGB')


def core(row, field):
    if not isinstance(row, dict) or 'extensions' in row:
        raise ValueError(f'{field}: expected a core object without extensions')
    return row


def bindings(doc):
    core(doc, 'document')
    if core(doc.get('asset'), 'asset').get('version') != '2.0' or doc.get('extensionsUsed') or doc.get('extensionsRequired'):
        raise ValueError('expected extension-free glTF 2.0')
    images = items(doc.get('images'), 'images', 8192, 1)
    textures = items(doc.get('textures'), 'textures', 8192, 1)
    materials = items(doc.get('materials'), 'materials', 4096, 1)
    sources = []
    for texture in textures:
        source = uint(core(texture, 'texture').get('source'), 'texture.source', len(images) - 1)
        core(images[source], 'image')  # URI and buffer references remain inert.
        sources.append(source)
    uses = {}
    for i, material in enumerate(materials):
        core(material, 'material')
        pbr = core(material.get('pbrMetallicRoughness', {}), 'pbrMetallicRoughness')
        for slot in SLOTS:
            parent = pbr if slot in SLOTS[:2] else material
            if slot in parent:
                index = uint(core(parent[slot], slot).get('index'), slot, len(textures) - 1)
                uses[i, slot] = (index, sources[index])
    if not uses:
        raise ValueError('no core material texture uses')
    return uses


def audit(doc, data, filename):
    uses = bindings(doc)
    exact(data, 'document', 'views')
    if data['document'] != filename:
        raise ValueError('observation document name does not match the supplied file')
    observed = {}
    for row in items(data['views'], 'views', len(uses)):
        exact(row, 'material', 'slot', 'texture', 'format', 'manualDecode')
        if row['slot'] not in SLOTS or row['format'] not in FORMATS:
            raise ValueError('unsupported slot or view format')
        key = uint(row['material'], 'material'), row['slot']
        tex = uint(row['texture'], 'texture')
        if key in observed or key not in uses or uses[key][0] != tex:
            raise ValueError('duplicate view or mismatched material, slot or texture')
        manual = flag(row['manualDecode'], 'manualDecode')
        observed[key] = int(row['format'] == FORMATS[1]) + int(manual)

    roles, rows = {}, []
    for key, (tex, image) in uses.items():
        material, slot = key
        color = slot in COLOR
        roles.setdefault(image, set()).add(color)
        count = observed.get(key)
        if count is None:
            status = 'unknown'
        elif not color:
            status = 'unexpected_decode' if count else 'consistent'
        else:
            status = ('missing_decode', 'consistent', 'double_decode')[count]
        rows.append({'material': material, 'slot': slot, 'texture': tex, 'image': image,
                     'expected_rgb': 'sRGB' if color else 'linear',
                     'decode_count': count, 'status': status})
    return {'uses': rows, 'mixed_images': sorted(i for i, kinds in roles.items() if len(kinds) > 1)}


def main():
    try:
        if len(sys.argv) != 3:
            raise ValueError('usage: texture_color_space.py DOCUMENT.gltf VIEWS.json')
        path = Path(sys.argv[1])
        output = json.dumps(audit(load(path), load(Path(sys.argv[2])), path.name), allow_nan=False)
    except (OSError, ValueError, RecursionError, ArithmeticError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == '__main__':
    sys.exit(main())
