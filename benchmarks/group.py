#!/usr/bin/env python3.14
"""Measure standalone and grouped ROM compression using temporary, verified packs."""
import argparse
import csv
from collections import Counter
from pathlib import Path
import struct
import os
import subprocess
import tempfile
import zlib

import disc
import gamecube
import profiles
import systems
import xbox

BLOCK = 512 * 1024
U32 = struct.Struct('<I')
HEADER = struct.Struct('<4sQ')
ENTRY = struct.Struct('<HQII')
NAMES = ('raw', 'zstd3', 'zstd19', 'neural32', 'neural64', 'nes', 'n64', 'ps1-sector', 'flac', *systems.CODECS)


def stage(files, raw):
    # An image and its candidate can together be several GiB. Keep offsets
    # in RAM and compare every hash hit with the actual staged block.
    ids, refs = {}, {}
    next_id = 0
    with raw.open('w+b') as out:
        for path in files:
            refs[path] = []
            with path.open('rb') as src:
                while block := src.read(BLOCK):
                    bucket = ids.setdefault((len(block), hash(block)), [])
                    end = out.tell()
                    for k, offset in bucket:
                        out.seek(offset)
                        matches = out.read(len(block)) == block
                        out.seek(end)
                        if matches:
                            break
                    else:
                        k = next_id
                        next_id += 1
                        bucket.append((k, end + U32.size))
                        out.write(U32.pack(len(block)) + block)
                    refs[path].append(k)
    return refs


def take(src, n):
    data = src.read(n)
    if len(data) != n:
        raise ValueError('Truncated benchmark stream')
    return data


def read_blocks(raw, encoded, hint_bytes=0, store=None):
    normal, wide = [], []
    with raw.open('rb') as src, encoded.open('rb') as packed:
        while size := src.read(4):
            n, = U32.unpack(size)
            src.seek(n + hint_bytes, 1)
            for option in (normal, wide):
                codec = take(packed, 1)
                if option is wide and codec == b'\xff':
                    wide.append(normal[-1])
                    continue
                length = take(packed, 4)
                m, = U32.unpack(length)
                if not 0 < m <= n or codec[0] >= len(NAMES):
                    raise ValueError('Invalid compressed block')
                stream = size + codec + length + take(packed, m)
                option.append(store(stream) if store else stream)
        if packed.read(1):
            raise ValueError('Unexpected worker output')
    return normal, wide


def write_pack(pack, files, refs, streams, discs=None):
    discs = discs or {}
    magic = b'TGB2' if any(f.name in discs for f in files) else b'TGB1'
    offsets, codecs = {}, Counter()
    with pack.open('wb') as out:
        out.write(HEADER.pack(magic, 0))
        for f in files:
            for k in refs[f.name]:
                if k not in offsets:
                    offsets[k] = out.tell()
                    stream = streams[k]
                    codecs[NAMES[stream[4]]] += 1
                    out.write(stream)
        index = out.tell()
        out.write(U32.pack(len(files)))
        for f in files:
            name = f.name.encode()
            size = crc = 0
            with f.open('rb') as src:
                while data := src.read(BLOCK):
                    size += len(data)
                    crc = zlib.crc32(data, crc)
            row = refs[f.name]
            count = len(row) | (disc.EXPAND if f.name in discs else 0)
            out.write(ENTRY.pack(len(name), size, crc, count))
            out.write(name)
            out.write(struct.pack(f'<{len(row)}Q', *(offsets[k] for k in row)))
        out.seek(0)
        out.write(HEADER.pack(magic, index))
    return codecs


