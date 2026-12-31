<p align="center">
  <img src="assets/taterpak-logo.png" alt="TaterPak with the Tater mascot" width="560" />
</p>

# TaterPak

TaterPak compresses ROMs and disc images losslessly into verified `.tpak` archives. It stores identical blocks once per file and keeps the smallest encoding it tries, including Zstandard, console-specific methods, and TaterCrunch’s neural predictor. The SDK lets apps and emulators read game data on demand.

[Downloads](https://github.com/TaterTotterson/TaterPak/releases/latest) · [Installation and usage](#get-started)

## Benchmark results

These measurements use complete files. Sizes are totals in MiB. **Source** is the data restored from TPAK. **Saved vs. source** compares total archive bytes with total restored bytes. NSZ, CSO, and CHD sizes come from the same games, where measured. Pilot rows are smaller samples. [Full results and test method](benchmarks/Savings.md#complete-system-grid)

| Tested system or input | Files | Source | TPAK | Saved vs. source | TPAK vs. other formats | Mode |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| NES / Famicom | 10 | 2.38 | 0.779 | 67.31% | — | Standard |
| Game & Watch | 10 | 0.031 | 0.024 | 22.45% | — | Standard |
| Game Boy | 10 | 2.12 | 0.922 | 56.63% | — | Standard |
| Game Boy Color | 10 | 15.0 | 3.12 | 79.18% | — | Standard |
| SNES / Super Famicom | 10 | 14.2 | 7.81 | 45.20% | — | Standard |
| Virtual Boy | 10 | 11.0 | 2.20 | 80.02% | — | Standard |
| Game Boy Advance | 10 | 72.0 | 27.3 | 62.11% | — | Standard |
| Nintendo 64 | 10 | 160.0 | 118.9 | 25.67% | — | Standard |
| Nintendo 64DD | 7 | 433.5 | 95.3 | 78.01% | — | Standard |
| DS / DSi | 10 | 408.3 | 158.2 | 61.27% | — | Quick |
| 3DS | 10 | 1,898.4 | 1,066.2 | 43.84% | — | Quick |
| GameCube NKit | 10 | 6,237.8 | 4,787.4 | 23.25% | — | Fast-load |
| Wii WBFS | 10 | 4,615.2 | 3,807.3 | 17.50% | — | Quick |
| 3DO ISO | 10 | 4,392.5 | 2,670.1 | 39.21% | — | Fast-load |
| Xbox Stellar CSO → XISO | 10 | 7,043.6 | 4,969.4 | 29.45% | CSO 6,084.3 · **TPAK 18.32% smaller** | Fast-load |
| Switch NSP | 10 | 4,450.4 | 3,272.0 | 26.48% | NSZ 3,334.1 · **TPAK 1.86% smaller** | Quick |
| Switch 2 NUP | 2 | 14,794.6 | 14,100.3 | 4.69% | — | Fast-load · 32 MiB |
| Xbox 360 Arcade | 10 | 1,290.7 | 1,089.5 | 15.59% | — | Quick |
| PlayStation 1 CHD → BIN/CUE (manual) | 10 | 4,339.2 | 2,479.0 | 42.87% | CHD 2,627.1 · **TPAK 5.64% smaller** | Fast-load |
| MSU-1 audio track | 10 | 189.4 | 101.0 | 46.66% | — | Quick |
| PlayStation 1 BIN/CUE (from CHD) | 5 (pilot) | 715.3 | 360.2 | 49.65% | CHD 378.9 · **TPAK 4.95% smaller** | Standard |
| Mega Drive / Genesis | 3 (pilot) | 0.869 | 0.360 | 58.57% | — | Standard |
| Master System | 3 (pilot) | 0.141 | 0.029 | 79.09% | — | Standard |
| Game Gear | 3 (pilot) | 0.203 | 0.066 | 67.62% | — | Standard |
| Saturn data ISO | 3 (pilot) | 4.32 | 1.12 | 74.16% | — | Fast-load |
| Dreamcast CDI | 3 (pilot) | 45.0 | 18.4 | 59.19% | — | Fast-load |
| PlayStation 2 data ISO | 3 (pilot) | 155.4 | 67.1 | 56.81% | — | Fast-load |
| PSP homebrew PBP | 3 (pilot) | 3.23 | 0.890 | 72.45% | — | Standard |
| PC Engine | 3 (pilot) | 1.13 | 0.179 | 84.13% | — | Standard |
| Neo Geo P1 chip | 3 (pilot) | 1.62 | 0.016 | 99.04% | — | Standard |
| Atari 2600 | 3 (pilot) | 0.043 | 0.007 | 84.32% | — | Standard |
| Atari 5200 | 3 (pilot) | 0.078 | 0.019 | 75.81% | — | Standard |
| Atari 7800 | 3 (pilot) | 0.071 | 0.010 | 85.81% | — | Standard |
| Atari Lynx | 3 (pilot) | 0.493 | 0.197 | 60.12% | — | Standard |
| Atari Jaguar | 3 (pilot) | 6.00 | 1.47 | 75.50% | — | Standard |

The Switch comparison uses the same original NSPs for both formats. Xbox TPAKs restore XISO, and the PS1 CHDs were manually extracted to BIN/CUE before packing. Wii savings include one image that shrank 98.04%. The other nine Wii images saved 0.87% by total bytes. [Packing and extraction timings](benchmarks/Performance.md)

## What you can do with TaterPak

- **Pack a mixed game library.** Pack one game or a folder. Each game gets its own archive, and matching BIN/CUE pairs stay together.
- **Browse games without extracting them.** Read titles, systems, member names, and sizes from the archive index.
- **Stream a playable file.** Send one archive member to a pipe with `taterpak stream`, including the BIN or CUE from a disc pair.
- **Load games from an app or emulator.** The C SDK can load verified game data into memory, provide a temporary file, or read the needed ranges from a directly stored disc image.
- **Verify and restore games.** Check the archive and restored file hashes before relying on a copy. The CLI keeps your originals and refuses to overwrite existing files.

## Get started

- [Install or build TaterPak](docs/INSTALL.md)
- [Pack, verify, and restore games](docs/CLI.md)
- [Supported inputs](benchmarks/Profiles.md#input-formats)
- [Embed the C SDK](C-API.md) · [Libretro example](examples/libretro_frontend.c) · [C++ header](include/taterpak/taterpak.hpp)

TaterPak uses TPKX revision 5 for default 512 KiB blocks, revision 6 for larger Fast-load blocks, and revision 7 when it stores a native platform ID. The C SDK uses ABI 2. [Format specification](FORMAT.md) · [Compatibility policy](COMPATIBILITY.md)

Native IDs help a library identify games even when filenames are shortened.
New packs can carry 3DS title IDs, DS and GBA game codes, and GameCube and Wii
disc IDs when those headers are readable. Tater Tube Server uses GameCube and
Wii disc IDs for cover lookup and 3DS title IDs for game icons; DS and GBA
still match covers by filename. Local cover art remains separate from TPAKs.

For original Xbox, TaterPak expands supported Stellar CSOs and Repackinator
CCIs to ISO before packing. Keep numbered CCI parts in the same folder and
select any part to pack the complete disc. Unpacking restores the ISO. Use
`--profile generic` to preserve a source file as-is.

The Xbox 360 profile converts ISOs to GoD with the bundled `tater-iso2god`
helper. It trims unused XDVDFS space before creating one TPAK for each GoD
header or data part. Keep the generated folder layout when moving the
archives to a Tater Tube library. Existing GoD files can also be packed.

## License

TaterPak source code, headers, and examples are available under the [MIT License](LICENSE). Include the license notice when distributing TaterPak with your app. Release bundles carry the notices for bundled dependencies in `licenses/`.
