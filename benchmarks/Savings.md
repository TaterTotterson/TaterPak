# TaterPak space savings by system

<!-- native-savings:start -->
## Complete system grid

All sizes are MiB. Source is the file content TPAK restores: for NSZ, Stellar CSO and manually extracted CHD inputs, it is NSP, XISO and BIN/CUE respectively. The NSZ, CHD and CSO columns show compressed versions of the same measured files where available. A positive “vs other” value means TPAK is smaller than that compressed format; a negative value means it is larger. Survey and pilot rows use different sampling methods, detailed below. Switch 2 remains opt-in despite its measured result.

| System / tested input | Files | Source | NSZ | CHD | CSO | TPAK | Saved vs source | TPAK vs other | Mode |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| NES / Famicom | 10 survey | 2.38 | — | — | — | 0.779 | 67.31% | — | standard |
| Game & Watch | 10 survey | 0.031 | — | — | — | 0.024 | 22.45% | — | standard |
| Game Boy | 10 survey | 2.12 | — | — | — | 0.922 | 56.63% | — | standard |
| Game Boy Color | 10 survey | 15.0 | — | — | — | 3.12 | 79.18% | — | standard |
| SNES / Super Famicom | 10 survey | 14.2 | — | — | — | 7.81 | 45.20% | — | standard |
| Virtual Boy | 10 survey | 11.0 | — | — | — | 2.20 | 80.02% | — | standard |
| Game Boy Advance | 10 survey | 72.0 | — | — | — | 27.3 | 62.11% | — | standard |
| Nintendo 64 | 10 survey | 160.0 | — | — | — | 118.9 | 25.67% | — | standard |
| Nintendo 64DD | 7 survey | 433.5 | — | — | — | 95.3 | 78.01% | — | standard |
| DS / DSi | 10 survey | 408.3 | — | — | — | 158.2 | 61.27% | — | quick |
| 3DS | 10 survey | 1,898.4 | — | — | — | 1,066.2 | 43.84% | — | quick |
| GameCube NKit | 10 survey | 6,237.8 | — | — | — | 4,787.4 | 23.25% | — | fast-load |
| Wii WBFS | 10 survey | 4,615.2 | — | — | — | 3,807.3 | 17.50% | — | quick |
| 3DO ISO | 10 survey | 4,392.5 | — | — | — | 2,670.1 | 39.21% | — | fast-load |
| Xbox Stellar CSO → XISO | 10 survey | 7,043.6 | — | — | 6,084.3 | 4,969.4 | 29.45% | +18.32% | fast-load |
| Switch NSP | 10 survey | 4,450.4 | 3,334.1 | — | — | 3,272.0 | 26.48% | +1.86% | quick |
| Switch NSZ → NSP | 10 survey | 3,584.6 | 3,225.5 | — | — | 3,389.2 | 5.45% | -5.07% | fast-load |
| Switch 2 NUP | 9 survey | 94,238.6 | — | — | — | 91,243.1 | 3.18% | — | fast-load |
| Xbox 360 Arcade | 10 survey | 1,290.7 | — | — | — | 1,089.5 | 15.59% | — | quick |
| PlayStation 1 CHD → BIN/CUE (manual) | 10 survey | 4,339.2 | — | 2,627.1 | — | 2,479.0 | 42.87% | +5.64% | fast-load |
| MSU-1 audio track | 10 survey | 189.4 | — | — | — | 101.0 | 46.66% | — | quick |
| PlayStation 1 BIN/CUE (from CHD) | 5 pilot | 715.3 | — | 378.9 | — | 360.2 | 49.65% | +4.95% | standard |
| Mega Drive / Genesis | 3 pilot | 0.869 | — | — | — | 0.360 | 58.57% | — | standard |
| Master System | 3 pilot | 0.141 | — | — | — | 0.029 | 79.09% | — | standard |
| Game Gear | 3 pilot | 0.203 | — | — | — | 0.066 | 67.62% | — | standard |
| Saturn data ISO | 3 pilot | 4.32 | — | — | — | 1.12 | 74.16% | — | fast-load |
| Dreamcast CDI | 3 pilot | 45.0 | — | — | — | 18.4 | 59.19% | — | fast-load |
| PlayStation 2 data ISO | 3 pilot | 155.4 | — | — | — | 67.1 | 56.81% | — | fast-load |
| PSP homebrew PBP | 3 pilot | 3.23 | — | — | — | 0.890 | 72.45% | — | standard |
| PC Engine | 3 pilot | 1.13 | — | — | — | 0.179 | 84.13% | — | standard |
| Neo Geo P1 chip | 3 pilot | 1.62 | — | — | — | 0.016 | 99.04% | — | standard |
| Atari 2600 | 3 pilot | 0.043 | — | — | — | 0.007 | 84.32% | — | standard |
| Atari 5200 | 3 pilot | 0.078 | — | — | — | 0.019 | 75.81% | — | standard |
| Atari 7800 | 3 pilot | 0.071 | — | — | — | 0.010 | 85.81% | — | standard |
| Atari Lynx | 3 pilot | 0.493 | — | — | — | 0.197 | 60.12% | — | standard |
| Atari Jaguar | 3 pilot | 6.00 | — | — | — | 1.47 | 75.50% | — | standard |

