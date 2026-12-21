# TaterPak 1.0.0

TaterPak is a lossless compressor for ROMs and disc images. Its CLI packs one game per archive, keeps matching BIN/CUE pairs together, and verifies restored bytes. The embeddable C SDK lets apps and emulators inspect archives without extracting them, load verified bytes or temporary files, and read directly stored members by offset.

## Highlights

- TPKX revision 5 is the archive format for every supported system. C ABI 2 is the stable C interface for 1.x.
- TaterCrunch combines a built-in neural predictor with system-specific codecs, Zstandard, and repeated-block reuse. Standard and Wide prioritize compression, and Fast-load prioritizes decoding speed.
- The README summarizes 35 pre-release benchmark results, including same-game comparisons with NSZ, Stellar CSO, and CHD. [Benchmark data](https://github.com/TaterTotterson/TaterPak/blob/v1.0.0/benchmarks/Savings.md)
- Switch preprocessing is experimental. NSZ and XCZ inputs expand to NSP and XCI before packing. Check the input guide for Switch requirements and the restored formats for converted inputs. [Supported inputs](https://github.com/TaterTotterson/TaterPak/blob/v1.0.0/benchmarks/Profiles.md#input-formats)

## Downloads

| Platform | Package |
| --- | --- |
| Apple silicon, macOS 26 or later | CLI tarball and C SDK |
| Linux ARM64 | Standalone CLI tarball and Ubuntu 22.04 C SDK |
| Windows x64 | Portable CLI ZIP |
| All supported build targets | Source tarball and MIT license |

Use the SHA-256 checksum file to check your download. The compatibility bundle contains the revision 5 fixture manifest and compiled C ABI 2 clients for the SDK platforms. [Installation](https://github.com/TaterTotterson/TaterPak/blob/v1.0.0/docs/INSTALL.md) · [C SDK guide](https://github.com/TaterTotterson/TaterPak/blob/v1.0.0/C-API.md)
