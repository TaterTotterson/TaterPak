"""Record and check fixed TaterPak 1.0 archive and C client inputs."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from cli_test import BLOCK, golden
from disc_test import ps1


HERE = Path(__file__).resolve().parent
BASELINE = HERE / 'compatibility_1.0.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(cli, *args):
    return subprocess.check_output([cli, *args], text=True)


def record(cli, destination):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        source, packed = root / 'source', root / 'packed'
        source.mkdir()
        for name, content in golden().items():
            (source / name).write_bytes(content)
        range_file = source / 'Range.rom'
        range_file.write_bytes(b'A' * BLOCK + b'B' * BLOCK + b'A' * BLOCK + b'end')
        bin_file, cue_file = ps1(source)
        cases = [
            ('Map', [source / 'Map.nes'], []),
            ('Grid', [source / 'Grid.rom'], ['--64']),
            ('Range', [range_file], ['--fast-load', '--title', 'Baseline Range']),
            ('game', [bin_file, cue_file], ['--fast-load']),
        ]
        records = {}
        for name, inputs, flags in cases:
            rows = json.loads(run(cli, 'pack', '--threads', '1', '--json', '-o', packed, *flags, *inputs))
            info, = rows
            if not info['verified'] or info['version'] != 5:
                raise RuntimeError(f'Expected a verified revision 5 archive for {name}')
            if name == 'game' and not any(m['reconstruction'] == 'sectors' for m in info['members']):
                raise RuntimeError('The disc fixture must cover sector reconstruction')
            path = packed / f'{name}.tpak'
            records[path.name] = {'archive': base64.b64encode(path.read_bytes()).decode('ascii'),
                                  'members': {p.name: sha(p) for p in inputs}}
        # Deliberately exclusive. Routine testing must never replace the saved release inputs.
        with destination.open('x', encoding='utf-8') as fp:
            json.dump({'writer': info['writer'], 'fixtures': records}, fp, indent=2)
            fp.write('\n')


def materialize(destination, fixtures):
    for name, info in fixtures.items():
        (destination / name).write_bytes(base64.b64decode(info['archive'], validate=True))


def verify(cli):
    saved = json.loads(BASELINE.read_text(encoding='utf-8'))
    fixtures = saved['fixtures']
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        materialize(root, fixtures)
        for name, info in fixtures.items():
            restored = root / Path(name).stem
            run(cli, 'unpack', '--threads', '1', '-o', restored, root / name)
            actual = {p.name: sha(p) for p in restored.iterdir()}
            if actual != info['members']:
                raise RuntimeError(f'{name} restored different files or bytes')
    print(f'All {len(fixtures)} saved archives from {saved["writer"]} restored byte for byte.')


def build_client(sdk, output):
    # Keep the loader path relative to the binary so it can run against later SDKs.
    loader = '@loader_path/lib' if sys.platform == 'darwin' else '$ORIGIN/lib'
    subprocess.run([os.environ.get('CC', 'cc'), '-std=c99', '-I', sdk / 'include',
                    HERE / 'compatibility_client.c', '-L', sdk / 'lib', '-ltaterpak',
                    f'-Wl,-rpath,{loader}', '-o', output], check=True)


def check_client(client, sdk, version):
    fixtures = json.loads(BASELINE.read_text(encoding='utf-8'))['fixtures']
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        staged = root / 'client'
        shutil.copy2(client, staged)
        shutil.copytree(sdk / 'lib', root / 'lib', symlinks=True)
        materialize(root, {'Range.tpak': fixtures['Range.tpak']})
        subprocess.run([staged, root / 'Range.tpak', version], check=True)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    commands = args.add_subparsers(dest='command', required=True)
    make = commands.add_parser('record')
    make.add_argument('cli', type=Path)
    make.add_argument('destination', type=Path)
    check = commands.add_parser('verify')
    check.add_argument('cli', type=Path)
    compile_client = commands.add_parser('build-client')
    compile_client.add_argument('sdk', type=Path)
    compile_client.add_argument('output', type=Path)
    run_client = commands.add_parser('check-client')
    run_client.add_argument('client', type=Path)
    run_client.add_argument('sdk', type=Path)
    run_client.add_argument('version')
    options = args.parse_args()
    if options.command == 'record':
        record(options.cli.resolve(), options.destination)
    elif options.command == 'verify':
        verify(options.cli.resolve())
    elif options.command == 'build-client':
        build_client(options.sdk.resolve(), options.output.resolve())
    else:
        check_client(options.client.resolve(), options.sdk.resolve(), options.version)


if __name__ == '__main__':
    main()
