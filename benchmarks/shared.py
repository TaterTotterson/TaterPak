"""Test exact shared phrases as a reversible transform before block compression."""
import struct
import subprocess
import zlib

PREFIX = struct.Struct('<QII')
REF = struct.Struct('<QII')


def split(path, worker, fine=False):
    data = path.read_bytes()
    sizes = subprocess.check_output([worker, 'fine' if fine else 'cuts'], input=data)
    pos = 0
    for length, in struct.iter_unpack('<I', sizes):
        yield data[pos:pos+length]
        pos += length
    if pos != len(data):
        raise ValueError('Incorrect phrase boundaries')


def prepare(files, dest, worker, fine=False):
    # Only matches between different files qualify. Keep dictionary phrases
    # in first-use order, so adjacent references can share a single descriptor.
    seen, shared = set(), set()
    for f in files:
        keys = set(split(f, worker, fine))
        shared.update(keys & seen)
        seen.update(keys)
    del seen
    positions = {}
    dictionary = bytearray()
    members = []
    for f in files:
        refs, literals = [], bytearray()
        data = f.read_bytes()
        for part in split(f, worker, fine):
            if part not in shared:
                literals.extend(part)
                continue
            if part not in positions:
                positions[part] = len(dictionary)
                dictionary.extend(part)
            offset = positions[part]
            if refs and refs[-1][0] == len(literals) and refs[-1][1] + refs[-1][2] == offset:
                refs[-1][2] += len(part)
            else:
                refs.append([len(literals), offset, len(part)])
        member = dest / f.name
        with member.open('wb') as out:
            out.write(PREFIX.pack(len(data), zlib.crc32(data), len(refs)))
            for ref in refs:
                out.write(REF.pack(*ref))
            out.write(literals)
        members.append(member)
    table = dest / '__shared__.dict'
    if table in members:
        raise ValueError('Reserved table name')
    table.write_bytes(dictionary)
    return [table, *members]


def restore(member, dictionary):
    size, crc, n = PREFIX.unpack_from(member)
    end = PREFIX.size + n * REF.size
    data = memoryview(member)
    literals = data[end:]
    restored = bytearray()
    start = 0
    for pos, offset, length in REF.iter_unpack(data[PREFIX.size:end]):
        if not start <= pos <= len(literals) or offset + length > len(dictionary):
            raise ValueError('Invalid phrase reference')
        restored.extend(literals[start:pos])
        restored.extend(dictionary[offset:offset+length])
        start = pos
    restored.extend(literals[start:])
    if len(restored) != size or zlib.crc32(restored) != crc:
        raise ValueError('Phrase restore failed')
    return restored
