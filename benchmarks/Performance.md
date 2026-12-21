# TaterPak 0.3 performance

Use the default 32-input mode for storage. Choose `pack --fast-load` for games you launch often if the extra space is acceptable. Choose `--threads 1` when memory is tight. These measurements cover a local Apple M3 Ultra with 28 CPU cores, release builds of 0.2.0-alpha.1 and 0.3.0-alpha.1, and files on local storage.

## Small games

The 18 cartridges occupied 905,648 bytes before compression. The default 0.3 build packed them **2.97 times as fast** as 0.2 with the same archive total. Packing includes verification. The times below cover all 18 games, including process startup. Peak RAM is the median peak resident memory of the pack process.

| Build and settings | Pack | Verify | Unpack | Peak RAM | Archive bytes | Saved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.2 default | 5.245 s | 1.742 s | 1.727 s | 27.6 MiB | 264,157 | 70.83% |
| 0.3 default | 1.767 s | 0.606 s | 0.611 s | 80.5 MiB | 264,157 | 70.83% |
| 0.3 one worker | 5.229 s | 1.689 s | 1.731 s | 26.8 MiB | 264,157 | 70.83% |
| 0.3 fast-load | 0.041 s | 0.008 s | 0.011 s | 26.3 MiB | 330,888 | 63.46% |

### Loading one game into an emulator

In the same process, the median `taterpak::load` call took **59.62 ms** with the default archives and **0.076 ms** with fast-load. Those fast-load archives took **25.26% more space**. The call includes opening the archive, validating the index and payload, decoding and verifying the restored bytes in memory. The test excludes emulator startup, rendering, cold storage and network latency.

The [loader benchmark](../tools/measure_load.cpp) first loads each file once to warm the cache. It then performs three timed passes in the same order, with one game in memory at a time. The numbers above are medians of the per-game medians. See [individual measurements](LoadTimes.csv). The API defaults to a combined 64 MiB of restored data. Codec workspace is additional.

## Larger inputs

All times below are seconds. Each pair shows 0.2 followed by 0.3. The last column is the median sampled peak of temporary files under `TMPDIR` when packing, in MiB. Staged output and alternate archive candidates on the destination volume are excluded.

