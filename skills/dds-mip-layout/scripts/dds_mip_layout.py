"""Map tightly packed 2D block-compressed DDS subresources without decoding texels."""

import json
import os
import struct
import sys
from pathlib import Path

LEGACY = {b'DXT1': 8, b'DXT3': 16, b'DXT5': 16, b'ATI1': 8, b'ATI2': 16}
DXGI = {
    71: ('BC1_UNORM', 8), 72: ('BC1_UNORM_SRGB', 8),
    74: ('BC2_UNORM', 16), 75: ('BC2_UNORM_SRGB', 16),
    77: ('BC3_UNORM', 16), 78: ('BC3_UNORM_SRGB', 16),
    80: ('BC4_UNORM', 8), 81: ('BC4_SNORM', 8),
    83: ('BC5_UNORM', 16), 84: ('BC5_SNORM', 16),
    95: ('BC6H_UF16', 16), 96: ('BC6H_SF16', 16),
    98: ('BC7_UNORM', 16), 99: ('BC7_UNORM_SRGB', 16),
}


def layout(path):
    if not path.is_file():
        raise ValueError('expected a regular DDS file')
    with path.open('rb') as stream:
        size = os.fstat(stream.fileno()).st_size
        header = stream.read(148)
    if len(header) < 128 or header[:4] != b'DDS ':
        raise ValueError('missing DDS header or magic')
    length, flags, h, w, pitch, depth, count = struct.unpack_from('<7I', header, 4)
    pf_size, pf_flags, fourcc = struct.unpack_from('<II4s', header, 76)
    caps, caps2 = struct.unpack_from('<II', header, 108)
    if length != 124 or pf_size != 32 or not pf_flags & 4:
        raise ValueError('expected 124-byte header and 32-byte FOURCC pixel format')
    if flags & 0x1007 != 0x1007 or not caps & 0x1000 or flags & 8:
        raise ValueError('missing basic DDS fields or unsupported pitch flag')
    if not w or not h or depth > 1 or caps2 & 0x20FE00 or flags & 0x800000:
        raise ValueError('expected a nonempty 2D texture, not a cube or volume')
    if flags & 0x20000:
        if not 1 <= count <= max(w, h).bit_length():
            raise ValueError('impossible mip count')
    elif count > 1:
        raise ValueError('mip count without DDSD_MIPMAPCOUNT')
    else:
        count = 1

    offset, slices = 128, 1
    if fourcc == b'DX10':
        if len(header) < 148:
            raise ValueError('short DDS_HEADER_DXT10')
        fmt, dimension, misc, slices, _ = struct.unpack_from('<5I', header, 128)
        if fmt not in DXGI or dimension != 3 or misc & 4 or not 1 <= slices <= 2048:
            raise ValueError('unsupported DXGI format, dimension, cube or array size')
        name, block = DXGI[fmt]
        offset = 148
    elif fourcc in LEGACY:
        name, block = fourcc.decode('ascii'), LEGACY[fourcc]
    else:
        raise ValueError('unsupported legacy FOURCC')

    levels = []
    for layer in range(slices):
        for mip in range(count):
            width, height = max(1, w >> mip), max(1, h >> mip)
            row = ((width + 3) // 4) * block
            length = row * ((height + 3) // 4)
            if offset + length > size:
                raise ValueError(f'truncated slice {layer}, mip {mip}: need end {offset + length}, have {size}')
            levels.append({'slice': layer, 'mip': mip, 'width': width, 'height': height,
                           'row_bytes': row, 'offset': offset, 'length': length})
            offset += length
    declared = pitch if flags & 0x80000 else None
    return {'format': name, 'block_bytes': block, 'array_size': slices, 'mip_count': count,
            'declared_linear_size': declared, 'file_bytes': size,
            'linear_size_matches': None if declared is None else declared == levels[0]['length'],
            'levels': levels, 'trailing_bytes': size - offset}


def main():
    try:
        if len(sys.argv) != 2:
            raise ValueError('usage: dds_mip_layout.py FILE.dds')
        output = json.dumps(layout(Path(sys.argv[1])), allow_nan=False)
    except (OSError, ValueError, struct.error) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == '__main__':
    sys.exit(main())
