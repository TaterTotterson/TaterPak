"""Synthetic coverage for native sector maps. No game files are needed."""
import contextlib
import csv
import io
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'benchmarks'))
import disc
import group
import profiles
import xbox


def check_map(root):
    rng = random.Random(4)
    a, b, c = [rng.randbytes(2048) for _ in range(3)]
    edited = c[:1023] + bytes([c[1023] ^ 1]) + c[1024:]
    data = a + b + c + a + b + c + edited + a*5 + edited
    path, target = root / 'image', root / 'packed'
    path.write_bytes(data)
    disc.compact(path, target, '3do')
    encoded = target.read_bytes()
    assert encoded[:8192] == a + b + c + edited
    assert disc.RUN.unpack_from(encoded, 8192) == (3, 3, 0)
    assert disc.RUN.unpack_from(encoded, 8192 + disc.RUN.size) == (7, 5, disc.REPEAT)
    assert b''.join(disc.restore(encoded)) == data

    def reject(broken):
        try:
            b''.join(disc.restore(broken))
        except ValueError:
            return
        raise AssertionError('Corrupt map accepted')

    reject(encoded[:-1])
    reject(b'')
    for offset, value in [(8192, 0), (8196, 0), (8200, 3), (8204, 4),
                          (100, 0), (-disc.FOOTER.size + 8, 0), (-9, 0xffffffff)]:
        broken = bytearray(encoded)
        struct.pack_into('<I', broken, offset, value)
        reject(broken)
    with patch.object(disc, 'hash', return_value=1, create=True):
        collided = root / 'collision'
        disc.compact(path, collided, '3do')
        assert b''.join(disc.restore(collided.read_bytes())) == data
    path.write_bytes(a + b + c)
    assert disc.compact(path, root / 'unique', '3do') is None
    assert not (root / 'unique').exists()


def check_staging(root):
    paths = [root / n for n in ['a', 'b', 'c']]
    for p, body in zip(paths, [b'ab', b'cd', b'ab']):
        p.write_bytes(body)
    staged = root / 'blocks'
    with patch.object(group, 'hash', return_value=1, create=True):
        refs = group.stage(paths, staged)
    assert [refs[p] for p in paths] == [[0], [1], [0]]
    assert staged.read_bytes() == struct.pack('<I2sI2s', 2, b'ab', 2, b'cd')


def check_wii(root):
    header = bytearray(0x50000)
    header[:6] = b'RABC01'
    header[24:28] = bytes.fromhex('5d1c9ea3')
    path = root / 'raw.iso'
    path.write_bytes(header)
    assert profiles.detect(path) == 'generic'
    header[-4:] = bytes.fromhex('c3f81a8e')
    path.write_bytes(header)
    assert profiles.detect(path) == 'wii'
    header[0x200:0x204] = b'NKIT'
    path.write_bytes(header)
    assert profiles.detect(path) == 'generic'


def ps1(root):
    assert disc.address(0) == bytes.fromhex('000200')
    assert disc.address(4349) == bytes.fromhex('005974')
    assert disc.address(4350) == bytes.fromhex('010000')
    assert disc.address(449850) is None
    path, cue = root / 'game.bin', root / 'game.cue'
    payload = random.Random(90).randbytes(2336)
    sectors = [bytearray(profiles.SYNC + disc.address(i) + b'\x02' + payload) for i in range(102)]
    sectors[16][24:64] = b'\x01CD001\x01\0' + b'PLAYSTATION'.ljust(32)
    sectors[18][14] ^= 1
    sectors[19][2000] ^= 2
    sectors[20][-1] ^= 3
    sectors[21][15] = 1
    sectors[22][1] = 0
    # Audio deliberately resembles Mode 2 data. The cue boundary wins.
    path.write_bytes(b''.join(sectors))
    cue.write_text('FILE "game.bin" BINARY\n TRACK 01 MODE2/2352\n INDEX 01 00:00:00\n'
                   ' TRACK 02 AUDIO\n INDEX 01 00:01:00\n')
    options = disc.prepare([path, cue], root / 'prepared', 'auto')
    (target, info), = options.items()
    assert info.audio == 7 * 2352
    data = target.read_bytes()
    assert data[info.audio:info.audio + 27*2352] == b''.join(sectors[75:])
    assert b''.join(disc.restore(data)) == path.read_bytes()
    return path, cue


