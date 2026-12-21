# Homebrew and demo compression results

TaterPak identified 42 Internet Archive samples across 14 systems. The default 32-input profiles reduced separate packs from **72.97 MiB to 66.69 MiB** compared with generic compression. Of 42 files, 38 got smaller and four tied. All single and grouped restores matched the supplied bytes.

[Sample sources and individual sizes](ArchiveSamples.csv) · [Exact system totals](ArchiveResults.csv) · [Supported formats](Profiles.md#input-formats)

## Comparison

Each row covers three samples. The sizes are in MiB. Generic and Single sum three independent packs, first with the generic model, then with automatic profiles. Saved is the percentage reduction from the supplied files. Profile gain counts the additional bytes saved over generic compression, including disc transformations. Group is one pack for that system. Group gain measures the difference between Single and Group. The last column gives the profile gain on the reserved sample alone.

| System | Input | Generic | Single | Saved | Profile gain (B) | Group | Group gain (B) | Reserved gain (B) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mega Drive / Genesis | 0.869 | 0.363 | 0.360 | 58.64% | 3,931 | 0.360 | 32 | 2,536 |
| Master System | 0.141 | 0.029 | 0.029 | 79.48% | 198 | 0.029 | 32 | 105 |
| Game Gear | 0.203 | 0.066 | 0.065 | 67.88% | 430 | 0.065 | 32 | 0 |
| Saturn ISO | 4.318 | 0.806 | 0.784 | 81.84% | 23,056 | 0.784 | 32 | 15,940 |
| Dreamcast CDI | 44.971 | 16.132 | 11.324 | 74.82% | 5,042,141 | 11.324 | 52 | 4,723,922 |
| PS2 ISO | 155.391 | 52.743 | 51.344 | 66.96% | 1,467,044 | 51.344 | 32 | 773,174 |
| PSP PBP | 3.230 | 0.911 | 0.889 | 72.47% | 23,202 | 0.889 | 32 | 2,070 |
| PC Engine | 1.125 | 0.183 | 0.178 | 84.18% | 5,517 | 0.178 | 32 | 517 |
| Neo Geo P1 | 1.625 | 0.015 | 0.015 | 99.07% | 327 | 0.015 | 32 | 92 |
| Atari 2600 | 0.043 | 0.007 | 0.006 | 85.59% | 366 | 0.006 | 32 | 136 |
| Atari 5200 | 0.078 | 0.020 | 0.018 | 76.53% | 1,382 | 0.018 | 32 | 82 |
| Atari 7800 | 0.071 | 0.010 | 0.009 | 86.61% | 882 | 0.009 | 32 | 618 |
| Atari Lynx | 0.493 | 0.197 | 0.196 | 60.22% | 789 | 0.196 | 32 | 0 |
| Atari Jaguar | 6.000 | 1.485 | 1.469 | 75.51% | 16,432 | 1.469 | 32 | 3,672 |
| **Total** | **218.558** | **72.968** | **66.687** | **69.49%** | **6,585,697** | **66.687** | **468** | **5,522,864** |

The biggest gain came from the [Dreamcast CDI filter](Profiles.md#repeated-disc-sectors). Just one sample, [Foam Wars](https://archive.org/details/foam-warsb-1dc), accounted for 4,723,922 bytes. The PS2 profile saved another 1,467,044 bytes across its three discs. Cartridge gains were smaller in absolute terms. Grouping within each system saved only 468 bytes across the 14 collections.

## What the samples cover

- Two different titles per platform were used for development. A third was reserved for a separate compression check. Header inspection included all files. No shared training data or dictionaries were used. Each reserved title also ran alone. All 14 standalone sizes matched the corresponding single-game results in the three-file trials. Twelve reserved titles improved and the Game Gear and Lynx titles tied.
- The test used standard mode with the default 32 inputs. It included filenames, checksums, indexes and reconstruction data. The generic run disabled all console profiles. The `generic_fixed_bytes` column in the system CSV compares block codecs after any sector mapping. For the original-file comparison use the individual results in the sample CSV.
- The Saturn and PS2 samples are data ISOs. Dreamcast samples are CDI files with 2,336-byte Mode 2 sectors. The PSP samples are three EBOOT.PBP files. Their separate assets and UMD images are outside the measurement.
- Neo Geo measurements cover P1 program chips alone. Their large amounts of repeated data explain the high compression ratio. Graphics, audio and entire arcade ZIPs are outside the measurement.
- These are small homebrew and demo samples. Results can vary considerably on retail games, other disc layouts and larger libraries.

## Local files and verification

The 42 benchmark inputs are in `samples/archive/<system>/` and excluded from version control. The sample manifest records the Internet Archive item, original file, extracted member when applicable, local name, role, exact size and checksums. Downloads were checked against the Archive file SHA-1. Each local input has a separate SHA-256. Some files were renamed for distinct names and system suffixes. No downloaded game was executed. Source links record provenance and do not establish redistribution rights.

From the project root, run these commands with fresh CSV paths. Supply individual files or the visible files in each system directory.

```sh
./taterpak --report profiles.csv samples/archive/*/*
./taterpak --profile generic --report generic.csv samples/archive/*/*
```

The [verification commands](Profiles.md#verification) build the worker and run synthetic tests. With the local files present, add `--samples` to the retro test to check sizes, SHA-256 and profile detection for the full set.

```sh
python3.14 tests/retro_test.py "$workdir/worker" --samples
```
