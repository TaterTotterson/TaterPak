#!/usr/bin/env python3
"""Measure independent, verified native TPAK archives on a fixed ROM sample.

The plan CSV is intentionally explicit: selection is made once and is never
changed in response to compression results. Original ROMs are only read.
"""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import tempfile
import time


ROOT = Path(os.environ.get('TATERPAK_BENCH_ROMS', '/Volumes/Retronas/roms'))
HERE = Path(__file__).resolve().parent
CLI = HERE.parent / 'build/native/taterpak'
PLAN = HERE / 'NativeSavingsPlan.csv'
RESULTS = HERE / 'NativeSavings.csv'
KEYS = Path(os.environ.get('TATERPAK_SWITCH_KEYS', '~/.switch/prod.keys')).expanduser()
SCRATCH = Path(os.environ.get('TATERPAK_BENCH_SCRATCH', '/Volumes/TaterSpeed/TaterPak-BenchScratch'))

# Paths, accepted suffixes, minimum and maximum sizes, and scan depth.
# Caps keep the full-file survey practical; they must be disclosed with results.
SYSTEMS = {
    'NES / Famicom': ('nintendo/famicom', ('.nes',), 16, 16 << 20, 1),
    'Game & Watch': ('nintendo/gameandwatch', ('.bin',), 1024, 32 << 10, 1),
    'Game Boy': ('nintendo/gameboy', ('.gb',), 16 << 10, 8 << 20, 1),
    'Game Boy Color': ('nintendo/gameboycolor', ('.gbc',), 16 << 10, 16 << 20, 1),
    'SNES / Super Famicom': ('nintendo/superfamicom', ('.sfc', '.smc'), 32 << 10, 16 << 20, 1),
    'Virtual Boy': ('nintendo/virtualboy', ('.vb',), 64 << 10, 16 << 20, 1),
    'Game Boy Advance': ('nintendo/gameboyadvance', ('.gba',), 64 << 10, 64 << 20, 1),
    'Nintendo 64': ('nintendo/nintendo64', ('.z64', '.n64', '.v64'), 1 << 20, 128 << 20, 1),
    'Nintendo 64DD': ('nintendo/nintendo64dd', ('.ndd',), 1 << 20, 128 << 20, 1),
    'DS / DSi': ('nintendo/ds', ('.nds',), 1 << 20, 256 << 20, 2),
    '3DS': ('nintendo/3ds', ('.3ds',), 1 << 20, 512 << 20, 1),
    'GameCube NKit': ('nintendo/gamecube/iso', ('.iso',), 16 << 20, 1 << 30, 2),
    'Wii WBFS': ('nintendo/wii', ('.wbfs',), 16 << 20, 1 << 30, 1),
    '3DO ISO': ('panasonic/3do', ('.iso',), 16 << 20, 1 << 30, 2),
    'PlayStation 1 CHD': ('sony/playstation1', ('.chd',), 16 << 20, 512 << 20, 2),
    'Xbox Stellar CSO': ('microsoft/xbox/iso/stellar-netiso', ('.cso',), 16 << 20, 1 << 30, 1),
    'Xbox 360 Arcade': ('microsoft/xbox360/games/arcade', ('',), 1 << 20, 512 << 20, 3),
    'Switch NSP': ('nintendo/switch/nsp/base', ('.nsp',), 16 << 20, 1 << 30, 1),
    'Switch NSZ': ('nintendo/switch/nsp/homebrew', ('.nsz',), 8 << 20, 1 << 30, 1),
    'Switch 2 NUP': ('nintendo/switch2', ('.nup',), 1 << 30, 16 << 30, 1),
    'MSU-1 audio track': ('nintendo/superfamicom/msu1', ('.pcm',), 1 << 20, 64 << 20, 2),
}


def candidates(relative, extensions, low, high, depth):
    base = ROOT / relative
    found = []
    for directory, dirs, files in os.walk(base):
        level = len(Path(directory).relative_to(base).parts)
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and d != 'Tater Tube' and level + 1 < depth)
        for name in files:
            if name.startswith('.') or Path(name).suffix.lower() not in extensions:
                continue
            path = Path(directory) / name
            if path.is_symlink():
                continue
            size = path.stat().st_size
            if low <= size <= high:
                found.append((size, str(path.relative_to(ROOT))))
    return sorted(found)


