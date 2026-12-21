# TaterPak Famicom benchmark

This local benchmark tests TaterPak and the TaterCrunch engine on a directory of at least 40 ordinary, headered NES files. It tests whether a compressor can benefit from a collection of games while keeping each game independently accessible. It includes no game files or trained weights.

## Reproducing the experiment

Run `./taterpak benchmark --help` from the project root to see the benchmark options. The commands below use the same script from this directory.

On the Mac used for this run, Python 3.14 includes the standard Zstandard module. The C++ test uses clang++ with the system zlib. From this directory run

```sh
/opt/homebrew/bin/python3 benchmark.py "/path/to/famicom"
```

The script reads visible top-level .nes files, skips symlinks and subdirectories, and copies the input to a private temporary directory. It builds the C++ experiment there, tests each method and removes temporary files on exit.

TaterPak uses `.tpak` for its experimental archives, including `neural.tpak` for the 32-input comparison and `wide.tpak` for 64 inputs.

For a set of about 300 MiB, allow several GiB of free RAM and temporary disk space. The experiment uses up to 14 worker threads. The short timing comparison reads 40 entries one at a time after the index and shared state have loaded.

## 64-input neural predictor

Run this from the benchmark directory to compare the 64-input model with the best previous stream for each game.

```sh
python3.14 benchmark.py --wide "/path/to/famicom"
```

