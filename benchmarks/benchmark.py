#!/usr/bin/env python3.14
"""TaterPak lossless ROM benchmark. Files use automatic system profiles. A legacy Famicom directory benchmark is also available. Temporary .tpak archives are removed on exit."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from compression import zstd
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import time
import zipfile


def timed_check(names, read, originals):
    times = []
    for name in names:
        start = time.perf_counter_ns()
        raw = read(name)
        times.append((time.perf_counter_ns() - start) / 1e6)
        if raw != originals[name]:
            raise ValueError(f"Round trip failed for {name!r}")
    times.sort()
    return f"{len(times)} verified, p50 {times[len(times)//2]:.3f} ms, p95 {times[len(times)*95//100]:.3f} ms"


def zip_test(root, files, sample, method, level, label):
    path = root / (label + ".zip")
    with zipfile.ZipFile(path, "w", compression=method, compresslevel=level) as archive:
        for k, data in files.items():
            archive.writestr(k, data)
    names = list(files)
    random.Random(44).shuffle(names)
    with zipfile.ZipFile(path) as archive:
        size = path.stat().st_size
        print(label, size, "bytes,", timed_check(names, archive.read, files), flush=True)
        print("  matched sample", timed_check(sample, archive.read, files), flush=True)
    path.unlink()


def dictionary_test(root, files, samples, size):
    dictionary = zstd.train_dict(samples, size)
    cd = dictionary.as_digested_dict

    def encode(raw):
        return zstd.compress(raw, level=19, zstd_dict=cd)

    path = root / "dictionary.pack"
    with ThreadPoolExecutor(5) as pool, path.open("wb") as out:
        out.write(b"test" + struct.pack("<IQ", len(dictionary), 0) + dictionary.dict_content)
        index = {}
        for (name, raw), blob in zip(files.items(), pool.map(encode, files.values())):
            index[name] = [out.tell(), len(blob), hashlib.sha256(raw).hexdigest()]
            out.write(blob)
        pos = out.tell()
        out.write(zstd.compress(json.dumps(index).encode(), 19))
        out.seek(8)
        out.write(struct.pack("<Q", pos))

    with path.open("rb") as f:
        if f.read(4) != b"test":
            raise ValueError("Wrong archive")
        ds, pos = struct.unpack("<IQ", f.read(12))
        dd = zstd.ZstdDict(f.read(ds)).as_digested_dict
        f.seek(pos)
        index = json.loads(zstd.decompress(f.read()))

        def read(name):
            offset, length, digest = index[name]
            f.seek(offset)
            raw = zstd.decompress(f.read(length), zstd_dict=dd)
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("Wrong digest")
            return raw

        names = list(files)
        random.Random(82).shuffle(names)
        print("Zstd dictionary", len(dictionary), path.stat().st_size,
              "bytes,", timed_check(names, read, files), flush=True)
    path.unlink()


def run(source, root, comparison=None):
    data = root / "data"
    data.mkdir()
    paths = sorted(p for p in source.iterdir()
                   if p.suffix.lower() == ".nes" and not p.name.startswith(".")
                   and not p.is_symlink() and p.is_file())
    if len(paths) < 40:
        raise ValueError("The matched timing sample requires 40 or more top-level .nes files")

    def stage(p):
        raw = p.read_bytes()
        if not 16 <= len(raw) <= 64 * 1024**2 or not raw.startswith(b"NES\x1a"):
            raise ValueError(f"Expected a headered NES image up to 64 MiB for {p.name!r}")
        if "\n" in p.name or "\r" in p.name:
            raise ValueError("Line breaks in filenames are unsupported")
        with (data / p.name).open("xb") as f:
            f.write(raw)
        return p.name, raw

    with ThreadPoolExecutor(6) as pool:
        files = dict(pool.map(stage, paths))
    raw_total = sum(map(len, files.values()))
    unique = len(set(files.values()))
    print(len(files), "ROMs,", raw_total, "bytes,", unique, "distinct", flush=True)

    def compile_tool(name):
        cpp = Path(__file__).resolve().with_name(name + ".cpp")
        exe = root / name
        subprocess.run(["clang++", "-std=c++17", "-O3", "-ffp-contract=off", str(cpp),
                        "-lz", "-o", str(exe)], cwd=root, check=True)
        return str(exe)

    exe = compile_tool("predict")
    if comparison:
        if comparison in ("--dictionary", "--delta", "--neural", "--wide"):
            dictionary = compile_tool("dictionary")
            subprocess.run([exe, "--tables"], cwd=root, check=True)
            subprocess.run([dictionary], cwd=root, check=True)
            if comparison in ("--delta", "--neural", "--wide"):
                subprocess.run([compile_tool("delta")], cwd=root, check=True)
            if comparison in ("--neural", "--wide"):
                neural = compile_tool("neural")
                subprocess.run([neural], cwd=root, check=True)
                if comparison == "--wide":
                    subprocess.run([neural, "--wide"], cwd=root, check=True)
        else:
            subprocess.run([exe, comparison], cwd=root, check=True)
        return
    for n in (8192, 4096, 1024):
        pool = set()
        per_rom = 0
        for raw in files.values():
            chunks = {raw[i:i+n] for i in range(16, len(raw), n)}
            pool.update(chunks)
            per_rom += sum(map(len, chunks))
        print(n, "byte blocks, additional across-ROM savings before coding",
              per_rom - sum(map(len, pool)), "bytes", flush=True)
        del pool

    subprocess.run([exe], cwd=root, check=True)
    sample = (root / "selected.txt").read_text().splitlines()
    zip_test(root, files, sample, zipfile.ZIP_DEFLATED, 9, "Deflate")
    zip_test(root, files, sample, zipfile.ZIP_ZSTANDARD, 19, "Zstandard")
    zip_test(root, files, sample, zipfile.ZIP_LZMA, None, "LZMA")
    rng = random.Random(82)
    samples = []
    for raw in files.values():
        starts = range(16, len(raw) - 4095, 4096)
        for i in rng.sample(starts, min(len(starts), 4)):
            samples.append(raw[i:i+4096])
    rng.shuffle(samples)
    for size in [112640, 524288]:
        if len(samples) * 4096 >= 8 * size:
            dictionary_test(root, files, samples, size)
    joined = b"".join(files.values())
    solid = zstd.compress(joined, 19)
    if zstd.decompress(solid) != joined:
        raise ValueError("Single stream did not round trip")
    print("Single Zstandard stream without index", len(solid), "bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    import group
    group.add_options(parser)
    parser.add_argument("inputs", type=Path, nargs="+", help="ROM files or one directory")
    comparison = parser.add_mutually_exclusive_group()
    comparison.add_argument("--graphics", action="store_const", dest="comparison", const="--graphics",
                            help="Compare the original model with two NES graphics predictors only")
    comparison.add_argument("--cpu", action="store_const", dest="comparison", const="--cpu",
                            help="Test 6502 instruction contexts on top of graphics selection")
    comparison.add_argument("--tables", action="store_const", dest="comparison", const="--tables",
                            help="Test structured data prediction on top of graphics and CPU selection")
    comparison.add_argument("--dictionary", action="store_const", dest="comparison",
                            const="--dictionary",
                            help="Test shared sequences across games after table selection")
    comparison.add_argument("--delta", action="store_const", dest="comparison", const="--delta",
                            help="Compare exact and edited cross-game templates after dictionary selection")
    comparison.add_argument("--neural", action="store_const", dest="comparison", const="--neural",
                            help="Test 32 inputs after dictionary and delta selection")
    comparison.add_argument("--wide", action="store_const", dest="comparison", const="--wide",
                            help="Also try 64 inputs")
    args = parser.parse_args()
    files = args.inputs
    directory = len(files) == 1 and files[0].is_dir()
    if directory:
        files = sorted(p for p in files[0].iterdir()
                       if not p.name.startswith('.') and not p.is_symlink() and p.is_file())
    legacy_only = args.comparison not in (None, '--neural', '--wide')
    legacy = (directory and args.sector_maps and not (args.profile or args.share or args.quick or args.report)
              and (legacy_only or sum(p.suffix.lower() == '.nes' for p in files) >= 40))
    if legacy_only and not legacy:
        parser.error('The legacy NES comparison flags require a Famicom directory')
    if not files or any(not f.is_file() for f in files):
        parser.error('Provide existing files or one nonempty directory')
    with tempfile.TemporaryDirectory(prefix="taterpak-benchmark-") as tmp:
        root = Path(tmp).resolve()
        if legacy:
            run(args.inputs[0].resolve(), root, args.comparison)
        else:
            group.execute(files, group.build_worker(root), args, args.comparison == '--wide')
