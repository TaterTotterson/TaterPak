"""Package a MinGW x64 build made with mingw-deps.sh on Debian 12."""
import argparse
import io
from pathlib import Path
import re
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from source_bundle import RELEASE, ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exe', type=Path)
    parser.add_argument('sources', type=Path)
    args = parser.parse_args()
    headers = subprocess.check_output(['x86_64-w64-mingw32-objdump', '-p', args.exe], text=True)
    imports = {name.lower() for name in re.findall(r'DLL Name:\s*(\S+)', headers)}
    if ('pei-x86-64' not in headers or 'bcrypt.dll' not in imports or
            imports - {'advapi32.dll', 'bcrypt.dll', 'kernel32.dll', 'msvcrt.dll'}):
        raise ValueError(f'Unexpected Windows architecture or DLL imports: {sorted(imports)}')
    name = f'TaterPak-{RELEASE}-windows-x64'
    files = {'taterpak.exe': args.exe.read_bytes()}
    converter = args.exe.parent / 'tater-iso2god.exe'
    if not converter.is_file() or converter.stat().st_size < 10000:
        raise ValueError('Missing Xbox 360 ISO converter')
    files['tater-iso2god.exe'] = converter.read_bytes()
    files['licenses/iso2god.txt'] = (ROOT / 'third_party/iso2god/LICENSE').read_bytes()
    if RELEASE.encode() not in files['taterpak.exe']:
        raise ValueError('Wrong executable version')
    files['LICENSE'] = (ROOT / 'LICENSE').read_bytes()
    readme = (ROOT / 'tools' / 'windows-readme.txt').read_text(encoding='utf-8')
    files['README.txt'] = readme.replace('@VERSION@', RELEASE).replace('\n', '\r\n').encode()
    for component, pattern in [('FLAC', 'flac-*/COPYING.Xiph'), ('Ogg', 'libogg-*/COPYING'),
                               ('LZ4', 'lz4-*/lib/LICENSE'), ('Zstandard', 'libzstd-*/LICENSE'),
                               ('zlib', 'zlib-*/LICENSE')]:
        license_file, = args.sources.glob(pattern)
        files[f'licenses/{component}.txt'] = license_file.read_bytes()
    files['licenses/MinGW-w64.txt'] = Path('/usr/share/doc/mingw-w64-common/copyright').read_bytes()
    files['licenses/GCC.txt'] = Path('/usr/share/doc/gcc-mingw-w64-x86-64-posix/copyright').read_bytes()
    files['licenses/GPL-3.txt'] = Path('/usr/share/common-licenses/GPL-3').read_bytes()
    buf = io.BytesIO()
    with ZipFile(buf, 'w') as archive:
        for file, data in sorted(files.items()):
            entry = ZipInfo(f'{name}/{file}')
            entry.external_attr = (0o100755 if file.endswith('.exe') else 0o100644) << 16
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    target = ROOT / 'dist' / f'{name}.zip'
    target.parent.mkdir(exist_ok=True)
    with target.open('xb') as out:
        out.write(buf.getvalue())
    print(target)


if __name__ == '__main__':
    main()
