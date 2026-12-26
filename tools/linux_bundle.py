"""Package the standalone Linux CLI from a static Alpine build."""
import argparse
import gzip
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile
import tempfile
from typing import NamedTuple

from source_bundle import FILES, RELEASE, ROOT


class LinuxTarget(NamedTuple):
    label: str
    machine: str
    isa: str
    elf_machine: int
    loader: str


TARGETS = {
    'arm64': LinuxTarget('ARM64', 'aarch64', 'ARMv8-A', 183, 'ld-linux-aarch64.so.1'),
    'x86_64': LinuxTarget('x86-64', 'x86_64', 'x86-64', 62, 'ld-linux-x86-64.so.2'),
}


def check_elf_machine(path, target):
    with path.open('rb') as binary:
        header = binary.read(20)
    if header[:6] != b'\x7fELF\x02\x01' or header[18:20] != target.elf_machine.to_bytes(2, 'little'):
        raise ValueError(f'Expected a little-endian {target.label} ELF64 binary')


def check_static_executable(path, target):
    check_elf_machine(path, target)
    details = subprocess.check_output(['readelf', '-W', '-l', '-d', path], text=True)
    if 'INTERP' in details or '(NEEDED)' in details:
        raise ValueError('The portable executable must not require a loader or shared libraries')


def main(default_arch=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exe', type=Path)
    parser.add_argument('--arch', choices=TARGETS, default=default_arch, required=default_arch is None)
    args = parser.parse_args()
    target = TARGETS[args.arch]
    name = f'TaterPak-{RELEASE}-linux-{args.arch}'
    check_static_executable(args.exe, target)
    with tempfile.TemporaryDirectory() as tmp:
        stripped = Path(tmp) / 'taterpak'
        subprocess.run(['strip', '-o', stripped, args.exe], check=True)
        check_static_executable(stripped, target)
        version = subprocess.check_output([stripped, '--version'], text=True)
        if not version.startswith(f'TaterPak {RELEASE} '):
            raise ValueError(f'Unexpected build version {version!r}')
        contents = {'taterpak': stripped.read_bytes()}
    converter = args.exe.parent / 'tater-iso2god'
    check_static_executable(converter, target)
    subprocess.run([converter, '--version'], check=True, capture_output=True)
    contents['tater-iso2god'] = converter.read_bytes()
    contents['licenses/iso2god.txt'] = (ROOT / 'third_party/iso2god/LICENSE').read_bytes()
    contents['LICENSE'] = (ROOT / 'LICENSE').read_bytes()
    readme = (ROOT / 'tools/linux-readme.txt').read_text(encoding='utf-8')
    contents['README.txt'] = (readme.replace('@VERSION@', RELEASE).replace('@ARCH@', target.label)
                              .replace('@MACHINE@', target.machine).replace('@ISA@', target.isa).encode())
    for filename in FILES['licenses/linux-arm64'].split():
        contents['licenses/' + filename] = (ROOT / 'licenses/linux-arm64' / filename).read_bytes()
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode='wb', mtime=0) as stream, \
            tarfile.open(fileobj=stream, mode='w') as tar:
        for filename, data in sorted(contents.items()):
            entry = tarfile.TarInfo(f'{name}/{filename}')
            entry.size = len(data)
            entry.mode = 0o755 if filename in ('taterpak', 'tater-iso2god') else 0o644
            tar.addfile(entry, io.BytesIO(data))
    output = ROOT / 'dist' / f'{name}.tar.gz'
    output.parent.mkdir(exist_ok=True)
    with output.open('xb') as out:
        out.write(buf.getvalue())
    print(hashlib.sha256(buf.getvalue()).hexdigest(), output)


if __name__ == '__main__':
    main()