def select(found, count):
    if len(found) <= count:
        return found
    # One item from each equal-count size stratum. The offset is seeded from
    # the stratum number rather than chosen after observing results.
    out = []
    for i in range(count):
        start = i * len(found) // count
        end = (i + 1) * len(found) // count
        offset = int(hashlib.sha256(f'taterpak-native-2026:{i}'.encode()).hexdigest()[:8], 16) % (end - start)
        out.append(found[start + offset])
    return out


def planned_sample(system, found):
    if system == 'MSU-1 audio track':
        games = {}
        for size, path in found:
            games.setdefault(str(Path(path).parent), []).append((size, path))
        # A median-sized track from each game prevents one soundtrack from
        # supplying several of the ten measured units.
        found = sorted(files[len(files)//2] for files in games.values())
    return select(found, 10)


def make_plan():
    if PLAN.exists():
        raise SystemExit(f'Plan already exists: {PLAN}')
    with PLAN.open('w', newline='') as fp:
        writer = csv.DictWriter(fp, ['system', 'relative_path', 'source_bytes', 'eligible_count', 'size_cap_bytes'])
        writer.writeheader()
        for system, (relative, extensions, low, high, depth) in SYSTEMS.items():
            found = candidates(relative, extensions, low, high, depth)
            selected = planned_sample(system, found)
            for size, path in selected:
                writer.writerow(dict(system=system, relative_path=path, source_bytes=size,
                                     eligible_count=len(found), size_cap_bytes=high))
            print(system, len(selected), '/', len(found), flush=True)


def extend_plan():
    planned = {r['system'] for r in csv.DictReader(PLAN.open(newline=''))}
    with PLAN.open('a', newline='') as fp:
        writer = csv.DictWriter(fp, ['system', 'relative_path', 'source_bytes', 'eligible_count', 'size_cap_bytes'])
        for system, (relative, extensions, low, high, depth) in SYSTEMS.items():
            if system in planned:
                continue
            found = candidates(relative, extensions, low, high, depth)
            selected = planned_sample(system, found)
            for size, path in selected:
                writer.writerow(dict(system=system, relative_path=path, source_bytes=size,
                                     eligible_count=len(found), size_cap_bytes=high))
            print(system, len(selected), '/', len(found), flush=True)


FIELDS = ['system', 'relative_path', 'source_bytes', 'archive_bytes', 'restored_bytes',
          'saved_pct', 'writer', 'mode', 'profile', 'verified', 'elapsed_seconds', 'error']


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as fp:
        for block in iter(lambda: fp.read(4 << 20), b''):
            h.update(block)
    return h.hexdigest()


def run_one(row, fast=False, fast_load=False):
    path = ROOT / row['relative_path']
    if path.stat().st_size != int(row['source_bytes']):
        raise ValueError('Source size changed since planning')
    system = row['system']
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix='native-savings-', dir=SCRATCH) as dirname:
        work = Path(dirname)
        inputs = [path]
        if system != 'PlayStation 1 CHD' and path.stat().st_size >= 16 << 20:
            staged = work / 'source'
            staged.mkdir()
            local = staged / path.name
            shutil.copyfile(path, local)
            if local.stat().st_size != path.stat().st_size:
                raise ValueError('Local source copy has the wrong size')
            inputs = [local]
        if system == 'PlayStation 1 CHD':
            expanded = work / 'expanded'
            expanded.mkdir()
            cue, binfile = expanded / 'game.cue', expanded / 'game.bin'
            proc = subprocess.run(['chdman', 'extractcd', '-i', str(path), '-o', str(cue),
                                   '-ob', str(binfile)], capture_output=True, text=True)
            if proc.returncode:
                raise RuntimeError((proc.stderr or proc.stdout)[-1200:])
            inputs = [binfile, cue]
        packed = work / 'packed'
        packed.mkdir()
        cmd = [str(CLI), 'pack', '--json', '--threads', '8', '-o', str(packed)]
        if fast_load:
            cmd.append('--fast-load')
        elif fast:
            cmd.append('--quick')
        if system in ('Switch NSP', 'Switch NSZ'):
            cmd.extend(['--switch-decrypt', '--switch-keys', str(KEYS)])
        cmd.extend(str(p) for p in inputs)
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode:
            raise RuntimeError((proc.stderr or proc.stdout)[-1200:])
        info = json.loads(proc.stdout)[0]
        archive = Path(info['archive'])
        if not info['verified'] or archive.stat().st_size != info['archive_bytes']:
            raise ValueError('Unverified or inconsistent archive')
        restored = work / 'restored'
        restored.mkdir()
        proc = subprocess.run([str(CLI), 'unpack', '--json', '--threads', '8', '-o', str(restored), str(archive)],
                              capture_output=True, text=True)
        if proc.returncode:
            raise RuntimeError((proc.stderr or proc.stdout)[-1200:])
        extracted = [p for p in restored.rglob('*') if p.is_file()]
        if len(extracted) != len(info['members']):
            raise ValueError(f'Expected {len(info["members"])} restored files, found {len(extracted)}')
        if sum(p.stat().st_size for p in extracted) != info['restored_bytes']:
            raise ValueError('Restored size mismatch')
        by_name = {p.name: p for p in extracted}
        for member in info['members']:
            if digest(by_name[member['name']]) != member['sha256']:
                raise ValueError('Restored SHA-256 mismatch')
        # For direct files, also compare to the independent supplied input.
        if system == 'PlayStation 1 CHD':
            for original in inputs:
                if digest(original) != digest(by_name[original.name]):
                    raise ValueError('Restored bytes differ from CHD extraction')
        elif path.suffix.lower() not in ('.nsz', '.cso') and digest(path) != digest(extracted[0]):
            raise ValueError('Restored bytes differ from supplied file')
        size = int(row['source_bytes'])
        return dict(system=system, relative_path=row['relative_path'], source_bytes=size,
                    archive_bytes=info['archive_bytes'], restored_bytes=info['restored_bytes'],
                    saved_pct=round(100 * (1 - info['archive_bytes'] / size), 6),
                    writer=info['writer'], mode='fast-load' if fast_load else 'quick' if fast else 'standard',
                    profile=info['members'][0]['profile'], verified=True,
                    elapsed_seconds=round(time.monotonic() - start, 3), error='')


def run(systems, quick_systems, fast_systems, results_path, start_index=0, end_index=None):
    SCRATCH.mkdir(exist_ok=True)
    plan = list(csv.DictReader(PLAN.open(newline='')))
    done = set()
    if results_path.exists():
        done = {r['relative_path'] for r in csv.DictReader(results_path.open(newline='')) if r['verified'] == 'True'}
    with results_path.open('a', newline='') as fp:
        writer = csv.DictWriter(fp, FIELDS)
        if fp.tell() == 0:
            writer.writeheader()
        positions = {}
        for row in plan:
            index = positions.get(row['system'], 0)
            positions[row['system']] = index + 1
            if index < start_index or end_index is not None and index >= end_index:
                continue
            if systems and row['system'] not in systems or row['relative_path'] in done:
                continue
            print('START', row['system'], row['relative_path'], flush=True)
            try:
                result = run_one(row, row['system'] in quick_systems,
                                 row['system'] in fast_systems)
            except Exception as exc:
                result = {k: '' for k in FIELDS}
                result.update(system=row['system'], relative_path=row['relative_path'],
                              source_bytes=row['source_bytes'], verified=False, error=str(exc).replace('\n', ' ')[:800])
            writer.writerow(result)
            fp.flush()
            os.fsync(fp.fileno())
            print('DONE', result['system'], result['saved_pct'], result['error'], flush=True)


def report(results_path):
    rows = [r for r in csv.DictReader(results_path.open(newline='')) if r['verified'] == 'True']
    for system in SYSTEMS:
        group = [r for r in rows if r['system'] == system]
        if not group:
            continue
        source = sum(int(r['source_bytes']) for r in group)
        archive = sum(int(r['archive_bytes']) for r in group)
        saved = [float(r['saved_pct']) for r in group]
        print(f'{system}|{len(group)}|{source}|{archive}|{statistics.mean(saved):.2f}%|'
              f'{statistics.median(saved):.2f}%|{100*(1-archive/source):.2f}%|'
              f'{sum(x < 0 for x in saved)}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['plan', 'extend-plan', 'run', 'report'])
    parser.add_argument('--system', action='append', default=[])
    parser.add_argument('--quick-system', action='append', default=[])
    parser.add_argument('--fast-load-system', action='append', default=[])
    parser.add_argument('--results', type=Path, default=RESULTS)
    parser.add_argument('--start-index', type=int, default=0)
    parser.add_argument('--end-index', type=int)
    args = parser.parse_args()
    if args.action == 'plan':
        make_plan()
    elif args.action == 'extend-plan':
        extend_plan()
    elif args.action == 'run':
        run(set(args.system), set(args.quick_system), set(args.fast_load_system),
            args.results, args.start_index, args.end_index)
    else:
        report(args.results)
