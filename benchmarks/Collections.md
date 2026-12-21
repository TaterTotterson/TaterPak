# TaterPak collection and PlayStation disc tests

These measurements precede the [automatic profiles](Profiles.md). The commands below use the generic profile to reproduce the original baseline. The current `--share` test also tries shorter matches.

**Grouping worked best for different editions of the same game.** The ten N64 ROMs shrank from 188.00 MiB to 116.16 MiB with the 32-input hybrid and a dictionary of shared passages. Adding the 64-input model saved another 0.76 MiB. For the five PS1 games, the existing CHDs were 32.94 MiB smaller in total than the 32-input TaterPak group.

All results are from complete files. Every restored N64 ROM, disc image and cue sheet matched the source byte for byte. The staged copies of all 15 source files also matched the NAS originals by SHA-256. The samples were chosen to compare related and unrelated games and different disc layouts. They are too small to predict savings across either library.

## Nintendo 64

The ten games were USA .z64 files. Hybrid 32 considers TaterCrunch 32, Zstandard and uncompressed data for every block. Hybrid 64 adds TaterCrunch 64 to those choices. All pack measurements include the index and any shared data.

| Method | Bytes | MiB | Saved |
| --- | ---: | ---: | ---: |
| Zstandard 3, separate files | 155,303,152 | 148.11 | 21.22% |
| Zstandard 19, separate files | 149,449,143 | 142.53 | 24.19% |
| 7-Zip, non-solid | 144,385,428 | 137.70 | 26.76% |
| Hybrid 32, separate | 142,700,521 | 136.09 | 27.61% |
| Hybrid 32, fixed blocks | 142,700,155 | 136.09 | 27.61% |
| Hybrid 64, separate | 141,729,326 | 135.16 | 28.10% |
| Hybrid 64, fixed blocks | 141,728,980 | 135.16 | 28.10% |
| Hybrid 32, shared phrases | 121,804,105 | 116.16 | 38.21% |
| Hybrid 64, shared phrases | 121,010,347 | 115.40 | 38.61% |
| 7-Zip, solid | 117,900,588 | 112.44 | 40.19% |

### Where grouping helps

With only fixed 512 KiB blocks, a single Hybrid 32 pack saved **366 bytes** over ten separate packs. Shared passages often start at different offsets or end partway through a block. A second test stored those shorter repeated sequences once and recorded where to insert them. That saved **19.93 MiB** over ten separate packs.

All sizes below are MiB. The three TaterPak columns use Hybrid 32. The extra saving is relative to the size of separate packs for the same games. The three rows are overlapping tests.

| Sample | Input | Separate | Fixed blocks | Shared phrases | Extra vs separate | Solid 7-Zip |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Two Ocarina editions | 64.00 | 44.54 | 44.54 | 28.17 | 36.75% | 23.81 |
| Nine games excluding Master Quest | 156.00 | 113.81 | 113.81 | 110.20 | 3.17% | 110.60 |
| All ten games | 188.00 | 136.09 | 136.09 | 116.16 | 14.64% | 112.44 |

The two Ocarina of Time editions alone saved 16.37 MiB when grouped. Removing Master Quest from the ten-game sample dropped the benefit of grouping to 3.60 MiB. On that nine-game set, the 32-input pack was 0.40 MiB smaller than solid 7-Zip. Solid 7-Zip won on the full sample and on the two editions.

### Individual games

These are standalone results in MiB. Each game used its own model and index. Master Quest is the GameCube release in the N64 folder.

| Game | Original | Zstd 19 | Hybrid 32 | Hybrid 64 | Saved at 32 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Banjo-Kazooie (Rev 1) | 16.00 | 15.55 | 15.42 | 15.41 | 3.62% |
| F-Zero X | 16.00 | 12.14 | 11.48 | 11.40 | 28.27% |
| GoldenEye 007 | 12.00 | 10.00 | 9.50 | 9.42 | 20.80% |
| Majora’s Mask | 32.00 | 24.12 | 23.39 | 23.16 | 26.92% |
| Ocarina of Time (Rev 2) | 32.00 | 22.87 | 22.26 | 22.11 | 30.44% |
| Ocarina of Time, Master Quest | 32.00 | 22.85 | 22.28 | 22.13 | 30.36% |
| Mario Kart 64 | 12.00 | 8.06 | 6.99 | 6.92 | 41.78% |
| Star Fox 64 (Rev 1) | 12.00 | 9.70 | 9.16 | 9.12 | 23.63% |
| Super Mario 64 | 8.00 | 5.69 | 4.89 | 4.85 | 38.85% |
| Super Smash Bros. | 16.00 | 11.55 | 10.72 | 10.65 | 33.03% |

## PlayStation

The source collection uses CHD. Each temporary copy was verified and extracted into a complete BIN plus a CUE with matching track layout. The table compares those two files with a separate Hybrid 32 pack, a 7-Zip archive and the size of the existing CHD. Savings use the BIN and CUE total as the starting size. All sizes are MiB.

| Disc | Tracks | BIN + CUE | Hybrid 32 | Saved | 7-Zip | CHD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| American Pool | 1 | 32.15 | 1.02 | 96.82% | 1.05 | 1.08 |
| Batman Forever - The Arcade Game | 2 | 65.17 | 20.84 | 68.02% | 23.39 | 24.58 |
| Ridge Racer | 14 | 445.54 | 322.11 | 27.70% | 349.19 | 295.96 |
| SimCity 2000 | 1 | 95.60 | 31.38 | 67.18% | 32.54 | 27.92 |
| Tactics Ogre | 3 | 76.86 | 36.53 | 52.47% | 43.84 | 29.41 |

