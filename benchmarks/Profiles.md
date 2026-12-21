# TaterPak automatic system profiles

`./taterpak` chooses a profile for each input file and tests it against the generic compressor. **The generic result wins ties.** Unknown systems need no configuration. The comparison runs after any Xbox CSO expansion or GameCube padding removal. On supported discs the benchmark also compares [two sector layouts](#repeated-disc-sectors). See [space saved per system](Savings.md) for separate and collection results. The same profiles run in [native single-game archives](../docs/CLI.md#quick-start) and temporary benchmarks. Use `./taterpak pack` to save a game. The commands below measure temporary packs.

## Using the benchmark

```sh
./taterpak "game.nes"
./taterpak "game.z64" "other.rom" "disc.bin" "disc.cue"
./taterpak --profile generic "disc.bin" "disc.cue"
./taterpak --share "edition-1.z64" "edition-2.z64"
./taterpak --wide --profile auto "small-test-folder"
```

- File arguments default to automatic detection and a 32-input neural model. The output lists the detected profile, number of blocks won by each codec, byte totals and verification status. The group and standalone trials both include file names, block index, lengths and checksums.
- `--profile generic` disables system candidates, GameCube padding detection and CSO expansion. `--profile nes`, `--profile n64` and the other names below restrict profile trials to recognized files of that type. An incompatible file stays generic. `--wide` also tries 64 inputs and retains the 32-input result whenever it is smaller.
- A directory argument selects visible, top-level regular files. Use `--profile auto` for mixed directories. For compatibility, an unqualified directory with at least 40 NES files uses the original Famicom benchmark and skips other types. Its older comparison flags remain available. Use explicit file arguments to limit the sample.
- `--share` compares the intact profiled group with two dictionaries of shared passages. It selects the smallest complete pack. `--quick` skips generic neural coding for blocks that Zstandard 3 cannot shrink. This shortcut can miss useful matches.
- Python 3.14, Clang with C++17, zlib and libzstd are needed. The optional `flac` command enables CD and MSU-1 audio compression. The Xbox CSO reader uses `liblz4` for compressed sectors. Temporary files are removed on exit. Use small selections because the benchmark holds several copies of the data in memory.

## Measure savings by system

```sh
./taterpak --share --report results.csv "game.gb" "other.gb" "game.sfc"
```

`--report` runs a separate benchmark for each detected system and creates a new CSV. Supply a fresh output path. The report groups by recognized format even with `--profile generic`, so a baseline run can use the same files. With `--wide` it writes both model widths. Each row includes the input total, the sum of single packs, the generic and profiled fixed-block collections, profile savings in bytes, the winning collection, bytes saved, percentages against input and extra bytes saved by grouping. The grouped comparison uses the same files as the single comparison. An empty input file has an undefined savings percentage and gets a blank percentage field when its whole group is empty.

The system column identifies the supplied format. A Stellar CSO stays in the `cso` report row even when its contents use the `xbox` predictor. `original_bytes` counts the supplied files. `restored_bytes` counts the files the pack reconstructs, and `expanded_csos` counts successful conversions. Single and collection savings use the supplied file sizes.

`compacted_bytes` counts the selected input to block compression, including all reconstruction maps. Subtract `padding_saved_bytes` (GameCube) and `sector_input_saved_bytes` (repeated sectors) from `restored_bytes` to get this value. These reductions measure the input size before coding. The generic fixed-block baseline and `profile_saved_bytes` compare codecs on that same layout.

`sector_pack_saved_bytes` measures the **additional bytes saved in the fixed-block collection** after compression, accounting for the map, index and block sharing. It excludes any further savings from `--share`. To compare standalone results, run the same files again with `--no-sector-map` and compare `single_bytes`. This keeps the other console filters enabled.

A same-name CUE accompanying a recognized PS1 BIN counts with that disc. Other unknown files share the generic row, including artwork if supplied. Select game files explicitly to avoid mixing in extras. A directory input is nonrecursive. The reporting option bypasses the legacy Famicom directory mode. Use distinct filenames within each group. No ROM data goes into the CSV.

## Input formats

For `taterpak pack`, pass the original game files and let TaterPak detect the format.

- A supported Stellar CSO restores as an XISO `.iso` by default. Select `--profile cso` to preserve the original CSO bytes.
- Switch NSP, XCI, NSZ, and XCZ inputs use experimental preprocessing and require setup. [Switch packing](#switch-packing)
- Switch 2 NUP files restore byte for byte. Pass the file explicitly to include it.

**Generic compression accepts files from any system.** To enable a specialized profile, supply a file whose contents match one of the layouts below. The extensions are common examples. The benchmark checks the header and file layout for each file independently.

| System | Common filenames | Layout that enables the profile |
| --- | --- | --- |
| NES / Famicom | `Game.nes` | A 16-byte iNES or NES 2.0 header followed by the declared ROM data. An optional 512-byte trainer is supported. |
| Nintendo 64 | `Game.z64`, `Game.v64`, `Game.n64` | A cartridge image starting with a recognized byte-order signature. The file must be at least 4,096 bytes and its size divisible by four. |
| PlayStation 1 | `Game.bin`, preferably with `Game.cue` | A raw Mode 2 image with 2,352-byte sectors and a PlayStation volume descriptor in sector 16. |
| PlayStation 2 · `ps2` | `.iso` | ISO 9660 data disc. The root SYSTEM.CNF must contain a [BOOT2 directive](https://www.psdevwiki.com/ps2/index.php?title=System.cnf) for a CD-ROM path. Tries little-endian MIPS word contexts. |
| PSP · `psp` | `EBOOT.PBP`, renamed `.pbp` | Checks the [PBP](https://emudocs.layle.dev/PSP/Executables/) header, ordered section offsets, parameter signature and executable bounds. Tries MIPS contexts. UMD ISO and CSO files fall outside this profile. |
| Mega Drive / Genesis · `megadrive` | `.md`, `.bin`, `.gen` | Flat [Sega ROM header](https://www.plutiedev.com/rom-header) at 0x100 and a reset address within the file. Tries big-endian 68000 contexts. |
| Master System · `sms` and Game Gear · `gg` | `.sms`, `.gg` | [TMR SEGA](https://www.smspower.org/Development/ROMHeader) at 0x1FF0, 0x3FF0 or 0x7FF0. Region codes 3–4 indicate SMS and 5–7 indicate Game Gear. A `.gg` suffix with a valid SMS header selects Game Gear for homebrew compatibility. Both try four-byte tile rows. |
| Saturn · `saturn` | Data `.iso` | [Saturn boot header](https://reverseengineering.wiki/index.php/Format%3ASaturn_IP.BIN_boot_header) and ISO 9660 primary volume descriptor. Tries SH-2 word contexts. |
| Dreamcast · `dreamcast` | `.cdi`, data `.iso` | Checks the [Dreamcast boot string](https://mc.pp.se/dc/ip0000.bin.html) and volume descriptor. Tries SH-4 prediction. CDI requires the observed 0x80000006 footer and a data track in the first 4 MiB with 2,336-byte sectors. |
| PC Engine / TurboGrafx-16 · `pce` | `.pce` | Whole 8 KiB banks with an optional 512-byte copier header. Checks the first bank's reset and interrupt vectors. Tries 6502-family instruction and graphics contexts. |
| Neo Geo · `neogeo` | P1 program chip | The [68000 program header](https://wiki.neogeodev.org/index.php/68k_program_header) can be in native or word-swapped order. The predictor follows the stored order. No graphics or audio chips were measured. |
| Atari 2600 · `a2600` and 5200 · `a5200` | `.a26`, `.a52` | The tested sizes span powers of two from 2 to 64 KiB. The corresponding suffix and a plausible reset vector are required. Ambiguous headerless `.bin` files stay generic. |
| Atari 7800 · `a7800` | `.a78` | Checks [ATARI7800](https://7800.8bitdev.org/index.php/A78_Header_Specification) and the payload size declared in a 128-byte header. |
| Atari Lynx · `lynx` | `.lnx` | Checks [LYNX](https://atarigamer.github.io/lynxcc/lnx.html), version 1 and the first bank's page size. The 2600, 5200, 7800 and Lynx share the 6502-family predictor. |
| Atari Jaguar · `jaguar` | `.j64`, `.rom` | Recognizes the tested 2, 4 and 6 MiB layouts with the 04040404 marker and in-range cartridge entry address at 0x404. Tries 68000 contexts. |
| Game & Watch · `gamewatch` | `.bin` | The two observed dump sizes, 1,856 and 4,096 bytes, with a repeated end marker on every 64-byte page. Stores the marker implicitly. |
| Game Boy · `gb` and Color · `gbc` | `.gb`, `.gbc` | [Cartridge header](https://github.com/gbdev/pandocs/blob/master/src/The_Cartridge_Header.md), logo prefix, valid header checksum and color flag. Both use paired graphics rows and 16-byte tile contexts. |
| Super Nintendo / Super Famicom · `snes` | `.sfc`, `.smc` | [Internal map header](https://snes.nesdev.org/wiki/ROM_header) at a recognized LoROM, HiROM or ExHiROM offset, including an optional 512-byte copier prefix. Checks map mode, size field, reset vector and checksum complement. Tests paired planes with a 32-byte tile stride. |
| Virtual Boy · `vb` | `.vb` | Power-of-two image, 64 KiB to 16 MiB, with the observed [footer](https://fileformats.org/code/firmware/vb/header/) and game code. Tests V810 halfword contexts. |
| Game Boy Advance · `gba` | `.gba` | Logo prefix, fixed byte and [header checksum](https://github.com/mstan/gbarecomp/blob/main/src/gba/gba_rom_header.h). Tests little-endian ARM and Thumb patterns. |
| Nintendo DS and DSi · `nds` | `.nds` | [Header](https://reverseengineering.wiki/index.php/Format%3ANintendo_DS_ROM_image_%28NDS%29) with a recognized logo, unit code and an in-bounds ARM9 region. Uses the ARM model. |
| Nintendo 3DS · `3ds` | `.3ds` | [NCSD](https://3dbrew.org/wiki/NCSD) image with the first partition at the observed offset. Tries ARM prediction on compressible blocks. |
| Nintendo 64DD · `64dd` | `.ndd` | 64,931,840-byte disk image with matching system-area signatures. Reuses N64 word prediction without swapping. Other disk sizes stay generic. |
| GameCube · `gamecube` | `.iso`, `.nkit.iso` | Disc magic at byte 28 and a six-character alphanumeric ID. Checks raw images for [reproducible padding](#gamecube) and tries PowerPC prediction. Extraction returns the supplied format. |
| Wii · `wii` | `.wbfs`, raw `.iso` | [WBFS](https://github.com/wiidev/usbloadergx/blob/enhanced/source/libs/libwbfs/libwbfs.h) header with 512-byte sectors and Wii disc magic in the first record. A [raw Wii disc](https://wiibrew.org/wiki/Wiidisc) needs the ID, Wii magic at 0x18, a zero GameCube field and the marker at 0x4FFFC. Both layouts can use PowerPC prediction. |
| Panasonic 3DO · `3do` | `.iso` | [Opera disc label](https://www.3dodev.com/documentation/games/opera/game_identification) and 2,048-byte blocks. Tries the ARM model. Separate audio tracks are outside the ISO test. |
| Original Xbox · `xbox` | `.iso`, `.xiso`, Stellar `.cso` | Checks the XDVDFS descriptor at sector 32, both volume signatures and root directory bounds. Supports single-part Stellar v2 images. |
| Direct CSO · `cso` | `.cso` | CISO v1 or v2 with 24-byte header and 2,048-byte blocks. Differences consecutive 32-bit values, separates their byte positions and tries Zstandard. The format alone does not prove the console. |
| Xbox 360 Arcade · `xbox360` | Extensionless LIVE package | Matches the observed header length and Arcade content type. Tries PowerPC prediction. Retail metadata, individual Data fragments and Xbox launcher executables stay generic. |
| Switch · `switch` | `.nsp` | NSP needs both its suffix and a plausible PFS0 header. Only tests repeated trailing bytes in each block. |
| Switch 2 · `switch2` | `.nup` | Matches the sampled NUP header prefix. Tests padding in the supplied container and preserves the NUP byte for byte; it does not extract or repack the raw/Zstandard file extents. |
| MSU-1 audio · `msu1` | `.pcm` | MSU1 signature, 8-byte header and whole 4-byte frames. Tries FLAC on the original bytes including the header. Each track counts as one file. |

The system names in backticks are also the values for `--profile`. For the first three rows use `nes`, `n64` and `ps1`. These checks recognize specific layouts from the test set. They do not validate an entire dump. The ARM and PowerPC trials skip blocks that Zstandard 3 cannot shrink. Those models, the tile, V810, Game & Watch and CSO trials also test encoding a repeated final byte once. The temporary benchmarks process Switch and Switch 2 data as supplied.

A headerless NES dump, an unrecognized ISO or an unknown ROM goes through the generic path. ZIP, 7z and CHD files also use that path. TaterPak does not inspect their inner files. If you want to test a specific game inside an archive, supply a separate unpacked copy. Keep your original.

### Switch packing

Install NSZ and put its `nsz` command on `PATH`. Switch packing also requires your own readable `prod.keys` file. TaterPak checks `~/.switch/prod.keys` by default. Use `--switch-keys PATH` to select a different file. [NSZ project](https://github.com/nicoboss/nsz)

```sh
./taterpak pack --switch-keys /path/to/prod.keys Game.nsp
./taterpak verify TaterPak-Packed/Game.tpak
./taterpak unpack TaterPak-Packed/Game.tpak
```

You can pass `Game.nsz` or `Cartridge.xcz` to the same pack command. TaterPak expands these inputs and restores the resulting NSP or XCI. Keep the source if you need the original NSZ or XCZ container. Standalone verification and extraction use Python and PyCryptodome. Switch archives contain the section keys needed for reconstruction, so treat them as sensitive.

### Repeated disc sectors

Supply the original file. The [built-in sector encoder](disc.py) looks for exact matches anywhere in the same image, including repeats that cross the normal 512 KiB block boundaries. It stores one literal copy and a map of where each copy belongs. It checks every match byte for byte. A lookup collision can miss a match but cannot substitute different data.

| Recognized layout | What can be stored once |
| --- | --- |
| 3DO data ISO and original Xbox XISO | Identical 2,048-byte sectors, including nonzero filler and repeated game data. The Xbox scan runs after supported Stellar CSO expansion. |
| PS2, Saturn and Dreamcast data ISO | Identical 2,048-byte sectors. For Dreamcast CDI the separate filter groups subheaders, data and residual check bytes inside each block. It preserves partial sectors and nonstandard check bytes. |
| Wii WBFS and raw Wii ISO | Identical 2,048-byte chunks of the supplied file. WBFS stays a WBFS. The encoder treats partition contents as opaque bytes. |
| PS1 Mode 2 BIN | Sectors with the standard sync and [minute, second and frame address](https://psx-spx.consoledev.net/cdromformat/) can share bytes 15 through 2351. Every byte in that range must match, including the mode, subheader and check bytes. The decoder rebuilds each address from its original sector number. |

The PS1 scan stops at the first audio track when a supported CUE identifies it. Passing both files keeps the CUE in the same single-game pack. Atypical sync or address bytes remain literal. The sector map requires no CHD conversion tool at runtime. To use this PS1 profile, supply the BIN and matching CUE. A CHD itself stays on the generic path.

The benchmark tries the ordinary layout and the mapped candidate. It counts actual coded blocks and eight bytes per index reference. A candidate must shrink its standalone pack without increasing the current fixed-block group. Selection follows input order and accounts for blocks already shared by other files. With `--wide` both widths must pass. Dictionary trials run afterward on the selected files. The console prints `Sector map` with the standalone saving or `Keeping original sectors` when the candidate loses. A file with no matches skips the second trial.

```sh
./taterpak --report mapped.csv "Disc.iso" "Other.iso"
./taterpak --no-sector-map --report baseline.csv "Disc.iso" "Other.iso"
```

The extra trial can nearly double the coding work when both layouts contain many different blocks. [Measured savings](Savings.md#repeated-disc-sectors) varied substantially by title. GameCube uses its own generated-padding check below. Unsupported layouts and `--profile generic` bypass the sector map.

#### Sector map format

A flagged `TGB2` member ends with `SCT1` or `GCP1` after block and dictionary decoding. An `SCT1` member contains literal sectors followed by ordered 12-byte records and a 21-byte footer. Each record has a 32-bit output sector number, a 32-bit count and a 32-bit literal sector index. Bit 31 of the index repeats one sector for the entire run. Otherwise the run copies consecutive literals. References must point to earlier literals in this member. The footer holds the original 64-bit byte length, CRC32, 32-bit run count, 8-bit layout (0 for 2,048 bytes or 1 for Mode 2) and the four-byte marker. All integers are little-endian.

The decoder checks range bounds, literal consumption and CRC32. The benchmark separately compares every reconstructed byte with the original image or the expanded Xbox XISO.

### GameCube

Use the file you have. TaterCrunch handles raw GameCube images directly. A file with `NKIT` at offset `0x200` or a `.nkit.iso` suffix stays in its supplied form. No NKit installation, conversion or recovery files are needed.

```sh
./taterpak "Game.iso"
./taterpak --report gamecube.csv "Game.iso" "Other.nkit.iso"
```

With `auto` or `gamecube`, the [built-in encoder](gamecube.hpp) checks recognized raw images from 4,096 to 1,459,978,240 bytes. It preserves the first 0x440 bytes, then compares the disc against the standard padding generated from its ID, disc number and position. It records exact runs of at least 64 bytes within each 32 KiB region and complete zero-filled regions. Adjacent runs of the same kind share a record. A changed byte inside a gap is stored literally. If the map would save no space, the original bytes go straight to block compression.

Look for `GameCube padding` to see the reduction before compression. The decoder restores the padding from the archived header and range map. It verifies the original size and CRC32. The benchmark also compares the output byte for byte with the input, including modified discs. See the [full-disc results and controlled comparison](Savings.md#native-gamecube-padding).

The temporary pack uses `TGB2` when at least one member needs reconstruction. Bit 31 of that member's block count signals a disc map. A GameCube member contains the literal bytes, consecutive pairs of 32-bit offsets and lengths, then the original length, original CRC32, range count and `GCP1` marker. Integers are little-endian. Bit 31 of a length identifies zeros. The remaining ranges use the [GameCube seed calculation documented in nod](https://docs.rs/nod/latest/src/nod/util/lfg.rs.html) and the [generator described by Dolphin](https://github.com/dolphin-emu/dolphin/blob/master/docs/WiaAndRvz.md). Both are reference material. The implementation runs inside TaterCrunch.

### Original Xbox

```sh
./taterpak "Game.cso"
./taterpak --profile xbox "Game.iso"
./taterpak --report xbox.csv "Game.cso"
./taterpak --profile cso "Game.cso"
```

For `auto` and `xbox`, a supported `Game.cso` becomes **Game.iso** inside the temporary pack. The benchmark reads the source, expands the sectors to a private temporary file, and uses the expanded bytes for the index, checksum, compression and restore check. It removes the temporary image and pack on exit. No CSO encoder is needed for extraction. Keep the original if the exact container matters.

The reader supports the single-file [Stellar CSO v2 layout](https://github.com/MakeMHz/stellar-cso/blob/e1d1f4a51e9427bb9be3775740cbbaf583fb8023/ciso.py) with a 24-byte header, 2,048-byte sectors, four-byte alignment and length-prefixed LZ4 blocks mixed with raw sectors. It checks index positions, sector lengths, final padding and the [Xbox volume descriptor](https://xboxdevwiki.net/XDVDFS). Content drives detection. Renaming a file alone cannot enable this path. Split CSOs and full disc dumps with the game partition at another offset are outside this profile.

The Xbox predictor tests little-endian word patterns, nearby pixel and record bytes, and x86 call and jump operands. Each block competes with the generic codecs, including raw storage. The Xbox predictor skips blocks that Zstandard 3 cannot shrink. Both 32 and 64 inputs are supported.

Look for `Restores as Game.iso` and `Profile xbox Game.iso`. If a required LZ4 decoder is missing or the layout is unsupported, the command prints `Keeping original CSO` and benchmarks the container directly. On macOS, Homebrew provides `liblz4` through `brew install lz4`. No Python LZ4 package is required. Use `--profile cso` to keep the original container and try its index filter, or `--profile generic` for the original bytes without profile candidates. Names must remain distinct after expansion. Allow space for the expanded image as well as benchmark data.

### PlayStation tracks

Keep `Game.bin` and `Game.cue` in the same folder with matching names. The CUE should name the supplied BIN in a single `FILE "Game.bin" BINARY` line. Pass both files explicitly.

```sh
./taterpak "Game.bin" "Game.cue"
```

- **BIN only** can use sector prediction when the image matches the PS1 layout. The benchmark does not automatically load a nearby CUE.
- **CUE only** tests the text file. TaterPak never opens the paths listed inside it.
- **One BIN with multiple tracks** can use FLAC when the first track is `MODE2/2352` and all later tracks are `AUDIO`. The CUE must have valid track indexes and be at most 1 MiB. Without the optional `flac` executable, detected audio blocks keep the generic choices.
- **Multiple BINs** are handled as individual files. A CUE referring to several BINs does not enable audio detection or automatic disc grouping.

### Check the selected profile

Look for the detected name such as `Profile nes`, `Profile snes` or `Profile generic` in the benchmark output. A PS1 pair normally shows `Profile ps1` for the BIN and `Profile generic` for the CUE. An `audio byte` offset on the BIN line means the program located the first audio track. A detected profile can still lose to generic compression on individual blocks.

## Original three profiles

| Profile | Detection | Extra candidates |
| --- | --- | --- |
| Generic | Always available | Raw storage, Zstandard 3 and 19, TaterCrunch 32 and optional 64 |
| NES | iNES or NES 2.0 signature and sizes that fit the file | 6502 instruction history, table prediction, planar graphics and pixel reordering. Large ROMs carry local program and tile boundaries for each 512 KiB block. |
| N64 | Cartridge magic in any of the three common byte orders, with a length divisible by four | Normalize word order for the predictor, use MIPS opcode and byte-position contexts, or separate the four byte positions into streams. Preserve the original order on restore. |
| PS1 | Raw 2,352-byte Mode 2 sectors and a PlayStation volume descriptor | Separate headers, payloads and predicted check bytes. Try lossless FLAC on whole blocks of CD audio identified by an accompanying cue sheet. |

The [CD sector filter](cd_sector.hpp) follows the [Mode 2 XA layout](https://www.jipdec.or.jp/archives/publications/J0000664.pdf#page=96). It predicts sector check bytes and stores the difference from the original, preserving unusual values. It leaves partial sectors at block boundaries intact. The decoder reads the selected codec and its parameters from the pack, so it does not have to repeat system detection.

## Results on complete files

The comparison below uses identical 512 KiB boundaries for both columns, no shared phrase dictionary and 32 inputs. All sizes include archive metadata. The last column measures the additional reduction from the generic pack.

| Sample | Original bytes | Generic bytes | Profiled bytes | Smaller than generic |
| --- | ---: | ---: | ---: | ---: |
| 10 NES games | 2,080,928 | 932,676 | 873,803 | 6.31% |
| 10 N64 games | 197,132,288 | 142,700,155 | 141,167,565 | 1.07% |
| 5 PS1 discs and cues | 750,073,017 | 431,898,063 | 380,124,600 | 11.99% |

The ten NES images were Castlevania, Contra, Duck Hunt, Kirby’s Adventure, The Legend of Zelda, Mega Man 2, Metroid, Super Mario Bros., Super Mario Bros. 3 and Tetris. The NES profile won all 11 blocks, including both blocks of Kirby’s Adventure. The N64 and PlayStation samples match the [previous collection tests](Collections.md). The N64 candidates won 273 of 372 distinct blocks. Other N64 blocks retained 83 generic neural streams and 16 Zstandard streams.

### PlayStation results

Sizes are MiB. The input includes a complete BIN and matching cue sheet per disc, extracted from a temporary copy of each existing CHD. The CHD column measures the original files. Each restore was checked against the extracted BIN and CUE. The profile does not recreate a CHD container.

| Disc | Input | Generic | PS1 profile | Existing CHD |
| --- | ---: | ---: | ---: | ---: |
| American Pool | 32.15 | 1.02 | 0.82 | 1.08 |
| Batman Forever | 65.17 | 20.84 | 17.51 | 24.58 |
| Ridge Racer | 445.54 | 322.11 | 294.90 | 295.96 |
| SimCity 2000 | 95.60 | 31.38 | 21.66 | 27.92 |
| Tactics Ogre | 76.86 | 36.53 | 27.63 | 29.41 |
| **Combined** | **715.33** | **411.89** | **362.52** | **378.95** |

Of the 1,366 distinct blocks, 896 used FLAC, 387 used the sector filter and 83 kept the generic neural stream. On this sample the profiled pack used 16.43 MiB less than the existing CHDs. The comparison concerns size and restoration. It does not measure emulator support or streaming performance.

### Shared data

The original dictionary split repeated passages at content-dependent boundaries between 128 and 4,096 bytes. A second option uses 32 to 1,024 bytes, with a possible shorter final piece. Only exact matches between files qualify. Removing shared bytes changes alignment and may remove headers, so dictionary candidates compress the transformed members generically and compete with the complete profiled pack.

On the ten N64 games at 32 inputs, the original dictionary used 121,804,105 bytes (116.16 MiB). The shorter matches used **120,971,546 bytes (115.37 MiB)**, saving another 832,559 bytes. On the ten NES games the shorter dictionary used 934,391 bytes, so the benchmark kept the 873,803-byte profiled pack. The PS1 trials above used fixed blocks.

## Verification

A mixed trial combined Duck Hunt, Super Mario 64, Tactics Ogre and its cue sheet. All four files restored byte for byte. The profile tests cover arbitrary sector check bytes, incomplete sectors, all three N64 byte orders, NES pages, invalid headers, unknown files and a mismatched cue sheet. Run these from the project root on the test Mac.

```sh
workdir=$(mktemp -d)
clang++ -std=c++17 -O3 -ffp-contract=off -I/opt/homebrew/include -L/opt/homebrew/lib \
  benchmarks/group_codec.cpp -lzstd -lz -o "$workdir/worker"
clang++ -std=c++17 -O2 -ffp-contract=off -Ibenchmarks -I/opt/homebrew/include \
  -L/opt/homebrew/lib tests/profiles.cpp -lzstd -lz -o "$workdir/profiles"
"$workdir/profiles"
python3.14 tests/group_test.py "$workdir/worker"
python3.14 tests/gamecube_test.py "$workdir/worker"
python3.14 tests/disc_test.py "$workdir/worker"
python3.14 tests/retro_test.py "$workdir/worker"
python3.14 tests/xbox_test.py "$workdir/worker"
python3.14 tests/smoke.py
```
