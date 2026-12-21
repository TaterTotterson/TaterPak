# TaterPak Famicom compression results

The [64-input predictor](README.md#64-input-neural-predictor) reduced the Famicom archive from **99.51 MiB to 98.69 MiB**. The complete file measured **103,486,045 bytes**, a **67.03% reduction** from the originals. Doubling the inputs from 32 to 64 saved **852,554 bytes (0.82%)**.

The input consisted of 1,394 distinct top-level NES images totaling 313,857,824 bytes (299.32 MiB). Each image included its header. This test skipped subdirectories and other file types. One MiB is 1,048,576 bytes.

## 64-input predictor

| Archive component | 32 inputs (NRL1) in bytes | 64 inputs (NRL2) in bytes |
| --- | ---: | ---: |
| Game streams including reference lists | 101,592,558 | 100,740,004 |
| Compressed shared dictionary | 2,624,925 | 2,624,925 |
| Starting model | 42,144 | 42,144 |
| Header and index | 78,972 | 78,972 |
| **Total** | **104,338,599** | **103,486,045** |

All 1,394 games got smaller. Savings ranged from 5 to 3,824 bytes per game, with a median of 564.5 bytes. For 210 games the saving was at least 1 KiB. The network kept eight hidden units. Its new inputs use partial bytes, differences between successive bytes and bit patterns at several distances. Each active decoder needed an additional 4.22 MiB of working memory over the 32-input version.

### Independent access and verification

After reopening the 64-input archive, the decoder read all 1,394 games in shuffled order. Every game passed CRC32 and matched its staged original byte for byte.

The original and optimized 32-input builds produced byte-for-byte identical archives. A separate check of the 64-input archive confirmed that the starting weights, compressed dictionary and all 285,997 bytes of reference lists were unchanged. It also checked names, offsets, lengths, CRC fields and the earlier flags. Only the new flag and the stream sizes and offsets changed in the index.

For an independent read, a scratch copy retained the shared data, index and one 104,603-byte stream. The other 1,393 streams were absent. The decoder reconstructed a 262,160-byte game with 344 patch exceptions. It passed CRC32 and matched the original byte for byte.

The [synthetic tests](../tests/smoke.py) exercised cases that the full collection did not. In a mixed test, 16 of 40 games used the new model and 24 retained their previous compressed bytes. A second set of 40 ties left the entire archive unchanged. The optimized and scalar encoders also emitted identical bytes for 32 and 64 inputs across all 12 combinations of graphics, CPU and table settings.

### Extraction speed

On this Apple M3 Ultra, the optimized 64-input decoder was faster than the first 64-input prototype on all 40 titles. It cut total extraction time by **38.2%** on identical streams. Both implementations reproduced the original bytes. The optimized 32-input decoder still had the lowest median extraction time.

| Decoder | Median per game | 95th percentile | Total for 40 games |
| --- | ---: | ---: | ---: |
| 32 inputs, optimized | 409.58 ms | 1,019.08 ms | 16.33 s |
| 64 inputs, first prototype | 1,161.93 ms | 2,867.38 ms | 44.11 s |
| 64 inputs, optimized | 699.37 ms | 1,798.90 ms | 27.25 s |

This test used the same 40 titles as the benchmark, cycling through the six possible decoder orders. Every game used the new network in the 64-input archive. The three readers ran one at a time. Times include seeking, reading, decoding and CRC32 with the index, model and dictionary already loaded. They exclude source comparisons, NAS access and emulator startup. The median averages the middle two readings. The 95th percentile uses the 39th sorted time, following the benchmark.

In a separate run, the built-in paired test alternated which archive was read first. Its reported 50th percentile uses the 21st sorted reading. The optimized 32-input and 64-input decoders took 435.68 ms and 734.68 ms respectively at that percentile. Both runs put the extra cost of 64 inputs near 0.30 seconds per game. Timings in the older sections below predate these optimizations.

## 32-input neural predictor

The [32-input predictor](README.md#32-input-neural-predictor) reduced the Famicom archive from **101.84 MiB to 99.51 MiB**. The measured file is **104,338,599 bytes**, 519,001 bytes below 100 MiB. This is a **66.76% reduction** from the original files and a 2.30% improvement over the delta archive.

| Archive component | Previous DLT1 in bytes | Wider NRL1 in bytes |
| --- | ---: | ---: |
| Game streams including reference lists | 104,045,753 | 101,592,558 |
| Compressed shared dictionary | 2,624,925 | 2,624,925 |
| Starting model | 42,144 | 42,144 |
| Header and index | 78,972 | 78,972 |
| **Total** | **106,791,794** | **104,338,599** |

**All 1,394 games got smaller.** Savings ranged from 19 to 11,397 bytes per game, with a median of 1,609 bytes. For 1,017 games the saving was at least 1 KiB. The total gain was 2,453,195 bytes (2.34 MiB). The encoder tried both versions with the same graphics mode, CPU and table flags, dictionary and patches. The only change to each game's coding was the probability model.

An independent audit confirmed that the starting weights, compressed dictionary and all 285,997 bytes of reference lists were identical between archives. It checked names, flags, lengths and contiguous offsets. For a separate extraction test, a scratch file retained the shared data, index and one 105,504-byte stream. The decoder restored a 262,160-byte game with 344 patch exceptions and matched the original byte for byte with all other streams absent.

### Verification and extraction time

The reader reopened the archive and verified all **1,394 games** in shuffled order. Each passed its CRC32 check and matched the staged original byte for byte. The [synthetic tests](../tests/smoke.py) also exercised wins, ties and larger streams. In a mixed set of 40 games, 19 used the wider model and 21 kept their original streams.

| Archive | Median | 95th percentile |
| --- | ---: | ---: |
| Previous DLT1 | 406.41 ms | 831.95 ms |
| Wider NRL1 | 769.53 ms | 1,604.66 ms |

The wider predictor added about **363 ms** to median extraction time and **4.38 MiB** of temporary memory per active decoder. The paired test read the same 40 titles one at a time, alternating which archive went first. All 40 used the new network. Times include seeking, reading, decoding and checking CRC32 with the index and dictionary already loaded. They exclude NAS access and emulator startup. Compare the two rows within this run because system load varied between experiments.

### Choosing the network

The first 32 games in the seeded archive order were used for the final design comparison. The table shows only game streams before dictionary and patch selection. It uses the same initial weights, graphics, CPU and table settings throughout. Each row adds to the preceding one.

| Predictor | Bytes on 32 games |
| --- | ---: |
| Original network and table model | 2,847,947 |
| Add predictions from partial bytes and neighboring bits to the linear terms | 2,784,821 |
| Connect the new inputs to all eight hidden units | 2,783,715 |
| Learn a correction from hidden activations and table estimates | 2,782,153 |
| Also condition the original inputs on bit position, prediction strength and recent high nibbles | **2,779,771** |

Most of the gain came from the new input signals. A separate prototype with an additional eight-unit hidden layer used 2,784,333 bytes on this sample. The selected design keeps one hidden layer.

On a separate 128 games, positions 65 through 192 in the same shuffle, the selected design reduced the payload from 9,300,350 to 9,082,182 bytes (2.35%). Neither sample included the 16 games used for the original starting weights. The full collection includes all of those games and counts the actual dictionary, patches, weights and index.

## Similarity and delta compression

The [delta experiment](README.md#similarity-and-delta-comparison) reduced the archive from **102.08 MiB to 101.84 MiB**. This saved **249,123 bytes (0.23%)** beyond the shared dictionary. The result is **65.97% smaller** than the original collection and 1.84 MiB above 100 MiB.

| Method | Stream savings | Extra dictionary bytes | Net savings | Total bytes |
| --- | ---: | ---: | ---: | ---: |
| Previous dictionary | — | — | — | 107,040,917 |
| Additional exact matches | 541,699 | 371,152 | 170,547 | 106,870,370 |
| Matches with edits allowed | 778,944 | 529,821 | **249,123** | **106,791,794** |

Both trials used the same sampled positions and measured complete game streams and compressed dictionaries. The exact-only total is computed from those measured components. The encoder wrote the smaller trial to disk. Allowing edits saved **78,576 bytes** beyond the additional exact matches. The dictionary grew enough to absorb 68% of the stream savings, limiting the net benefit.

The selected archive contained 104,045,753 bytes of game streams, a 2,624,925-byte compressed dictionary and 121,116 bytes of header, index and shared weights. The streams include 158,898 bytes of new reference data. The archive used 11,852 new templates, each referenced by at least two games. All 41,991 earlier dictionary entries retained their IDs and contents.

* **1,364 games** had smaller streams. The other 30 kept their prior streams. Among the winners, the median saving was 260.5 bytes and the largest was 12,206 bytes before paying for shared data.
* **1,054 games** used at least one template with edits. Across 26,251 new references, 5,859 had edits. The templates supplied 1,855,481 bytes and the individual games supplied 22,156 changed bytes.
* An independent test removed all 1,393 other streams from a scratch copy. The decoder restored a 262,160-byte game with 344 changed positions from its 108,152-byte stream and shared data. The output matched the original byte for byte.

All **1,394 games** passed a CRC32 check and a byte-for-byte comparison with the staged originals after reopening the archive and shuffling the read order. The unchanged streams matched their earlier compressed bytes. A separate audit checked the offsets, lengths, flags, template usage and reference byte counts.

### Delta extraction time

| Archive | Median dictionary load | Median per game | 95th percentile per game |
| --- | ---: | ---: | ---: |
| Prior dictionary | 627 ms | 372.26 ms | 876.42 ms |
| Dictionary with edited templates | 735 ms | 368.36 ms | 872.70 ms |

The load column measures dictionary reconstruction and validation once per open, using four local opens per archive in alternating order. The larger dictionary took about **108 ms more** to load. The per-game columns measure local reads, decoding and CRC32 checks with shared data already loaded. The paired test alternated which archive went first for the same 40 games, all of which used the new references. A median difference of about 4 ms in one sample gives little evidence of a change in per-game speed. Timings exclude the NAS and emulator startup.

## Shared sequences across games

The [shared dictionary](README.md#shared-dictionary-comparison) reduced the archive from **104.11 MiB to 102.08 MiB**, including the dictionary, references, index and weights. It saved another **2.03 MiB (1.95%)** over table prediction. The full archive is **65.90% smaller** than the original collection.

| Archive component | TBL1 baseline in bytes | DCT1 with dictionary in bytes |
| --- | ---: | ---: |
| Game streams including any references | 109,046,296 | 104,824,697 |
| Compressed dictionary including block metadata | 0 | 2,095,104 |
| Model weights | 42,144 | 42,144 |
| Header and index | 78,972 | 78,972 |
| **Total** | **109,167,412** | **107,040,917** |

The game streams shrank by 4,221,599 bytes after counting 127,099 bytes of references. Subtracting the cost of the dictionary left **2,126,495 bytes** of net savings. The dictionary contains 41,991 different sequences. Each appeared in at least two games, with the most common one appearing in 69.

An initial version used a single cut frequency and stored a separate reference for each match. It produced a verified 107,298,174-byte archive (102.33 MiB). Combining long and short matches and grouping adjacent references saved another 257,257 bytes. The final encoder estimated the following gains before re-encoding the games with the winning dictionary.

| Scan setting | Phrases retained | Estimated net bytes saved |
| --- | ---: | ---: |
| 64 | 36,910 | 1,998,352 |
| 32 | 54,759 | 1,982,337 |
| 16 | 76,396 | 1,843,248 |
| Mixed | 41,991 | 2,127,280 |

**1,314 games** used the dictionary. The remaining **80** retained their original compressed streams. Among games that got smaller, the median saving was 294 bytes and the largest was 217,194 bytes. The 100 biggest winners accounted for 83.9% of the stream savings before paying for the dictionary. A collection with different games could see a different benefit.

### Independent access

All **1,394 games** were decoded independently in shuffled order. Each passed CRC32 verification and a byte comparison against the staged original. The 80 fallback streams were identical to their TBL1 versions.

A separate extraction test kept the header, weights, dictionary, index and one 82,557-byte stream in a scratch file. It left holes in place of all 1,393 other streams. The chosen game used the dictionary and all 262,160 restored bytes matched the original. Only the 2,216,220 shared and index bytes and the requested stream were available to that decoder.

A separate index audit checked the offsets, source lengths, CRC32 values and reference counts. The 104,299 phrase uses covered 9,877,545 bytes and were grouped into 32,104 runs, including singletons. Re-encoding the selected baseline modes with the updated code reproduced the old TBL1 file byte for byte.

### Dictionary load and game extraction

Loading and checking the dictionary took **650 ms** once when opening the local archive. Three further opens of the isolated test file took 642–647 ms for this step. Keeping the archive open lets subsequent requests reuse the dictionary.

With the index, model and dictionary loaded, a paired run timed the same 40 games one at a time. The order alternated between the two archives. Of the 40 games, 39 used the dictionary. Times include seeking, local reads, decoding and CRC32 verification. They exclude NAS transfers and emulator startup.

| Archive | Median | 95th percentile |
| --- | ---: | ---: |
| TBL1 baseline | 412.01 ms | 855.32 ms |
| DCT1 with shared dictionary | 417.28 ms | 892.69 ms |

The medians differed by about 5 ms in this run. The decoder still updates its predictions for each copied bit. This experiment prioritizes size and independent access. The native format and floating-point model remain unsuitable for long-term storage.

## Structured data prediction

| Encoding choice | Total bytes | MiB |
| --- | ---: | ---: |
| Graphics and 6502 selection | 111,713,104 | 106.54 |
| Table prediction with per-game fallback | **109,167,412** | **104.11** |

All **1,394 games** produced smaller streams. Savings ranged from 6 to 22,915 bytes per game, with a median of 1,620.5 bytes. For 1,013 games, the saving was at least 1 KiB. The encoder kept each game's graphics and CPU settings and compared complete streams. The selected archive contained 109,046,296 bytes of streams and 121,116 bytes of metadata and shared weights.

All 1,394 entries decoded independently in shuffled order. Each passed a CRC32 check and a byte comparison with the original. A separate audit verified contiguous offsets, names, prior mode flags and identical shared weights. The real set did not exercise the fallback. The [synthetic tests](../tests/smoke.py) covered ties and larger candidates as well as wins.

### Local extraction time

An additional paired test read the same 40 titles from each archive using one decoder build. The test alternated which archive went first. The new predictor was active for 40 of those titles. Timings include local reads, decompression and CRC checks with the index and weights already loaded. NAS transfer and emulator startup are excluded.

| Archive | Median | 95th percentile |
| --- | ---: | ---: |
| Graphics and 6502 | 309.97 ms | 647.46 ms |
| Graphics, 6502 and table selection | 376.76 ms | 785.97 ms |

Each decoder using the extra predictors allocates 1 MiB for its count tables and a few KiB of additional state. None of that state is stored on disk. This prototype still uses native data layout and floating-point arithmetic. The benchmark deletes the archive after verification.

### Which predictions helped?

A separate diagnostic used the first 64 images after the same seeded shuffle. It retained the headers and 10,100,736 program bytes, cleared the CHR sizes, forced CPU mode and started with fresh weights per game. Each variant encoded and decoded the same inputs. These are payload totals for the diagnostic, separate from the full-archive measurements.

| Extra predictions | Bytes | Savings over the diagnostic baseline |
| --- | ---: | ---: |
| None | 4,148,860 | — |
| Repeated record fields only | 4,058,998 | 2.17% |
| Numeric changes only | 4,050,660 | 2.37% |
| Both | 4,019,794 | 3.11% |

The groups overlap in what they can predict. Both together gave the smallest output on this sample.

## 6502 prediction

The [6502 experiment](README.md#6502-comparison) reduced the full archive from **108.68 MiB to 106.54 MiB**, saving another 2.14 MiB (1.97%). The measured archive includes its index, checksums and model weights.

| Encoding choice | Total bytes | MiB |
| --- | ---: | ---: |
| Graphics selection alone | 113,958,665 | 108.68 |
| CPU option on every eligible image, calculated from measured streams | 111,738,986 | 106.56 |
| CPU option only when smaller | **111,713,104** | **106.54** |

The CPU option improved **1,369 games**. The remaining 25 games kept their previous streams because the new option increased their size. The encoder held the graphics order fixed for each game and compared complete encoded files. One unused bit in the existing mode byte records the decision. The selected archive contains 111,591,988 bytes of streams and 121,116 bytes of shared weights, header and index.

The collection contains 200,335,360 PRG-ROM bytes. In a separate scan, the instruction heuristic activated on 69,506,500 of them (34.7%). This measures how often it recognized a plausible instruction sequence. PRG-ROM also includes data, and the scan cannot establish which bytes a game actually executes.

The driver decoded all 1,394 entries independently in shuffled order. Each passed both CRC32 and direct comparison against the local source copy. A separate archive audit checked the index bounds, entry names, shared weights, graphics mode choices and checksums. All fallback streams matched their counterparts byte for byte.

### Matched extraction times

The same decoder read 40 local games from each archive, alternating the order of the two reads. The sample contained 40 entries using the CPU option. Timings include reading and decoding one stream and checking its CRC, with weights and index already loaded. They exclude NAS transfer and emulator startup.

| Archive | Median | 95th percentile |
| --- | ---: | ---: |
| Graphics selection | 265.62 ms | 586.12 ms |
| Graphics and CPU selection | 258.76 ms | 581.95 ms |

These are measurements from one paired run. Compare timings within each table because the earlier runs below used different builds and system loads.

## What changed in the graphics experiment

The graphics experiment brought the collection from **115.13 MiB to 108.68 MiB**. It saved 6.45 MiB (5.60%) over the original neural prototype, including the cost of selecting a different predictor for each game.

The encoder used the same 42,144 bytes of trained weights for every candidate. It found 113,500,160 bytes of separate CHR-ROM in 1,023 images. This covers 7,093,760 tile positions. The other 371 images used the original predictor. The [benchmark guide](README.md#graphics-comparison) explains how the two new predictors work.

| Encoding choice | Bytes for the full set | MiB | Games choosing this mode out of 1,023 |
| --- | ---: | ---: | ---: |
| Original neural predictor | 120,720,346 | 115.13 | 4 |
| Spatial prediction in NES bitplane order | 114,882,345 | 109.56 | 273 |
| Spatial prediction in pixel order | 114,570,500 | 109.26 | 746 |
| Smallest stream per game | **113,958,665** | **108.68** | |

The two fixed graphics totals use the measured streams plus the original archive overhead. The last row is the actual indexed file, including 1,394 bytes of mode flags. The per-game choice saved another 611,835 bytes over using pixel order everywhere. The total net gain averages 0.95 bytes per tile position.

The graphics-only archive contained 113,837,549 bytes of compressed streams, 42,144 bytes of model weights, a 16-byte header and 78,956 bytes of index data. The index stores a filename, offset, compressed length, original length, CRC32 and mode for each entry.

The driver reopened the archive and decoded all 1,394 images in shuffled order. Each image passed its CRC32 check and a byte-for-byte comparison with the input. A separate check validated the offsets, names, lengths and mode selections against the original archive. All streams that kept the original mode were identical to the baseline.

### Graphics extraction speed

A separate paired test read the same 40 games from both archives, alternating which archive went first. It used the same decoder build with the index and weights loaded. The test included local reads and CRC checks. It excluded NAS access and emulator startup. Thirty entries used a graphics mode.

| Archive | Median | 95th percentile |
| --- | ---: | ---: |
| Original | 260.68 ms | 581.78 ms |
| Per-game selection | 263.29 ms | 562.36 ms |

The median differed by about 2.6 ms in this sample. The encoder tries up to three streams for each game. The decoder only runs the selected one.

## Comparison with other compressors

The following figures include the archive index and any shared weights or dictionary. Each archive allows individual games to be read independently.

| Indexed archive | Bytes | MiB | Reduction from original |
| --- | ---: | ---: | ---: |
| ZIP with Deflate 9 | 152,971,913 | 145.9 | 51.3% |
| ZIP with Zstandard 19 | 142,289,819 | 135.7 | 54.7% |
| Zstandard 19 with 110 KiB dictionary | 141,645,402 | 135.1 | 54.9% |
| Zstandard 19 with 512 KiB dictionary | 141,279,041 | 134.7 | 55.0% |
| ZIP with LZMA | 133,023,250 | 126.9 | 57.6% |
| Adaptive neural predictor with shared weights | 120,720,346 | 115.1 | 61.5% |
| Adaptive predictor with graphics selection | 113,958,665 | 108.7 | 63.7% |
| Graphics and CPU selection | 111,713,104 | 106.5 | 64.4% |
| Graphics, CPU and table selection | 109,167,412 | 104.1 | 65.2% |
| With cross-game dictionary | 107,040,917 | 102.1 | 65.9% |
| With shared templates and edits | 106,791,794 | 101.8 | 66.0% |
| With wider neural predictor | **104,338,599** | **99.5** | **66.8%** |

## How much did sharing help?

The original neural archive saved **11.73 MiB** over LZMA, a 9.25% smaller file. The model learned from 16 games, then each game started with those same weights and updated its own copy. Decoding repeated the updates using the reconstructed bits. This is an experimental predictor built for the comparison.

A control that learned from scratch on every game produced 121,103,615 bytes of compressed payload. Starting from the shared weights reduced that to 120,600,624 bytes. After counting 42,144 bytes of weights, the net benefit from pretraining was **460,847 bytes (0.44 MiB)** at equal index size. Most of the advantage over LZMA came from the per-game coding method. This test does not isolate the neural network's contribution from the hand-designed predictors and range coder.

The original fixed-block test measured raw duplication before coding. After counting repeated 8 KiB blocks only once inside each ROM, removing further duplicates across the library would save 5,996,544 bytes before compression and index costs, about 1.9% of the input. The block test started 16 bytes into each file.

## Original timing comparison

All 1,394 games came back byte-for-byte from each indexed archive after opening it and reading in shuffled order. A separate serial test used the same 40 titles across the following four methods. These are local reads with the index already loaded. The timings exclude NAS access and emulator startup.

| Method | Median | 95th percentile |
| --- | ---: | ---: |
| ZIP with Deflate 9 | 0.40 ms | 1.06 ms |
| ZIP with Zstandard 19 | 0.38 ms | 0.92 ms |
| ZIP with LZMA | 3.44 ms | 9.52 ms |
| Adaptive neural predictor | 307.81 ms | 680.06 ms |

In this earlier run the original experimental decoder took roughly 90 times as long as LZMA at the median. It also depends on matching floating-point behavior between encoding and decoding. This is a local feasibility test. Long-term use would need a portable, deterministic decoder and tests across machines. No emulator was modified or tested.
