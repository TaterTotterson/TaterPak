# Switch 2 NUP compression: full-file speed and space

Two complete NUPs from the fixed [savings plan](NativeSavingsPlan.csv) were packed independently with TaterPak 0.6.0-alpha.1 on an Apple M3 Ultra with 28 CPU cores. Each source was copied from the NAS to local scratch once, then tested with fast-load, quick and standard compression. `pack` includes TaterPak's own restore verification. A separate `unpack` restored each full file, and its SHA-256 matched the staged source. All six runs verified. Times exclude the source copy and the independent final SHA calculation. Exact bytes and times are in [FullNupSpeed.csv](FullNupSpeed.csv); the [runner](full_nup_speed.py) reproduces the method.

| Full input | Mode | Workers | Source MiB | TPAK MiB | Saved versus NUP | Pack + verify | Unpack |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Pokopia + Expansion Pass | Fast-load | 8 | 6,981.2 | 6,734.7 | 3.5304% | 50.7 s | 10.4 s |
| Pokopia + Expansion Pass | Quick | 24 | 6,981.2 | 6,746.2 | 3.3665% | 674.0 s | 299.4 s |
| Pokopia + Expansion Pass | Standard | 24 | 6,981.2 | 6,691.1 | 4.1560% | 1,796.5 s | 707.8 s |
| Mario Tennis Fever | Fast-load | 8 | 7,813.3 | 7,786.5 | 0.3440% | 55.0 s | 14.0 s |
| Mario Tennis Fever | Quick | 24 | 7,813.3 | 7,786.7 | 0.3410% | 165.5 s | 50.5 s |
| Mario Tennis Fever | Standard | 24 | 7,813.3 | 7,785.3 | 0.3583% | 1,322.1 s | 69.6 s |

Across these two files, fast-load saved **1.8475%** of source bytes, quick saved **1.7687%**, and standard saved **2.1503%**. Quick produced TPAKs **12,236,450 bytes larger** than fast-load in total, while taking longer to pack and unpack on both games. Standard saved **46,973,127 additional bytes** (44.8 MiB) versus fast-load, but its combined pack and verify time was **3,118.6 seconds** versus **105.6 seconds**. Combined unpack time was **777.3 seconds** versus **24.3 seconds**.

Quick mode can lose to fast-load on NUPs because it skips the high-level Zstandard trial when the initial fast pass cannot beat raw bytes. Fast-load skips neural codecs but still tries high-level Zstandard. Standard tests both and yielded the smallest archive on these two files. The [nine-file NUP savings row](Savings.md#current-native-tpak-survey) uses fast-load and a different sample size; it is not a matched standard-mode survey.

## Why the small probe was misleading

An earlier 128 MiB probe joined four 32 MiB windows from the first NUP, beginning at 0%, 25%, 50% and 75% of the remaining file length, aligned to 512 KiB blocks. On that sample, quick made a smaller archive than fast-load. **The complete first NUP reversed that result**, as did the second complete NUP. Use the full-file results above for these two games.

| Sample mode | Workers | Pack + verify | TPAK bytes |
| --- | ---: | ---: | ---: |
| Fast-load | 8 | 1.25 s | 120,069,977 |
| Quick | 8 | 37.78 s | 117,567,526 |
| Quick repeat | 8 | 36.57 s | 117,567,526 |
| Quick | 12 | 27.94 s | 117,567,526 |
| Quick | 16 | 24.76 s | 117,567,526 |
| Quick | 24 | 20.66 s | 117,567,526 |
| Quick | 32 | 21.13 s | 117,567,526 |

The small probe did show that 24 workers improved quick-mode time on this host without changing its archive size. It did not predict the full NUP's space result. More workers use more memory and can contend with other active packs. Two codec-pruning experiments were discarded: exact early rejection did not improve time, and a 20% Zstandard threshold enlarged the sample archive while failing to beat unmodified quick mode with 24 workers.
