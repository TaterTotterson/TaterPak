# Switch 2 NUP file-order probe

This is a bounded test of one reversible, file-aware preprocessing idea. It does **not** change the TaterPak archive format or extract NUPs for playback. The [NUP v1 format](https://github.com/SPIN0ZAi/nup-extractor/blob/main/docs/SPEC.md) stores file extents as raw bytes or Zstandard frames and can reference the same extent from multiple file entries.

The probe read five local NUPs without changing them. For each one, it verified the TOC hash, identified unique stored extents, and chose the 16 MiB blob window containing the most bytes from raw files no larger than 512 KiB. This deliberately favors a file-aware approach. It kept every byte in the window, including gaps and compressed extents. The candidate reordered pieces by codec and filename extension. Inverting that order reproduced the original window byte for byte before either pack was made. Repeated references to an extent were counted once.

Both inputs were named `sample.bin` and packed separately with TaterPak 0.6.0-alpha.1 using `pack --quick --threads 2 --profile generic`. Quick mode still tries the neural codec on blocks it considers compressible. Pack verified each archive. The table compares complete standalone TPAK sizes; positive gain means reordering helped.

| NUP sample | Small raw files in window | Original-order TPAK | File-order TPAK | Gain |
| --- | ---: | ---: | ---: | ---: |
| A | 146 | 16,767,970 | 16,777,974 | -10,004 |
| B | 465 | 16,777,974 | 16,774,648 | 3,326 |
| C | 284 | 13,930,387 | 13,929,532 | 855 |
| D | 170 | 16,707,446 | 16,707,550 | -104 |
| E | 1,222 | 16,755,552 | 16,755,776 | -224 |
| **Total, 80 MiB sampled** | **2,287** | **80,939,329** | **80,945,480** | **-6,151** |

The candidate grew by 6,151 bytes, or 0.0073% of the sampled input. A real implementation would also need to encode or derive the reorder operation. This result does not support adding this particular transform.

These are selected blob windows, not full-game savings. They test file ordering with the existing codec, not every possible file-aware predictor. Decompressing a stored Zstandard frame was outside the test because byte-exact NUP restoration would need its original frame back. The [whole-file NUP survey](Savings.md#whole-files) separately measured two NUPs at 1.77% saved with the earlier temporary pack layout.

## Reproduce with your own NUP

Run the probe with a private scratch directory outside the ROM library. It writes two 16 MiB files containing unencrypted game data and leaves the source NUP untouched. Delete the scratch directory after the comparison.

```sh
python3 benchmarks/nup_file_probe.py "/path/to/game.nup" /tmp/nup-probe 16
build/native/taterpak pack --quick --threads 2 --profile generic --json -o /tmp/nup-probe/base /tmp/nup-probe/base_input/sample.bin
build/native/taterpak pack --quick --threads 2 --profile generic --json -o /tmp/nup-probe/file-order /tmp/nup-probe/sorted_input/sample.bin
```

Compare the `archive_bytes` fields. The probe checks that its reordered bytes can be put back in their original positions before writing the samples.
