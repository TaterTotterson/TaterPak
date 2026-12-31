# TaterPak 1.1.6

## What's changed

- **Identify games inside new TPAKs.** Read native title IDs from supported Xbox, Xbox 360 GoD, Switch, and 3DS inputs; game codes from DS and GBA; and disc IDs from GameCube and Wii. You can also supply a verified ID explicitly when packing.
- **Carry IDs between devices.** TPKX revision 7 stores a native platform ID separately from the content ID. The CLI and C SDK expose it to libraries and players. Archives without an ID continue to use revision 5 or 6, and the new reader accepts all three revisions.
- **Keep cover matching portable.** Tater Tube Server can use these IDs to find artwork even when a game filename is abbreviated. Existing archives still open; repack one if you want it to carry an ID.

[Installation guide](https://github.com/TaterTotterson/TaterPak/blob/v1.1.6/docs/INSTALL.md) · [Pack and inspect games](https://github.com/TaterTotterson/TaterPak/blob/v1.1.6/docs/CLI.md)

## Downloads

| Platform | Package |
| --- | --- |
| Apple silicon, macOS 26 or later | CLI tarball and C SDK |
| Linux ARM64 | Standalone CLI tarball and Ubuntu 22.04 C SDK |
| Linux x86-64 | Standalone CLI tarball and Ubuntu 22.04 C SDK |
| Windows x64 | Portable CLI ZIP |
| All supported build targets | Source tarball and MIT license |

Use the SHA-256 checksum file to check your download. The compatibility bundle includes the 1.0.0 archive fixtures and compiled C ABI 2 clients for the SDK platforms. [C SDK guide](https://github.com/TaterTotterson/TaterPak/blob/v1.1.6/C-API.md)
