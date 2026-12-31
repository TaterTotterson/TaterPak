# Use the TaterPak CLI

## Quick start

Open a terminal in the folder with the executable and replace `Game.nes` with the path to one of your ROMs. In Windows PowerShell, use `.\taterpak.exe`. [Installation guide](INSTALL.md)

```sh
./taterpak pack "Game.nes"
./taterpak info "TaterPak-Packed/Game.tpak"
./taterpak verify "TaterPak-Packed/Game.tpak"
./taterpak unpack "TaterPak-Packed/Game.tpak"
```

The archive goes in `TaterPak-Packed/` and the restored copy goes in `TaterPak-Unpacked/`, relative to your current folder. Use `-o DIR` to choose a destination. TaterPak refuses to overwrite an existing file.

## Pack a folder

```sh
./taterpak pack "My ROMs" -o "Packed games"
./taterpak list "Packed games" --json
./taterpak unpack "Packed games" -o "Restored games"
```

Folder scans process visible files at the top level, including Switch 2 NUPs. They skip symlinks, existing TPAKs and common cover image files. To pack a BIN/CUE pair individually, pass both files in the same command. [Supported inputs](../benchmarks/Profiles.md#input-formats)

## Inspect a game

Use `info` for one archive and `list` for a folder. Both read the index without decoding the game. Use `verify` to check the complete payload and the SHA-256 of each restored member. All five commands support `--json` for scripts and integrations.

```sh
./taterpak pack "Demo (USA).nes" --system nes --title "Demo" --year 1991
./taterpak info "TaterPak-Packed/Demo (USA).tpak" --json
```

TaterPak infers basic metadata from the input and reads native IDs from supported original Xbox disc images, Xbox 360 GoD sets, 3DS, DS, GBA, GameCube and Wii headers. GameCube and Wii disc IDs require a readable disc header; compressed disc containers without one leave the ID empty. For Switch packages, it can store the conventional title ID in a `[16-hex-digit]` filename; the filename alone does not verify the package contents. Use `--system` to set the system for your catalog independently of the compression profile. For a verified ID from another source, pass both `--native-id-type` (`title_id`, `game_code` or `disc_id`) and `--native-id` using uppercase letters or hex digits as appropriate. Keep cover art alongside the games.

## Pack Xbox disc images

TaterPak expands compatible original Xbox CCI and Stellar v2 CSO files to ISO
before packing. For a split CCI, keep the numbered parts together in the same
folder and pass any one part to `pack`.

```sh
./taterpak pack "Game.1.cci"
./taterpak unpack "TaterPak-Packed/Game.tpak"
```

This restores `Game.iso`. Use `--profile generic` if you need to package a
single input file and restore its original bytes.

For Xbox 360, choose the system or profile when packing an ISO. TaterPak
trims unused XDVDFS space and converts the disc to a GoD set before
compressing each GoD member. Keep the output folder layout when importing
the TPAKs into Tater Tube Server.

```sh
./taterpak pack --system xbox360 "Game.iso" -o "Packed 360"
```

The source ISO stays in place. Source builds need the Rust toolchain to build
`third_party/iso2god` and place `tater-iso2god` beside the TaterPak CLI.

## Stream a playable file

Use `stream` to send one decoded member to standard output. For a multi-file archive, use `list` to find the exact member name and pass it with `--member`. Send the binary output to a pipe or redirect it to a file.

```sh
./taterpak stream "Game.tpak" > "Game.nes"
./taterpak stream "Disc.tpak" --member "Disc.bin" > "Disc.bin"
```

Check the command's exit status before using redirected output. A failed validation or write can leave a partial file. Switch archives that require reconstruction prepare the package before sending its bytes in the standalone CLI.

## Choosing a packing mode

| Mode | Option | When to use it |
| --- | --- | --- |
| Standard | Default | Start here for everyday ROM storage. TaterPak tries its 32-input neural predictor and system-specific codecs. |
| Quick | `--quick` | Skip expensive generic compression trials on blocks that are hard to shrink. |
| Fast-load | `--fast-load` | Prioritize fast decoding for playback or streaming. It skips neural codecs and can produce larger archives. |
| Wide | `--64` | Try the 64-input predictor as well. Packing and loading can take longer. |

All modes use the same archive format. Choose either wide or fast-load for a single pack command. Use `--threads 1` to reduce peak memory. Large disc images can need additional temporary disk space while packing. [Mode timings and memory use](../benchmarks/Performance.md)

With `--fast-load`, use `--block-size` to choose a power of two from `512KiB` through `64MiB`.
Larger blocks can improve compression for some games and require more memory for a random read.
The default of 512 KiB writes revision 5 when no native platform ID is available. Larger sizes write revision 6 without an ID. Packs with a native ID write revision 7 and require an updated reader.

```sh
./taterpak pack --fast-load --block-size 32MiB "Game.nsp"
```

## Reproduce benchmarks

Run `./taterpak benchmark --help` from the source tree to see the historical compression experiments. [Benchmark guide](../benchmarks/README.md) · [System profile experiments](../benchmarks/Profiles.md)
