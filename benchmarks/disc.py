"""Optional, reversible references to earlier literal sectors in a single disc."""
from collections import Counter
from dataclasses import dataclass
import mmap
from pathlib import Path
import struct
import zlib

import profiles

SYSTEMS = ('3do', 'xbox', 'wii', 'ps1', 'ps2', 'saturn', 'dreamcast')
# In TGB2 the high bit of the block count requests reconstruction after
# block and dictionary decoding. The footer selects GCP1 or SCT1.
EXPAND = 1 << 31
MAGIC = b'SCT1'
FOOTER = struct.Struct('<QIIB4s')  # original length, CRC, run count, layout, magic
RUN = struct.Struct('<III')        # logical start, sector count, tagged literal index
REPEAT = 1 << 31
DATA, MODE2 = 0, 1


@dataclass(frozen=True)
class Candidate:
    source: Path
    system: str
    audio: int | None


def address(sector):
    """Standard Mode 2 address in BCD. Unusual addresses remain literal."""
    minutes, frames = divmod(sector + 150, 60 * 75)
    if minutes >= 100:
        return None
    seconds, frame = divmod(frames, 75)
    return bytes(16 * (v // 10) + v % 10 for v in (minutes, seconds, frame))


def compact(path, dest, system, audio=None):
    """Build a candidate. Index hits must also pass exact byte comparison."""
    layout = MODE2 if system == 'ps1' else DATA
    width = profiles.SECTOR if layout == MODE2 else 2048
    size = path.stat().st_size
    if not size or size % width or size // width >= REPEAT:
        return None
    limit = size if audio is None else audio
    runs = []
    seen = {}
    omitted = 0
    with path.open('rb') as src, mmap.mmap(src.fileno(), 0, access=mmap.ACCESS_READ) as data:
        for offset in range(0, limit, width):
            index = offset // width
            sector = data[offset:offset+width]
            if layout == MODE2:
                if (sector[15] != 2 or not sector.startswith(profiles.SYNC)
                        or sector[12:15] != address(index)):
                    continue
                sector = sector[15:]
            key = hash(sector)
            match = seen.get(key)
            # Limit the lookup table on large images. The encoded references
            # still point directly to literals, never to other references.
            if match is None or sector != data[match[0]:match[0]+len(sector)]:
                if len(seen) >= 524288:
                    seen.clear()
                seen[key] = (offset + width - len(sector), index - omitted)
                continue
            ref = match[1]
            omitted += 1
            if runs and runs[-1][0] + runs[-1][1] == index:
                _, count, prev = runs[-1]
                if ref == prev + count:
                    runs[-1][1] += 1
                    continue
                if ref == (prev & ~REPEAT) and (count == 1 or prev & REPEAT):
                    runs[-1][1] += 1
                    runs[-1][2] |= REPEAT
                    continue
            runs.append([index, 1, ref])

        # Metadata must fit in the space saved by the omitted sectors.
        saving = omitted * width - len(runs) * RUN.size - FOOTER.size
        if saving <= 0:
            return None
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('xb') as out, memoryview(data) as view:
            pos = 0
            for index, count, ref in runs:
                out.write(view[pos:index*width])
                pos = (index + count) * width
            out.write(view[pos:])
            for run in runs:
                out.write(RUN.pack(*run))
            out.write(FOOTER.pack(size, zlib.crc32(view), len(runs), layout, MAGIC))
    return Candidate(path, system, None if audio is None else audio - omitted * width)


def prepare(files, directory, requested):
    if requested not in ('auto', *SYSTEMS):
        return {}
    cues = {(f.parent, f.stem): f for f in files if f.suffix.lower() == '.cue'}
    options = {}
    for i, path in enumerate(files):
        size = path.stat().st_size
        if size < 4096 or (size % 2048 and size % profiles.SECTOR):
            continue
        system = profiles.detect(path, requested)
        if system not in SYSTEMS or (system == 'dreamcast' and path.suffix.lower() == '.cdi'):
            continue
        audio = None
        if system == 'ps1':
            audio = profiles.audio_start(path, cues.get((path.parent, path.stem)))
        dest = directory / str(i) / path.name
        candidate = compact(path, dest, system, audio)
        if candidate:
            options[dest] = candidate
    return options


def restore(data):
    """Yield original bytes from a seekable compact member, with no source file."""
    if len(data) < FOOTER.size:
        raise ValueError('Truncated sector map')
    size, crc, count, layout, marker = FOOTER.unpack_from(data, -FOOTER.size)
    width = profiles.SECTOR if layout == MODE2 else 2048
    end = len(data) - FOOTER.size - count * RUN.size
    if (marker != MAGIC or layout not in (DATA, MODE2) or not count
            or size <= len(data) or size % width or size // width >= REPEAT
            or end < width or end % width):
        raise ValueError('Invalid sector map')
    position = literal = checksum = 0
    for i in range(count + 1):
        if i == count:
            start, length, ref = size // width, 0, 0
        else:
            start, length, ref = RUN.unpack_from(data, end + i * RUN.size)
            if not length or start < position or start + length > size // width:
                raise ValueError('Invalid sector range')
        stop = literal + (start - position) * width
        if stop > end:
            raise ValueError('Missing literal sectors')
        while literal < stop:
            chunk = data[literal:min(stop, literal + 1048576)]
            checksum = zlib.crc32(chunk, checksum)
            yield chunk
            literal += len(chunk)
        repeat, source = bool(ref & REPEAT), ref & ~REPEAT
        if length and (source + (1 if repeat else length)) * width > literal:
            raise ValueError('Invalid forward sector reference')
        for j in range(length):
            offset = (source if repeat else source+j) * width
            sector = data[offset:offset+width]
            if layout == MODE2:
                stamp = address(start + j)
                if stamp is None or not sector.startswith(profiles.SYNC) or sector[15] != 2:
                    raise ValueError('Invalid Mode 2 sector reference')
                sector = profiles.SYNC + stamp + sector[15:]
            checksum = zlib.crc32(sector, checksum)
            yield sector
        position = start + length
    if literal != end or checksum != crc:
        raise ValueError('Sector reconstruction checksum or length mismatch')


def verify(compact, original):
    with mmap.mmap(compact.fileno(), 0, access=mmap.ACCESS_READ) as data, original.open('rb') as src:
        if len(data) < FOOTER.size or FOOTER.unpack_from(data, -FOOTER.size)[0] != original.stat().st_size:
            raise ValueError('Wrong restored sector image size')
        for chunk in restore(data):
            if chunk != src.read(len(chunk)):
                raise ValueError(f'Sector restoration failed for {original.name}')
        if src.read(1):
            raise ValueError('Truncated restored disc')


def choose(files, options, refs, choices):
    """Accept only savings that survive block coding and collection sharing."""
    if not options:
        return files, {}
    alternatives = {item.source: path for path, item in options.items()}
    uses = Counter(k for f in files for k in set(refs[f]))
    selected, originals = [], {}
    for source in files:
        candidate = alternatives.get(source)
        if candidate is None:
            selected.append(source)
            continue
        old, new = set(refs[source]), set(refs[candidate])
        removed, added = old - new, new - old
        # Names, fixed entry fields and the pack header keep the same size.
        # Shared blocks cost bytes only on the first use of their stream.
        index = 8 * (len(refs[source]) - len(refs[candidate]))
        savings = []
        for title, streams in choices:
            single = index + sum(len(streams[k]) for k in removed) - sum(len(streams[k]) for k in added)
            group = (index + sum(len(streams[k]) for k in removed if uses[k] == 1)
                     - sum(len(streams[k]) for k in added if not uses[k]))
            savings.append((single, group))
        if any(single <= 0 or group < 0 for single, group in savings):
            selected.append(source)
            print('Keeping original sectors', source.name, flush=True)
            continue
        uses.subtract(removed)
        uses.update(added)
        selected.append(candidate)
        originals[source.name] = source
        print('Sector map', source.name, 'single pack bytes saved',
              *(single for single, _ in savings), flush=True)
    return selected, originals