### Five-disc totals

The input was 750,073,017 bytes (715.33 MiB) across five BIN files and five CUE sheets. The combined TaterPak test here used exact 512 KiB block sharing. It saved **91 bytes** over the five separate disc packs. The 64-input and shared phrase archive comparisons were limited to N64.

| Method | Bytes | MiB | Saved |
| --- | ---: | ---: | ---: |
| Zstandard 3 | 537,411,252 | 512.52 | 28.35% |
| Zstandard 19 | 515,781,175 | 491.89 | 31.24% |
| 7-Zip per disc | 471,864,123 | 450.00 | 37.09% |
| Hybrid 32 per disc | 431,898,154 | 411.89 | 42.42% |
| Hybrid 32 group | 431,898,063 | 411.89 | 42.42% |
| Existing CHD files | 397,355,592 | 378.95 | 47.02% |

TaterPak beat 7-Zip on each of the five discs. Its standalone packs were smaller than the existing CHD files on American Pool and Batman Forever. Ridge Racer alone accounts for 445.54 MiB of the input. Its cue sheet places the first audio track's pregap 1,566 sectors into the disc, so over 99% of the BIN belongs to the audio tracks including their gaps. Its CHD was 26.16 MiB smaller than the TaterPak result. These measurements compare complete disc representations. The comparison does not establish that either format is smaller on every audio track.

### Packing CHDs directly

A separate quick test started with the **original CHD bytes**. It tried Zstandard 3 on all 760 blocks and ran the full 32-input comparison on the five blocks that shrank. All other blocks stayed raw. That group used 397,235,980 bytes, saving only 119,612 bytes (0.03%) against the five original CHDs. The quick check can miss blocks that respond only to other codecs. Each recovered CHD matched the input exactly. This was a different check from restoring BIN and CUE files.

**Keep the existing CHDs for this sample.** For N64, use 32 inputs as the starting point and test shared passages when a collection contains multiple editions. The performance of the shared dictionary on unrelated libraries still needs more data.

## Reproduce the TaterPak tests

Use a small selection of local files. The Python driver keeps encoded and decoded blocks in memory and writes temporary archives. It can need several times the input size in memory and free disk space. These are experimental benchmarks. They leave the original files untouched and remove their packs on exit.

On the test Mac, the following commands run from the TaterPak root with Python 3.14, Clang, zlib and Homebrew Zstandard. Set `roms` to a folder containing only the selected games.

```sh
workdir=$(mktemp -d)
worker="$workdir/group_codec"
clang++ -O3 -std=c++17 -ffp-contract=off -I/opt/homebrew/include -L/opt/homebrew/lib \
  benchmarks/group_codec.cpp -lzstd -lz -o "$worker"

python3.14 tests/group_test.py "$worker"
python3.14 benchmarks/group.py --worker "$worker" --profile generic --wide "$roms"/*.z64
python3.14 benchmarks/group.py --worker "$worker" --profile generic --wide --share "$roms"/*.z64
```

For the PS1 comparison, set `discs` to a temporary folder containing one BIN and one CUE per game. Set `chds` to the folder holding the matching CHDs. MAME chdman 0.289 verified each source CHD, then extracted each one to a single BIN plus a same-stem CUE. For example, run these commands from a temporary directory with a local copy of the CHD.

```sh
chdman verify -i "Ridge Racer (USA).chd"
chdman extractcd -i "Ridge Racer (USA).chd" -o "Ridge Racer (USA).cue" -ob "Ridge Racer (USA).bin"
```

Back in the project root, run

```sh
python3.14 benchmarks/group.py --worker "$worker" --profile generic "$discs"/*.bin "$discs"/*.cue
python3.14 benchmarks/group.py --worker "$worker" --quick "$chds"/*.chd
```

Each input needs a distinct base filename including its extension. A same-stem BIN and CUE form one disc for the standalone comparison. The tool does not parse cue sheets or associate multiple BINs with one CUE.

## Measurement details

- The [driver](group.py) writes a temporary pack, reopens the index and restores each file by its block offsets. Each pack includes block lengths, codec IDs, the file index, names, original lengths and CRC32 checksums. Every restored file is checked byte for byte. The verifier caches decoded blocks across trials only when the complete encoded block is identical.
- The [worker](group_codec.cpp) uses the [same codecs](block_codec.hpp) as the single-ROM benchmark. Each independent 512 KiB block keeps the smallest of raw bytes, Zstandard 3, Zstandard 19 and TaterCrunch 32. Wide mode also considers TaterCrunch 64. The predictors start fresh on each block. This differs from the earlier Famicom test, which trains shared model weights.
- The ordinary group test stores identical blocks once within each pack. The [shared phrase experiment](shared.py) uses a rolling hash to find shorter pieces, usually between 128 and 4,096 bytes, with a possible short final piece. Exact byte comparisons determine matches. Only pieces found in multiple files enter the dictionary. Each game stores the remaining bytes and instructions for inserting matches. The test counts the compressed dictionary and instructions. Reading a member requires its own blocks and the shared dictionary.
- Zstandard 1.5.7 controls use one frame per file. For 7-Zip 26.06, the test requested LZMA2 at level 9 with a 256 MiB dictionary limit and two threads. Solid N64 archives used one compression stream for the selected set. Non-solid N64 archives used one stream per game. Each PS1 7-Zip archive contained a single BIN and its CUE. All Zstandard and 7-Zip outputs were restored and compared with their inputs.
- Times are omitted because the runs overlapped. A solid archive may need to decode preceding files to reach one game. TaterPak stores references to each member's blocks. The size comparison alone cannot predict game launch times.
