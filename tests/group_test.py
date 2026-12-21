"""Run the collection benchmark on synthetic files using a compiled group worker."""
import csv
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'benchmarks' / 'group.py'


sys.path.insert(0, str(SCRIPT.parent))
import profiles


def system_tests(root, trial, observer=None):
    def fixture(system, patches, size=32768, suffix='.rom'):
        f = root / (system + suffix)
        with f.open('wb') as dst:
            dst.truncate(size)
            for offset, value in patches.items():
                dst.seek(offset)
                dst.write(value)
        if observer:
            observer(f, system)
        assert profiles.detect(f) == system, system
        assert profiles.detect(f, system) == system
        assert profiles.detect(f, 'nes') == 'generic'
        assert profiles.detect(f, 'generic') == 'generic'
        return f

    gb = bytes.fromhex('ceed6666cc0d000b')
    logo = bytes.fromhex('24ffae51699aa221')
    cart = fixture('gb', {260: gb, 333: b'\xe7'})
    color = fixture('gbc', {260: gb, 323: b'\x80', 333: b'\x67'})
    gba = fixture('gba', {4: logo, 178: b'\x96', 189: b'\x51'})
    fixture('nds', {192: logo, 348: b'\x56\xcf', 32: b'\0\x40', 44: b'\0\x20'})
    for offset, size in [(0x7fc0, 32768), (0xffc0 + 512, 66048), (0x40ffc0, 8388608)]:
        fixture('snes', {offset+21: b'\x20\0\x09', offset+28: b'\xff\xff',
                         offset+61: b'\x80'}, size)
    fixture('vb', {65536-544+25: b'01VABC'}, 65536)
    fixture('64dd', {0: bytes.fromhex('e848d31610'), 8: bytes.fromhex('0c1824303c485460')},
            64931840)
    fixture('gamecube', {0: b'ABC001', 28: bytes.fromhex('c2339f3d')})
    fixture('3do', {0: b'\1ZZZZZ\1', 76: b'\0\0\x08\0'})
    fixture('3ds', {256: b'NCSD\x40', 288: b'\x20'})
    fixture('wii', {0: b'WBFS', 8: b'\x09\x15', 536: bytes.fromhex('5d1c9ea3')})
    fixture('cso', {0: b'CISO\x18', 16: b'\0\x08\0\0\x02'})
    fixture('xbox360', {0: b'LIVE', 832: bytes.fromhex('0000ad0e000d0000')}, 65536)
    audio = fixture('msu1', {0: b'MSU1'})
    watch = fixture('gamewatch', {0: (bytes(range(63))+b'\x80')*29}, 1856)
    fixture('switch', {0: b'PFS0\1', 8: b'\x10'}, suffix='.nsp')
    excluded = root / 'discard.XCI'
    excluded.write_bytes(bytes(32768))
    renamed = fixture('generic', {256: b'HEAD', 304: b'\0\xf0'}, 65536, '.rom')
    for path in (excluded, renamed):
        assert profiles.detect(path) == 'generic'
        assert profiles.detect(path, for_report=True) is None
    fixture('switch2', {0: bytes.fromhex('4e5550018000010080000000')})
    for f in (cart, color, gba, watch):
        data = f.read_bytes()
        f.write_bytes(data[:10])
        assert profiles.detect(f) == 'generic'
        f.write_bytes(data)
    broken = root / 'bad.gba'
    broken.write_bytes(gba.read_bytes()[:189] + bytes(32768-189))
    assert profiles.detect(broken) == 'generic'
    if trial is None:
        return
    twin = root / 'twin.gb'
    twin.write_bytes(cart.read_bytes())
    output = root / 'results.csv'
    trial([cart, twin, color, watch, audio, broken, excluded, renamed], '--report', output, '--share', '--wide')
    with output.open() as src:
        rows = list(csv.DictReader(src))
    existing = output.read_bytes()
    conflict = subprocess.run([sys.executable, '-B', SCRIPT, '--report', output, '--worker',
                               'unused-worker', cart], capture_output=True)
    assert conflict.returncode and b'already exists' in conflict.stderr
    assert output.read_bytes() == existing
    assert len(rows) == 10
    assert {r['system'] for r in rows} == {'gb', 'gbc', 'gamewatch', 'msu1', 'generic'}
    for r in rows:
        raw, single, fixed, best = (int(r[k+'_bytes']) for k in ('original', 'single', 'fixed', 'collection'))
        assert best <= fixed <= single
        assert int(r['generic_fixed_bytes']) - fixed == int(r['profile_saved_bytes']) >= 0
        assert raw - best == int(r['collection_saved_bytes'])
        assert raw - single == int(r['single_saved_bytes'])
        assert single - best == int(r['extra_saved_bytes'])
        if r['system'] == 'generic':
            assert int(r['units']) == 1 and raw == broken.stat().st_size
        if r['system'] == 'gb':
            assert int(r['units']) == 2 and single > best
    assert cart.read_bytes() == twin.read_bytes()
    empty = root / 'empty'
    empty.touch()
    empty_csv = root / 'empty.csv'
    trial([empty], '--report', empty_csv)
    with empty_csv.open() as src:
        row, = csv.DictReader(src)
    assert not row['single_saved_pct'] and not row['collection_saved_pct']
    # Only repeated trailing bytes can help a padding-only profile.
    package = root / 'blocks.nsp'
    start = b'PFS0\1\0\0\0\x10' + bytes(7)
    random_bytes = random.Random(55).randbytes(524288 - 18)
    package.write_bytes(start + random_bytes + b'xy' + random_bytes + b'\xff'*16 + b'x')
    result = trial([package], '--quick')
    assert 'Profile switch' in result and result.count('verified') == 2