## Current native TPAK survey

These are **independent TPAK 0.6.0-alpha.1 archives** made from full files. Each `pack` verified its archive; the runner then unpacked it and checked every restored SHA-256. Results use the supplied file size as the baseline, including NSZ, CSO and CHD where those are the supplied formats. The runner supplied each CSO directly to `pack`; its default `auto` profile expanded the file to XISO internally. TPAK restores NSP from NSZ and XISO from Stellar CSO. The PlayStation CHDs were manually extracted to BIN/CUE before packing and are a comparison experiment, not an automatic TaterPak input transform.

Mean is the arithmetic average of each game’s saving percentage. Weighted is `1 − sum(TPAK bytes) / sum(source bytes)` for the selected games. Negative savings and games that grew are included. These small samples describe the tested size range; they are not precise averages for every game in a system’s library. All amounts below are MiB (1,048,576 bytes).

| Supplied input | Tested / eligible | Source MiB | TPAK MiB | Mean saved | Median | Weighted saved | Grew | Mode |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| NES / Famicom | 10 / 1394 | 2.38 | 0.779 | 64.52% | 66.80% | 67.31% | 0 | standard |
| Game & Watch | 10 / 12 | 0.031 | 0.024 | 16.06% | 30.24% | 22.45% | 4 | standard |
| Game Boy | 10 / 1052 | 2.12 | 0.922 | 52.38% | 52.35% | 56.63% | 0 | standard |
| Game Boy Color | 10 / 928 | 15.0 | 3.12 | 78.12% | 79.27% | 79.18% | 0 | standard |
| SNES / Super Famicom | 10 / 1747 | 14.2 | 7.81 | 50.20% | 50.84% | 45.20% | 0 | standard |
| Virtual Boy | 10 / 22 | 11.0 | 2.20 | 78.17% | 79.25% | 80.02% | 0 | standard |
| Game Boy Advance | 10 / 1543 | 72.0 | 27.3 | 62.99% | 64.53% | 62.11% | 0 | standard |
| Nintendo 64 | 10 / 391 | 160.0 | 118.9 | 27.47% | 22.96% | 25.67% | 0 | standard |
| Nintendo 64DD | 7 / 7 | 433.5 | 95.3 | 78.01% | 77.54% | 78.01% | 0 | standard |
| DS / DSi | 10 / 645 | 408.3 | 158.2 | 58.74% | 62.49% | 61.27% | 0 | quick |
| 3DS | 10 / 148 | 1,898.4 | 1,066.2 | 35.77% | 35.10% | 43.84% | 0 | quick |
| GameCube NKit | 10 / 310 | 6,237.8 | 4,787.4 | 25.29% | 25.55% | 23.25% | 0 | fast-load |
| Wii WBFS | 10 / 17 | 4,615.2 | 3,807.3 | 13.98% | 1.03% | 17.50% | 0 | quick |
| 3DO ISO | 10 / 508 | 4,392.5 | 2,670.1 | 41.09% | 41.59% | 39.21% | 0 | fast-load |
| Xbox Stellar CSO → XISO | 10 / 23 | 6,084.3 | 4,969.4 | 17.06% | 16.89% | 18.32% | 0 | fast-load |
| Switch NSP | 10 / 24 | 4,450.4 | 3,272.0 | 25.36% | 22.93% | 26.48% | 0 | quick |
| Switch NSZ → NSP | 10 / 24 | 3,225.5 | 3,389.2 | -3.43% | -2.34% | -5.07% | 10 | fast-load |
| Switch 2 NUP | 9 / 9 | 94,238.6 | 91,243.1 | 3.31% | 3.29% | 3.18% | 0 | fast-load |
| Xbox 360 Arcade | 10 / 30 | 1,290.7 | 1,089.5 | 23.12% | 18.36% | 15.59% | 0 | quick |
| PlayStation 1 CHD → BIN/CUE (manual) | 10 / 1678 | 2,627.1 | 2,479.0 | 4.59% | 0.88% | 5.64% | 4 | fast-load |
| MSU-1 audio track | 10 / 982 | 189.4 | 101.0 | 48.82% | 46.63% | 46.66% | 0 | quick |

The Wii mean and weighted total include Wii Fit, whose verified WBFS shrank by 98.04%. Four 1 MiB spot checks between 10% and 75% of that supplied file contained only zero bytes. The other nine Wii files saved 0.87% by total bytes. The outlier remains in the fixed ten-game result above.