This runs the [32-input comparison](#32-input-neural-predictor) first. The [64-input extension](wide.hpp) keeps the same eight hidden units. It adds 32 predictions to the hidden layer and to the context-dependent linear terms.

* Sixteen predictions use partial bytes, bytes separated by gaps, and differences between consecutive bytes. For example, one looks for a recurring pair of high nibbles one and three bytes back, regardless of the intervening byte.
* Sixteen more look at nearby bits in earlier bytes at distances of 1, 2, 3, 4, 5, 6, 8 and 12 bytes. The most distant pair looks back 12 and 24 bytes. The predictor uses zero padding at the beginning of a game.

The new counters and weights start from zero on each read. They add about 4.22 MiB of working memory per active decoder over the 32-input version. Shared starting weights, the compressed dictionary, reference lists, graphics order, CPU and table settings all stay fixed.

`Wide always` sums the measured sizes as if every game used 64 inputs. `Wide selected` measures the archive written to disk. Bit 7 of the existing flags byte selects the 64-input predictor in a temporary NRL2 archive. It takes precedence over bit 6, which records the earlier selection. For ties and losses, the encoder copies the previous game stream and flags exactly. If no game wins, it copies the previous archive unchanged.

### Decoder speed and compatibility

On ARM64 with NEON, [vector operations](neural.hpp) calculate four products or weight updates together. They preserve the order of additions used to produce each probability. The [counter update table](bit_counts.hpp) holds both possible transitions for each of the 65,536 counter states. Its 256 KiB are shared across threads. Neither optimization adds bytes to the archive.

Compile with `-ffp-contract=off` as in [benchmark.py](benchmark.py). Adding `-DTATERCRUNCH_SCALAR` selects the original vector arithmetic and counter formulas for comparison. The [smoke test](../tests/smoke.py) compares the encoded bytes from the two builds for both widths with all combinations of graphics, CPU and table modes. Matching results on one machine do not establish portability across different compilers or processors.

## 32-input neural predictor

From this directory run

```sh
python3.14 benchmark.py --neural "/path/to/famicom"
```

This runs the full `--delta` comparison and then isolates the effect of changing the predictor. The [neural benchmark](neural.cpp) keeps the previous graphics order, CPU and table settings, dictionary, patch positions and initial model weights. It copies each game's original reference bytes and re-encodes the remaining bits.

The [network](predictor.hpp) still has eight hidden units with clipped ReLU activations. The [extension](neural.hpp) doubles the input count from 16 to 32. Each new input is a prediction of the next bit based on a particular kind of history.

* Eight inputs use combinations of half bytes and earlier bytes. For example, the high four bits of two preceding bytes can repeat even when the low bits change. Some histories follow opcode and operand roles in likely code or spacing within tiles in graphics.
* Eight inputs compare bit positions and neighboring bits in previously decoded bytes. They use distances of 1, 2, 4 and 8 bytes. The current byte contributes only the prefix already known to the decoder.

The predictor learns how to combine these signals for the current bit position, data type and recent history. It also uses the hidden activations together with the table predictor's estimates to correct the final probability. Weights and counters for the extension start at zero for each game. The encoder and decoder both learn from every reconstructed bit, including bits supplied by the dictionary. This adds working memory and computation during extraction.

The `Neural always` total uses the measured lengths of all candidate streams. The `Neural selected` total is the file written and verified. Each entry keeps its earlier stream on a tie or loss. Bit 6 of the existing flags byte identifies a widened stream in the temporary NRL1 archive. No extra weights or index bytes are written. An archive with no winning games remains unchanged.

The [reader](indexed.hpp) checks every game against its CRC32 and staged source, verifies unchanged fallback streams and compares 40 paired local extraction times. The two archives use the same dictionary, loaded before timing individual reads.

## Similarity and delta comparison

From this directory run

```sh
python3.14 benchmark.py --delta "/path/to/famicom"
```

This runs `--dictionary` first, then looks for related passages left in the individual game streams. The decoder needs only the shared dictionary and the selected game. No other game serves as a parent, so there is no chain of files to extract.

The [matcher](similarity.hpp) samples eight-byte sequences by content. It keeps their exact bytes and positions, skipping the header, spans already covered by dictionary references and samples that cost less than three compressed bytes. It ignores samples with more than 16 occurrences. A matching sample can occur at a different offset in each game. Filenames and regional labels play no role.

The [encoder](delta.cpp) compares two methods using those same samples.

* **Exact** extends a matching sample until the first differing byte in each direction.
* **Edited** can bridge short stretches of substitutions. An equal byte scores one point and a differing byte costs seven. Each direction stops when its score drops 16 points below its best, keeping the best endpoint. An insertion or deletion can start a new alignment at the next matching sample.

A new shared template comes from a pair of games, covers 16 to 192 bytes and occupies space in the compressed dictionary. Either method can also reuse existing dictionary entries. The encoder favors high estimated savings, avoids overlaps and drops new templates whose measured coding cost outweighs the estimated benefit. This is a heuristic search. It can miss useful matches.

Each [patch](patches.hpp) stores the gap from the previous patch, a template ID and any positions where the game differs from that template. The game stream encodes the changed bytes using the usual predictor. For example, if one byte of a 64-byte routine changes, the template supplies 63 bytes and the game supplies the remaining byte. Predictors still update on all 64 bytes.

The temporary DLT1 format uses bit 5 of the existing index byte. Old dictionary references come first, followed by the patch list and range-coded data. Old template IDs stay valid. The encoder measures the full compressed dictionary and every candidate stream, keeping the old streams on ties. It writes the smaller overall trial, falling back to the entire previous file if neither saves space. Only the selected archive is reopened and verified. The [reader](indexed.hpp) checks every entry in shuffled order and times the same 40 local reads on each side of the comparison.

## Shared dictionary comparison

From this directory run

```sh
python3.14 benchmark.py --dictionary "/path/to/famicom"
```

This runs the full `--tables` comparison, then tests how much more space can be saved by storing exact matches between games once. The [dictionary driver](dictionary.cpp) first decodes the verified TBL1 archive and tracks the compressed bytes consumed at each position. A repeating block of zeros can be long and still cost almost nothing in the existing stream.

1. The [matcher](dictionary.hpp) skips the 16-byte header and scans the bytes in the order used by each game's predictor. A rolling fingerprint sets chunk boundaries so a shifted sequence can still match. Each match requires identical bytes in at least two games. The fingerprint alone cannot establish a match.
2. The encoder tests three cut frequencies. After the first 15 bytes of a chunk, the target cut probabilities are 1/64, 1/32 and 1/16, with maximum lengths of 192, 128 and 64 bytes. A fourth trial fills gaps in the coarsest scan with shorter matches. It skips overlaps.
3. A phrase must appear worth storing after allowing four bytes per reference and estimating its share of the compressed dictionary. The encoder compresses the surviving phrases again. It ranks the four trials using the actual dictionary and reference sizes and the estimated savings in the game streams. Range coder output can shift across boundaries, so this ranking is approximate.
4. The encoder tests the highest ranked dictionary on the games with matches. Each reference gives a gap and a change in phrase ID. Adjacent phrases with consecutive IDs can share one reference. For each game, the encoder keeps the smaller complete stream, preferring TBL1 on ties. If the total savings fail to cover the dictionary, the entire TBL1 archive is retained.

The temporary DCT1 archive stores the dictionary between the existing model and the game streams. Phrases are length-prefixed and compressed in independent 64 KiB blocks with CRC32 checks, using the existing weights. The first stream offset marks the end of the dictionary. Bit 4 of the index flags marks a stream with references. The index occupies the same space as in TBL1.

The decoder loads the dictionary once. For each requested game, it fills the referenced spans before decoding the remaining bits. All predictors still learn from the copied bytes in the normal order. The decoder restores the original graphics layout and checks the complete game's CRC32. It never needs to decode a second game.

The benchmark reopens the archive, verifies the offsets, weights, flags and unchanged fallback streams, then compares every decoded game with its staged original. The paired timing test alternates which archive goes first on the same 40 entries. Dictionary loading is timed separately. `Payload saved` includes the cost of the references. `saved vs tables` includes the dictionary as well.

## Structured data comparison

Run the full sequence of graphics, CPU and structured data experiments from this directory.

```sh
python3.14 benchmark.py --tables "/path/to/famicom"
```

For example, an eight-byte record might begin with a two-byte address and end with six other fields. The low address byte then appears every eight bytes. The [table predictor](tables.hpp) scores 22 possible record widths between 1 and 256 bytes. Scores grow when the same field repeats or changes by a consistent amount. Older evidence fades so a different field spacing can take over.

Four predictors track record columns, neighboring fields and changes from the previous record. Four more extrapolate numeric changes along a row, down a column, across rows and through little-endian 16-bit values. Arithmetic wraps at the original field width. These are statistical guesses. The model needs no information about a game's music or level format.

Each predictor counts bit patterns relative to its guess. A small set of weights learns how to combine their estimates with the original network's prediction. The range coder still stores the actual bits. The decoder repeats the computation using only the bytes and bit prefixes it has already reconstructed. The weights, record scores and 1 MiB of count tables start fresh for each game.

* Only PRG-ROM bytes receive the extra predictions, starting after five bytes of program history. The weights distinguish likely 6502 code from other data. They can use the new predictions in both cases.
* The encoder retains the previously selected graphics and CPU settings, then compares two complete streams with and without table prediction. It keeps the earlier stream on a tie. Other combinations may be smaller.
* The temporary TBL1 archive uses bit 3 of the existing index byte for the new option. The lower three bits still record the graphics and CPU settings. No additional model or index bytes are stored.
* The CPU line gives the previous baseline. The “Tables always” total uses measured candidate sizes. “Tables selected” is the size of the file actually written and checked. The reported gain is over the CPU baseline, including all metadata.

## 6502 comparison

From this directory run

```sh
python3.14 benchmark.py --cpu "/path/to/famicom"
```

This option runs graphics selection first, then retries each image with the same winning graphics order and the same initial model. The [6502 predictor](cpu6502.hpp) uses the [documented instruction forms](https://www.nesdev.org/obelisk-6502-guide/reference.html) to estimate the role of the next byte. It reads only the bounded PRG-ROM section declared by the header, skipping the header itself, any trainer, CHR-ROM and trailing data.

* After four plausible opcodes, seven predictors switch from fixed byte distances to patterns in instruction history. They use the predicted role, recent opcodes, addressing form and previous operands. Short byte histories and repeated-sequence matching remain available.
* The scanner treats BRK and undocumented opcodes as boundaries when it expects an opcode. Those bytes can still occur as operands. It may mistake data for code. The decoder repeats the same guesses using only bytes already decoded, so it needs no code map or emulator.
* The encoder compares complete streams because the model keeps adapting after the program section. It retains the earlier stream in a tie. It tests the CPU option only with the winning graphics mode, so another combination could be smaller.
* The temporary CPU1 archive uses bits 0–1 of the existing index byte for the graphics mode and bit 2 for the CPU option. Each game starts with a fresh instruction history. No new model is stored.

The `selected payload` line measures the graphics baseline. The `CPU always archive` line estimates the size if every eligible game used the option. The `CPU selected payload` line gives the measured archive size and the net bytes saved over the graphics baseline. The benchmark verifies the selected streams by CRC32 and byte comparison. No game code runs during compression or verification.

## Graphics comparison

Run this command from the benchmarks directory to compare three ways to encode each image. This skips the ZIP and Zstandard dictionary tests.

```sh
python3.14 benchmark.py --graphics "/path/to/famicom"
```

The three candidates start from identical weights trained once with the original predictor. The encoder resets the model for each candidate. It keeps the shortest complete stream, preferring the original on a tie.

| Mode | What changes in the CHR-ROM section |
| --- | --- |
| Original | Uses the original byte histories and match prediction throughout. |
| Planar | Keeps the two NES bitplanes in their original order. Six predictors use previously observed pixels, including the first plane when predicting the second. |
| Pixels | Reorders each 16-byte tile into adjacent pairs of color bits, then uses the same spatial predictors. The decoder restores the plane order before checking the output. |

The [header reader and tile logic](graphics.hpp) use the [NES 2.0 file layout](https://www.nesdev.org/wiki/NES_2.0) and [NES pattern table format](https://www.nesdev.org/wiki/PPU_pattern_tables). The reader handles iNES and NES 2.0 sizes and skips an optional 512-byte trainer. Only complete, in-bounds CHR-ROM sections receive the tile treatment. Other images use the original predictor. No pixel data is discarded.

The [predictor](predictor.hpp) learns from decoded bits only. Each tile starts with a blank neighborhood. The six pixel tables occupy 384 KiB during coding and are rebuilt for each game. They take no archive space. The [driver](predict.cpp) stores a one-byte mode per index entry in the graphics experiment, including entries with no CHR-ROM. The reported net savings subtract this cost. Fixed-mode totals are calculated from the measured payloads and the original index size. Only the selected streams are written to the graphics archive and verified.

## Original comparison

* Each ZIP uses one independent entry per game. The three codecs are Deflate at level 9, Zstandard at level 19 and the Python ZIP writer's default LZMA settings.
* Two additional archives share Zstandard dictionaries trained on sampled 4 KiB regions of these same files. Each entry has its own frame. The index includes the original filename, location, size and SHA-256 digest.
* The neural experiment trains a starting model on 16 games selected from the same collection. The model mixes predictions from byte histories, spaced bytes and repeated sequences using eight hidden units with clipped ReLU activations and context-dependent linear weights. A binary range coder stores the actual bits. The predictor updates after each bit on both encode and decode, starting afresh from the same saved weights for every game. This design tests shared prediction and random access. It uses a different network architecture and training procedure from Nintendo's application.
* The control uses the same adaptive predictor, initialized separately without the shared training. Its size comparison counts compressed payloads only. Only the shared version is written to an indexed file and decoded for verification. Training on data from the collection is intentional for this storage test.
* A single Zstandard stream is also measured to show the effect of giving up independent access. Its byte count omits filenames and offsets.

Each indexed archive is reopened and its entries are read in shuffled order. The decoded bytes are compared with the staged originals. Reported archive sizes include the index and any shared weights or dictionary. Different containers have different metadata costs. The local timings exclude network latency, opening the archive, reading the index and launching an emulator. They are indicative measurements from one machine.

## Limits

The experimental file uses native C++ layout and floating-point math. Reading it on a different build or processor could produce different predictions. It is temporary by design. Keep original files for long-term storage. Use the Python entry point to run this experiment inside its own working directory.
