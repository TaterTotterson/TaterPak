"""Lossless raw GameCube preprocessing for the temporary pack benchmark."""
import subprocess

import profiles
import systems

CAPACITY = 1459978240


def prepare(files, directory, worker, profile):
    if profile not in ('auto', 'gamecube'):
        return files, {}
    originals, members = {}, []
    for path in files:
        members.append(path)
        size = path.stat().st_size
        if not 4096 <= size <= CAPACITY or path.name.lower().endswith('.nkit.iso'):
            continue
        # The worker inherits the OS file position after the header check.
        with path.open('rb', buffering=0) as src:
            head = src.read(0x204)
            if (not systems.gamecube_header(head) or head[0x200:] == b'NKIT'
                    or profiles.detect(path) != 'gamecube'):
                continue
            src.seek(0)
            dest = directory / str(len(members)) / path.name
            dest.parent.mkdir(parents=True)
            with dest.open('xb') as out:
                subprocess.run([worker, 'gc-compact'], stdin=src, stdout=out, check=True)
        saved = size - dest.stat().st_size
        if saved <= 0:
            dest.unlink()
            continue
        print('GameCube padding', path.name, saved, 'bytes saved including map', flush=True)
        originals[path.name] = path
        members[-1] = dest
    return members, originals


def verify(worker, compact, original):
    """Recreate the ISO from archive bytes alone, then compare with the source."""
    with original.open('rb') as src:
        # Compare the output as it arrives, without another full disc on disk.
        cmd = [worker, 'gc-restore', compact.name]
        with subprocess.Popen(cmd, stdout=subprocess.PIPE) as decoder:
            while expected := src.read(1024 * 1024):
                if expected != decoder.stdout.read(len(expected)):
                    raise ValueError(f'GameCube restoration failed for {original.name}')
            if decoder.stdout.read(1):
                raise ValueError('Unexpected bytes after restored GameCube disc')
            if decoder.wait():
                raise ValueError(f'GameCube checksum or decoding failed for {original.name}')