The sample plan selected one file from each equal-count size stratum with a fixed hash seed, before compression results were known. The [plan](NativeSavingsPlan.csv) records each path, eligible count and size cap. Large-file caps are 1 GiB for GameCube, Wii, 3DO, Xbox and Switch, 512 MiB for 3DS, Xbox 360 and PlayStation CHD, 256 MiB for DS, and 16 GiB for Switch 2. These limits exclude larger games from the reported averages. The source library includes hacks, translations and other non-retail files. All seven available 64DD images were used. The MSU-1 row uses one audio track from each of ten different folders; it is a track average, not a complete-game average. Standard mode uses the default 32-input neural model. Quick mode retains neural trials on compressible blocks. Fast-load uses the same TPAK archive format but skips neural codecs. Source files remained on the NAS; large inputs were copied to private local scratch and removed after verification. A separate [full-size NUP mode comparison](NupSpeed.md) measures standard, quick and fast-load on the same two Switch 2 files, including pack and unpack time.

[Native per-game bytes](NativeSavings.csv) · [DS/3DS quick per-game bytes](NativeSavingsQuick.csv) · [Fast-load per-game bytes](NativeSavingsFast.csv) · [NSZ same-game bytes](NativeNszComparisons.csv) · [Reproducible runner](native_savings.py) · [NSZ comparison runner](compare_nsz.py) · [Report generator](report_native_savings.py)

### Additional verified full-file samples

These are independent archives made with the current native TPAK. Each archive was verified and unpacked, and every restored SHA-256 was compared with the file provided to pack. The 14 homebrew/demo systems use the three fixed Internet Archive samples from [ArchiveProfiles.md](ArchiveProfiles.md), including one reserved title per system. Saturn, Dreamcast and PS2 use fast-load; the others use standard. The five PS1 BIN/CUE pairs were extracted from fixed CHDs before packing with standard mode. Their source column measures the extracted BIN/CUE bytes. These small, purpose-selected sets are real whole-file measurements but are not population estimates for the systems.

| Tested input | Files | Source MiB | TPAK MiB | Mean saved | Median | Weighted saved | Grew | Mode |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PlayStation 1 BIN/CUE (from CHD) | 5 | 715.3 | 360.2 | 69.81% | 75.53% | 49.65% | 0 | standard |
| Mega Drive / Genesis | 3 | 0.869 | 0.360 | 70.44% | 86.87% | 58.57% | 0 | standard |
| Master System | 3 | 0.141 | 0.029 | 79.91% | 80.36% | 79.09% | 0 | standard |
| Game Gear | 3 | 0.203 | 0.066 | 71.13% | 65.17% | 67.62% | 0 | standard |
| Saturn data ISO | 3 | 4.32 | 1.12 | 74.47% | 76.75% | 74.16% | 0 | fast-load |
| Dreamcast CDI | 3 | 45.0 | 18.4 | 73.73% | 75.62% | 59.19% | 0 | fast-load |
| PlayStation 2 data ISO | 3 | 155.4 | 67.1 | 61.71% | 47.77% | 56.81% | 0 | fast-load |
| PSP homebrew PBP | 3 | 3.23 | 0.890 | 69.87% | 72.76% | 72.45% | 0 | standard |
| PC Engine | 3 | 1.13 | 0.179 | 86.29% | 92.77% | 84.13% | 0 | standard |
| Neo Geo P1 chip | 3 | 1.62 | 0.016 | 98.31% | 98.99% | 99.04% | 0 | standard |
| Atari 2600 | 3 | 0.043 | 0.007 | 74.98% | 73.30% | 84.32% | 0 | standard |
| Atari 5200 | 3 | 0.078 | 0.019 | 76.31% | 76.07% | 75.81% | 0 | standard |
| Atari 7800 | 3 | 0.071 | 0.010 | 86.40% | 88.17% | 85.81% | 0 | standard |
| Atari Lynx | 3 | 0.493 | 0.197 | 56.03% | 67.64% | 60.12% | 0 | standard |
| Atari Jaguar | 3 | 6.00 | 1.47 | 75.50% | 78.73% | 75.50% | 0 | standard |

The five source CHDs total 378.9 MiB. Their TPAKs total 360.2 MiB, 4.95% smaller than the CHDs; the restored files are BIN/CUE pairs.

A separate full-file [Ridge Racer timing](RidgeRacerSpeed.json) unpacked its 445.5 MiB BIN/CUE pair from the standard TPAK in 5.1 seconds using eight threads, including archive verification and file publication.

[Pilot per-file results, standard](NativePilotSavings.csv) · [pilot per-file results, fast-load](NativePilotSavingsFast.csv) · [PS1 per-disc results](NativePilotPS1.csv) · [PS1 fixed plan](NativePilotPS1Plan.csv) · [reproducible pilot runner](pilot_savings.py)