| Input | Pack | Verify | Unpack | Peak pack RAM (MiB) | Pack scratch (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Saturn ISO | 5.523 → 5.700 | 1.180 → 1.224 | 1.184 → 1.220 | 83.7 → 82.7 | 3.83 → 1.47 |
| 6 MiB patterns | 1.774 → 1.758 | 0.873 → 0.844 | 0.866 → 0.871 | 191.9 → 197.1 | 6 → 0 |
| 128 MiB repeated blocks | 1.232 → 0.212 | 0.672 → 0.056 | 0.660 → 0.158 | 72.0 → 8.2 | 128 → 0 |
| 128 MiB random, quick | 0.499 → 0.387 | 0.215 → 0.134 | 0.210 → 0.216 | 34.1 → 26.3 | 256 → 0 |

The Saturn ISO took about 3% longer to pack and unpack. Its archive stayed at 462,642 bytes. Fast-load brought its unpack time to 0.011 s at 652,863 bytes, a 41.1% increase in size. The patterned input changed little. Two workers cut its peak pack RAM to 45.8 MiB and increased pack time to 7.780 s. Repeated blocks benefit from constant-fill encoding and reuse during decoding. The random file grew by 4,497 bytes in both builds and took slightly longer to unpack in 0.3.

Verification now hashes the restored stream directly. Disc reconstruction still uses temporary maps, and preparing a disc or BIN/CUE pair can need extra space. Zero sampled scratch means the monitor saw no file data under `TMPDIR`. It can miss files with short lifetimes. Both `pack` and `unpack` still stage files privately on the output volume.

## Space saved by system

Both 0.3 modes packed and restored the same [42 homebrew and demo files](ArchiveSamples.csv), three per profile. Every unpacked file and every original matched the recorded SHA-256 in both runs. These figures include each independent archive's full index, payload and checksums. Fast-load used 35.91% more space than the default across this set. See the [per-file sizes](NativeModes.csv).

| System | Original bytes | Default bytes | Default saved | Fast-load bytes | Fast-load saved |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mega Drive | 911,736 | 377,412 | 58.61% | 431,602 | 52.66% |
| Master System | 147,456 | 30,550 | 79.28% | 38,584 | 73.83% |
| Game Gear | 212,992 | 68,706 | 67.74% | 82,266 | 61.38% |
| Saturn ISO | 4,528,128 | 822,777 | 81.83% | 1,169,891 | 74.16% |
| Dreamcast CDI | 47,155,045 | 11,874,004 | 74.82% | 19,242,328 | 59.19% |
| PlayStation 2 ISO | 162,938,880 | 53,837,895 | 66.96% | 70,376,971 | 56.81% |
| PSP PBP | 3,386,838 | 932,842 | 72.46% | 1,289,126 | 61.94% |
| PC Engine | 1,180,160 | 186,999 | 84.15% | 247,724 | 79.01% |
| Neo Geo P1 | 1,703,936 | 16,078 | 99.06% | 25,589 | 98.50% |
| Atari 2600 | 45,056 | 6,789 | 84.93% | 8,935 | 80.17% |
| Atari 5200 | 81,920 | 19,527 | 76.16% | 25,199 | 69.24% |
| Atari 7800 | 74,112 | 10,221 | 86.21% | 13,101 | 82.32% |
| Atari Lynx | 517,260 | 206,049 | 60.17% | 234,970 | 54.57% |
| Atari Jaguar | 6,291,456 | 1,540,862 | 75.51% | 1,857,398 | 70.48% |
| **All 42 files** | 229,174,975 | 69,930,711 | 69.49% | 95,043,684 | 58.53% |

This set is weighted toward PS2 and Dreamcast disc images. The Neo Geo files are individual program chips. Results on full retail games may differ. These are native TPKX revision 2 archives. The [older collection experiments](ArchiveProfiles.md) use a different layout.

## Method and reproduction

The [raw CLI measurements](Performance.csv) contain three trials per configuration and one trial for each explicit worker limit. Tables use medians. The [Python runner](../tools/measure.py) records elapsed time, per-process peak resident memory via `wait4` and the sum of logical scratch file sizes sampled every 5 ms. Each trial rechecks input and extracted names and SHA-256 values. It requires Python 3.11 or later on macOS or Linux. Use a folder with visible regular files and no automatic CSO-to-ISO conversions.

| CSV workload | Files |
| --- | --- |
| cart | Three games each for Atari 2600, 5200, 7800, Game Gear, Master System and Famicom |
| disc | Saturn Ring World Demo ISO, 1,933,312 bytes |
| mixed | Twelve 512 KiB blocks. Byte j of block i is `(j * (i + 2) + (j >> 8) + i) & 255`, starting at zero |
| repeat | 256 blocks of 512 KiB. Block i is filled with byte `i % 4` |
| random | 128 successive 1 MiB draws using Python `random.Random(357).randbytes`. Both builds used `--quick` |

From the source directory after building the CLI, supply your own folder of games and two fresh output folders.

```sh
python3 tools/measure.py build/native/taterpak Games
python3 tools/measure.py build/native/taterpak Games --threads 1
python3 tools/measure.py build/native/taterpak Games --fast-load
cmake --build build/native --target measure_load
build/native/taterpak pack Games -o Default
build/native/taterpak pack Games --fast-load -o Fast
build/native/measure_load Default/*.tpak
build/native/measure_load Fast/*.tpak
```

The loader target requires a build with testing enabled. No game data is included in the source or binary packages. The small local tests cannot predict performance for a full library or other machines.
