"""Create a local TaterPak source tarball from an explicit project file list."""
import gzip
import hashlib
import io
from pathlib import Path
import re
import tarfile

ROOT = Path(__file__).resolve().parents[1]
api = (ROOT / 'include/taterpak/taterpak.hpp').read_text()
RELEASE = re.search(r'version\[\] = "([^"]+)"', api)[1]

FILES = {
    '': '.gitignore CMakeLists.txt LICENSE README.md RELEASE_NOTES.md FORMAT.md C-API.md COMPATIBILITY.md WINDOWS.md LINUX-ARM64.md',
    'assets': 'taterpak-logo.png',
    'cmake': 'mingw-x64.cmake c-api.map',
    'docs': 'INSTALL.md CLI.md',
    'licenses/linux-arm64': 'flac.txt gcc.txt gcc-runtime.txt libogg.txt lz4.txt musl.txt openssl.txt zlib.txt zstd.txt',
    'include/taterpak': 'taterpak.hpp taterpak.h',
    'examples': 'frontend.c libretro_frontend.c',
    'src': '''
        archive.cpp c_api.cpp codec.cpp disc.cpp entry.cpp internal.hpp io.cpp main.cpp
        portable.hpp profiles.cpp switch.cpp switch_plain.py switch_plain_script.hpp xbox360.cpp
    ''',
    'tools': '''
        source_bundle.py sdk_bundle.py launch.sh measure.py measure_load.cpp mingw-deps.sh test-wine.sh
        windows_bundle.py windows-readme.txt linux_bundle.py linux_arm64_bundle.py linux-readme.txt
    ''',
    'benchmarks': '''
        ArchiveProfiles.md ArchiveResults.csv ArchiveSamples.csv Collections.md DiscSectors.csv
        GameCube.csv N64.md Profiles.md README.md Results.md Savings.csv Savings.md Switch-NSP.md
        Performance.md Performance.csv LoadTimes.csv NativeModes.csv
        NativeSavings.csv NativeSavingsFast.csv NativeSavingsPlan.csv NativeSavingsQuick.csv NativeNszComparisons.csv
        NativePilotPS1.csv NativePilotPS1Plan.csv NativePilotSavings.csv NativePilotSavingsFast.csv RidgeRacerSpeed.json
        FullNupSpeed.csv NupFileAware.md NupSpeed.md
        compare_nsz.py full_nup_speed.py native_savings.py nup_file_probe.py pilot_savings.py
        ps1_extract_speed.py report_native_savings.py
        archive.hpp benchmark.py bit_counts.hpp block_codec.hpp cd_sector.hpp compare.cpp
        cpu6502.hpp delta.cpp dictionary.cpp dictionary.hpp disc.py gamecube.hpp gamecube.py
        graphics.hpp group.py group_codec.cpp indexed.hpp machine.hpp neural.cpp neural.hpp
        patches.hpp predict.cpp predictor.hpp profile_codec.hpp profiles.py retro.py shared.py
        similarity.hpp systems.py tables.hpp strict_math.hpp wide.hpp xbox.py
    ''',
    'tests': '''
        c_api_test.c c_api_test.py libretro_test.py
        compatibility.py compatibility_client.c compatibility_1.0.json
        cli_test.py library_test.cpp native_profiles.py switch_plain_test.py xbox360_iso_test.py cpu6502.cpp delta.cpp dictionary.cpp disc_test.py gamecube_test.py
        graphics.cpp group_test.py neural.cpp profiles.cpp retro_test.py smoke.py tables.cpp xbox_test.py
    ''',
    'third_party/iso2god': 'Cargo.toml Cargo.lock LICENSE README.upstream.md UPSTREAM.md',
    'third_party/iso2god/src': 'lib.rs',
    'third_party/iso2god/src/bin': 'iso2god.rs',
    'third_party/iso2god/src/executable': 'mod.rs xbe.rs xex.rs',
    'third_party/iso2god/src/game_list': 'mod.rs titles.jsonl',
    'third_party/iso2god/src/god': 'con_header.rs empty_live.bin file_layout.rs gdf_sector.rs hash_list.rs mod.rs',
    'third_party/iso2god/src/iso': 'directory_table.rs iso_type.rs mod.rs volume_descriptor.rs',
    'third_party/iso2god/tests': 'trim_iso.rs',
}


def build():
    name = f'TaterPak-{RELEASE}'
    output = ROOT / 'dist' / f'{name}-source.tar.gz'
    output.parent.mkdir(exist_ok=True)
    # Keep the bundle independent of local paths, users and file timestamps.
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode='wb', mtime=0) as stream, \
            tarfile.open(fileobj=stream, mode='w') as archive:
        for directory, filenames in FILES.items():
            for filename in filenames.split():
                path = Path(directory) / filename
                if (ROOT / path).is_symlink():
                    raise ValueError(f'Unexpected symlink at {path}')
                data = (ROOT / path).read_bytes()
                entry = tarfile.TarInfo(f'{name}/{path.as_posix()}')
                entry.size = len(data)
                entry.mode = 0o755 if filename.endswith('.sh') or filename == 'benchmark.py' else 0o644
                archive.addfile(entry, io.BytesIO(data))
        link = tarfile.TarInfo(f'{name}/taterpak')
        link.type = tarfile.SYMTYPE
        link.linkname = 'tools/launch.sh'
        link.mode = 0o755
        archive.addfile(link)
    contents = buf.getvalue()
    if not output.is_symlink() and output.is_file() and output.read_bytes() == contents:
        print('Identical bundle already exists')
    else:
        with output.open('xb') as dst:
            dst.write(contents)
    print(hashlib.sha256(contents).hexdigest(), output)


if __name__ == '__main__':
    build()
