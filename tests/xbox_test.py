"""Exercise Xbox detection, conversion and the actual pack verifier without ROMs."""
import contextlib
import csv
import io
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'benchmarks'))
import profiles
import xbox


def image():
    data = bytearray(40 * 2048)
    signature = b'MICROSOFT*XBOX*MEDIA'
    data[65536:65556] = data[67564:67584] = signature
    struct.pack_into('<II', data, 65556, 34, 100)
    data[34 * 2048:35 * 2048] = bytes(range(256)) * 8
    return bytes(data)


def stellar(data, compressed):
    # Known raw LZ4 encoding of exactly one sector of zero bytes.
    zeros = b'\x1f\x00\x01\x00' + b'\xff' * 7 + b'\xee\x50' + bytes(5)
    count = len(data) // 2048
    out = bytearray(struct.pack('<4sIQIBBH', b'CISO', 24, len(data), 2048, 2, 2, 0))
    out.extend(bytes(4 * (count + 1)))
    for i in range(count):
        out.extend(bytes(-len(out) % 4))
        sector = data[i*2048:(i+1)*2048]
        use_lz4 = compressed and sector == bytes(2048)
        struct.pack_into('<I', out, 24 + i*4, len(out) // 4 | (use_lz4 << 31))
        out.extend(struct.pack('<I', len(zeros)) + zeros if use_lz4 else sector)
    struct.pack_into('<I', out, 24 + count*4, len(out) // 4)
    out.extend(bytes(1024 - len(out) % 1024))
    return bytes(out)


def cci(data):
    sector_size = 2048
    assert len(data) % sector_size == 0
    out = bytearray(struct.pack('<4sIQQIBBH', b'CCIM', 32, len(data), 0, sector_size, 1, 2, 0))
    index = []
    zeros = b'\x1f\x00\x01\x00' + b'\xff' * 7 + b'\xee\x50' + bytes(5)
    for offset in range(0, len(data), sector_size):
        sector = data[offset:offset+sector_size]
        position = len(out) // 4
        if sector == bytes(sector_size):
            pad = -(len(zeros) + 1) % 4
            out.extend(bytes([pad]) + zeros + bytes(pad))
            position |= 1 << 31
        else:
            out.extend(sector)
        index.append(position)
    struct.pack_into('<Q', out, 16, len(out))
    index.append(len(out) // 4)
    out.extend(struct.pack(f'<{len(index)}I', *index))
    return bytes(out)


def main(worker):
    def trial(*args):
        return subprocess.check_output([sys.executable, '-B', ROOT / 'benchmarks/group.py',
                                        '--worker', worker, *args], text=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        iso = image()
        try:
            xbox._lz4()
            lz4 = True
        except xbox.InvalidCSO:
            lz4 = False
        data = stellar(iso, lz4)
        source = root / 'first.CSO'
        source.write_bytes(data)
        native = root / 'second.rom'
        native.write_bytes(iso)
        assert profiles.detect(native) == 'xbox'
        assert profiles.detect(native, 'cso') == 'generic'
        assert profiles.detect(source) == 'cso'
        dest = root / 'restored.iso'
        xbox.expand(source, dest)
        assert dest.read_bytes() == iso
        for selected in ('generic', 'cso'):
            result = trial('--profile', selected, source)
            assert 'Expanded' not in result and 'first.CSO' in result
        result = trial('--wide', '--share', '--profile', 'xbox', source, native)
        assert 'Profile xbox first.iso' in result and 'Profile xbox second.rom' in result
        assert result.count('verified') >= 6
        report = root / 'stats.csv'
        result = trial('--report', report, source)
        assert 'Restores as first.iso' in result and 'Profile xbox first.iso' in result
        with report.open() as src:
            row, = csv.DictReader(src)
        assert int(row['original_bytes']) == len(data)
        assert int(row['restored_bytes']) == len(iso) and row['expanded_csos'] == '1'
        assert int(row['single_saved_bytes']) == len(data) - int(row['single_bytes'])
        assert source.read_bytes() == data and not (root / 'first.iso').exists()

        def retained(contents):
            bad = root / 'other.cso'
            bad.write_bytes(contents)
            with tempfile.TemporaryDirectory() as working, contextlib.redirect_stdout(io.StringIO()):
                path, = xbox.prepare([bad], Path(working), 'auto')
                assert path == bad and bad.read_bytes() == contents
                assert not list(Path(working).rglob('*.iso'))

        retained(stellar(bytes(len(iso)), False))
        retained(data[:-1024])
        retained(data[:-1] + b'x')
        for offset, value in [(8, 0xfffffffe), (24, 0), (24 + 35*4, 0), (24 + 40*4, 1)]:
            broken = bytearray(data)
            struct.pack_into('<I', broken, offset, value)
            retained(broken)
        if lz4:
            broken = bytearray(data)
            struct.pack_into('<I', broken, 24 + 41*4, 4096)
            retained(broken)
        with patch.object(xbox, '_lz4', side_effect=xbox.InvalidCSO('missing library')):
            retained(stellar(iso, True))
        for pos in (65536, 67564, 65556):
            broken = bytearray(iso)
            broken[pos:pos+4] = b'xxxx'
            native.write_bytes(broken)
            assert profiles.detect(native) == 'generic'
        collision = root / 'first.iso'
        collision.write_bytes(b'leave me alone')
        try:
            xbox.prepare([source, collision], root / 'collision', 'auto')
        except ValueError as exc:
            assert 'Duplicate' in str(exc)
        else:
            raise AssertionError('Duplicate output names accepted')
        assert collision.read_bytes() == b'leave me alone'
        print('Xbox tests passed. LZ4 exercised:', lz4)


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