def choice_tests():
    origin, other, option = Path('base'), Path('other'), Path('candidate')
    options = {option: disc.Candidate(origin, '3do', None)}
    refs = {origin: [0], other: [0], option: [1]}
    small, big = [('32', [bytes(100), bytes(80)])], [('64', [bytes(70), bytes(80)])]
    with contextlib.redirect_stdout(io.StringIO()):
        assert disc.choose([origin], options, refs, small)[0] == [option]
        assert disc.choose([origin], options, refs, small + big)[0] == [origin]
        assert disc.choose([origin, other], options, refs, small)[0] == [origin, other]
        # One stream saved only in the index, with a four-byte larger payload.
        refs[origin] = [0, 0]
        assert disc.choose([origin], options, refs, [('32', [bytes(70), bytes(74)])])[0] == [option]


def main(worker):
    def trial(*args):
        return subprocess.check_output([sys.executable, '-B', ROOT / 'benchmarks/group.py',
                                        '--worker', worker, *args], text=True)

    choice_tests()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        check_map(root)
        check_staging(root)
        check_wii(root)
        bin_file, cue = ps1(root)
        rng = random.Random(19)
        disks = []
        for system in ('3do', 'wii', 'xbox'):
            data = bytearray(rng.randbytes(512*1024))
            if system == '3do':
                data[:7] = b'\x01ZZZZZ\x01'
                data[76:80] = (2048).to_bytes(4, 'big')
            elif system == 'wii':
                data[:4] = b'WBFS'
                data[8:10] = bytes((9, 21))
                data[536:540] = bytes.fromhex('5d1c9ea3')
            else:
                data[65536:65556] = data[67564:67584] = xbox.SIGNATURE
                struct.pack_into('<II', data, 65556, 34, 100)
            data += data[8192:73728] + rng.randbytes(2048)
            path = root / (system + '.rom')
            path.write_bytes(data)
            assert profiles.detect(path) == system
            disks.append(path)
        unknown = root / 'generic.iso'
        unknown.write_bytes(bytes(65536))
        assert not disc.prepare([unknown], root / 'skip', 'auto')
        assert not disc.prepare(disks, root / 'skip', 'generic')
        assert not disc.prepare(disks[1:], root / 'skip', '3do')
        report = root / 'stats.csv'
        out = trial('--quick', '--report', report, *disks, bin_file, cue)
        assert out.count('verified') == 8
        with report.open() as src:
            rows = {r['system']: r for r in csv.DictReader(src)}
        assert rows.keys() == {'3do', 'wii', 'xbox', 'ps1'}
        for r in rows.values():
            assert r['units'] == '1' and r['single_bytes'] == r['collection_bytes']
            assert int(r['restored_bytes']) == int(r['compacted_bytes']) + int(r['sector_input_saved_bytes'])
            assert r['padding_saved_bytes'] == '0' and int(r['sector_pack_saved_bytes']) > 0
        baseline = root / 'baseline.csv'
        out = trial('--quick', '--no-sector-map', '--report', baseline, *disks, bin_file, cue)
        assert 'Sector map' not in out
        with baseline.open() as src:
            for before in csv.DictReader(src):
                result = rows[before['system']]
                assert before['sector_input_saved_bytes'] == before['sector_pack_saved_bytes'] == '0'
                assert int(before['fixed_bytes']) - int(result['fixed_bytes']) == int(result['sector_pack_saved_bytes'])
        # Force shared phrases in both dictionaries without sharing a full block.
        twin = root / 'another.rom'
        twin.write_bytes(b'prefix' + disks[0].read_bytes()[:32000])
        out = trial('--quick', '--share', '--wide', disks[0], twin, bin_file, cue)
        assert 'Sector map 3do.rom' in out and 'Sector map game.bin' in out
        assert out.count('verified') == 12
        out = trial('--profile', 'generic', '--quick', disks[0])
        assert 'Sector map' not in out
        gc = root / 'gc.iso'
        header = bytearray(rng.randbytes(32768))
        header[:6] = b'GTST01'
        header[28:32] = bytes.fromhex('c2339f3d')
        gc.write_bytes(header + bytes(65536))
        out = trial('--quick', disks[2], gc, unknown)
        assert 'GameCube padding gc.iso' in out and 'Sector map xbox.rom' in out
        assert out.count('verified') == 4
        print('Disc tests passed')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
