# Install TaterPak

Download and extract the CLI package for your platform to a writable folder. Open a terminal in that folder and run `./taterpak --version`. On Windows, open PowerShell and run `.\taterpak.exe --version`. [TaterPak releases](https://github.com/TaterTotterson/TaterPak/releases)

On Linux, use `linux-x86_64` for 64-bit Intel and AMD systems or `linux-arm64` for 64-bit ARM. Run `uname -m` to check. The CLI tarballs include a standalone executable. The C SDK archives are built on Ubuntu 22.04 and list their runtime library requirements in the bundled README. [Windows x64](../WINDOWS.md) · [Linux ARM64](../LINUX-ARM64.md)

After installation, [pack and restore your first game](CLI.md#quick-start). Switch packages have separate setup requirements. [Switch packing](../benchmarks/Profiles.md#switch-packing)

## Build from source

Install CMake 3.18+, C99 and C++17 compilers, and the development libraries for zlib, Zstandard, LZ4, FLAC, and Ogg. Linux also uses OpenSSL Crypto. On macOS the build searches the standard Homebrew prefixes. [Linux ARM64 builds](../LINUX-ARM64.md) · [Windows cross-build](../WINDOWS.md)

Run the build from the TaterPak source directory.

```sh
cmake -S . -B build/native -DCMAKE_BUILD_TYPE=Release
cmake --build build/native --parallel 4
ctest --test-dir build/native --output-on-failure
./build/native/taterpak --version
```

To convert Xbox 360 ISOs from a source build, also build the bundled
converter and place it beside the CLI:

```sh
CARGO_TARGET_DIR="$PWD/build/iso2god" cargo build --release --locked --manifest-path third_party/iso2god/Cargo.toml
cp build/iso2god/release/iso2god build/native/tater-iso2god
```

The source-tree launcher `./taterpak` builds the native CLI on first use. For the generated CLI tests, install Python 3.10 or newer. The legacy benchmark tests use Python 3.14. To prepare a local source bundle, run `python3.14 tools/source_bundle.py`. [Release checks](../COMPATIBILITY.md#release-checks)
