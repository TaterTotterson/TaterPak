# TPKX archive format

TPAK archives use the magic `TPKX` and extension `.tpak`. Revision 5 uses 512 KiB blocks without a native platform ID. Revision 6 records a larger Fast-load block size. Revision 7 adds a native platform ID to portable metadata. All three revisions support Switch reconstruction. [Archive compatibility policy](COMPATIBILITY.md#archives)

TaterPak stores one game per archive. A game can be a single regular file or a same-stem BIN and CUE pair. No external dictionary, model file, source path or original ROM is needed for decoding. The experimental Switch restore path requires Python and PyCryptodome in the standalone library. Temporary TGB1 and TGB2 benchmark files use separate formats.

## Layout

Integers are little-endian and unsigned unless marked signed. Fields have no implicit padding. Each SHA-256 value is 32 raw bytes. Concatenate these sections in order.

| Section | Size | Contents |
| --- | ---: | --- |
| Header | 12 bytes for revision 5, 16 for revisions 6 and 7 | ASCII `TPKX`, u8 revision `5`, `6`, or `7`, u8 maximum predictor width 32 or 64, u16 member count 1 or 2, u32 index length in bytes. Revisions 6 and 7 append a u32 decoded block size. Revision 6 requires width 32 and blocks above 512 KiB. Revision 7 permits 512 KiB blocks with either width or larger blocks with width 32. |
| Index | Variable | One record per member in restoration order, followed by one portable metadata section |
| Index digest | 32 bytes | SHA-256 over the complete header followed by the index |
| Payload | Variable | Distinct block streams in first-use order |
| Payload digest | 32 bytes | SHA-256 over the payload, including block headers |

The payload starts at `header size + index length + 32` and ends 32 bytes before EOF. An empty payload uses SHA-256 of the empty string. Reject unknown revisions. The reader limits each member to 128 GiB and bounds the entire index before reading it. The block size B is 524,288 bytes for revision 5. Revision 6 permits powers of two from 1 MiB through 64 MiB; revision 7 permits 512 KiB through 64 MiB. An archive uses the same block size for all members.

## Member record

| Offset | Field | Meaning |
| ---: | --- | --- |
| 0 | u16 | UTF-8 filename byte count N, 1 to 255 |
| 2 | u8 | ASCII profile byte count P, 1 to 32 |
| 3 | u8 | Flags described below |
| 4 | u64 | Final restored size R |
| 12 | u64 | Size S after block decoding, before any disc reconstruction |
| 20 | 32 bytes | SHA-256 of the final R bytes |
| 52 | N bytes | Flat restored filename, including its extension |
| 52 + N | P bytes | Detected [profile identifier](benchmarks/Profiles.md#input-formats) or `generic` |
| 52 + N + P | u64 array | Offsets from the beginning of the payload, one per block |
| After offsets, flag 32 only | 8 bytes plus records | `SWP1`, u32 section count, then 64 bytes per section |

The array has `ceil(S / B)` entries. Empty members have zero entries. The profile describes the input to compression. Each stream carries its own decoding instructions. The reader accepts only safe single-component filenames. Paths, control characters, Windows-reserved names and trailing dots or spaces are rejected. See [validate_name](src/io.cpp) for the exact checks.

| Flag | Meaning |
| --- | --- |
| 1 | Rebuild a disc using the SCT1 sector map after block decoding |
| 2 | Rebuild the original GameCube ISO using the GCP1 map |
| 4 | An Xbox CSO or CCI was expanded before packing. The name, size and hash describe the restored .iso |
| 16 | The source was an NSZ or XCZ expanded to an NSP or XCI before packing |
| 32 | The Switch member requires reconstruction using the section map after block decoding |

Allowed flag values are 0, 1, 2, 4, 5, 16, 32 and 48. Values 1, 2 and 5 use `0 < S < R`. All other values use `S = R`. Each 64-byte Switch section record has u64 absolute offset, u64 length, u64 NCA-relative counter offset, u64 cipher type (3 or 4), a 16-byte AES key and a 16-byte counter. Records are ordered and nonoverlapping. The index digest checks the map for corruption, and the restored SHA-256 checks the result. Section keys are sensitive. GCP1 images are limited to 1,459,978,240 bytes. The [sector reader](src/disc.cpp), [GameCube reader](benchmarks/gamecube.hpp) and [Switch transform](src/switch.cpp) define the reversible transforms.

## Portable metadata

The following fields start immediately after the last member's offset array or, for flag 32, its section map. All are covered by the index digest. A text field consists of a u16 byte count and exactly that many UTF-8 bytes, at most 4096, excluding C0 controls and DEL. Empty fields have length zero. Timestamps use Unix seconds.

| Order | Type | Meaning |
| --- | --- | --- |
| 1 | u64 | Combined source bytes before Xbox CSO, Xbox CCI or Switch package expansion. Otherwise equals the sum of restored member sizes. |
| 2 | u64 | Packing time, positive and at most 2^63 − 1 |
| 3 | Text | TaterPak writer version |
| 4–12 | Text, in order | System ID, system display name, title, region, year, genre, developer, publisher, description |
| 13–14, revision 7 only | Text, in order | Native ID type, then native ID. Both are required. Types are `title_id` (8 or 16 uppercase hex digits), `game_code` (4 uppercase letters/digits), or `disc_id` (6 uppercase letters/digits). |
| Next | Repeated for each member | Text original extension including the dot, then signed i64 original modification time. Zero means unknown. |

The system ID permits up to 64 lowercase ASCII letters, digits, underscores or hyphens. An empty ID means unknown. Metadata is limited to 32768 bytes. The index ends immediately after the last member's modification time. Trailing bytes are invalid. For an expanded Xbox disc, the source extension is `.cso` or `.cci` and the restored name ends in `.iso`. For split CCI inputs the archive records the total size of the parts and the first part’s modification time. For expanded NSZ and XCZ inputs, the source extensions are `.nsz` and `.xcz` and the restored names end in `.nsp` and `.xci` respectively. Unpack applies the source date when the destination filesystem supports it.

The native ID identifies the title within its system; the system field provides its namespace. It is separate from the content ID and may be absent when no recognizable ID is available. Header and filename IDs are parsed, not cryptographically authenticated. The content ID is derived from the hashes already in the index. For a single file it is the restored member's SHA-256 in lowercase hex. For a pair it is the lowercase hex SHA-256 of the 32 raw BIN digest bytes followed by the 32 raw CUE digest bytes, regardless of index order. Archive paths, catalog text, dates and compression choices do not affect it. Changing a reference inside a CUE changes the CUE bytes and therefore the ID.

## Block streams

Each stream starts with u32 decoded length, u8 codec ID and u32 encoded length followed by exactly that many encoded bytes. Decoded length is B except for a possibly shorter last block. Encoded length is between 1 and decoded length. A new offset must point to the very next stream. Repeated offsets reuse an earlier stream with exactly the same decoded length. No gaps, unused streams or trailing data are allowed.

| ID | Codec or transform |
| ---: | --- |
| 0 | Raw, equal lengths |
| 1–2 | Zstandard, encoded at levels 3 or 19 |
| 3–4 | TaterCrunch generic, 32 or 64 inputs |
| 5 | NES mode and optional page bounds, then neural data |
| 6 | N64 word prediction or separated byte lanes |
| 7 | PS1 sector filter with alignment and inner codec |
| 8 | FLAC, stereo signed 16-bit little-endian PCM at 44,100 Hz |
| 9–13 | Game Boy tiles, SNES tiles, ARM, V810, PowerPC |
| 14 | Game & Watch page transform |
| 15 | Differenced little-endian offsets with separated lanes and Zstandard |
| 16 | Repeated final byte, stored once before the literal prefix |
| 17–24 | Xbox x86, 68000, Sega 8-bit, 6502, SH-2, little-endian MIPS, Neo Geo 68000, SH-4 |
| 25 | Dreamcast CDI sector filter with alignment and inner codec |

The native reference implementation consists of the [reader](src/archive.cpp), [codec selection](src/codec.cpp), [block codecs](benchmarks/block_codec.hpp), [profile parameters and inverse transforms](benchmarks/profile_codec.hpp) and [predictor](benchmarks/predictor.hpp). Machine predictor payloads begin with a width byte of 32 or 64. Each block resets all prediction state. Encoder heuristics and third-party compression library versions can affect which representation wins.

The `--fast-load` encoder uses only IDs 0, 1, 2, 8 and 16. Those are the only valid IDs in revision 6 and in revision 7 when blocks exceed 512 KiB, including for short final blocks. Width 32 is an upper limit and does not imply that a neural stream is present. Repeated constant blocks can use ID 16 with a one-byte payload and an empty literal prefix in any mode.

## Compatibility and verification

The native library uses `-DTATERPAK_STRICT_MATH -fno-fast-math -ffp-contract=off`. It requires a little-endian host, IEEE binary32 and binary64, round-to-nearest and no excess precision. The [lookup table formulas](benchmarks/strict_math.hpp) specify the arithmetic for log odds, match length gain and probability rounding. Neural dot products use four accumulation lanes and add the two adjacent pairs before the final sum. Fusing operations or reassociating sums can break decoding.

The [CLI tests](tests/cli_test.py) pin the encoded payload digests for two synthetic inputs at both predictor widths. The [compatibility test](tests/compatibility.py) independently restores saved archives and checks the file names and member hashes. Run both on each target platform before claiming compatibility.

`list` and `info` validate the header and index. `verify` and `unpack` also validate block boundaries and payload SHA-256, decode every member, apply the indicated reconstruction step and check the restored size and SHA-256. `pack` reopens its staged result and runs the same checks before publication. The hashes detect corruption. They do not authenticate the creator of an archive.
