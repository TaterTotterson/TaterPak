# Linux ARM64

The standalone package targets little-endian ARMv8-A Linux with a 64-bit kernel and userspace. It includes the C++ runtime, musl, OpenSSL Crypto, zlib, Zstandard, LZ4, FLAC and Ogg. No installation or shared libraries are required. The current source targets TPKX revision 5. The measurements below describe the earlier 0.4 build.

## Running on a device

Check that `uname -m` reports `aarch64`. A device running a 32-bit ARM Linux image needs a different build. Extract the package somewhere that permits executables. If a storage card is mounted with `noexec`, put the executable in your home directory and use `-o` to keep archives on the card.

```sh
tar -xzf TaterPak-1.0.0-linux-arm64.tar.gz
cd TaterPak-1.0.0-linux-arm64
./taterpak --version
./taterpak pack "/path/to/Game.nes"
./taterpak list TaterPak-Packed --json
./taterpak verify TaterPak-Packed/Game.tpak
./taterpak unpack TaterPak-Packed/Game.tpak
cmp "/path/to/Game.nes" "TaterPak-Unpacked/Game.nes"
```

Replace both example source paths with your own file. The last command exits successfully and prints nothing when both files match. The CLI never overwrites output files. On Linux it first tries an exclusive rename, allowing publication on filesystems that lack hard links. If exclusive rename is unavailable it attempts an exclusive hard link. Publication fails if the filesystem supports neither.

## Memory and storage

The ARM64 package automatically uses up to two workers. `--threads 1` reduces peak memory further. A larger system can use `--threads 4` or another explicit limit up to 32. The default predictor still uses 32 inputs. `pack --fast-load` trades some space for faster game loading. `pack --64` uses additional predictor memory.

One run of the [measurement tool](tools/measure.py) per configuration on the packaged binary gave the following results. The workload was a synthetic 4 MiB file with eight distinct 512 KiB blocks. Peak RAM is the pack process's maximum resident memory. The times include pack verification. All three cases restored the original SHA-256.

| Workers | Peak pack RAM | Pack | Verify | Unpack | Archive size |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 20.8 MiB | 11.234 s | 5.577 s | 5.595 s | 2,539 bytes |
| 2 (automatic) | 35.3 MiB | 5.879 s | 2.898 s | 3.039 s | 2,539 bytes |
| 8 | 123.1 MiB | 1.759 s | 0.907 s | 0.970 s | 2,539 bytes |

The tests ran on Apple silicon in an ARM64 Linux VM under Docker. The same file passed packing, verification and extraction in an Ubuntu container with two CPUs, a 64 MiB memory limit and no swap. These figures apply only to that input and host. Device speeds, disc layouts and memory requirements vary. Physical Raspberry Pi and handheld testing is pending.

Disc preprocessing, reconstruction maps and temporary output can require substantial additional space. If `/tmp` uses RAM, set `TMPDIR` to an existing writable directory on a disk with sufficient free space. A supported Stellar Xbox CSO restores to ISO by default. Use `--profile cso` for exact CSO recovery.

## Verification

The release passed the native library test, 36 detection routes and ten CLI tests. The extracted executable also packed and restored nine synthetic games in an isolated filesystem containing no system libraries.

Archives were exchanged in both directions with macOS ARM64 0.4.0-alpha.2, Linux x86-64 0.3.0-alpha.1 under emulation and Windows x64 0.4.0-alpha.1 under Wine. All three packing modes restored the expected ten files, including the paired BIN/CUE. The generic and NES neural test archives were byte-identical across the four builds at both widths. Third-party codec versions can produce different archive bytes. Compare restored member hashes for game identity.

## Building the standalone package

Use a fresh source directory on ARM64 Alpine Linux 3.24. The build used Alpine 3.24.4 with GCC 15.2, musl 1.2.6, OpenSSL 3.5.10, zlib 1.4, Zstandard 1.6.0, LZ4 1.10.0, FLAC 1.4.3 and Ogg 1.3.6. Dependency notices for this build are in [licenses/linux-arm64](licenses/linux-arm64).

```sh
apk add --no-cache build-base cmake ninja python3 openssl-dev openssl-libs-static \
    flac-dev flac-static libogg-dev libogg-static lz4-dev lz4-static \
    zstd-dev zstd-static zlib-dev zlib-static
cmake -S . -B build/arm -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_CXX_FLAGS=-march=armv8-a -DBUILD_TESTING=ON \
    -DTATERPAK_STATIC_LINUX=ON -DTATERPAK_AUTO_THREADS=2
cmake --build build/arm --parallel 2
ctest --test-dir build/arm --output-on-failure
python3 -B tools/linux_arm64_bundle.py build/arm/taterpak
```

The packaging script checks the ELF architecture, absence of a dynamic loader and shared dependencies, and executable version. It strips debug symbols and writes a new tarball under `dist`. The ordinary CMake build keeps its standard worker limit unless `TATERPAK_AUTO_THREADS` is set explicitly.