def verify(pack, files, worker, cache, originals=None, discs=None):
    discs = discs or {}
    expand = set()
    # Decode each distinct compressed stream once across all trials. Each pack
    # must supply the exact stream to hit the cache, including length and codec.
    with pack.open('rb') as src:
        magic, index = HEADER.unpack(take(src, HEADER.size))
        if magic not in (b'TGB1', b'TGB2'):
            raise ValueError('Wrong benchmark pack')
        pack_size = os.fstat(src.fileno()).st_size
        if not HEADER.size <= index <= pack_size - U32.size:
            raise ValueError('Invalid pack index')
        src.seek(index)
        count, = U32.unpack(take(src, 4))
        rows = {}
        for _ in range(count):
            length, size, crc, n = ENTRY.unpack(take(src, ENTRY.size))
            name = take(src, length).decode()
            if n & disc.EXPAND:
                if magic != b'TGB2':
                    raise ValueError('Invalid pack version for disc member')
                expand.add(name)
                n &= ~disc.EXPAND
            if n > (pack_size - src.tell()) // 8 or n != (size + BLOCK - 1) // BLOCK:
                raise ValueError('Invalid block count')
            rows[name] = size, crc, struct.unpack(f'<{n}Q', take(src, 8*n))
        if count != len(files) or set(rows) != {f.name for f in files} or src.read(1):
            raise ValueError('Pack index mismatch')
        if expand != set(rows).intersection(discs):
            raise ValueError('Disc member flags do not match inputs')
        streams = {}
        for f in reversed(files):
            for offset in rows[f.name][2]:
                if offset not in streams:
                    src.seek(offset)
                    head = take(src, 9)
                    streams[offset] = head + take(src, U32.unpack(head[5:])[0])

    missing = list(dict.fromkeys(s for s in streams.values() if s not in cache))
    # Raw blocks can be verified in place, without a second worker copy.
    for s in missing:
        if s[4] == 0:
            if len(s)-9 != U32.unpack_from(s)[0]:
                raise ValueError('Wrong raw length')
            cache[s] = memoryview(s)[9:]
    missing = [s for s in missing if s[4] != 0]
    audio = [s for s in missing if s[4] == profiles.FLAC]
    if audio:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(8) as pool:
            for stream, result in zip(audio, pool.map(lambda s: profiles.flac(s[9:], True), audio,
                                                      buffersize=16), strict=True):
                if len(result) != U32.unpack_from(stream)[0]:
                    raise ValueError('Wrong audio length')
                cache[stream] = result
        missing = [s for s in missing if s[4] != profiles.FLAC]
    if missing:
        with tempfile.TemporaryFile() as inp, tempfile.TemporaryFile() as out:
            inp.writelines(missing)
            inp.seek(0)
            subprocess.run([worker, 'decode'], stdin=inp, stdout=out, check=True)
            out.seek(0)
            for s in missing:
                cache[s] = take(out, U32.unpack_from(s)[0])
            if out.read(1):
                raise ValueError('Trailing bytes after decode')

    dictionary = None
    order = reversed(files)
    if originals is not None:
        from shared import restore
        order = [files[0], *reversed(files[1:])]
    for f in order:
        size, crc, offsets = rows[f.name]
        length = checksum = 0
        with f.open('rb') as original:
            for i in offsets:
                block = cache[streams[i]]
                if block != original.read(len(block)):
                    raise ValueError(f'Failed to restore {f.name}')
                length += len(block)
                checksum = zlib.crc32(block, checksum)
            if original.read(1) or length != size or checksum != crc:
                raise ValueError(f'Wrong length or checksum for {f.name}')
        if originals is not None:
            data = b''.join(cache[streams[i]] for i in offsets)
            if dictionary is None:
                dictionary = data
                continue
            member = restore(data, dictionary)
            if member != originals[f.name].read_bytes():
                raise ValueError(f'Failed to restore original {f.name}')
        if f.name in expand:
            blocks = ([member] if originals is not None else
                      (cache[streams[i]] for i in offsets))
            with tempfile.NamedTemporaryFile() as compact:
                compact.writelines(blocks)
                compact.flush()
                if compact.tell() < 4:
                    raise ValueError('Missing disc reconstruction map')
                compact.seek(-4, os.SEEK_END)
                marker = compact.read(4)
                if marker == disc.MAGIC:
                    disc.verify(compact, discs[f.name])
                elif marker == b'GCP1':
                    gamecube.verify(worker, compact, discs[f.name])
                else:
                    raise ValueError('Unknown disc reconstruction map')


def trials(files, refs, streams, worker, tmp, cache, title, discs=None):
    discs = discs or {}
    units = {}
    for f in files:
        # Keep PS1 cue sheets with their single BIN. All other files stand alone.
        source = discs.get(f.name, f)
        key = (source.parent, source.stem) if source.suffix.lower() in ('.bin', '.cue') else f
        units.setdefault(key, []).append(f)
    pack = tmp / 'trial.tpak'

    def trial(label, members):
        codecs = write_pack(pack, members, refs, streams, discs)
        verify(pack, members, worker, cache, discs=discs)
        size = pack.stat().st_size
        total = sum(discs.get(f.name, f).stat().st_size for f in members)
        print(title, label, total, size, dict(codecs), 'verified', sep='\t', flush=True)
        return size

    grouped = trial('Group', files)
    single = sum(trial(key[1] if isinstance(key, tuple) else key.name, paths)
                 for key, paths in units.items())
    print(title, 'Separate total', single, 'Extra saving in group', single-grouped, flush=True)
    return grouped, single, len(units)


