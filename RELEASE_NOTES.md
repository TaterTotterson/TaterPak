# TaterPak 1.1.5

## What's changed

- **Pack Xbox 360 ISOs as GoD TPAKs.** Select `--system xbox360` or `--profile xbox360`. TaterPak trims trailing unused XDVDFS space, converts the ISO into a complete Games on Demand set, and compresses each GoD member into its own TPAK under the standard `00007000` folder layout. The source ISO stays in place.
- **Keep Xbox 360 packages consistent.** Packing a GoD input accepts GoD members and rejects unrelated files. Release packages include the pinned ISO2GoD helper and its license.
- **Preserve safe extraction paths.** Nested GoD archive directories are created as needed, and duplicate output targets are rejected before packing.
- **Build the Windows package reliably.** The cross-build container now includes the host C compiler needed by Rust build scripts.

[Installation guide](https://github.com/TaterTotterson/TaterPak/blob/v1.1.5/docs/INSTALL.md) · [Pack Xbox disc images](https://github.com/TaterTotterson/TaterPak/blob/v1.1.5/docs/CLI.md#pack-xbox-disc-images)

## Downloads

| Platform | Package |
| --- | --- |
| Apple silicon, macOS 26 or later | CLI tarball and C SDK |
| Linux ARM64 | Standalone CLI tarball and Ubuntu 22.04 C SDK |
| Linux x86-64 | Standalone CLI tarball and Ubuntu 22.04 C SDK |
| Windows x64 | Portable CLI ZIP |
| All supported build targets | Source tarball and MIT license |

Use the SHA-256 checksum file to check your download. The compatibility bundle includes the 1.0.0 archive fixtures and compiled C ABI 2 clients for the SDK platforms. [C SDK guide](https://github.com/TaterTotterson/TaterPak/blob/v1.1.5/C-API.md)
