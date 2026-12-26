"""Check the level index of an offline 2D RGBA8 KTX 2 file, without decompression."""

import json
import os
import struct
import sys
from pathlib import Path

IDENTIFIER = b'\xabKTX 20\xbb\r\n\x1a\n'


def read_exact(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise ValueError('short header, index or descriptor')
    return data


def index(stream):
    size = os.fstat(stream.fileno()).st_size
    if read_exact(stream, 12) != IDENTIFIER:
        raise ValueError('expected KTX 2 identifier')
    (fmt, unit, width, height, depth, layers, faces, count, scheme,
     dfd, dfd_len, kvd, kvd_len, sgd, sgd_len) = struct.unpack('<13IQQ', read_exact(stream, 68))
    if fmt not in (37, 43) or unit != 1 or not width or not height or depth or layers or faces != 1:
        raise ValueError('expected single-face, non-array RGBA8 UNORM or SRGB 2D texture')
    if scheme not in (0, 2, 3) or sgd or sgd_len:
        raise ValueError('expected none, Zstandard or ZLIB with no global data')
    if count > max(width, height).bit_length():
        raise ValueError('too many mip levels for dimensions')
    records = max(1, count)
    entries = list(struct.iter_unpack('<QQQ', read_exact(stream, records * 24)))
    if dfd != stream.tell() or dfd_len < 28 or dfd_len % 4 or dfd + dfd_len > size:
        raise ValueError('invalid DFD extent')
    if struct.unpack('<I', read_exact(stream, 4))[0] != dfd_len:
        raise ValueError('DFD total size disagrees with index')
    cursor = dfd + dfd_len
    if kvd_len:
        if kvd != cursor or kvd_len % 4 or kvd + kvd_len > size:
            raise ValueError('invalid key/value extent')
        cursor += kvd_len
    elif kvd:
        raise ValueError('unexpected offset for absent key/value data')

    # RGBA8 and these metadata sections are multiples of four. Supercompressed
    # payloads have byte alignment. Neither branch requires inter-level padding.
    levels = []
    order = list(reversed(range(records)))
    for mip in order:
        offset, length, raw = entries[mip]
        w, h = max(1, width >> mip), max(1, height >> mip)
        if offset != cursor or not length or offset + length > size:
            raise ValueError(f'level {mip}: expected start {cursor} and nonempty in-file payload')
        if raw != w * h * 4 or (scheme == 0 and length != raw):
            raise ValueError(f'level {mip}: lengths inconsistent with RGBA8 or compression scheme')
        levels.append({'level': mip, 'width': w, 'height': h, 'byteOffset': offset,
                       'byteLength': length, 'uncompressedByteLength': raw})
        cursor += length
    if cursor != size:
        raise ValueError('unassigned bytes after final payload')
    return {'vkFormat': fmt, 'levelCount': count, 'supercompressionScheme': scheme,
            'physical_order': order, 'levels': levels[::-1], 'file_bytes': size}


def main():
    try:
        if len(sys.argv) != 2:
            raise ValueError('usage: ktx2_level_index.py FILE.ktx2')
        path = Path(sys.argv[1])
        if not path.is_file():
            raise ValueError('expected a regular KTX 2 file')
        with path.open('rb') as stream:
            output = json.dumps(index(stream), allow_nan=False)
    except (OSError, ValueError, struct.error) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == '__main__':
    sys.exit(main())
