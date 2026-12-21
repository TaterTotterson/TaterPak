#!/usr/bin/env python3
"""Produce verified NSZ comparison sizes for the fixed native savings NSP plan."""
import csv
import argparse
import os
from pathlib import Path
import subprocess
import tempfile
import time

from native_savings import PLAN, ROOT, SCRATCH, HERE

RESULTS = HERE / 'NativeNszComparisons.csv'
FIELDS = ['relative_path', 'nsp_bytes', 'nsz_bytes', 'nsz_saved_pct', 'level', 'keep',
          'verified', 'elapsed_seconds', 'error']


def run_one(row):
    source = ROOT / row['relative_path']
    with source.open('rb') as fp:
        if fp.read(4) != b'PFS0':
            raise ValueError('Invalid NSP header')
    if source.stat().st_size != int(row['source_bytes']):
        raise ValueError('Source changed since plan creation')
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix='nsz-comparison-', dir=SCRATCH) as dirname:
        cmd = ['/opt/homebrew/bin/nsz', '-C', '-K', '-V', '-l', '18', '-m', '1',
               '-o', dirname, str(source)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode:
            raise RuntimeError((proc.stderr or proc.stdout)[-1200:])
        outputs = list(Path(dirname).glob('*.nsz'))
        if len(outputs) != 1:
            raise ValueError(f'Expected one NSZ, found {len(outputs)}')
        nsz_bytes = outputs[0].stat().st_size
        return dict(relative_path=row['relative_path'], nsp_bytes=row['source_bytes'],
                    nsz_bytes=nsz_bytes,
                    nsz_saved_pct=round(100*(1-nsz_bytes/int(row['source_bytes'])), 6),
                    level=18, keep=True, verified=True,
                    elapsed_seconds=round(time.monotonic()-start, 3), error='')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int, default=10)
    args = parser.parse_args()
    SCRATCH.mkdir(exist_ok=True)
    plan = [r for r in csv.DictReader(PLAN.open(newline='')) if r['system'] == 'Switch NSP'][:args.limit]
    done = set()
    if RESULTS.exists():
        done = {r['relative_path'] for r in csv.DictReader(RESULTS.open(newline='')) if r['verified'] == 'True'}
    with RESULTS.open('a', newline='') as fp:
        writer = csv.DictWriter(fp, FIELDS)
        if fp.tell() == 0:
            writer.writeheader()
        for row in plan:
            if row['relative_path'] in done:
                continue
            print('START NSZ', row['relative_path'], flush=True)
            try:
                result = run_one(row)
            except Exception as exc:
                result = {k: '' for k in FIELDS}
                result.update(relative_path=row['relative_path'], nsp_bytes=row['source_bytes'],
                              verified=False, error=str(exc).replace('\n', ' ')[:800])
            writer.writerow(result)
            fp.flush()
            os.fsync(fp.fileno())
            print('DONE NSZ', result['nsz_saved_pct'], result['error'], flush=True)
