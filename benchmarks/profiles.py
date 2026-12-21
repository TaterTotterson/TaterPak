"""Content-based profile selection and optional lossless CD audio coding."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

import retro
import systems

PROFILES = ('auto', 'generic', 'nes', 'n64', 'ps1', *systems.PROFILES)
FLAC = 8
SYNC = b'\x00' + b'\xff' * 10 + b'\x00'
SECTOR = 2352
N64_HEADERS = (bytes.fromhex('80371240'), bytes.fromhex('37804012'), bytes.fromhex('40123780'))


def nes_layout(data):
    if len(data) < 16 or not data.startswith(b'NES\x1a'):
        return None
    sizes = []
    for i, unit in ((4, 16384), (5, 8192)):
        high = (data[9] >> (4 * (i - 4))) & 15 if data[7] & 12 == 8 else 0
        if high == 15:
            sizes.append((1 << (data[i] >> 2)) * (1 + 2 * (data[i] & 3)))
        else:
            sizes.append((high * 256 + data[i]) * unit)
    start = 16 + (512 if data[6] & 4 else 0)
    return start, start + sizes[0], start + sum(sizes)


def detect(path, requested='auto', *, for_report=False):
    # XCI images are outside the survey, even when renamed. They may
    # still be passed explicitly to the ordinary generic file benchmark.
    if path.suffix.lower() == '.xci':
        return None if for_report else 'generic'
    if requested == 'generic' and not for_report:
        return 'generic'
    with path.open('rb') as src:
        data = src.read(17 * SECTOR)
    length = path.stat().st_size
    if (length > 0xf000 and data[256:260] == b'HEAD'
            and data[304:312] == bytes.fromhex('00f0000000000000')):
        return None if for_report else 'generic'
    profile = 'generic'
    layout = nes_layout(data)
    if layout and layout[0] < layout[2] <= length:
        profile = 'nes'
    elif length >= 4096 and length % 4 == 0 and data.startswith(N64_HEADERS):
        profile = 'n64'
    elif (len(data) >= 17 * SECTOR and length % SECTOR == 0 and data.startswith(SYNC)
          and data[15] == 2 and data[16 * SECTOR:].startswith(SYNC)):
        # A raw CD sector alone is not evidence of a PlayStation disc.
        pvd = data[16 * SECTOR + 24:]
        if pvd.startswith(b'\x01CD001\x01') and pvd[8:40].strip() == b'PLAYSTATION':
            profile = 'ps1'
    if profile == 'generic':
        profile = systems.detect(path, data, length)
    return profile if requested in ('auto', profile) else 'generic'


def audio_start(bin_path, cue):
    """Accept a single MODE2/2352 track followed solely by audio on one BIN."""
    if cue is None or cue.stat().st_size > 1024 * 1024:
        return None
    text = cue.read_bytes().decode('utf-8-sig', errors='replace')
    lines = [line.strip() for line in text.splitlines()]
    files = [line for line in lines if line.upper().startswith('FILE ')]
    if len(files) != 1:
        return None
    m = re.fullmatch(r'FILE\s+(?:"([^"]+)"|(\S+))\s+BINARY', files[0], re.I)
    if not m or (m[1] or m[2]).casefold() != bin_path.name.casefold():
        return None
    tracks, starts = [], []
    for line in lines:
        if line.upper().startswith('TRACK '):
            m = re.fullmatch(r'TRACK\s+(\d+)\s+(\S+)', line, re.I)
            if not m or int(m[1]) != len(tracks) + 1:
                return None
            tracks.append(m[2].upper())
        if line.upper().startswith('INDEX '):
            m = re.fullmatch(r'INDEX\s+0[01]\s+(\d+):(\d\d):(\d\d)', line, re.I)
            if not m or not tracks or int(m[2]) >= 60 or int(m[3]) >= 75:
                return None
            offset = ((int(m[1])*60 + int(m[2]))*75 + int(m[3])) * SECTOR
            if offset >= bin_path.stat().st_size or (starts and offset < starts[-1][1]):
                return None
            starts.append((len(tracks), offset))
    if (len(tracks) >= 2 and tracks[0] == 'MODE2/2352' and set(tracks[1:]) == {'AUDIO'}
            and {i for i, _ in starts} == set(range(1, len(tracks)+1)) and starts[0] == (1, 0)):
        return next(pos for i, pos in starts if i == 2)
    return None


def plan(files, refs, block_size, requested, options=None):
    # Hints are encoder-only. Decoding uses the codec tag inside the archive.
    cues = {(p.parent, p.stem): p for p in files if p.suffix.lower() == '.cue'}
    hints, audio = {}, set()
    for path in files:
        if options and path in options:
            # Compaction changes alignment and volume bounds. Detection and
            # cue parsing must have happened on the supplied disc.
            profile, start = options[path].system, options[path].audio
        else:
            profile = detect(path, requested)
            start = audio_start(path, cues.get((path.parent, path.stem))) if profile == 'ps1' else None
        if profile in ('nes', 'n64'):
            with path.open('rb') as src:
                header = src.read(16)
            length = path.stat().st_size
        track = (retro.cdi_start(path) if profile == 'dreamcast'
                 and path.suffix.lower() == '.cdi' else None)
        machine = profile
        if profile == 'neogeo':
            with path.open('rb') as src:
                src.seek(256)
                if src.read(7) == b'NEO-GEO':
                    machine = 'megadrive'  # Native big-endian 68000 program order.
        if not options or path not in options:
            print('Profile', profile, path.name, 'audio byte ' + str(start) if start else '', flush=True)
        for i, k in enumerate(refs[path]):
            offset = i * block_size
            if track is not None and offset + block_size > track:
                skip = track - offset if offset < track else (track - offset) % retro.CDI_SECTOR
                hints[k] = retro.CDI_HINT + skip
            elif profile in systems.HINTS:
                hints[k] = systems.extra_hint(machine)
            elif profile == 'msu1':
                audio.add(k)
            elif profile == '64dd':
                hints[k] = 1 << 30
            elif profile == 'nes':
                if length <= block_size:
                    hints[k] = 1
                else:
                    # Each page records only its local PRG bounds. Blocks with
                    # ambiguous padding or partial tiles keep the generic codec.
                    first, end, limit = nes_layout(header)
                    n = min(block_size, length - offset)
                    begin = max(0, first - offset)
                    cut = min(n, max(0, end - offset))
                    if offset + n <= limit and (n - cut) % 16 == 0:
                        hints[k] = (1 << 31) | (begin << 20) | cut
            elif profile == 'n64':
                swap = (0, 1, 3)[N64_HEADERS.index(header[:4])]
                hints[k] = (1 << 30) | swap
            elif profile == 'ps1':
                if start is not None and offset >= start:
                    audio.add(k)
                else:
                    hints[k] = 3 + (-offset % SECTOR)
    if audio and not shutil.which('flac'):
        print('FLAC unavailable. Using the generic codecs for audio.', flush=True)
        audio.clear()
    return hints, audio


def flac(data, decode=False):
    options = ['--force-raw-format', '--endian=little', '--sign=signed']
    if decode:
        options.append('--decode')
    else:
        options.extend(['--channels=2', '--bps=16', '--sample-rate=44100',
                        '--no-seektable', '--no-padding', '-8'])
    return subprocess.run(['flac', '--silent', '--stdout', *options, '-'], input=data,
                          capture_output=True, check=True).stdout


def improve(raw, normal, wide, worker, use_wide, hints, audio, read_blocks, store=None):
    """Try profile candidates against the existing winner, counting every byte."""
    def choose(k, small, large):
        if len(small) < len(normal[k]):
            normal[k] = small
        if len(large) < len(wide[k]):
            wide[k] = large

    if not hints and not audio:
        return
    padding = systems.extra_hint('switch')
    with tempfile.TemporaryDirectory(prefix='tater-profile-') as temp:
        data, result = Path(temp)/'data', Path(temp)/'result'
        keys, sound = [], []
        with raw.open('rb') as src, data.open('wb') as out:
            for i in range(len(normal)):
                size = src.read(4)
                n, = struct.unpack('<I', size)
                if i in audio and n % 4 == 0:
                    sound.append((i, src.tell(), n))
                if i in hints:
                    # A padding-only candidate needs at least two identical
                    # trailing bytes. Avoid staging large unrelated payloads.
                    if hints[i] == padding:
                        start = src.tell()
                        src.seek(start + max(0, n-2))
                        tail = src.read(min(n, 2))
                        if len(tail) < 2 or tail[0] != tail[1]:
                            continue
                        src.seek(start)
                    keys.append(i)
                    out.write(size + struct.pack('<I', hints[i]) + src.read(n))
                else:
                    src.seek(n, 1)
        if keys:
            with data.open('rb') as inp, result.open('wb') as out:
                subprocess.run([worker, 'profile64' if use_wide else 'profile32'],
                               stdin=inp, stdout=out, check=True)
            a, b = read_blocks(data, result, hint_bytes=4, store=store)
            for i, small, large in zip(keys, a, b, strict=True):
                choose(i, small, large)

        def encode_audio(job):
            k, pos, n = job
            with raw.open('rb') as src:
                src.seek(pos)
                payload = flac(src.read(n))
            return k, struct.pack('<IBI', n, FLAC, len(payload)) + payload

        if sound:
            with ThreadPoolExecutor(8) as pool:
                for k, stream in pool.map(encode_audio, sound, buffersize=16):
                    if store:
                        stream = store(stream)
                    choose(k, stream, stream)
