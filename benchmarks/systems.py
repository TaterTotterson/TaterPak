"""Conservative content checks for the additional cartridge and disc layouts."""
import re
import struct

import retro
import xbox

# Wire order follows profiles:: in profile_codec.hpp. Several systems can
# share one predictor. The profile name is never required for extraction.
CODECS = ('gb-tiles', 'snes-tiles', 'arm', 'v810', 'powerpc', 'watch-pages',
          'index-delta', 'padding', 'xbox-x86', 'm68k', 'sega8', 'mos6502',
          'sh2', 'mips-le', 'neo68k', 'sh4', 'cdi-sector')
HINTS = {
    'gb': 'gb-tiles', 'gbc': 'gb-tiles', 'snes': 'snes-tiles',
    'gba': 'arm', 'nds': 'arm', '3ds': 'arm', '3do': 'arm',
    'vb': 'v810', 'gamecube': 'powerpc', 'wii': 'powerpc',
    'xbox': 'xbox-x86', 'xbox360': 'powerpc', 'gamewatch': 'watch-pages', 'cso': 'index-delta',
    'switch': 'padding', 'switch2': 'padding',
    'megadrive': 'm68k', 'sms': 'sega8', 'gg': 'sega8', 'saturn': 'sh2',
    'dreamcast': 'sh4', 'ps2': 'mips-le', 'psp': 'mips-le', 'pce': 'mos6502',
    'neogeo': 'neo68k', 'a2600': 'mos6502', 'a5200': 'mos6502',
    'a7800': 'mos6502', 'lynx': 'mos6502', 'jaguar': 'm68k',
}
PROFILES = (*HINTS, '64dd', 'msu1')
LOGO = bytes.fromhex('24ffae51699aa221')


def extra_hint(profile):
    return 0x10000 + 9 + CODECS.index(HINTS[profile])


def snes(h):
    if len(h) != 64 or h[21] not in (0x20, 0x21, 0x22, 0x23, 0x25, 0x30, 0x31, 0x32, 0x33, 0x35, 0x3a):
        return False
    complement, checksum = struct.unpack_from('<HH', h, 28)
    return complement ^ checksum == 0xffff and h[61] >= 0x80 and 5 <= h[23] <= 15


def gamecube_header(data):
    return data[28:32] == bytes.fromhex('c2339f3d') and data[:6].isalnum()


def raw_wii(path, data, size):
    # Require the Wii header and the separate end-of-system-area marker.
    # A suffix alone never identifies the console.
    if (size < 0x50000 or size % 2048 or not data[:6].isalnum()
            or data[24:32] != bytes.fromhex('5d1c9ea300000000')
            or data[0x200:0x204] == b'NKIT' or path.name.lower().endswith('.nkit.iso')):
        return False
    with path.open('rb') as src:
        src.seek(0x4fffc)
        return src.read(4) == bytes.fromhex('c3f81a8e')


def detect(path, data, size):
    """Only the small header, optional map headers and VB footer are read."""
    def little(i):
        return int.from_bytes(data[i:i+4], 'little')

    if size in (1856, 4096) and data[63::64] == b'\x80' * (size // 64) and len(set(data)) > 32:
        return 'gamewatch'
    if size >= 12 and size % 4 == 0 and data.startswith(b'MSU1'):
        return 'msu1'
    system = retro.detect(path, data, size)
    if system:
        return system
    if size < 4096:
        return 'generic'
    if (size >= 32768 and data[260:268] == bytes.fromhex('ceed6666cc0d000b')
            and (sum(data[0x134:0x14e]) + 25) % 256 == 0):
        return 'gbc' if data[0x143] in (0x80, 0xc0) else 'gb'
    if (data[4:12] == LOGO and data[0xb2] == 0x96
            and (sum(data[0xa0:0xbe]) + 25) % 256 == 0):
        return 'gba'
    if (data[192:200] == LOGO and data[348:350] == b'\x56\xcf' and data[18] in (0, 2, 3)
            and 512 <= little(32) < size and 0 < little(44) <= size - little(32)):
        return 'nds'
    if (size == 64931840 and data.startswith(bytes.fromhex('e848d31610'))
            and data[8:16] == bytes.fromhex('0c1824303c485460')):
        return '64dd'
    if gamecube_header(data):
        return 'gamecube'
    if raw_wii(path, data, size):
        return 'wii'
    if data.startswith(b'\x01ZZZZZ\x01') and data[76:80] == b'\0\0\x08\0' and size % 2048 == 0:
        return '3do'
    if data[256:260] == b'NCSD' and little(288) == 32 and little(260) > 32 and size > 16384:
        return '3ds'
    if (data.startswith(b'WBFS') and data[8] == 9 and 15 <= data[9] <= 26
            and data[536:540] == bytes.fromhex('5d1c9ea3')):
        return 'wii'
    if (data.startswith(b'LIVE') and data[832:836] == b'\0\0\xad\x0e'
            and data[836:840] == b'\0\x0d\0\0' and size >= 0xad0e):
        return 'xbox360'
    if data.startswith(b'CISO') and little(4) == 24 and little(16) == 2048 and data[20] in (1, 2):
        return 'cso'
    if (data.startswith(b'PFS0') and data[12:16] == bytes(4) and little(4) and little(8)
            and 16 + 24 * little(4) + little(8) < size and path.suffix.lower() == '.nsp'):
        return 'switch'
    if data.startswith(bytes.fromhex('4e5550018000010080000000')):
        return 'switch2'

    if xbox.is_xiso(path, size):
        return 'xbox'

    copier = size % 32768
    offsets = [pos + copier for pos in (0x7fc0, 0xffc0, 0x40ffc0)
               if copier in (0, 512) and size >= pos + copier + 64]
    if offsets and snes(data[offsets[0]:offsets[0]+64]):
        return 'snes'
    vb_size = 65536 <= size <= 16 * 1024**2 and size & (size - 1) == 0
    if vb_size or len(offsets) > 1:
        with path.open('rb') as src:
            if vb_size:
                src.seek(size - 544)
                footer = src.read(32)
                if footer[20:25] == bytes(5) and re.fullmatch(b'[0-9A-Z]{2}V[0-9A-Z]{3}', footer[25:31]):
                    return 'vb'
            for offset in offsets[1:]:
                src.seek(offset)
                if snes(src.read(64)):
                    return 'snes'
    return 'generic'
