"""Create two reversible 16 MiB NUP blob samples for a file-order comparison.

Usage: python3 benchmarks/nup_file_probe.py input.nup scratch_dir 16
The source is read-only. The scratch directory contains unencrypted game bytes.
"""

import hashlib
import struct
import sys
from collections import defaultdict
from pathlib import Path

if len(sys.argv) != 4:
    raise SystemExit('usage: nup_file_probe.py input.nup scratch_dir window_mib')

source = Path(sys.argv[1])
work = Path(sys.argv[2])
window = int(sys.argv[3]) * 1024 * 1024
if window <= 0:
    raise SystemExit('window_mib must be positive')
work.mkdir(parents=True, exist_ok=True)

with source.open('rb') as stream:
    header = stream.read(128)
    assert header[:4] == b'NUP\x01'
    toc_offset, toc_size = struct.unpack_from('<QQ', header, 8)
    blob_offset = struct.unpack_from('<Q', header, 0x38)[0]
    file_size = struct.unpack_from('<Q', header, 0x40)[0]
    assert file_size == source.stat().st_size and toc_size <= 100_000_000
    stream.seek(toc_offset)
    toc = stream.read(toc_size)
assert hashlib.sha256(toc).digest() == header[0x18:0x38]

packages = struct.unpack_from('<I', header, 0x48)[0]
dirs, files = struct.unpack_from('<QQ', toc, 8)
pool_offset, pool_size = struct.unpack_from('<QQ', toc, 0x18)
pool = toc[pool_offset:pool_offset + pool_size]
start = 0x30 + 0x40 * packages + 0x18 * dirs
extents = {}
for i in range(files):
    pos = start + 0x50 * i
    name_offset, name_size = struct.unpack_from('<II', toc, pos)
    size, offset, stored = struct.unpack_from('<QQQ', toc, pos + 8)
    codec = toc[pos + 0x40]
    if not stored:
        continue
    assert blob_offset <= offset and offset + stored <= file_size
    name = pool[name_offset:name_offset + name_size].decode('utf-8')
    ext = Path(name).suffix.lower()
    key = (offset, stored)
    if key in extents:
        assert extents[key][:2] == (size, codec)
    else:
        extents[key] = (size, codec, ext)

ordered = sorted((offset, offset + stored, size, codec, ext)
                 for (offset, stored), (size, codec, ext) in extents.items())
assert all(left[1] <= right[0] for left, right in zip(ordered, ordered[1:]))

scores = defaultdict(lambda: [0, 0])
for offset, end, size, codec, ext in ordered:
    if codec != 0 or size > 512 * 1024:
        continue
    bucket = offset // window
    if end <= (bucket + 1) * window <= file_size:
        scores[bucket][0] += size
        scores[bucket][1] += 1
if not scores:
    raise SystemExit('no complete window contains a small raw NUP extent')
bucket = max(scores, key=lambda b: (scores[b][0], scores[b][1]))
begin, finish = bucket * window, (bucket + 1) * window

pieces = []
cursor = begin
for offset, end, size, codec, ext in ordered:
    if end <= begin:
        continue
    if offset >= finish:
        break
    left, right = max(begin, offset), min(finish, end)
    if cursor < left:
        pieces.append((cursor, left, 2, 'gap'))
    pieces.append((left, right, codec, ext))
    cursor = right
if cursor < finish:
    pieces.append((cursor, finish, 2, 'gap'))
assert sum(right - left for left, right, _, _ in pieces) == window

with source.open('rb') as stream:
    stream.seek(begin)
    original = stream.read(window)
assert len(original) == window

sorted_pieces = sorted(pieces, key=lambda p: (p[2], p[3], p[0]))
reordered = b''.join(original[left - begin:right - begin]
                     for left, right, _, _ in sorted_pieces)
assert len(reordered) == window
reconstructed = bytearray(window)
cursor = 0
for left, right, _, _ in sorted_pieces:
    length = right - left
    reconstructed[left - begin:right - begin] = reordered[cursor:cursor + length]
    cursor += length
assert bytes(reconstructed) == original

base_input = work / 'base_input'
sorted_input = work / 'sorted_input'
base_input.mkdir(exist_ok=True)
sorted_input.mkdir(exist_ok=True)
(base_input / 'sample.bin').write_bytes(original)
(sorted_input / 'sample.bin').write_bytes(reordered)
print('source', source.name)
print('window', begin, finish, 'bytes', window)
print('small_raw_bytes', scores[bucket][0], 'small_raw_files', scores[bucket][1])
print('pieces', len(pieces), 'raw_pieces', sum(p[2] == 0 for p in pieces),
      'zstd_pieces', sum(p[2] == 1 for p in pieces))
print('original_sha256', hashlib.sha256(original).hexdigest())
print('reordered_sha256', hashlib.sha256(reordered).hexdigest())