def encode(files, worker, tmp, wide, quick, profile, gains=None, sector_maps=True, store=None):
    raw, encoded = tmp / 'input', tmp / 'encoded'
    options = disc.prepare(files, tmp / 'sectors', profile) if sector_maps else {}
    inputs = [*files, *options]
    refs = stage(inputs, raw)
    command = [worker, '64' if wide else '32']
    if quick:
        command.append('quick')
    with raw.open('rb') as src, encoded.open('wb') as out:
        subprocess.run(command, stdin=src, stdout=out, check=True)
    normal, full = read_blocks(raw, encoded, store=store)
    if store:
        encoded.unlink()
    choices = [('Hybrid32', normal)]
    if wide:
        choices.append(('Hybrid64', full))
    mapped = {}
    if profile is not None:
        hints, audio = profiles.plan(inputs, refs, BLOCK, profile, options)
        before = {title: list(map(len, streams)) for title, streams in choices}
        profiles.improve(raw, normal, full, worker, wide, hints, audio, read_blocks, store)
        if store:
            raw.unlink()
        original = files
        files, mapped = disc.choose(files, options, refs, choices)
        selected = {k for f in files for k in refs[f]}
        previous = {k for f in original for k in refs[f]}
        index_gain = 8 * (sum(len(refs[f]) for f in original) - sum(len(refs[f]) for f in files))
        for title, streams in choices:
            # Profile gains use the selected layout. Sector-map gains also
            # include the difference in index lengths and shared blocks.
            delta = sum(before[title][k] - len(streams[k]) for k in selected)
            if gains is not None:
                map_gain = (index_gain + sum(len(streams[k]) for k in previous - selected)
                            - sum(len(streams[k]) for k in selected - previous))
                gains[title] = delta, map_gain
            print('Profile savings on distinct blocks at', title[-2:], 'inputs', delta,
                  'bytes', flush=True)
            if options:
                for k in range(len(streams)):
                    if k not in selected:
                        streams[k] = None
    return {f.name: refs[f] for f in files}, choices, files, mapped


def run(files, worker, wide=False, share=False, quick=False, profile='auto', totals=None,
        sector_maps=True):
    if not files or len({f.name for f in files}) != len(files):
        raise ValueError('Provide one or more files with distinct names')
    with tempfile.TemporaryDirectory(prefix='tater-test-') as folder:
        tmp = Path(folder)
        sources = files
        files = xbox.prepare(sources, tmp / 'xiso', profile)
        expanded = sum(f != src for f, src in zip(files, sources, strict=True))
        restored = sum(f.stat().st_size for f in files)
        files, discs = gamecube.prepare(files, tmp / 'gc', worker, profile)
        after_padding = sum(f.stat().st_size for f in files)
        gains = {}
        refs, choices, files, mapped = encode(files, worker, tmp, wide, quick, profile, gains, sector_maps)
        discs.update(mapped)
        compacted = sum(f.stat().st_size for f in files)
        cache = {}
        winners = {}
        for title, streams in choices:
            size, separate, count = trials(files, refs, streams, worker, tmp, cache, title, discs)
            if totals is not None:
                gain, map_gain = gains[title]
                totals[title] = (count, separate, size, gain, restored, expanded, compacted,
                                 restored-after_padding, after_padding-compacted, map_gain)
            winners[title] = (size, 'blocks')
        if not share:
            return winners
        from shared import prepare
        originals = {f.name: f for f in files}
        total = restored
        for fine in (False, True):
            # Stripping shared passages changes alignment and headers. Compare
            # these alternatives at archive level with the intact profile pack.
            label = 'short phrases' if fine else 'shared phrases'
            dest = tmp / label
            dest.mkdir()
            members = prepare(files, dest, worker, fine)
            print('Dictionary bytes', members[0].stat().st_size, label, flush=True)
            if not members[0].stat().st_size:
                continue
            refs, choices, _, _ = encode(members, worker, tmp, wide, quick, None)
            for title, streams in choices:
                pack = tmp / 'shared.tpak'
                codecs = write_pack(pack, members, refs, streams, discs)
                verify(pack, members, worker, cache, originals, discs)
                size = pack.stat().st_size
                print(title, label, total, size, dict(codecs), 'verified', sep='\t', flush=True)
                if size < winners[title][0]:
                    winners[title] = (size, label)
        for title, (size, label) in winners.items():
            print(title, 'Selected', label, size, 'bytes', flush=True)
        return winners