### Supplied compressed formats

The restored size is the NSP, XISO or BIN/CUE content inside TPAK. Savings compare archive size with the supplied NSZ, CSO or CHD size; expansion itself is never counted as a saving.

| Supplied input | Files | Supplied MiB | Restored MiB | TPAK MiB | Saved versus supplied |
| --- | ---: | ---: | ---: | ---: | ---: |
| Switch NSZ | 10 | 3,225.5 | 3,584.6 | 3,389.2 | -5.07% |
| Xbox Stellar CSO | 10 | 6,084.3 | 7,043.6 | 4,969.4 | 18.32% |
| PlayStation 1 CHD | 10 | 2,627.1 | 4,339.2 | 2,479.0 | 5.64% |

### NSP versus NSZ on the same games

The ten selected NSPs were also compressed with NSZ 4.6.1 at its default level 18 using `-K -V` to retain reconstruction metadata and verify output. TPAK used Switch decryption with user-provided keys and quick mode. The percentages are weighted by the same ten original NSPs.

| Format | Total MiB | Saved versus NSP |
| --- | ---: | ---: |
| NSP | 4,450.4 | — |
| NSZ | 3,334.1 | 25.08% |
| TPAK | 3,272.0 | 26.48% |

Across these ten games, TPAK is 1.86% smaller than the NSZ total. Individual results, including any games where NSZ wins, are in the linked CSV files.

### Quick versus fast-load on matched games

These smaller matched subsets isolate the codec-mode difference on the same supplied files. They are checks, not a second system-wide average.

| Input | Matched files | Fast-load MiB | Quick MiB | Quick gain |
| --- | ---: | ---: | ---: | ---: |
| GameCube NKit | 1 | 131.2 | 117.7 | 10.26% |
| 3DO ISO | 2 | 154.9 | 108.8 | 29.78% |
| Xbox Stellar CSO | 1 | 212.6 | 203.1 | 4.47% |
| Switch NSZ | 7 | 797.9 | 777.8 | 2.51% |
| PlayStation 1 CHD | 2 | 156.3 | 127.4 | 18.44% |

Quick gain compares archive bytes on the matched files; a negative value means quick produced a larger TPAK.

