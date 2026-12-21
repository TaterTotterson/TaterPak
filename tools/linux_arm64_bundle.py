"""Package the ARMv8-A Linux CLI from a static Alpine build."""
import argparse
import gzip
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile
import tempfile

from source_bundle import FILES, RELEASE, ROOT


def check_elf(path):
    header = path.read_bytes()[:20]
    if header[:6] != b'\x7fELF\x02\x01' or header[18:20] != b'\xb7\x00':
        raise ValueError('Expected a little-endian AArch64 ELF64 executable')
    details = subprocess.check_output(['readelf', '-W', '-l', '-d', path], text=True)
    if 'INTERP' in details or '(NEEDED)' in details:
        raise ValueError('The portable executable must not require a loader or shared libraries')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exe', type=Path)
    args = parser.parse_args()
    name = f'TaterPak-{RELEASE}-linux-arm64'
    check_elf(args.exe)
    with tempfile.TemporaryDirectory() as tmp:
        stripped = Path(tmp) / 'taterpak'
        subprocess.run(['strip', '-o', stripped, args.exe], check=True)
        check_elf(stripped)
        version = subprocess.check_output([stripped, '--version'], text=True)
        if not version.startswith(f'TaterPak {RELEASE} '):
            raise ValueError(f'Unexpected build version {version!r}')
        contents = {'taterpak': stripped.read_bytes()}
    contents['LICENSE'] = (ROOT / 'LICENSE').read_bytes()
    readme = (ROOT / 'tools/linux-arm64-readme.txt').read_text(encoding='utf-8')
    contents['README.txt'] = readme.replace('@VERSION@', RELEASE).encode()
    for filename in FILES['licenses/linux-arm64'].split():
        contents['licenses/' + filename] = (ROOT / 'licenses/linux-arm64' / filename).read_bytes()
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode='wb', mtime=0) as stream, \
            tarfile.open(fileobj=stream, mode='w') as tar:
        for filename, data in sorted(contents.items()):
            entry = tarfile.TarInfo(f'{name}/{filename}')
            entry.size = len(data)
            entry.mode = 0o755 if filename == 'taterpak' else 0o644
            tar.addfile(entry, io.BytesIO(data))
    target = ROOT / 'dist' / f'{name}.tar.gz'
    target.parent.mkdir(exist_ok=True)
    with target.open('xb') as out:
        out.write(buf.getvalue())
    print(hashlib.sha256(buf.getvalue()).hexdigest(), target)


if __name__ == '__main__':
    main()
