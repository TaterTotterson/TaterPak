# TaterPak Switch NSP benchmark

**Five complete files took 2.478 GiB as supplied and 1.443 GiB in one experimental pack.** Almost the entire 41.75% saving came from blocks shared by the two Pikmin packages. The other three titles gained just 32 bytes from sharing one archive instead of three.

## Sample and results

The source directory contained 102 top-level NSP files totaling 392.08 GiB. This test deliberately selected three unrelated titles and two large packages with the same title ID in their filenames. All five files stayed in their original form. The sample cannot predict the savings for the whole library.

Each row includes the archive header, names, file sizes, checksums, and block index. The encoder kept each block in its original form whenever the 32-input TaterCrunch stream would have been at least as large.

| Files | Input bytes | Packed bytes | Change from input |
| --- | ---: | ---: | ---: |
| Kirby Fighters 2 | 50,331,648 | 50,294,534 | 37,114 smaller |
| Tetris 99 | 154,510,602 | 154,480,513 | 30,089 smaller |
| Pokémon Quest | 232,735,497 | 232,714,280 | 21,217 smaller |
| Pikmin 2 | 1,111,509,264 | 1,111,576,270 | 67,006 larger |
| Pikmin 1+2 | 1,111,541,568 | 1,111,577,492 | 35,924 larger |
| **Five separate packs, total** | **2,660,628,579** | **2,660,643,089** | **14,510 larger** |
| First three together | 437,577,747 | 437,489,295 | 0.020% smaller |
| Pikmin pair together | 2,223,050,832 | 1,112,228,653 | 49.97% smaller |
| **All five together** | **2,660,628,579** | **1,549,717,932** | **41.75% smaller** |

The two Pikmin files have different lengths and checksums. They shared 6,646 identical blocks totaling 1,110,925,093 bytes. The combined pack preserved each file's unique data and original name. The other three files shared no whole blocks at these boundaries.

## Where the bytes went

| Component | Bytes |
| --- | ---: |
| Five input files | 2,660,628,579 |
| Identical bytes stored only once | −1,110,925,093 |
| Savings on the nine blocks that compressed well | −257,462 |
| Header and index | +271,908 |
| **Final archive** | **1,549,717,932** |

## Checks on the result

- Forcing neural compression on every block made the five separate archives **0.56% larger** than the inputs. A continuous single-stream test of Kirby Fighters 2 also grew by 0.44%, including its header and index.
- As an independent check, five separate Zstandard level 3 streams saved only 133,234 bytes in total (0.005%), before adding any archive index.
- The reader reopened the five standalone archives and all three grouped archives. It extracted files from each group in reverse order, checking each CRC32 and comparing the complete result byte for byte against the staged input.
- A separate fast test tried Zstandard level 1 on each distinct block and ran TaterCrunch only where Zstandard reduced the size. The check selected 9 of 9,331 blocks, covering 1,404,365 bytes. The resulting five-file archive matched the exhaustive version byte for byte and all five extracts passed. This shortcut can miss useful blocks on other datasets.
- On this Mac, the quick pass read the local copies, found duplicates, tested blocks and wrote the five-file archive in 6.48 seconds. The exhaustive run took 297 seconds to read, split and encode every distinct block before final archive assembly. Both figures exclude NAS transfer and verification. System load varied between runs, so these timings are indicative.

## Method and limits

This was a temporary large-file experiment using [TaterCrunch](predictor.hpp) on a local Apple M3 Ultra. The existing NES benchmark and CLI were unchanged. The experiment used 64-bit file offsets and file sizes. It split each input at content-dependent boundaries with a 32 KiB minimum except at the end of a file and a 512 KiB maximum. A rolling hash selected boundaries, and full byte comparisons confirmed matches. Two matching blocks could point to the same stored payload.

The predictor started fresh on each block with generic table prediction enabled. The test disabled NES-specific features and used exact block sharing in place of the Famicom benchmark's shared model, short dictionary phrases and edits. Each distinct block was compressed once and its measured stream reused in the relevant trials. All 9,331 neural streams were decoded and checked, including those rejected for growing the input.

## Recommendation

Check for shared blocks first and skip neural work on data unlikely to shrink. When the final archive would be larger than the source, keep the original file. Test the quick check on other kinds of data before making it the default.
