"""Read single-part Stellar CSO v2 images into temporary Xbox disc images."""
import ctypes
import ctypes.util
from functools import cache
import struct

SECTOR = 2048
DESCRIPTOR = 32
SIGNATURE = b'MICROSOFT*XBOX*MEDIA'
HEADER = struct.Struct('<4sIQIBBH')
U32 = struct.Struct('<I')
COMPRESSED = 1 << 31


class InvalidCSO(ValueError):
    """An unsupported layout or an inconsistent sector in a candidate CSO."""


def volume(sector, size):
    """Check both XDVDFS markers and the root directory bounds."""
    if (len(sector) != SECTOR or not sector.startswith(SIGNATURE)
            or not sector.endswith(SIGNATURE) or size % SECTOR):
        return False
    root, length = struct.unpack_from('<II', sector, 20)
    return root > DESCRIPTOR and 0 < length <= size - root * SECTOR


def is_xiso(path, size):
    if size < (DESCRIPTOR + 2) * SECTOR or size % SECTOR:
        return False
    with path.open('rb') as src:
        src.seek(DESCRIPTOR * SECTOR)
        return volume(src.read(SECTOR), size)


@cache
def _lz4():
    # No new mandatory dependency for files that do not use Stellar CSO.
    name = ctypes.util.find_library('lz4')
    if not name:
        raise InvalidCSO('liblz4 unavailable')
    try:
        decode = ctypes.CDLL(name).LZ4_decompress_safe
    except (OSError, AttributeError) as exc:
        raise InvalidCSO('cannot load liblz4') from exc
    decode.argtypes = (ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int)
    decode.restype = ctypes.c_int
    return decode


def _read(src, size):
    value = src.read(size)
    if len(value) != size:
        raise InvalidCSO('truncated CSO')
    return value


def _layout(header, size):
    if len(header) != HEADER.size:
        return None
    magic, start, expanded, block, version, shift, reserved = HEADER.unpack(header)
    if (magic, start, block, version, shift, reserved) != (b'CISO', 24, SECTOR, 2, 2, 0):
        return None
    count, remainder = divmod(expanded, SECTOR)
    # Each sector needs one index word and at least a length and payload.
    if remainder or count < DESCRIPTOR + 2 or 28 + 12 * count > size:
        raise InvalidCSO('invalid declared image size')
    return count


def _offset(entry):
    return (entry & (COMPRESSED - 1)) * 4


def _sector(src, current, following, buffer, last=False):
    start, end = _offset(current), _offset(following)
    if src.tell() != start or not start < end <= start + SECTOR:
        raise InvalidCSO('invalid sector offsets or split CSO')
    if current & COMPRESSED:
        length, = U32.unpack(_read(src, 4))
        if not 0 < length <= SECTOR - 4:
            raise InvalidCSO('bad LZ4 block length')
        packed = _read(src, length)
        if _lz4()(packed, buffer, length, SECTOR) != SECTOR:
            raise InvalidCSO('bad LZ4 sector')
        data = buffer.raw
    else:
        data = _read(src, SECTOR)
    # Stellar rounds each start up to four bytes, but truncates the
    # final index word before adding the trailing file padding.
    pos = src.tell()
    expected = (pos if last else pos + 3) & ~3
    if end != expected:
        raise InvalidCSO('sector length does not match index')
    if not last and end > pos:
        _read(src, end - pos)
    return data


def _probe(src, count, size):
    # Reject split or truncated images before allocating the index.
    src.seek(HEADER.size)
    first, = U32.unpack(_read(src, 4))
    src.seek(HEADER.size + count * 4)
    last, = U32.unpack(_read(src, 4))
    if (_offset(first) != HEADER.size + 4 * (count + 1) or last & COMPRESSED
            or not 0 <= size - _offset(last) <= 1027):
        raise InvalidCSO('invalid index bounds or split CSO')
    src.seek(HEADER.size + DESCRIPTOR * 4)
    entry, following = struct.unpack('<II', _read(src, 8))
    pos = _offset(entry)
    if pos < HEADER.size + 4 * (count + 1) or _offset(following) > size:
        raise InvalidCSO('invalid volume descriptor offset')
    src.seek(pos)
    data = _sector(src, entry, following, ctypes.create_string_buffer(SECTOR))
    return volume(data, count * SECTOR)


def expand(source, dest):
    """Write the exact XISO sectors to a new file. Never replace a source."""
    size = source.stat().st_size
    with source.open('rb') as src:
        count = _layout(_read(src, HEADER.size), size)
        if count is None or not _probe(src, count, size):
            raise InvalidCSO('not a Stellar Xbox image')
        src.seek(HEADER.size)
        table = _read(src, 4 * (count + 1))
        buffer = ctypes.create_string_buffer(SECTOR)
        current, = U32.unpack_from(table)
        with dest.open('xb') as out:
            for index in range(count):
                following, = U32.unpack_from(table, (index + 1) * 4)
                out.write(_sector(src, current, following, buffer, index + 1 == count))
                current = following
            tail = src.read(1025)
            if len(tail) > 1024 or any(tail):
                raise InvalidCSO('unexpected trailing data')


def prepare(files, directory, profile):
    """Only Xbox/auto trials change the stored member from CSO to XISO."""
    if profile not in ('auto', 'xbox'):
        return files
    prepared = []
    names = {p.name for p in files}
    for path in files:
        with path.open('rb') as src:
            magic = src.read(4)
        if path.suffix.lower() != '.xci' and magic == b'CISO':
            # Use a private subdirectory even when the input already ends
            # in .iso or another game has the same stem.
            dest = directory / str(len(prepared)) / path.with_suffix('.iso').name
            dest.parent.mkdir(parents=True)
            try:
                expand(path, dest)
            except InvalidCSO as exc:
                dest.unlink(missing_ok=True)
                print('Keeping original CSO', path.name, str(exc), flush=True)
            else:
                if dest.name != path.name and dest.name in names:
                    raise ValueError(f'Duplicate expanded file name {dest.name}')
                names.add(dest.name)
                print('Expanded', path.name, path.stat().st_size, 'bytes. Restores as',
                      dest.name, dest.stat().st_size, 'bytes', flush=True)
                path = dest
        prepared.append(path)
    return prepared
