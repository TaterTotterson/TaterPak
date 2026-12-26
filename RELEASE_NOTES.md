# TaterPak 1.1.2

## What's changed

- **Stream playable files from existing archives.** Use `taterpak stream` or the C++ streaming API to receive a ROM or disc member as it decodes. Select the BIN or CUE by name for paired discs.
- **Decode reconstructed discs on demand.** PlayStation sector maps and GameCube padding can be read in blocks as the disc is reconstructed. The final byte is sent after the restored file's checksum matches.
- **Works with TPKX revisions 5 and 6.** Existing archives work with this release. The C SDK continues to use ABI 2.

[Installation guide](https://github.com/TaterTotterson/TaterPak/blob/v1.1.2/docs/INSTALL.md) · [Streaming command](https://github.com/TaterTotterson/TaterPak/blob/v1.1.2/docs/CLI.md#stream-a-playable-file)

## Downloads

| Platform | Package |
| --- | --- |
| Apple silicon, macOS 26 or later | CLI tarball and C SDK |
| Linux ARM64 | Standalone CLI tarball and Ubuntu 22.04 C SDK |
| Linux x86-64 | Standalone CLI tarball and Ubuntu 22.04 C SDK |
| Windows x64 | Portable CLI ZIP |
| All supported build targets | Source tarball and MIT license |

Use the SHA-256 checksum file to check your download. The compatibility bundle includes the 1.0.0 archive fixtures and compiled C ABI 2 clients for the SDK platforms. [C SDK guide](https://github.com/TaterTotterson/TaterPak/blob/v1.1.2/C-API.md)
