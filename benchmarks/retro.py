"""Header and volume checks for the Archive homebrew benchmark."""
import re
import struct

SECTOR = 2048
CDI_SECTOR = 2336
CDI_HINT = 0x20000
DC_HEADER = b'SEGA SEGAKATANA SEGA ENTERPRISES'
PVD = b'\x01CD001\x01'


def ps2_volume(path, header, size):
    """Read only the ISO root directory and its bounded SYSTEM.CNF extent."""
    volume = header[16*SECTOR:17*SECTOR]
    if (size % SECTOR or len(volume) != SECTOR or not volume.startswith(PVD)
            or volume[128:132] != b'\0\x08\x08\0' or volume[156] < 34):
        return False

    def extent(record, maximum):
        sector, length = struct.unpack_from('<I4xI', record, 2)
        if (sector != int.from_bytes(record[6:10], 'big')
                or length != int.from_bytes(record[14:18], 'big')
                or not 0 < length <= maximum or sector < 17 or sector * SECTOR + length > size):
            return b''
        src.seek(sector * SECTOR)
        return src.read(length)

    with path.open('rb') as src:
        root = extent(volume[156:190], 1024*1024)
        pos = 0
        while pos < len(root):
            length = root[pos]
            if not length:
                pos = (pos // SECTOR + 1) * SECTOR
                continue
            rec = root[pos:pos+length]
            if len(rec) != length or length < 34 or 33 + rec[32] > length:
                return False
            name = rec[33:33+rec[32]].upper()
            if name in (b'SYSTEM.CNF', b'SYSTEM.CNF;1') and not rec[25] & 2:
                cfg = extent(rec, 65536)
                return bool(re.search(rb'(?im)^[ \t]*BOOT2[ \t]*=[ \t]*cdrom0?:[\\/]', cfg))
            pos += length
    return False


def cdi_start(path):
    """Find the data track in single-file 2336-byte Mode 2 CDI images."""
    with path.open('rb') as src:
        if src.seek(0, 2) < 17*CDI_SECTOR:
            return None
        src.seek(-8, 2)
        version, length = struct.unpack('<II', src.read(8))
        if version != 0x80000006 or not 8 <= length < src.tell():
            return None
        src.seek(0)
        first = src.read(4 * 1024 * 1024)
        offset = first.find(DC_HEADER)
        pvd = offset + 16 * CDI_SECTOR
        if offset >= 8 and first[pvd:pvd+len(PVD)] == PVD:
            return offset - 8
    return None


def detect(path, data, size):
    suffix = path.suffix.lower()
    if (size >= 512 and not size % 2 and data[256:260] == b'SEGA'
            and data[260:272].startswith((b' MEGA DRIVE', b' GENESIS', b' EVERDRIVE', b' MEGADRIVE'))
            and 0 < int.from_bytes(data[4:8], 'big') < size):
        return 'megadrive'
    for offset in (0x7ff0, 0x3ff0, 0x1ff0):
        if len(data) >= offset+16 and data[offset:offset+8] == b'TMR SEGA':
            region = data[offset+15] >> 4
            if region in (5, 6, 7):
                return 'gg'
            if region in (3, 4):
                # Several Game Gear homebrews use an SMS region byte.
                return 'gg' if suffix == '.gg' else 'sms'
    if (size >= 8192 and not size % 2 and
            (data[256:263] == b'NEO-GEO' or (data[256:262] == b'EN-OEG' and data[263:264] == b'O'))):
        return 'neogeo'
    if suffix == '.pce' and size >= 8192 and size % 8192 in (0, 512):
        vectors = struct.unpack_from('<5H', data, size % 8192 + 0x1ff6)
        if 0xe000 <= vectors[-1] < 0xfff6 and sum(0xe000 <= v < 0xfff6 for v in vectors) >= 3:
            return 'pce'
    if suffix in ('.a26', '.a52') and size in (2048, 4096, 8192, 16384, 32768, 65536):
        with path.open('rb') as src:
            src.seek(-4, 2)
            tail = src.read(4)
        if suffix == '.a26' and 0x1000 <= (int.from_bytes(tail[:2], 'little') & 0x1fff) < 0x1ffa:
            return 'a2600'
        if suffix == '.a52' and 0x4000 <= int.from_bytes(tail[2:], 'little') < 0xbffd:
            return 'a5200'
    if (data[1:10] == b'ATARI7800' and size > 128 and
            int.from_bytes(data[49:53], 'big') == size-128):
        return 'a7800'
    if (data.startswith(b'LYNX') and data[8:10] == b'\1\0' and size > 64
            and int.from_bytes(data[4:6], 'little') in (0x100, 0x200, 0x400, 0x800)):
        return 'lynx'
    if (suffix in ('.j64', '.rom') and size in (2 << 20, 4 << 20, 6 << 20)
            and data[0x400:0x404] == b'\4'*4
            and 0x800000 <= int.from_bytes(data[0x404:0x408], 'big') < 0x800000 + size):
        return 'jaguar'
    if data.startswith(b'\0PBP') and size >= 44:
        offsets = struct.unpack_from('<8I', data, 8)
        if (offsets[0] == 40 and data[40:44] == b'\0PSF' and offsets[1] >= 44
                and list(offsets) == sorted(offsets) and offsets[6] < offsets[7] <= size):
            return 'psp'
    if size >= 17*SECTOR and data[16*SECTOR:].startswith(PVD):
        if data.startswith(b'SEGA SEGASATURN ') and size % SECTOR == 0:
            return 'saturn'
        if data.startswith(DC_HEADER) and size % SECTOR == 0:
            return 'dreamcast'
        if ps2_volume(path, data, size):
            return 'ps2'
    if suffix == '.cdi' and size >= 17*CDI_SECTOR and cdi_start(path) is not None:
        return 'dreamcast'
    return None
