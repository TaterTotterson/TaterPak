# Windows x64

The portable ZIP contains an unsigned `taterpak.exe`, a short [PowerShell guide](tools/windows-readme.txt) and license notices. Extract the ZIP before running the executable from PowerShell or Command Prompt. The release workflow tests the extracted CLI on Windows x64 before publishing.

## Compatibility

- The executable uses Windows CNG for SHA-256. The packaged build imports only `ADVAPI32.dll`, `bcrypt.dll`, `KERNEL32.dll` and `msvcrt.dll`.
- The entry point receives UTF-16 arguments. Console output uses Windows Unicode writes and redirected output uses UTF-8. The [archive index](FORMAT.md) retains UTF-8 filenames on all platforms.
- Existing outputs are protected using a same-volume move without replacement. Folder scans exclude reparse points, which can include cloud placeholders. Use ordinary local files for initial tests. Windows device names are reserved on every platform.
- The Windows package passed the library test, 36 detection routes and ten CLI tests under Wine. The CLI tests exercise multithreaded output collisions, corrupt data, Unicode paths, both neural widths, fast-load, memory limits, disc reconstruction and source preservation.
- Tests exchanged synthetic archives in both directions with macOS arm64 0.4.0-alpha.1 and Linux x86-64 0.3.0-alpha.1. All three packing modes restored the expected files. The generic and NES neural test vectors matched byte for byte at 32 and 64 inputs. Compare verified member hashes across codec versions.

## Reproduce the portable build

The following commands use Debian 12 with matching binary and source package repositories enabled. Work from the root of the source tree. Install the tools in a disposable build environment. Keep the source packages and build directories separate from your game folders.

```sh
apt-get update
apt-get install -y --no-install-recommends g++-mingw-w64-x86-64-posix cmake \
    ninja-build make dpkg-dev gcc python3 wine64 xz-utils unzip
mkdir -p build/sources
(cd build/sources && apt-get source zlib libzstd lz4 flac libogg)
sh tools/mingw-deps.sh build/sources build/deps
export TATERPAK_MINGW_PREFIX="$PWD/build/deps/prefix"
cmake -S . -B build/win64 -G Ninja \
    -DCMAKE_TOOLCHAIN_FILE="$PWD/cmake/mingw-x64.cmake" \
    -DCMAKE_BUILD_TYPE=Release -DTATERPAK_STATIC_CODECS=ON -DBUILD_TESTING=ON
cmake --build build/win64 --parallel 4
SOURCE_DATE_EPOCH=0 x86_64-w64-mingw32-strip -o build/win64/portable.exe build/win64/taterpak.exe
python3 -B tools/windows_bundle.py build/win64/portable.exe build/sources
```

The dependency script expects one unpacked source directory for each codec. The test build used GCC 12 with POSIX threads, zlib 1.2.13, Zstandard 1.5.4, LZ4 1.9.4, FLAC 1.4.2 and Ogg 1.3.5 from Debian. The packaging tool checks the architecture, DLL import list and release string. It writes a new ZIP under `dist` and refuses to replace an existing file.

## Test the extracted executable

On Debian, run the following from the source root. Use a fresh Wine prefix for this project. The Python test driver runs on Linux. The CLI and library test programs are Windows executables. A 64-bit Wine setup can report a missing optional 32-bit helper during prefix initialization.

```sh
export WINEPREFIX="$PWD/build/wine-prefix"
export WINEARCH=win64
export WINE=/usr/lib/wine/wine64
export WINEDEBUG=-all
"$WINE" cmd /c ver
/usr/lib/wine/wineserver64 -p300
version=$(python3 -B -c 'from tools.source_bundle import RELEASE; print(RELEASE)')
unzip "dist/TaterPak-$version-windows-x64.zip" -d build/extracted
sh tools/test-wine.sh "build/extracted/TaterPak-$version-windows-x64/taterpak.exe" \
    build/win64/library_test.exe
```

On Windows, a quick check with a single ordinary ROM can use the following PowerShell commands from the extracted folder. Use a fresh destination and substitute your file path. Keep the original throughout the alpha.

```powershell
$original = 'D:\Games\Game.nes'
$before = (Get-FileHash -Algorithm SHA256 -LiteralPath $original).Hash
.\taterpak.exe pack $original
if ($LASTEXITCODE) { throw 'Pack failed' }
.\taterpak.exe unpack '.\TaterPak-Packed\Game.tpak'
if ($LASTEXITCODE) { throw 'Unpack failed' }
$restored = (Get-FileHash -Algorithm SHA256 -LiteralPath '.\TaterPak-Unpacked\Game.nes').Hash
if ($before -ne $restored) { throw 'Restored file differs' }
if ($before -ne (Get-FileHash -Algorithm SHA256 -LiteralPath $original).Hash) { throw 'Source changed' }
'Both SHA-256 checks passed'
```
