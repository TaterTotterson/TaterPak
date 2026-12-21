"""Validate retro profile routing with synthetic data and optional local samples."""
from pathlib import Path
import csv
import hashlib
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'benchmarks'))
import profiles
import retro


def check_samples():
    with (ROOT / 'benchmarks/ArchiveSamples.csv').open() as src:
        rows = list(csv.DictReader(src))
    for row in rows:
        path = ROOT / 'samples/archive' / row['system'] / row['file']
        assert path.stat().st_size == int(row['bytes'])
        with path.open('rb') as f:
            assert hashlib.file_digest(f, 'sha256').hexdigest() == row['sample_sha256']
        assert profiles.detect(path) == row['system'], path
    print(len(rows), 'local samples verified')


def main(worker, observer=None):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        files = []

        def image(system, suffix, length, fields):
            b = bytearray(length)
            for pos, value in fields.items():
                pos %= length
                b[pos:pos+len(value)] = value
            f = root / (system + suffix)
            f.write_bytes(b)
            if observer:
                observer(f, system)
            assert profiles.detect(f) == system, f
            assert profiles.detect(f, 'generic') == 'generic'
            assert profiles.detect(f, 'nes') == 'generic'
            if system != 'generic':
                files.append(f)
            return f

        image('megadrive', '.bin', 65536, {4: b'\x00\x00\x02\x00', 256: b'SEGA GENESIS'})
        logo = b'TMR SEGA'
        image('sms', '.rom', 8192, {8176: logo, 8191: b'\x4a'})
        image('gg', '.gg', 32768, {32752: logo, 32767: b'\x4c'})
        image('gg', '.rom', 32768, {32752: logo, 32767: b'\x6c'})
        image('generic', '.gg', 32768, {32767: b'\x6c'})
        image('pce', '.pce', 8704, {-10: b'\x10\xe0'*5})
        image('generic', '.pce', 8192, {-2: b'\x10\xe0'})
        image('neogeo', '.p1', 8192, {256: b'EN-OEG\0O'})
        image('neogeo', '.rom', 8192, {256: b'NEO-GEO'})
        image('a2600', '.a26', 2048, {-4: b'\x00\xf0'})
        image('a5200', '.a52', 32768, {-2: b'\x00\x40'})
        image('a7800', '.a78', 8320, {1: b'ATARI7800', 49: (8192).to_bytes(4,'big')})
        image('lynx', '.lnx', 65600, {0: b'LYNX\x00\x01\0\0\1\0'})
        image('jaguar', '.j64', 2<<20, {1024: b'\4'*4 + b'\x00\x80\x20\x00'})
        for ext in ('.a26', '.a52', '.a78', '.lnx', '.j64', '.p1', '.sms', '.iso', '.cdi', '.pbp'):
            image('generic', ext, 32768, {})
        package = b'\0PBP\0\0\1\0' + struct.pack('<8I', 40, 80, 80, 80, 80, 80, 80, 128)
        image('psp', '.pbp', 128, {0: package + b'\0PSF'})
        image('generic', '.pbp', 128, {0: package + b'\0PSF', 36:b'\xff'*4})
        image('saturn', '.iso', 65536, {0:b'SEGA SEGASATURN ', 32768:retro.PVD})
        image('dreamcast', '.iso', 65536, {0:retro.DC_HEADER, 32768:retro.PVD})
        track = 85241
        dc = image('dreamcast', '.cdi', 160000, {
            track+8: retro.DC_HEADER, track+8+16*retro.CDI_SECTOR: retro.PVD,
            -8: struct.pack('<II', 0x80000006, 170)})
        assert retro.cdi_start(dc) == track
        image('generic', '.cdi', 160000, {track+8:retro.DC_HEADER, -8:struct.pack('<II',0x80000006,170)})

        def extent(sector, size, name):
            pairs = b''.join(struct.pack('<I', n) + struct.pack('>I', n) for n in (sector, size))
            return bytes([33+len(name), 0]) + pairs + bytes(14) + bytes([len(name)]) + name

        fields = {32768:retro.PVD, 32768+128:b'\0\10\10\0', 32768+156:extent(17,2048,b'\0'),
                  17*2048:extent(18,40,b'SYSTEM.CNF;1'), 18*2048:b'BOOT2 = cdrom0:\\DEMO.ELF;1'}
        image('ps2', '.iso', 65536, fields)
        for change in ({18*2048:b'BOOT = cdrom0:\\DEMO.ELF;1'}, {17*2048:extent(99,40,b'SYSTEM.CNF;1')},
                       {32768+156:extent(17,0xffffffff,b'\0')}, {17*2048:b'\x01'}):
            image('generic', '.iso', 65536, fields | change)
        if worker is None:
            return
        out = subprocess.check_output([sys.executable, '-B', ROOT/'benchmarks/group.py',
                                       '--worker', worker, '--quick', '--wide', *files], text=True)
        assert out.count('verified') == 2 * (1+len(files))
        print('Retro profile tests passed')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
    if '--samples' in sys.argv:
        check_samples()
