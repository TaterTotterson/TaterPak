#!/usr/bin/env python3
"""Time full-size NUP packing and extraction in quick and fast-load modes."""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
CLI = HERE.parent / 'build/native/taterpak'
PLAN = HERE / 'NativeSavingsPlan.csv'
RESULTS = HERE / 'FullNupSpeed.csv'
ROOT = Path(os.environ.get('TATERPAK_BENCH_ROMS', '/Volumes/Retronas/roms'))
SCRATCH = Path(os.environ.get('TATERPAK_BENCH_SCRATCH', '/Volumes/TaterSpeed/TaterPak-BenchScratch'))
FIELDS = ['relative_path', 'mode', 'threads', 'source_bytes', 'archive_bytes',
          'restored_bytes', 'pack_seconds', 'unpack_seconds', 'verified', 'error']


def digest(path):
    hash_ = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(4 << 20), b''):
            hash_.update(data)
    return hash_.digest()


def command(args):
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout)[-1500:])
    return json.loads(result.stdout)[0]


def measure(row, source, source_hash, work, mode, threads):
    folder = work / mode
    packed = folder / 'packed'
    unpacked = folder / 'unpacked'
    packed.mkdir(parents=True)
    unpacked.mkdir()
    started = time.monotonic()
    flags = [] if mode == 'standard' else ['--' + mode]
    info = command([str(CLI), 'pack', '--json', '--threads', str(threads),
                    *flags, '-o', str(packed), str(source)])
    pack_seconds = round(time.monotonic() - started, 3)
    archive = Path(info['archive'])
    if not info['verified'] or info['members'][0]['profile'] != 'switch2':
        raise ValueError('Archive did not verify as Switch 2')
    if archive.stat().st_size != info['archive_bytes']:
        raise ValueError('Archive size mismatch')
    started = time.monotonic()
    restored = command([str(CLI), 'unpack', '--json', '--threads', str(threads),
                        '-o', str(unpacked), str(archive)])
    unpack_seconds = round(time.monotonic() - started, 3)
    files = [p for p in unpacked.iterdir() if p.is_file()]
    if len(files) != 1 or files[0].stat().st_size != source.stat().st_size:
        raise ValueError('Restored file mismatch')
    if not restored['verified'] or digest(files[0]) != source_hash:
        raise ValueError('Restored SHA-256 mismatch')
    result = dict(relative_path=row['relative_path'], mode=mode, threads=threads,
                  source_bytes=row['source_bytes'], archive_bytes=info['archive_bytes'],
                  restored_bytes=info['restored_bytes'], pack_seconds=pack_seconds,
                  unpack_seconds=unpack_seconds, verified=True, error='')
    shutil.rmtree(folder)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int, default=2)
    parser.add_argument('--start-index', type=int, default=0)
    parser.add_argument('--quick-threads', type=int, default=24)
    parser.add_argument('--fast-threads', type=int, default=8)
    parser.add_argument('--standard-threads', type=int, default=24)
    parser.add_argument('--mode', action='append', choices=('fast-load', 'quick', 'standard'))
    args = parser.parse_args()
    modes = args.mode or ['fast-load', 'quick']
    threads_for = {'fast-load': args.fast_threads, 'quick': args.quick_threads,
                   'standard': args.standard_threads}
    selected = [r for r in csv.DictReader(PLAN.open(newline=''))
                if r['system'] == 'Switch 2 NUP'][args.start_index:args.limit]
    completed = set()
    if RESULTS.exists():
        completed = {(r['relative_path'], r['mode']) for r in csv.DictReader(RESULTS.open(newline=''))
                     if r['verified'] == 'True'}
    SCRATCH.mkdir(exist_ok=True)
    with RESULTS.open('a', newline='') as output:
        writer = csv.DictWriter(output, FIELDS)
        if output.tell() == 0:
            writer.writeheader()
        for row in selected:
            source = ROOT / row['relative_path']
            if source.stat().st_size != int(row['source_bytes']):
                raise ValueError(f'Source size changed: {source}')
            if all((row['relative_path'], mode) in completed for mode in modes):
                continue
            print('STAGE', row['relative_path'], flush=True)
            with tempfile.TemporaryDirectory(prefix='full-nup-speed-', dir=SCRATCH) as dirname:
                work = Path(dirname)
                local = work / source.name
                shutil.copyfile(source, local)
                if local.stat().st_size != source.stat().st_size:
                    raise ValueError('Staged source size mismatch')
                source_hash = digest(local)
                for mode in modes:
                    if (row['relative_path'], mode) in completed:
                        continue
                    threads = threads_for[mode]
                    print('START', mode, row['relative_path'], flush=True)
                    try:
                        result = measure(row, local, source_hash, work, mode, threads)
                    except Exception as exc:
                        result = {field: '' for field in FIELDS}
                        result.update(relative_path=row['relative_path'], mode=mode,
                                      threads=threads, source_bytes=row['source_bytes'],
                                      verified=False, error=str(exc).replace('\n', ' ')[:1000])
                    writer.writerow(result)
                    output.flush()
                    os.fsync(output.fileno())
                    print('DONE', mode, result['archive_bytes'], result['pack_seconds'],
                          result['unpack_seconds'], result['error'], flush=True)
                    if result['verified'] is False:
                        raise RuntimeError(result['error'])


if __name__ == '__main__':
    main()