The older temporary-pack figures below and revision 2 native [performance results](Performance.md#space-saved-by-system) remain historical measurements. They are not pooled with this survey.
<!-- native-savings:end -->

The [Internet Archive homebrew and demo benchmark](ArchiveProfiles.md) adds separate and collection results for 14 more profiles. Its inputs are separate from this survey.

**In the historical survey below, use the Single column to budget for one file per game.** Collection shows the best verified pack tested on the same inputs. Extra is the additional space saved by grouping those packs, in bytes. A collection can look identical in MiB while still saving a few bytes of index overhead.

**The strongest case for a collection was related games.** Grouping saved 19.26 MiB on the ten N64 games and 6.40 MiB on the three GameCube images. On the complete Virtual Boy and 64DD sets, the extra saving was under 400 bytes per set with the methods tested.

[Exact byte counts and percentages](Savings.csv) · [Supported inputs and CSV commands](Profiles.md) · [Earlier collection tests](Collections.md)

The historical survey below predates the repeated-sector encoder and revision 5 Switch decryption. Its Switch NSP row measures opaque encrypted inputs; it is not an estimate for NSP/NSZ/XCI/XCZ packed with keys. See the [follow-up disc tests](#repeated-disc-sectors) for later 3DO, PS1, Wii and Xbox results and the [GameCube tests](#native-gamecube-padding) for generated padding.

## Whole files

Sizes are MiB (1,048,576 bytes). Savings are relative to the original total, weighted by input size rather than averaged across games. Single is the sum of all independent packs, including their individual headers. All sizes include names, indexes, checksums and any dictionary. Negative savings mean the pack grew. Results use the default 32-input predictor.

| System | Units | Original | Single | Saved | Collection | Saved | Extra bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| NES / Famicom | 10 | 1.98 | 0.833 | 58.00% | 0.833 | 58.01% | 144 |
| Game & Watch | 12 | 0.038 | 0.027 | 30.45% | 0.026 | 30.88% | 176 |
| Game Boy | 12 | 2.56 | 0.975 | 61.96% | 0.975 | 61.97% | 176 |
| Game Boy Color | 12 | 24.00 | 5.63 | 76.54% | 5.63 | 76.54% | 186 |
| SNES / Super Famicom | 12 | 16.50 | 7.64 | 53.72% | 7.64 | 53.72% | 176 |
| Virtual Boy | 22 | 23.50 | 5.40 | 77.00% | 5.40 | 77.01% | 336 |
| Game Boy Advance | 12 | 80.00 | 29.46 | 63.17% | 29.46 | 63.17% | 206 |
| Nintendo 64 | 10 | 188.00 | 134.63 | 28.39% | 115.37 | 38.63% | 20,196,267 |
| Nintendo 64DD | 7 | 433.47 | 95.32 | 78.01% | 95.32 | 78.01% | 366 |
| DS / DSi | 11 | 96.20 | 57.44 | 40.29% | 57.21 | 40.53% | 240,599 |
| 3DS | 5 | 32.75 | 26.19 | 20.03% | 26.19 | 20.03% | 64 |
| GameCube | 3 | 93.06 | 58.12 | 37.55% | 51.73 | 44.42% | 6,705,650 |
| Wii | 3 | 122.00 | 109.79 | 10.01% | 109.79 | 10.01% | 52 |
| 3DO | 4 | 115.62 | 36.90 | 68.09% | 36.90 | 68.09% | 172 |
| PlayStation 1 | 5 | 715.33 | 362.52 | 49.32% | 362.52 | 49.32% | 91 |
| Xbox (Stellar CSO) | 2 | 469.16 | 368.00 | 21.56% | 368.00 | 21.56% | 16 |
| Xbox 360 Arcade | 3 | 72.74 | 40.66 | 44.09% | 40.66 | 44.09% | 32 |
| Switch NSP | 2 | 102.46 | 102.38 | 0.0861% | 102.38 | 0.0861% | 16 |
| Switch 2 NUP ¹ | 2 | 14,794.55 | 14,532.89 | 1.77% | 14,532.89 | 1.77% | 16 |
| MSU-1 audio | 5 | 5.24 | 2.43 | 53.61% | 2.43 | 53.61% | 64 |

¹ NUP uses quick mode. The first Zstandard pass can skip generic neural coding on incompressible blocks. These large package measurements used a temporary batch driver with the same pack layout and block candidates to limit memory. The full collection was decoded and compared byte for byte with both staged sources. To verify the two independent packs, the driver reopened each one and matched its block streams in order, filenames, sizes and CRCs against the verified collection. The generic baseline uses the same index plus the original generic stream lengths.

A later [file-order probe](NupFileAware.md) tested a reversible rearrangement of raw NUP extents on five selected blob windows. It did not improve compression overall or change the whole-file results above.

One unit is a file except for PlayStation, where each unit is a BIN plus CUE. The 3DO test covers data ISOs without separate audio. MSU-1 counts audio tracks individually. The numbers describe the selected files, including small titles and some non-retail images. They are unsuitable for predicting the size of the entire library.

## What the profiles added

Both columns use 512 KiB blocks and identical indexes. For Xbox both columns measure the expanded XISOs, so this comparison isolates the predictor from the effect of expanding a CSO. **Profile gain** isolates the extra reduction over generic compression before dictionaries. A zero means generic compression won or tied on every block. The last column gives the method selected when sharing was enabled. “Blocks only” means sharing was off. The CSV includes individual dictionary trial sizes where available. A blank trial size means no recorded candidate, including Game & Watch where neither dictionary found common phrases.

| System | Files found | Generic bytes | Profiled bytes | Profile gain | Gain % | Collection method |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| NES / Famicom | 1,394 | 932,676 | 873,803 | 58,873 | 6.31% | blocks |
| Game & Watch | 12 | 28,156 | 27,779 | 377 | 1.34% | blocks |
| Game Boy | 1,052 | 1,033,134 | 1,021,882 | 11,252 | 1.09% | blocks |
| Game Boy Color | 928 | 5,972,584 | 5,902,723 | 69,861 | 1.17% | blocks |
| SNES / Super Famicom | 1,747 | 8,075,595 | 8,007,596 | 67,999 | 0.84% | blocks |
| Virtual Boy | 22 | 5,765,545 | 5,666,227 | 99,318 | 1.72% | blocks |
| Game Boy Advance | 1,544 | 31,335,047 | 30,892,871 | 442,176 | 1.41% | blocks |
| Nintendo 64 | 391 | 142,700,155 | 141,167,565 | 1,532,590 | 1.07% | short phrases |
| Nintendo 64DD | 7 | 102,430,149 | 99,953,636 | 2,476,513 | 2.42% | blocks only |
| DS / DSi | 4,880 | 60,739,076 | 60,231,505 | 507,571 | 0.84% | long phrases |
| 3DS | 250 | 27,838,063 | 27,459,686 | 378,377 | 1.36% | blocks only |
| GameCube | 712 | 61,407,725 | 60,943,770 | 463,955 | 0.76% | short phrases |
| Wii | 49 | 115,120,265 | 115,118,446 | 1,819 | 0.0016% | blocks only |
| 3DO | 1,137 | 39,641,158 | 38,691,363 | 949,795 | 2.40% | blocks only |
| PlayStation 1 | 1,722 | 431,898,063 | 380,124,600 | 51,773,463 | 11.99% | blocks only |
| Xbox (Stellar CSO) | 104 | 387,157,609 | 385,876,155 | 1,281,454 | 0.33% | blocks only |
| Xbox 360 Arcade | 51 | 42,925,422 | 42,640,061 | 285,361 | 0.66% | blocks only |
| Switch NSP | 102 | 107,349,808 | 107,349,807 | 1 | &lt;0.0001% | blocks only |
| Switch 2 NUP ¹ | 18 | 15,238,835,860 | 15,238,835,719 | 141 | &lt;0.0001% | blocks only |
| MSU-1 audio | 1,109 | 3,310,416 | 2,548,619 | 761,797 | 23.01% | blocks only |

Files found counts visible candidates by layout or directory, before header validation. The SNES count covers top-level SFCs, Switch NSP counts base files, Xbox 360 counts Arcade packages, and PS1 counts source CHDs. The 3DO count includes alternate copies and small padding ISOs. These counts include different editions and may count multiple files for the same game.

## Repeated disc sectors

The [native sector encoder](Profiles.md#repeated-disc-sectors) tries a second layout for each eligible image. These tests compare the same inputs with the same 32-input model and console predictors, first without sector maps and then with automatic selection. Both runs used standard mode and fixed blocks. The original survey and its CSV remain unchanged.

Sizes are MiB. Previous and Current are sums of standalone packs. The new saving counts bytes removed from those packs by this change alone. Saved compares Current with the supplied files. Extra counts bytes saved by grouping the current packs. [Exact per-game and collection measurements](DiscSectors.csv) include the baseline for each group.

| Input | Games | Supplied | Previous | Current | New saving, bytes | Saved | Collection | Extra bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3DO ISO | 4 | 115.62 | 36.90 | 31.97 | 5,173,310 | 72.35% | 31.97 | 48 |
| PS1 BIN + CUE | 3 | 129.67 | 19.26 | 17.66 | 1,675,262 | 86.38% | 17.66 | 32 |
| Wii WBFS | 3 | 122.00 | 109.79 | 109.78 | 1,539 | 10.01% | 109.78 | 32 |
| Xbox Stellar CSO | 2 | 469.16 | 368.00 | 365.43 | 2,698,258 | 22.11% | 365.43 | 16 |

Across all 12 games, the separate packs fell from 559,876,755 to 550,328,386 bytes. That saves another **9.11 MiB**. Combining games within each system saved a further 128 bytes in total. The benchmark verified all single and grouped restores byte for byte. These samples were chosen for manageable file sizes and do not predict savings across a whole library.

The largest individual gains on 3DO and PS1 came from AI Shougi (4,391,396 bytes) and Batman Forever (1,642,339 bytes). Wii Play and the Wii Backup disc together saved about 1.5 KiB. Super Mario All-Stars kept its existing layout. For similar WBFS files, `--no-sector-map` saves the extra coding work.

The PS1 inputs came from verified temporary CHD copies using MAME chdman 0.289. The measurements count each raw BIN and its CUE together. The Xbox inputs were Stellar CSOs. Both runs verified the expanded XISOs, and savings use the supplied CSO sizes. The 3DO and Wii trials restored the supplied ISO and WBFS files byte for byte. No CHD or CSO container reconstruction is included.

For an additional raw Wii detection check, TaterPak correctly identified and restored three 2 MiB samples starting at the Wii disc header inside the WBFS files. The collection had no full raw Wii ISOs for a size comparison. These samples are excluded from the table.

## Native GameCube padding

**Supply raw GameCube ISOs directly.** TaterCrunch [records padding it can reproduce](Profiles.md#gamecube) before applying the block codecs. Existing NKit images keep their original layout. These extra tests used the default 32-input model without `--quick` or shared phrases. They are separate from the survey above.

### Whole discs

Sizes are MiB. The middle column includes the reconstruction map. Savings compare the final single-game pack with the supplied file. Both raw images are modified editions selected for different kinds of padding. All three packs restored byte for byte. The [GameCube CSV](GameCube.csv) contains exact sizes for the three files, the mixed collection and the two samples.

| Input | Original | After padding step | Single pack | Saved |
| --- | ---: | ---: | ---: | ---: |
| Pokémon Colosseum – Restoration (Localized Title), raw ISO | 1,392.34 | 626.31 | 488.71 | 64.90% |
| Luigi’s Mansion – Mario’s Mansion, raw ISO | 1,392.34 | 184.75 | 125.29 | 91.00% |
| Animal Crossing (USA), existing NKit | 26.30 | 26.30 | 13.57 | 48.38% |

The mixed collection of Luigi’s Mansion and Animal Crossing used **145,609,441 bytes**, just 16 bytes less than the two standalone packs. The original two files totaled 1,487,552,512 bytes. The raw ISO and compact NKit file both restored exactly. Pokémon Colosseum ran separately.

### What the padding step added

For a controlled comparison, the same GameCube predictor packed the first 64 MiB of each raw disc twice. Only the padding step changed. The sizes below include all temporary pack metadata. Both runs restored identical bytes.

| First 64 MiB | Previous pack, bytes | With padding detection, bytes | Extra bytes saved |
| --- | ---: | ---: | ---: |
| Pokémon Colosseum | 63,603,280 | 829,757 | 62,773,523 |
| Luigi’s Mansion | 1,324,001 | 1,323,046 | 955 |

Generated filler dominated the Pokémon sample. The Luigi’s Mansion sample contained mostly zeros, which the existing block compressor already stored cheaply. The reduction before block compression can therefore be much larger than the extra saving in the final pack. These sample results do not estimate the extra saving across an entire disc.

## GameCube NKit versus full ISO

**Historical comparison.** These runs took place before TaterCrunch supported native GameCube padding. The full ISO column measures the older encoder. See the [current results](#native-gamecube-padding) for the new behavior.

**Keep the `.nkit.iso` image as the input.** Of 712 ISO files scanned, 684 had the GameCube disc signature and an `NKIT v01` header. The other 28 lacked the NKit marker. [NKit’s format guide](https://wiki.gbatemp.net/wiki/NKit/NKitFormat) explains how the format removes gaps and padding between files. Expanding the disc regenerates that padding. These files differ from the Xbox CSOs that store individually compressed sectors.

This comparison used the same three games as the survey, with a separate temporary pack per game. Sizes are MiB. Both routes used the GameCube profile, 32 inputs and `--quick`. Each full ISO was restored from its corresponding NKit image using [nkit2iso v0.1.0](https://pkg.go.dev/github.com/DonMikone/nkit2iso@v0.1.0). Its size and CRC32 matched the values in the NKit header. Every TaterPak result restored the supplied input byte for byte.

| Game | NKit | Pack from NKit | Full ISO | Pack from full ISO |
| --- | ---: | ---: | ---: | ---: |
| Animal Crossing (USA) | 26.30 | 13.57 | 1,392.34 | 1,379.67 |
| Doubutsu no Mori e+ (Japan) (v1.01) | 29.08 | 14.40 | 1,392.34 | 1,377.50 |
| Road Trip - The Arcade Edition (USA) | 37.69 | 30.54 | 1,392.34 | 1,385.27 |
| Total | 93.06 | 58.51 | 4,177.03 | 4,142.44 |

The three independent NKit packs totaled 61,350,937 bytes. The three packs from full ISOs totaled 4,343,661,563 bytes, **70.8 times as large**. These are additional trials and leave the standard-mode survey totals unchanged. Packing the NKit file preserves that compact file on extraction.

The default model was also tested on 128 distinct 512 KiB blocks starting halfway through each full ISO. None of these blocks overlapped a file listed in the restored disc’s filesystem. These blocks alone took about 63.64 MiB per game in encoded payload, before indexes. TaterPak codes each distinct block independently. Even this subset exceeded the 58.12 MiB needed for all three complete NKit files in standard mode. The full ISO totals above are quick-mode measurements.

## Xbox CSO versus XISO

The [Xbox profile](Profiles.md#original-xbox) expands a recognized Stellar CSO to a temporary XISO, then packs and verifies the **.iso** member. The starting CSOs totaled 491,947,008 bytes (469.16 MiB). Their expanded images totaled 615,186,432 bytes (586.69 MiB). The whole-file table counts savings against the CSOs, so the temporary expansion never counts as a saving.

These are independent packs at 32 inputs, in bytes. Each column uses the same two games. Only the last column is included in the original survey. It is the baseline for the [sector comparison](#repeated-disc-sectors).

| Game | Direct CSO pack | Generic XISO pack | Xbox XISO pack |
| --- | ---: | ---: | ---: |
| Metal Slug 3 (USA-JPN) | 217,054,070 | 213,252,867 | 213,114,897 |
| Xbox Live Arcade (GLO) | 186,139,786 | 173,904,758 | 172,761,274 |
| **Total** | **403,193,856** | **387,157,625** | **385,876,171** |

Expanding first saved 16,036,231 bytes (15.29 MiB) with generic XISO compression. Xbox prediction then saved another 1,281,454 bytes (1.22 MiB). Combined, the new route saved 16.52 MiB (4.30%) compared with the direct CSO packs. The original direct CSO measurement remains available through `--profile cso`.

[Stellar CSO](https://github.com/MakeMHz/stellar-cso/blob/e1d1f4a51e9427bb9be3775740cbbaf583fb8023/ciso.py) tries LZ4 independently on 2,048-byte sectors and stores sectors unchanged when the gain is too small. The indexes showed 105,192 of 129,184 sectors stored unchanged in Metal Slug 3 and 63,855 of 171,200 in Xbox Live Arcade. That leaves room for a compressor working across much larger blocks.

All 104 candidates passed the header, index-end and volume-descriptor checks. Two received full expansion, compression and restore tests. Both expanded images matched an independent reader byte for byte. In an earlier check, the Stellar encoder with Python 3.11 and python-lz4 4.3.3 regenerated the exact original CSOs from those two XISOs. Re-encoding is optional and outside the TaterPak restore process. The additional CSO slices below are historical tests of the container bytes.

## How to interpret grouping

- The fixed-block format saves 16 bytes per additional file from the shared header and file count. Larger gains require common data. For example, the 22 Virtual Boy images saved 336 bytes by sharing that overhead.
- The 11 DS / DSi files saved 160 bytes from fixed-block grouping. A dictionary with longer phrases saved another 240,439 bytes. The two phrase length ranges are the standard `--share` trials.
- The three GameCube images included Animal Crossing, Doubutsu no Mori e+ and Road Trip. Short phrases improved the fixed pack by 6,705,618 bytes. This sample includes related editions, so the gain may be lower on unrelated discs.
- The [N64 comparison](Profiles.md#shared-data) included related games. Short shared phrases reduced the 141,167,565-byte fixed pack to 120,971,546 bytes. Dictionaries compete with the original pack because removing repeated passages can disturb useful structure.
- An [earlier five-file NSP experiment](Switch-NSP.md) used a different block layout. It measured 2,660,628,579 original bytes, 2,660,643,089 bytes separately and 1,549,717,932 bytes together. Two related packages explain almost all of that 41.75% group saving. Those files are outside the table. Those historical Switch tests operated on opaque file bytes.
- The [earlier full Famicom run](Results.md) used a separate collection format and 64 inputs. Its result of 98.69 MiB for 1,394 games is separate from the 10-game comparison above.

## Sampling and verification

The read-only inventory covered 4,096 directories. It skipped hidden items and symlinks. There were no directory read errors. The new whole-file trials used 124 images or packages and five audio tracks. The NES, N64 and PS1 rows come from the [previous profile trials](Profiles.md#results-on-complete-files). For PS1, the baseline is the extracted BIN and CUE data. The original CHDs occupied 397,355,592 bytes.

All available Game & Watch, Virtual Boy and 64DD images were included. The smaller cartridge groups used sorted paths with a fixed random seed of 113. DS also sampled DSiWare. The complete DS row includes sampled images up to 32 MiB. For larger systems the survey favored the smallest eligible files to keep testing manageable. The 3DO set excludes headerless padding. One NSP without the expected header was excluded from the Switch row. Launchers, retail package fragments, artwork, saves and patches were excluded. Files that fail detection still have generic compression available.

Each new row compares actual temporary packs. Generic and specialized block encodings were reused across trials. Each distinct stream was decoded, and every restored member was checked for length, CRC and byte equality. The originals were left in place. TaterPak remains a benchmark and removes its temporary archives.

## Additional samples of larger files

These are **partial-file tests**. Each sample joins the first, middle and final 512 KiB blocks, including the last partial block, from each selected source. Selection uses the full source header. The sample is then packed as a short file. All these rows use standard mode with no dictionaries. These bytes and ratios describe the slices alone. They do not enter the whole-file results. A header or padding block can dominate a slice. The NUP probes can overlap the whole-file selections.

| System | Sources | Sample MiB | Single MiB | Group MiB | Group saved | Extra bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DS / DSi | 4 | 5.35 | 2.83 | 2.83 | 47.02% | 48 |
| 3DS | 11 | 13.14 | 10.15 | 10.15 | 22.76% | 160 |
| GameCube | 12 | 15.51 | 6.94 | 6.94 | 55.29% | 176 |
| Wii | 10 | 14.70 | 9.02 | 9.02 | 38.63% | 144 |
| 3DO | 9 | 10.93 | 4.18 | 4.18 | 61.74% | 188 |
| Xbox CSO | 12 | 15.45 | 7.66 | 7.66 | 50.42% | 176 |
| Xbox 360 Arcade | 7 | 8.96 | 6.02 | 6.02 | 32.90% | 96 |
| Switch NSP | 8 | 10.02 | 9.88 | 9.88 | 1.43% | 112 |
| Switch 2 NUP | 12 | 14.11 | 11.81 | 11.81 | 16.28% | 176 |

## Repeat with another set

```sh
./taterpak --report run.csv "one.gb" "two.gb" "other.sfc"
./taterpak --share --report shared.csv "first.z64" "second.z64"
```

Use a fresh CSV path on each run. The command groups inputs by their detected profile. Include only the files to be measured. Use small batches, especially on multi-gigabyte images. The CLI keeps data in memory. The [profile guide](Profiles.md#measure-savings-by-system) explains each column.
