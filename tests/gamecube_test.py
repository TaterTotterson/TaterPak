"""Run the GameCube pack and restore paths on synthetic data only."""
import csv
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile
import zlib

SCRIPT = Path(__file__).resolve().parents[1] / 'benchmarks' / 'group.py'
sys.path.insert(0, str(SCRIPT.parent))
import disc
import group

REGION = 32768


def check_index(worker, member, raw):
    # Put a compact member in an uncompressed block to inspect the wire format.
    data = member.read_bytes()
    stream = struct.pack('<IBI', len(data), 0, len(data)) + data
    pack = member.with_suffix('.tpak')
    discs = {member.name: raw}
    group.write_pack(pack, [member], {member.name: [0]}, [stream], discs)
    saved = pack.read_bytes()
    magic, index = group.HEADER.unpack_from(saved)
    flag = index + group.U32.size + group.ENTRY.size - group.U32.size
    assert magic == b'TGB2' and group.U32.unpack_from(saved, flag) == (disc.EXPAND | 1,)
    group.verify(pack, [member], worker, {}, discs=discs)
    for offset, value in [(0, b'TGB1'), (flag, group.U32.pack(1)), (flag, b'\xff' * 4)]:
        broken = bytearray(saved)
        broken[offset:offset+4] = value
        pack.write_bytes(broken)
        try:
            group.verify(pack, [member], worker, {}, discs=discs)
        except ValueError:
            pass
        else:
            raise AssertionError('Damaged GameCube index accepted')


def main(worker):
    def trial(*args):
        return subprocess.check_output([sys.executable, '-B', SCRIPT, '--worker', worker, *args],
                                       text=True)

    def compact(data):
        return subprocess.check_output([worker, 'gc-compact'], input=data)

    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        header = bytearray(random.Random(47).randbytes(REGION))
        header[:8] = b'GXXE01\0\0'
        header[28:32] = bytes.fromhex('c2339f3d')
        assert compact(header) == header
        original = bytes(header) + bytes(2 * REGION) + b'patched end'
        packed = compact(original)
        assert packed[:-24] == bytes(header) + b'patched end'
        assert struct.unpack('<5I4s', packed[-24:]) == (
            REGION, 0x80000000 | 2 * REGION, len(original), zlib.crc32(original), 1, b'GCP1')
        member = root / 'test.member'
        member.write_bytes(packed)
        assert subprocess.check_output([worker, 'gc-restore', member]) == original
        for offset, value in [(-24, 0), (-20, 0xffffffff), (-16, 0xffffffff),
                              (-12, 0), (-8, 0xffffffff), (-4, 0), (100, 0)]:
            bad = bytearray(packed)
            struct.pack_into('<I', bad, offset, value)
            member.write_bytes(bad)
            result = subprocess.run([worker, 'gc-restore', member], capture_output=True)
            assert result.returncode == 1 and b'GameCube' in result.stderr

        raw, tagged, named, unknown = [root / name for name in
                                       ('raw.rom', 'tagged.iso', 'named.NKIT.ISO', 'other.iso')]
        raw.write_bytes(original)
        member.write_bytes(packed)
        check_index(worker, member, raw)
        tagged.write_bytes(original[:512] + b'NKIT v01' + original[520:])
        named.write_bytes(original)
        unknown.write_bytes(bytes(len(original)))
        report = root / 'stats.csv'
        result = trial('--report', report, '--wide', '--share', raw, tagged, named)
        assert result.count('GameCube padding') == 1 and 'GameCube padding raw.rom' in result
        assert result.count('verified') == 12  # Three singles, group, two dictionaries per width.
        with report.open() as src:
            rows = list(csv.DictReader(src))
        assert [row['model'] for row in rows] == ['Hybrid32', 'Hybrid64']
        for row in rows:
            assert row['system'] == 'gamecube' and row['units'] == '3'
            assert int(row['original_bytes']) == int(row['restored_bytes']) == 3 * len(original)
            assert int(row['compacted_bytes']) == 2 * len(original) + len(packed)
            assert int(row['padding_saved_bytes']) == len(original) - len(packed)
        assert 'GameCube padding' not in trial('--profile', 'generic', raw)
        assert 'GameCube padding' not in trial('--profile', 'gamecube', unknown)
        assert 'GameCube padding' in trial('--profile', 'gamecube', raw)
        assert raw.read_bytes() == named.read_bytes() == original
        print('GameCube tests passed')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