def report(files, worker, output, wide=False, share=False, quick=False, profile='auto',
           sector_maps=True):
    """Measure each detected system separately. Keep same-stem PS1 cues with discs."""
    detected = {}
    for f in files:
        system = profiles.detect(f, for_report=True)
        if system is not None:
            detected[f] = system
    if not detected:
        raise SystemExit('No eligible files for the system report.')
    if len(detected) < len(files):
        print('Skipped excluded inputs', len(files) - len(detected), flush=True)
    discs = {(p.parent, p.stem) for p, system in detected.items()
             if system == 'ps1' and p.suffix.lower() == '.bin'}
    by_system = {}
    for f, system in detected.items():
        if f.suffix.lower() == '.cue' and (f.parent, f.stem) in discs:
            system = 'ps1'
        by_system.setdefault(system, []).append(f)

    # Never replace a source file or a previous measurement. A completed
    # row is still available if a later system cannot be processed.
    with output.open('x', newline='', encoding='utf-8') as dst:
        writer = csv.writer(dst)
        writer.writerow(('system', 'units', 'model', 'profile', 'quick', 'share',
                         'original_bytes', 'single_bytes', 'single_saved_bytes', 'single_saved_pct',
                         'generic_fixed_bytes', 'fixed_bytes', 'profile_saved_bytes',
                         'collection_bytes', 'collection_saved_bytes',
                         'collection_saved_pct', 'extra_saved_bytes', 'method', 'restored_bytes',
                         'expanded_csos', 'compacted_bytes', 'padding_saved_bytes',
                         'sector_input_saved_bytes', 'sector_pack_saved_bytes'))
        for system, members in sorted(by_system.items()):
            print('Measuring', system, flush=True)
            totals = {}
            original = sum(f.stat().st_size for f in members)
            winners = run(members, worker, wide, share, quick, profile, totals, sector_maps)

            def percent(size):
                return f'{100 * (original-size) / original:.6f}' if original else ''

            for title, (best, method) in winners.items():
                (units, single, fixed, gain, restored, expanded, compacted,
                 padding, sector_input, sector_pack) = totals[title]
                writer.writerow((system, units, title, profile, quick, share, original,
                                 single, original-single, percent(single),
                                 fixed+gain, fixed, gain, best,
                                 original-best, percent(best), single-best, method, restored, expanded,
                                 compacted, padding, sector_input, sector_pack))
                dst.flush()
    print('Saved system results to', output, flush=True)


def execute(files, worker, args, wide):
    options = (wide, args.share, args.quick, args.profile or 'auto')
    if args.report:
        if args.report.exists():
            raise SystemExit(f'Report already exists at {args.report}. Choose a new CSV path.')
        report(files, worker, args.report, *options, sector_maps=args.sector_maps)
    else:
        run(files, worker, *options, sector_maps=args.sector_maps)


def build_worker(directory, *, v1=False):
    worker = directory / 'group_codec'
    source = Path(__file__).resolve().with_name('group_codec.cpp')
    command = [os.environ.get('CXX', 'clang++'), '-O3', '-std=c++17']
    if v1:
        command.extend(['-DTATERPAK_STRICT_MATH', '-fno-fast-math', '-pthread'])
    command.append('-ffp-contract=off')
    for prefix in (Path('/opt/homebrew'), Path('/usr/local')):
        if (prefix / 'include/zstd.h').is_file():
            command += ['-I' + str(prefix / 'include'), '-L' + str(prefix / 'lib')]
            break
    subprocess.run([*command, source, '-lzstd', '-lz', '-o', worker], check=True)
    return worker


def add_options(parser):
    parser.add_argument('--profile', choices=profiles.PROFILES, default=None,
                        help='Auto and gamecube recognize reversible GameCube padding. '
                             'Auto and xbox expand Stellar CSOs to Xbox ISO. '
                             'Use cso or generic to preserve the container.')
    parser.add_argument('--report', type=Path, metavar='CSV',
                        help='Benchmark each detected system separately and create a new CSV')
    parser.add_argument('--share', action='store_true',
                        help='Compare whole blocks and two shared phrase sizes')
    parser.add_argument('--no-sector-map', action='store_false', dest='sector_maps',
                        help='Skip repeated-sector trials on supported disc images')
    parser.add_argument('--quick', action='store_true',
                        help='Skip generic neural coding where Zstandard 3 cannot shrink a block')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', type=Path, help='Use a precompiled group worker')
    parser.add_argument('--wide', action='store_true')
    add_options(parser)
    parser.add_argument('files', nargs='+', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='tater-worker-') as tmp:
        worker = args.worker.resolve() if args.worker else build_worker(Path(tmp))
        execute(args.files, worker, args, args.wide)