def main(worker):
    def trial(paths, *options):
        return subprocess.check_output(
            [sys.executable, '-B', SCRIPT, '--worker', worker, *options, *paths], text=True
        )

    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        system_tests(root, trial)
        rng = random.Random(7)
        a, b = root / 'one.z64', root / 'two.z64'
        data = rng.randbytes(32000)
        a.write_bytes(data)
        b.write_bytes(b'shift' + data + b'end')
        plain = trial([a, b], '--wide')
        shared = trial([a, b], '--wide', '--share')
        assert plain.count('verified') == 6 and shared.count('verified') == 10
        assert 'Profile generic one.z64' in plain
        assert plain == trial([a, b], '--wide', '--profile', 'generic')
        selected = [line for line in shared.splitlines() if 'Selected' in line]
        assert len(selected) == 2 and all(int(line.split()[-2]) < 40000 for line in selected)

        # A full identical block shared between discs, followed by unequal tails.
        full = rng.randbytes(512 * 1024)
        disc, cue, other = root / 'disc.bin', root / 'disc.cue', root / 'other.bin'
        disc.write_bytes(full + b'a')
        cue.write_bytes(b'FILE "disc.bin" BINARY\n')
        other.write_bytes(full + b'b')
        result = trial([disc, cue, other], '--quick')
        assert result.count('verified') == 3 and int(result.split()[-1]) > len(full)
        assert 'raw' in result

        # An empty shared dictionary must be reversible as well.
        b.write_bytes(b'x')
        assert 'Dictionary bytes 0 ' in trial([a, b], '--share')
        assert a.read_bytes() == data

        # Content determines the model. Extensions alone cannot select one.
        a.write_bytes(b'NES\x1a' + bytes([1, 1]) + bytes(10))
        assert profiles.detect(a) == 'generic'
        a.write_bytes(a.read_bytes() + data[:24576])
        assert profiles.detect(a) == 'nes' and profiles.detect(a, 'n64') == 'generic'
        for magic in profiles.N64_HEADERS:
            b.write_bytes(magic + data[:4092])
            assert profiles.detect(b) == 'n64'
        assert profiles.detect(b, 'generic') == 'generic'

        sector = profiles.SYNC + b'\0\0\0\x02' + bytes(2336)
        image = bytearray(sector * 224)
        disc.write_bytes(image)
        assert profiles.detect(disc) == 'generic'
        pos = 16 * 2352 + 24
        image[pos:pos+40] = b'\x01CD001\x01\0' + b'PLAYSTATION'.ljust(32)
        disc.write_bytes(image)
        assert profiles.detect(disc) == 'ps1'
        cue.write_text('FILE "disc.bin" BINARY\n TRACK 01 MODE2/2352\n INDEX 01 00:00:00\n'
                       ' TRACK 02 AUDIO\n INDEX 01 00:01:00\n')
        assert profiles.audio_start(disc, cue) == 75 * 2352
        result = trial([a, b, disc, cue], '--wide')
        for tag in ('nes', 'n64', 'ps1', 'generic'):
            assert 'Profile ' + tag in result
        assert result.count('verified') == 8
        csv_path = root / 'disc.csv'
        trial([disc, cue], '--report', csv_path)
        with csv_path.open() as src:
            row, = csv.DictReader(src)
        assert row['system'] == 'ps1' and int(row['units']) == 1
        assert int(row['original_bytes']) == len(image) + cue.stat().st_size
        cue.write_text(cue.read_text().replace('disc.bin', 'other.bin'))
        assert profiles.audio_start(disc, cue) is None
        if shutil.which('flac'):
            assert profiles.flac(profiles.flac(data), True) == data
    print('Group tests passed')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
