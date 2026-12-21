#!/usr/bin/env python3
"""Time full Ridge Racer BIN/CUE extraction from a standard TPAK."""

import csv
import json
from pathlib import Path
import subprocess
import tempfile
import time

import native_savings


HERE = Path(__file__).resolve().parent


def main():
    with (HERE / 'NativePilotPS1Plan.csv').open(newline='') as fp:
        row = next(r for r in csv.DictReader(fp)
                   if Path(r['relative_path']).name == 'Ridge Racer (USA).chd')
    source = native_savings.ROOT / row['relative_path']
    if source.stat().st_size != int(row['source_bytes']):
        raise ValueError('Ridge Racer CHD differs from the fixed plan')
    native_savings.SCRATCH.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='ridge-extract-', dir=native_savings.SCRATCH) as name:
        work = Path(name)
        expanded, packed, restored = (work / x for x in ('expanded', 'packed', 'restored'))
        for directory in (expanded, packed, restored):
            directory.mkdir()
        bin_file, cue_file = expanded / 'game.bin', expanded / 'game.cue'
        start = time.monotonic()
        subprocess.run(['chdman', 'extractcd', '-i', str(source), '-o', str(cue_file),
                        '-ob', str(bin_file)], check=True, capture_output=True)
        chd_seconds = time.monotonic() - start
        start = time.monotonic()
        result = subprocess.run([str(native_savings.CLI), 'pack', '--json', '--threads', '8',
                                 '-o', str(packed), str(bin_file), str(cue_file)],
                                check=True, capture_output=True, text=True)
        info = json.loads(result.stdout)[0]
        if not info['verified']:
            raise ValueError('TPAK pack did not verify')
        pack_seconds = time.monotonic() - start
        archive = Path(info['archive'])
        start = time.monotonic()
        subprocess.run([str(native_savings.CLI), 'unpack', '--json', '--threads', '8',
                        '-o', str(restored), str(archive)],
                       check=True, capture_output=True, text=True)
        elapsed = time.monotonic() - start
        for original in (bin_file, cue_file):
            if native_savings.digest(original) != native_savings.digest(restored / original.name):
                raise ValueError('Restored bytes differ from CHD extraction')
        result = {'source_chd_bytes': source.stat().st_size,
                  'restored_bytes': bin_file.stat().st_size + cue_file.stat().st_size,
                  'archive_bytes': archive.stat().st_size,
                  'chd_extract_seconds': round(chd_seconds, 3),
                  'pack_seconds': round(pack_seconds, 3),
                  'unpack_seconds': round(elapsed, 3),
                  'verified': True}
        (HERE / 'RidgeRacerSpeed.json').write_text(json.dumps(result, indent=2) + '\n')
        print(json.dumps(result))


if __name__ == '__main__':
    main()
