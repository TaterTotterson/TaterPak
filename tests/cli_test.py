"""Exercise the native CLI with generated data only."""
import hashlib
import json
import math
import os
from pathlib import Path, PureWindowsPath
import random
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
import disc_test
import xbox_test

EXE = Path(sys.argv.pop(1)).resolve() if __name__ == '__main__' and len(sys.argv)>1 else ROOT / 'taterpak'
LIB = Path(sys.argv.pop(1)).resolve() if __name__ == '__main__' and len(sys.argv)>1 else None
HEADER = struct.Struct('<4sBBHI')
STREAM = struct.Struct('<IBI')
BLOCK = 524288


def digest(path):
    return hashlib.sha256(path.read_bytes()).digest()


def first_offset(blob):
    n, m = struct.unpack_from('<HB', blob, HEADER.size)
    return HEADER.size + 52 + n + m


def normalized(blob):
    """Single-member vectors. Zero only the two dates."""
    blob = bytearray(blob)
    stored, = struct.unpack_from('<Q', blob, HEADER.size + 12)
    pos = first_offset(blob) + 8 * ((stored + BLOCK - 1) // BLOCK)
    end = HEADER.size + HEADER.unpack_from(blob)[-1]
    blob[pos+8:pos+16] = bytes(8)
    blob[end-8:end] = bytes(8)
    blob[end:end+32] = hashlib.sha256(blob[:end]).digest()
    return bytes(blob)


def golden():
    rows = b''.join(bytes((0xa9, i % 256, 0x85, i // 256, 0xa2, i*3 % 256, 0xd0, 0xf8))
                    for i in range(2048))
    grid = b''.join(bytes((i % 256, i*3 % 256, i // 256, (i*i >> 5) & 255)) for i in range(2048))
    return {'Map.nes': b'NES\x1a\x01' + bytes(11) + rows, 'Grid.rom': grid}


# Pin the codec bytes independently from the version stamped in the index.
# These vectors exercise a generic and a 6502 stream at both predictor widths.
EXPECTED = {
    32: {'Grid': '5adb5bc179466a9c8de926370db9bf5ec4f51b62ae483775937929f7b1720b80',
         'Map': 'fab4b69fc9be6188e5cfae174249fc140d935c2373aa4214ddac93bf43d961fe'},
    64: {'Grid': 'efa659988915251f5f43d04e4d67249ba0cee9ff390cf66d43662e77573a2397',
         'Map': '92ac722b0561bc85318fb029db0fc49ab6cf0ec4df4c41236601d38db9f4d7c9'},
}


class CliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.roms = self.root / 'roms'
        self.roms.mkdir()
        self.packs = self.root / 'TaterPak-Packed'
        self.back = self.root / 'TaterPak-Unpacked'

    def command(self, *args, fail=False, env=None):
        proc = subprocess.run([EXE, *args], cwd=self.root, env=env,
                              encoding='utf-8', capture_output=True)
        self.assertEqual(proc.returncode, 1 if fail else 0, proc.stderr)
        self.assertNotIn('Traceback', proc.stderr)
        return proc.stderr if fail else proc.stdout

    def check_load(self, archives, restored):
        if LIB:
            for archive in archives.glob('*.tpak'):
                subprocess.run([LIB, '--check-load', archive, restored], check=True)

    def test_native_platform_ids_round_trip(self):
        def pack(name, data, *options):
            source = self.roms / name
            source.write_bytes(data)
            self.command('pack', '--fast-load', '--profile', 'generic', *options, source)
            archive = self.packs / (source.stem + '.tpak')
            metadata = json.loads(self.command('info', '--json', archive))[0]
            return archive, metadata

        plain, info = pack('Plain.bin', b'no native identifier')
        self.assertEqual(plain.read_bytes()[4], 5)
        self.assertEqual(info['native_id'], '')

        xbox, info = pack('Xbox.bin', b'identified game', '--system', 'xbox',
                          '--native-id-type', 'title_id', '--native-id', '4D530021')
        self.assertEqual(xbox.read_bytes()[4], 7)
        self.assertEqual((info['native_id_type'], info['native_id']), ('title_id', '4D530021'))
        self.command('unpack', xbox)
        self.assertEqual((self.back / 'Xbox.bin').read_bytes(), b'identified game')
        fast, info = pack('XboxFast.bin', b'identified game', '--block-size', '1MiB',
                          '--system', 'xbox', '--native-id-type', 'title_id', '--native-id', '4D530021')
        self.assertEqual(fast.read_bytes()[4], 7)
        self.assertEqual(info['block_size'], 1 << 20)

        image = bytearray(40 * 2048)
        magic = b'MICROSOFT*XBOX*MEDIA'
        image[65536:65556] = image[67564:67584] = magic
        struct.pack_into('<II', image, 65556, 34, 2048)
        struct.pack_into('<II', image, 34 * 2048 + 4, 35, 0x200)
        image[34 * 2048 + 13] = 11
        image[34 * 2048 + 14:34 * 2048 + 25] = b'default.xbe'
        xbe = 35 * 2048
        image[xbe:xbe+4] = b'XBEH'
        struct.pack_into('<I', image, xbe + 0x104, 0x10000)
        struct.pack_into('<I', image, xbe + 0x118, 0x10120)
        struct.pack_into('<I', image, xbe + 0x128, 0x4d530021)
        _, info = pack('XboxImage.iso', image, '--system', 'xbox')
        self.assertEqual((info['native_id_type'], info['native_id']), ('title_id', '4D530021'))

        image = bytearray(0x200)
        image[0x100:0x104] = b'NCSD'
        image[0x108:0x110] = (0x0004000000030700).to_bytes(8, 'little')
        archive, info = pack('ThreeDS.3ds', image)
        self.assertEqual(archive.read_bytes()[4], 7)
        self.assertEqual((info['system'], info['native_id']), ('3ds', '0004000000030700'))

        cia = bytearray(0x2400)
        struct.pack_into('<I', cia, 0, 0x2020)
        struct.pack_into('<I', cia, 0x10, 0x204)
        struct.pack_into('>I', cia, 0x2040, 0x10004)
        cia[0x2040+0x140+0x4c:0x2040+0x140+0x54] = bytes.fromhex('0004000000030700')
        _, info = pack('ThreeDS-CIA.cia', cia)
        self.assertEqual((info['system'], info['native_id']), ('3ds', '0004000000030700'))

        image = bytearray(0x200)
        image[0x100:0x104] = b'NCCH'
        image[0x118:0x120] = (0x0004000000030700).to_bytes(8, 'little')
        _, info = pack('ThreeDS-CXI.cxi', image)
        self.assertEqual((info['system'], info['native_id']), ('3ds', '0004000000030700'))

        def crc16(data):
            value = 0xffff
            for byte in data:
                value ^= byte
                for _ in range(8):
                    value = (value >> 1) ^ (0xa001 if value & 1 else 0)
            return value

        image = bytearray(0x200)
        image[0x0c:0x10] = b'ABCE'
        image[0x15c:0x15e] = crc16(image[0xc0:0x15c]).to_bytes(2, 'little')
        image[0x15e:0x160] = crc16(image[:0x15e]).to_bytes(2, 'little')
        _, info = pack('DS.nds', image)
        self.assertEqual((info['native_id_type'], info['native_id']), ('game_code', 'ABCE'))

        image = bytearray(0xc0)
        image[0xac:0xb0] = b'ABCE'
        image[0xb2] = 0x96
        image[0xbd] = (-sum(image[0xa0:0xbd]) - 0x19) & 0xff
        _, info = pack('GBA.gba', image)
        self.assertEqual((info['native_id_type'], info['native_id']), ('game_code', 'ABCE'))

        for system, magic_offset, magic in [('gamecube', 0x1c, bytes.fromhex('c2339f3d')),
                                            ('wii', 0x18, bytes.fromhex('5d1c9ea3'))]:
            image = bytearray(0x40)
            image[:6] = b'ABCD01'
            image[magic_offset:magic_offset+4] = magic
            _, info = pack(system + '.iso', image, '--system', system)
            self.assertEqual((info['native_id_type'], info['native_id']), ('disc_id', 'ABCD01'))

        god = self.roms / '4D530021' / '00007000'
        god.mkdir(parents=True)
        header = bytearray(0xad0e)
        header[:4] = b'LIVE'
        struct.pack_into('>I', header, 0x340, 0xad0e)
        struct.pack_into('>I', header, 0x344, 0x7000)
        struct.pack_into('>I', header, 0x360, 0x4d530021)
        struct.pack_into('>I', header, 0x39d, 1)
        struct.pack_into('>Q', header, 0x3a1, 4096)
        (god / 'ABCD').write_bytes(header)
        parts = god / 'ABCD.data'
        parts.mkdir()
        (parts / 'Data0000').write_bytes(bytes(4096))
        for source in (god / 'ABCD', parts / 'Data0000'):
            output = self.root / source.name
            self.command('pack', '--system', 'xbox360', '--profile', 'generic',
                         '--fast-load', '-o', output, source)
            info = json.loads(self.command('info', '--json', output / (source.name + '.tpak')))[0]
            self.assertEqual((info['native_id_type'], info['native_id']), ('title_id', '4D530021'))

        self.command('pack', '--native-id-type', 'title_id', '--native-id', 'wrong',
                     self.roms / 'Plain.bin', fail=True)

    def test_stream_members_to_stdout(self):
        rom = bytes(range(256)) * 3000
        cue = b'FILE "Disc.bin" BINARY\r\n  TRACK 01 MODE2/2352\r\n    INDEX 01 00:00:00\r\n'
        (self.roms / 'Sample.rom').write_bytes(rom)
        (self.roms / 'Disc.bin').write_bytes(rom)
        (self.roms / 'Disc.cue').write_bytes(cue)
        self.command('pack', '--fast-load', self.roms)
        self.command('stream', self.packs / 'Disc.tpak', fail=True)
        self.command('stream', self.packs / 'Disc.tpak', '--member', 'Missing.bin', fail=True)
        for args, expected in [([self.packs / 'Sample.tpak'], rom),
                               ([self.packs / 'Disc.tpak', '--member', 'Disc.bin'], rom),
                               ([self.packs / 'Disc.tpak', '--member', 'Disc.cue'], cue)]:
            proc = subprocess.run([EXE, 'stream', *args], cwd=self.root, capture_output=True, check=True)
            self.assertEqual(proc.stdout, expected)
        self.assertFalse(self.back.exists())

    def test_threads_and_fast_load(self):
        data = golden()
        plain = random.Random(3).randbytes(BLOCK)
        data['Blocks.rom'] = (plain + b'A' * BLOCK + bytes(range(256)) * 2048) * 3 + b'end'
        for name, content in data.items():
            (self.roms / name).write_bytes(content)
        for bad in ['0', '-1', '33', '1x', '']:
            self.command('pack', '--threads', bad, self.roms, fail=True)
        self.command('pack', '--64', '--fast-load', self.roms, fail=True)
        self.assertFalse(self.packs.exists())
        fast = self.root / 'fast'
        for threads, folder in [('1', self.packs), ('3', fast)]:
            self.command('pack', '--threads', threads, '--fast-load', self.roms, '-o', folder)
        for file in fast.glob('*.tpak'):
            blob = file.read_bytes()
            self.assertEqual(normalized(blob), normalized((self.packs / file.name).read_bytes()))
            pos = HEADER.size + HEADER.unpack_from(blob)[-1] + 32
            while pos < len(blob) - 32:
                _, tag, size = STREAM.unpack_from(blob, pos)
                self.assertIn(tag, (0, 1, 2, 8, 16))
                pos += STREAM.size + size
            self.assertEqual(pos, len(blob) - 32)
        rows = json.loads(self.command('verify', '--threads', '2', fast, '--json'))
        self.assertEqual([r['members'][0]['name'] for r in rows], sorted(data))
        self.assertTrue(all(r['verified'] for r in rows))
        self.command('unpack', '--threads', '3', fast)
        self.assertEqual(data, {p.name: p.read_bytes() for p in self.back.iterdir()})
        self.check_load(fast, self.back)

    def test_round_trip_without_sources(self):
        data = golden()
        for name, content in data.items():
            f = self.roms / name
            f.write_bytes(content)
            f.chmod(0o444)
        before = {p: (p.stat().st_ino, p.stat().st_mtime_ns) for p in self.roms.iterdir()}
        for width, flags in ((32, []), (64, ['--64'])):
            folder = self.packs if width == 32 else self.root / 'wide'
            opts = [] if width == 32 else ['-o', folder]
            rows = json.loads(self.command('pack', self.roms, '--json', *flags, *opts))
            self.assertEqual(len(rows), 2)
            for row in rows:
                path = folder / PureWindowsPath(row['archive']).name
                self.assertTrue(row['verified'])
                self.assertEqual(row['width'], width)
                blob = path.read_bytes()
                payload = HEADER.size + HEADER.unpack_from(blob)[-1] + 32
                self.assertEqual(hashlib.sha256(blob[payload:-32]).hexdigest(),
                                 EXPECTED[width][path.stem])
        self.assertEqual(before, {p: (p.stat().st_ino, p.stat().st_mtime_ns)
                                  for p in self.roms.iterdir()})
        self.assertEqual(data, {p.name: p.read_bytes() for p in self.roms.iterdir()})
        self.roms.rename(self.root / 'offline')
        self.assertIn('Grid.rom', self.command('list', self.packs))
        rows = json.loads(self.command('info', self.packs, '--json'))
        self.assertEqual({r['members'][0]['profile'] for r in rows}, {'generic', 'nes'})
        self.assertTrue(all(r['version'] == 5 and r['format'] == 'TPKX' and not r['verified'] for r in rows))
        self.assertIn('SHA-256', self.command('verify', self.packs))
        self.assertFalse(self.back.exists())
        self.command('unpack', self.packs)
        self.assertEqual(data, {p.name: p.read_bytes() for p in self.back.iterdir()})
        self.command('unpack', self.root / 'wide', '-o', self.root / 'again')
        self.assertEqual(data, {p.name: p.read_bytes() for p in (self.root / 'again').iterdir()})

    def test_variable_fast_load_blocks(self):
        game = self.roms / 'Geometry.rom'
        block = bytes(range(256)) * 4096
        data = block * 2 + b'tail'
        game.write_bytes(data)
        for value in ('256KiB', '3MiB', '128MiB', '64', '-1MiB', '4294967296MiB'):
            self.command('pack', '--fast-load', '--block-size', value, game, fail=True)
        self.command('pack', '--block-size', '1MiB', game, fail=True)
        self.assertFalse(self.packs.exists())
        rows = json.loads(self.command('pack', '--fast-load', '--block-size', '1MiB', game, '--json'))
        archive = self.packs / 'Geometry.tpak'
        blob = archive.read_bytes()
        header_end = HEADER.size + 4
        index_end = header_end + HEADER.unpack_from(blob)[-1]
        self.assertEqual(blob[:5], b'TPKX\x06')
        self.assertEqual(struct.unpack_from('<I', blob, HEADER.size)[0], len(block))
        self.assertEqual(rows[0]['block_size'], len(block))
        self.assertEqual(rows[0]['members'][0]['blocks'], 3)
        n, m = struct.unpack_from('<HB', blob, header_end)
        first, repeated, tail = struct.unpack_from('<QQQ', blob, header_end + 52 + n + m)
        self.assertEqual(first, repeated)
        self.assertGreater(tail, repeated)
        self.command('unpack', archive)
        self.assertEqual((self.back / game.name).read_bytes(), data)
        self.check_load(self.packs, self.back)

        bad = self.root / 'bad.tpak'
        for value in (0, BLOCK, 3 << 20, 128 << 20):
            header_and_index = bytearray(blob[:index_end])
            struct.pack_into('<I', header_and_index, HEADER.size, value)
            bad.write_bytes(header_and_index + hashlib.sha256(header_and_index).digest() + blob[index_end+32:])
            self.assertIn('Invalid TPKX block size', self.command('info', bad, fail=True))

        # Revision 6 also rejects a legacy-only codec on a short final block.
        header_and_index = blob[:index_end+32]
        payload = bytearray(blob[index_end+32:-32])
        payload[tail+4] = 3
        bad.write_bytes(header_and_index + payload + hashlib.sha256(payload).digest())
        self.assertIn('Invalid compressed block header', self.command('verify', bad, fail=True))

    def test_folder_skips_cover_files(self):
        game = self.roms / 'Demo.nes'
        game.write_bytes(golden()['Map.nes'])
        for ext in ('.PNG', '.jpg', '.jpeg', '.WebP'):
            game.with_suffix(ext).write_bytes(b'local cover')
        rows = json.loads(self.command('pack', self.roms, '--json'))
        self.assertEqual([row['members'][0]['name'] for row in rows], [game.name])
        self.assertEqual(len(list(self.roms.iterdir())), 5)

    def test_switch_requires_keys_before_packing(self):
        missing = self.root / 'missing.keys'
        empty = self.root / 'empty.keys'
        empty.touch()
        for ext in ('.NSP', '.xci', '.nsz', '.xcz'):
            game = self.roms / ('Game' + ext)
            game.write_bytes(b'package fixture')
            for keys in (missing, empty, self.root):
                with self.subTest(extension=ext, keys=keys.name):
                    error = self.command('pack', game, '--profile', 'generic',
                                         '--switch-keys', keys, fail=True)
                    self.assertIn('Switch packing requires a readable, nonempty prod.keys file', error)
                    self.assertFalse(self.packs.exists())
                    self.assertEqual(game.read_bytes(), b'package fixture')

    def test_switch_uses_preprocessing_with_a_keys_path(self):
        keys = self.root / 'fixture.keys'
        keys.write_bytes(b'fixture for the preflight only')
        env = {**os.environ, 'TATERPAK_SWITCH_PYTHON': str(self.root / 'absent-helper')}
        pfs0 = struct.pack('<4sIII', b'PFS0', 1, 1, 0).ljust(4096, b'\0')
        for ext in ('.nsp', '.xci', '.nsz', '.xcz'):
            with self.subTest(extension=ext):
                game = self.roms / ('Game' + ext)
                game.write_bytes(pfs0)
                error = self.command('pack', game, '--profile', 'generic',
                                     '--switch-keys', keys, fail=True, env=env)
                # A failed spawn can be reported as a child exit on POSIX.
                self.assertRegex(error, r'(Switch helper (executable not found|could not be started|failed)|'
                                        r'Could not start Switch helper)')
                self.assertFalse((self.packs / 'Game.tpak').exists())

    def test_rejects_retired_revisions(self):
        game = self.roms / 'Game.rom'
        game.write_bytes(b'TaterPak sample')
        self.command('pack', game)
        current = (self.packs / 'Game.tpak').read_bytes()
        self.assertEqual(current[:5], b'TPKX\x05')
        end = HEADER.size + HEADER.unpack_from(current)[-1]
        for revision in (3, 4):
            old = self.root / f'old-{revision}.tpak'
            header_and_index = bytearray(current[:end])
            header_and_index[4] = revision
            old.write_bytes(header_and_index + hashlib.sha256(header_and_index).digest() + current[end+32:])
            self.assertIn(f'Unsupported TPKX revision {revision}', self.command('info', old, fail=True))

    def test_portable_index(self):
        game = self.roms / 'Demo (Japan).nes'
        game.write_bytes(golden()['Map.nes'])
        os.utime(game, (1234567890, 1234567890))
        original = json.loads(self.command('pack', game, '--json'))[0]
        self.assertNotIn('cover_bytes', original)
        self.assertEqual(original['region'], 'Japan')
        self.assertEqual(original['title'], 'Demo')
        self.assertEqual(original['system'], 'nes')
        self.assertEqual(original['content_id'], digest(game).hex())
        cover = self.root / 'art.png'
        cover.write_bytes(b'\x89PNG\r\n\x1a\n'+bytes(32))
        dest = self.root / 'new'
        self.command('pack', game, '--cover', cover, '-o', dest, fail=True)
        self.assertNotIn('--cover', self.command('pack', '--help'))
        self.command('pack', game, '--system', '../bad', '-o', dest, fail=True)
        fields = dict(system='nes', system_name='Famicom', title='Å Game', region='World',
                      year='1990', genre='Arcade', developer='Studio', publisher='Team',
                      description='Catalog text')
        flags = [item for k, v in fields.items() for item in ('--'+k.replace('_','-'), v)]
        self.command('pack', game, '--64', *flags, '-o', dest)
        copy = next(dest.glob('*.tpak')).rename(self.root / 'moved.tpak')
        result = json.loads(self.command('info', copy, '--json'))[0]
        self.assertEqual({k:result[k] for k in fields}, fields)
        self.assertEqual(result['content_id'], original['content_id'])
        self.assertEqual(result['source_bytes'], game.stat().st_size)
        self.assertNotIn('cover_bytes', result)
        self.assertTrue(result['writer'] and result['packed_at'] > 0)
        self.assertEqual(result['members'][0]['original_extension'], '.nes')
        self.assertEqual(result['members'][0]['modified_at'], 1234567890)
        self.command('unpack', copy)
        self.assertEqual(digest(game), digest(self.back / game.name))
        self.assertEqual(int((self.back / game.name).stat().st_mtime), 1234567890)

        # Even a correctly checksummed index must end after the last source date.
        blob = bytearray(copy.read_bytes())
        size = HEADER.unpack_from(blob)[-1]
        end = HEADER.size + size
        index = blob[:end] + cover.read_bytes()
        struct.pack_into('<I', index, 8, size + cover.stat().st_size)
        old = self.root / 'with-art.tpak'
        old.write_bytes(index + hashlib.sha256(index).digest() + blob[end+32:])
        self.command('verify', old, fail=True)

    def test_never_clobber(self):
        f = self.roms / 'Game.rom'
        f.write_bytes(b'original')
        self.command('pack', f, '-o', self.roms, fail=True)
        alias = self.roms / 'Game.bin'
        alias.write_bytes(b'second')
        self.command('pack', self.roms, fail=True)
        self.assertFalse(self.packs.exists())
        self.command('pack', f)
        archive = self.packs / 'Game.tpak'
        before = archive.read_bytes()
        self.command('pack', alias, fail=True)
        self.assertEqual(archive.read_bytes(), before)
        self.back.mkdir()
        out = self.back / f.name
        out.write_bytes(b'keep')
        self.command('unpack', archive, fail=True)
        self.assertEqual(out.read_bytes(), b'keep')
        self.assertEqual(archive.read_bytes(), before)
        self.assertEqual(f.read_bytes(), b'original')
        self.assertEqual(alias.read_bytes(), b'second')
        self.assertEqual(list(self.back.iterdir()), [out])

    def test_symlinks(self):
        f = self.roms / 'Game.rom'
        f.write_bytes(b'original')
        link = self.root / 'link'
        self.back.mkdir()
        try:
            link.symlink_to(self.roms, target_is_directory=True)
            (self.back / f.name).symlink_to(f)
            (self.roms / 'symlink').symlink_to(f)
        except OSError as error:
            if getattr(error, 'winerror', None) == 1314:
                self.skipTest('Windows symlink privilege unavailable')
            raise
        self.command('pack', f, '-o', link, fail=True)
        self.command('pack', self.roms)
        self.assertEqual(list(self.packs.iterdir()), [self.packs / 'Game.tpak'])
        self.command('unpack', self.packs, fail=True)
        self.assertEqual(f.read_bytes(), b'original')

    def test_unicode_arguments(self):
        game = self.roms / '星の森 (日本) 01.rom'
        game.write_bytes(b'\x00\x1a\r\n\xff' * 256)
        packs, dest = self.root / '新しい フォルダ', self.root / '復元 01'
        rows = json.loads(self.command('pack', game, '-o', packs, '--json'))
        archive = packs / game.with_suffix('.tpak').name
        self.assertTrue(archive.exists())
        self.assertIn(packs.name, rows[0]['archive'])
        self.assertEqual(rows[0]['members'][0]['name'], game.name)
        self.assertIn(game.name, self.command('list', archive))
        self.command('unpack', archive, '-o', dest)
        self.assertEqual((dest / game.name).read_bytes(), game.read_bytes())
        self.check_load(packs, dest)

    def test_reject_corrupt_or_unsafe_archive(self):
        f = self.roms / 'Game.rom'
        f.write_bytes(b'01234567')
        self.command('pack', f)
        data = (self.packs / 'Game.tpak').read_bytes()
        bad = self.root / 'bad.tpak'
        start = HEADER.size
        end = start + HEADER.unpack_from(data)[-1]

        def reject(blob):
            bad.write_bytes(blob)
            self.command('unpack', bad, fail=True)
            self.assertTrue(not self.back.exists() or not list(self.back.iterdir()))
            self.assertEqual(f.read_bytes(), b'01234567')
            self.assertEqual(bad.read_bytes(), blob)

        reject(b'TPAK'+bytes([1])+data[5:])
        for i in (0, 4, start, end, end + 32, -1):
            broken = bytearray(data)
            broken[i] ^= 1
            reject(broken)
        for blob in (data[:-1], data[:9], data + b'junk'):
            reject(blob)
        # Recalculate the index digest to exercise path, offset, member hash
        # and length validation independently of accidental corruption.
        for offset, replacement in ((start + 52, b'../x.rom'),
                                    (start + 52, b'CON .rom'),
                                    (start + 52, b'CONOUT$.'),
                                    (start + 52, b'CONIN$.a'),
                                    (start + 52, 'lpt².is'.encode()),
                                    (start + 52, b'com1.rom'),
                                    (start + 4, b'\xff'*8), (start + 20, bytes(32)),
                                    (first_offset(data), struct.pack('<Q', 1)),
                                    (first_offset(data)+8, struct.pack('<Q', 999)),
                                    (first_offset(data)+24, b'\xff\xff'),
                                    (4, b'\x02')):
            broken = bytearray(data)
            broken[offset:offset+len(replacement)] = replacement
            broken[end:end+32] = hashlib.sha256(broken[:end]).digest()
            reject(broken)
        self.assertFalse((self.root / 'x.rom').exists())
        # A syntactically valid payload digest cannot hide a false output hash.
        broken = bytearray(data)
        broken[-33] ^= 1
        broken[-32:] = hashlib.sha256(broken[end+32:-32]).digest()
        reject(broken)
        self.command('verify', bad, fail=True)

    def test_repeated_blocks_empty_and_unicode(self):
        block = random.Random(98).randbytes(BLOCK)
        f = self.roms / 'ポテト Game.rom'
        f.write_bytes(block * (33) + b'end')
        (self.roms / 'empty.rom').touch()
        (self.roms / 'skipped.tpak').touch()
        (self.roms / 'hidden').mkdir()
        (self.roms / '.hidden').touch()
        rows = json.loads(self.command('pack', '--quick', self.roms, '--json'))
        self.assertEqual(len(rows), 2)
        self.assertLess(sum(r['archive_bytes'] for r in rows), 2 * BLOCK)
        self.command('unpack', self.packs)
        self.assertEqual(digest(f), digest(self.back / f.name))
        self.assertEqual((self.back / 'empty.rom').stat().st_size, 0)
        self.check_load(self.packs, self.back)

    def test_audio(self):
        music = self.roms / 'Music.pcm'
        samples = (int(30000 * math.sin(i / 23)) for i in range(20000))
        music.write_bytes(b'MSU1' + bytes(4) + b''.join(struct.pack('<hh', v, v) for v in samples))
        self.command('pack', music)
        with (self.packs / 'Music.tpak').open('rb') as src:
            length = HEADER.unpack(src.read(HEADER.size))[-1]
            src.seek(length+32, 1)
            self.assertEqual(STREAM.unpack(src.read(STREAM.size))[1], 8)
        self.command('unpack', self.packs)
        self.assertEqual(music.read_bytes(), (self.back / music.name).read_bytes())

    def test_parallel_publish(self):
        src = self.roms / 'single.rom'
        src.write_bytes(golden()['Grid.rom'])
        writers = [subprocess.Popen([EXE, 'pack', src], cwd=self.root, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE) for _ in range(3)]
        for proc in writers:
            proc.communicate()
        self.assertEqual(sorted(p.returncode for p in writers), [0, 1, 1])
        self.assertEqual(list(self.packs.iterdir()), [self.packs / 'single.tpak'])
        self.command('unpack', self.packs)
        self.assertEqual(src.read_bytes(), (self.back / src.name).read_bytes())

    def test_xbox_cci(self):
        iso = xbox_test.image()
        single = self.roms / 'Single.cci'
        single.write_bytes(xbox_test.cci(iso))
        first = self.roms / 'Split.Disc.1.CCI'
        second = self.roms / 'Split.Disc.2.cci'
        third = self.roms / 'Split.Disc.3.cci'
        first.write_bytes(xbox_test.cci(iso[:33 * 2048]))
        second.write_bytes(xbox_test.cci(iso[33 * 2048:35 * 2048]))
        third.write_bytes(xbox_test.cci(iso[35 * 2048:]))

        # Selecting a middle part discovers its siblings and uses a single name.
        rows = json.loads(self.command('pack', second, single, '--quick', '--json'))
        self.assertEqual(len(rows), 2)
        amounts = {'Single.iso': single.stat().st_size,
                   'Split.Disc.iso': sum(part.stat().st_size for part in (first, second, third))}
        for row in rows:
            member, = row['members']
            self.assertTrue(member['expanded_cci'])
            self.assertFalse(member['expanded_cso'])
            self.assertEqual(member['original_extension'].lower(), '.cci')
            self.assertEqual(row['source_bytes'], amounts[member['name']])
            self.assertEqual(row['restored_bytes'], len(iso))
            self.assertEqual(row['system'], 'xbox')
        self.command('unpack', self.packs)
        for name in amounts:
            self.assertEqual((self.back / name).read_bytes(), iso)

        # A known gap or damaged block must never publish an archive.
        bad_output = self.root / 'rejected'
        second.unlink()
        self.command('pack', first, '-o', bad_output, fail=True)
        bad = bytearray(single.read_bytes())
        bad[32] = 4
        single.write_bytes(bad)
        self.command('pack', single, '-o', bad_output, fail=True)
        self.assertFalse(bad_output.exists() and list(bad_output.iterdir()))

    def test_discs_and_stellar_opt_out(self):
        binfile, cue = disc_test.ps1(self.roms)
        xbox = self.roms / 'Disc.cso'
        xbox.write_bytes(xbox_test.stellar(xbox_test.image(), True))
        gc = self.roms / 'Cube.iso'
        header = bytearray(random.Random(43).randbytes(32768))
        header[:6], header[28:32] = b'GXXE01', bytes.fromhex('c2339f3d')
        gc.write_bytes(header + bytes(65536) + b'end')
        rows = json.loads(self.command('pack', self.roms, '--json', '--quick'))
        self.assertEqual(len(rows), 3)
        members = {m['name']: m for r in rows for m in r['members']}
        self.assertEqual(members[gc.name]['reconstruction'], 'gamecube')
        self.assertEqual(members[binfile.name]['reconstruction'], 'sectors')
        self.assertTrue(members['Disc.iso']['expanded_cso'])
        self.assertEqual(members['Disc.iso']['original_extension'], '.cso')
        saved = json.loads(self.command('info', self.packs / 'Disc.tpak', '--json'))[0]
        self.assertEqual(saved['source_bytes'], xbox.stat().st_size)
        self.assertEqual(saved['restored_bytes'], len(xbox_test.image()))
        pair = self.packs / 'game.tpak'
        disc = json.loads(self.command('info', pair, '--json'))[0]
        self.assertEqual(disc['system'], 'psx')
        self.assertEqual(disc['content_id'], hashlib.sha256(digest(binfile) + digest(cue)).hexdigest())
        self.assertEqual(len(json.loads(self.command('list', pair, '--json'))[0]['members']), 2)
        self.back.mkdir()
        (self.back / cue.name).write_bytes(b'keep')
        self.command('unpack', pair, fail=True)
        self.assertFalse((self.back / binfile.name).exists())
        dest = self.root / 'discs'
        self.command('unpack', self.packs, '-o', dest)
        for f in (binfile, cue, gc):
            self.assertEqual(f.read_bytes(), (dest / f.name).read_bytes())
        self.assertEqual((dest / 'Disc.iso').read_bytes(), xbox_test.image())
        self.check_load(self.packs, dest)
        self.assertFalse((self.roms / 'Disc.iso').exists())
        raw = self.root / 'raw'
        self.command('pack', xbox, '-o', raw, '--profile', 'cso')
        self.command('unpack', raw)
        self.assertEqual(xbox.read_bytes(), (self.back / xbox.name).read_bytes())


if __name__ == '__main__':
    unittest.main(verbosity=2)
