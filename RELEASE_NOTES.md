# TaterPak 1.1.3

## What's changed

- **Pack original Xbox CCI images.** TaterPak expands Repackinator CCI images to ISO before compression. For a split image, keep all numbered parts in the same folder and select any part to pack the whole disc as one TPAK.
- **Unpack directly to ISO.** The archive restores the decoded disc image and remains readable by existing TPKX revision 5 and 6 readers.

[Installation guide](https://github.com/TaterTotterson/TaterPak/blob/v1.1.3/docs/INSTALL.md) · [Pack Xbox disc images](https://github.com/TaterTotterson/TaterPak/blob/v1.1.3/docs/CLI.md#pack-xbox-disc-images)

## Downloads

| Platform | Package |
| --- | --- |
| Apple silicon, macOS 26 or later | CLI tarball and C SDK |
| Linux ARM64 | Standalone CLI tarball and Ubuntu 22.04 C SDK |
| Linux x86-64 | Standalone CLI tarball and Ubuntu 22.04 C SDK |
| Windows x64 | Portable CLI ZIP |
| All supported build targets | Source tarball and MIT license |

Use the SHA-256 checksum file to check your download. The compatibility bundle includes the 1.0.0 archive fixtures and compiled C ABI 2 clients for the SDK platforms. [C SDK guide](https://github.com/TaterTotterson/TaterPak/blob/v1.1.3/C-API.md)
