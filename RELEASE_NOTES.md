# TaterPak 1.1.0

Fast load can use larger compression blocks for games and disc images. Choose a power of two from 512 KiB through 64 MiB. Larger blocks can improve compression on some games and increase the amount of data decoded for each random read.

## Highlights

- The CLI accepts `--fast-load --block-size 32MiB` and reports the archive's block size in `info`. The default is 512 KiB. [CLI guide](https://github.com/TaterTotterson/TaterPak/blob/v1.1.0/docs/CLI.md#choosing-a-packing-mode)
- Archives with larger blocks use TPKX revision 6 and require a revision 6 reader. TaterPak 1.1 reads both revisions 5 and 6 and keeps writing revision 5 at 512 KiB. Range reads use the block size recorded in the archive. [Archive format](https://github.com/TaterTotterson/TaterPak/blob/v1.1.0/FORMAT.md)
- The C SDK adds `tpak_pack_with_block_size` and `tpak_archive_block_size`. Existing C ABI 2 clients continue to work. C++ clients can use `Options::block_size` and `Archive::block_size`. [C SDK guide](https://github.com/TaterTotterson/TaterPak/blob/v1.1.0/C-API.md)

## Downloads

| Platform | Package |
| --- | --- |
| Apple silicon, macOS 26 or later | CLI tarball and C SDK |
| Linux ARM64 | Standalone CLI tarball and Ubuntu 22.04 C SDK |
| Windows x64 | Portable CLI ZIP |
| All supported build targets | Source tarball and MIT license |

Use the SHA-256 checksum file to check your download. The compatibility bundle includes the 1.0.0 archive fixtures and compiled C ABI 2 clients for the SDK platforms. [Installation guide](https://github.com/TaterTotterson/TaterPak/blob/v1.1.0/docs/INSTALL.md)
