#!/usr/bin/env python3
"""Recheck the fixed pilot samples with the current native TPAK."""

import argparse
import csv
from pathlib import Path

import native_savings


HERE = Path(__file__).resolve().parent
MANIFEST = HERE / 'ArchiveSamples.csv'
PS1_PLAN = HERE / 'NativePilotPS1Plan.csv'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fast-load', action='store_true')
    parser.add_argument('--ps1', action='store_true', help='pack the five fixed CHD extractions as BIN/CUE')
    parser.add_argument('--system', action='append', default=[])
    args = parser.parse_args()
    if args.ps1 and args.fast_load:
        parser.error('the fixed PS1 comparison uses Standard mode')
    native_savings.ROOT = (native_savings.ROOT if args.ps1
                           else HERE.parent / 'samples' / 'archive')
    results = HERE / ('NativePilotPS1.csv' if args.ps1 else
                      'NativePilotSavingsFast.csv' if args.fast_load else 'NativePilotSavings.csv')
    native_savings.SCRATCH.mkdir(exist_ok=True)
    with (PS1_PLAN if args.ps1 else MANIFEST).open(newline='') as fp:
        samples = list(csv.DictReader(fp))
    with results.open('a+', newline='') as fp:
        fp.seek(0, 2)
        has_data = fp.tell() > 0
        fp.seek(0)
        existing = list(csv.DictReader(fp)) if has_data else []
        done = {r['relative_path'] for r in existing if r['verified'] == 'True'}
        fp.seek(0, 2)
        writer = csv.DictWriter(fp, native_savings.FIELDS)
        if fp.tell() == 0:
            writer.writeheader()
        for sample in samples:
            system = sample['system']
            if args.system and system not in args.system:
                continue
            relative = sample['relative_path'] if args.ps1 else f"{system}/{sample['file']}"
            if relative in done:
                continue
            print('START', relative, flush=True)
            try:
                source = native_savings.ROOT / relative
                source_bytes = int(sample['source_bytes'] if args.ps1 else sample['bytes'])
                if source.stat().st_size != source_bytes:
                    raise ValueError('Source size differs from fixed sample manifest')
                if not args.ps1 and native_savings.digest(source) != sample['sample_sha256']:
                    raise ValueError('Source SHA-256 differs from fixed sample manifest')
                row = {'system': system, 'relative_path': relative,
                       'source_bytes': source_bytes}
                result = native_savings.run_one(row, fast_load=args.fast_load)
            except Exception as exc:
                result = {key: '' for key in native_savings.FIELDS}
                result.update(system=system, relative_path=relative,
                              source_bytes=sample['source_bytes'] if args.ps1 else sample['bytes'], verified=False,
                              error=str(exc).replace('\n', ' ')[:800])
            writer.writerow(result)
            fp.flush()
            print('DONE', relative, result['saved_pct'], result['error'], flush=True)


if __name__ == '__main__':
    main()
