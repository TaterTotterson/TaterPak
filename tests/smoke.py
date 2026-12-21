"""Exercise all benchmark paths with synthetic images and no external ROMs."""

from pathlib import Path
import random
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

PROJECT = Path(__file__).resolve().parents[1]


def main():
    # Every other image includes CHR-ROM. The timing sample needs 40 images.
    rng = random.Random(42)
    with TemporaryDirectory(prefix="taterpak-test-") as tmp:
        source = Path(tmp)
        for name in ("graphics", "cpu6502", "tables", "dictionary", "delta", "neural"):
            unit = source / (name + "-test")
            subprocess.run(
                ["clang++", "-std=c++17", "-O2", "-ffp-contract=off",
                 str(PROJECT / "tests" / (name + ".cpp")), "-lz", "-o", str(unit)],
                check=True,
            )
            if name == "neural":
                scalar = source / "scalar-test"
                subprocess.run(
                    ["clang++", "-std=c++17", "-O2", "-ffp-contract=off", "-DTATERCRUNCH_SCALAR",
                     str(PROJECT / "tests/neural.cpp"), "-lz", "-o", str(scalar)],
                    check=True,
                )
                subprocess.run([str(unit), "optimized.bin"], cwd=source, check=True)
                subprocess.run([str(scalar), "scalar.bin"], cwd=source, check=True)
                assert (source / "optimized.bin").read_bytes() == (source / "scalar.bin").read_bytes()
            else:
                subprocess.run([str(unit)], cwd=source, check=True)

        for i in range(40):
            has_tiles = i % 2
            header = b"NES\x1a" + bytes([1, has_tiles]) + bytes(10)
            # Exercise the CPU option on both CHR-ROM and CHR-RAM images.
            if i % 4 >= 2:
                program = bytearray()
                for _ in range(2048):
                    # LDA immediate, STA zero page, LDX immediate, BNE.
                    program.extend((0xA9, rng.randrange(256), 0x85, rng.randrange(256),
                                    0xA2, rng.randrange(256), 0xD0, 0xF8))
                image = header + program
            elif i % 8 == 1:
                # Keep the same random draws as the 512-byte block fixture below.
                noise = rng.randbytes(512)
                # Fixed-width rows with a wrapping little-endian address field.
                program = bytearray()
                for row in range(2048):
                    address = 0x8000 + row * 19
                    program.extend((address & 255, (address >> 8) & 255, row & 255,
                                    i, 0x80, noise[row % 512], 0, (3 * row) & 255))
                image = header + program
            elif i == 0:
                program = bytes([0xFF]) * 16384
                image = header + program
            else:
                image = header + rng.randbytes(512) * 32
            if has_tiles:
                # Related bitplanes, varied strokes and repeated tiles.
                for _ in range(512):
                    low = bytes(rng.choice((0, 24, 60, 126, 255)) for _ in range(8))
                    image += low + bytes((row >> 1) | row for row in low)
            (source / f"Sample {i:02d}.nes").write_bytes(image)

        def benchmark(*options):
            result = subprocess.run(
                [sys.executable, str(PROJECT / "benchmarks/benchmark.py"),
                 *options, str(source)],
                cwd=PROJECT, check=True, text=True, stdout=subprocess.PIPE,
            )
            print(result.stdout, end="")
            assert "verified 40 p50/p95" in result.stdout
            return result.stdout

        original = benchmark()
        graphics = benchmark("--graphics")
        assert "CHR bytes 163840 in 20 games, unchanged 20" in graphics
        baseline = int(re.search(r"file size (\d+)", original)[1])
        control = int(re.search(r"original payload \d+ fixed-mode archive (\d+)", graphics)[1])
        assert baseline == control
        match = re.search(r"mode bytes 40 archive (\d+) net saved (-?\d+)", graphics)
        archive, savings = map(int, match.groups())
        assert sum(map(int, re.findall(r"chosen (\d+)", graphics))) == 20
        assert archive <= baseline + 40 and baseline - archive == savings

        cpu = benchmark("--cpu")
        assert f"mode bytes 40 archive {archive} net saved {savings}" in cpu
        assert "PRG bytes 655360" in cpu
        counts = re.search(r"CPU wins (\d+) ties (\d+) larger (\d+)", cpu)
        wins, ties, larger = map(int, counts.groups())
        assert wins + ties + larger == 40 and wins > 0 and ties >= 1
        sizes = re.search(r"CPU selected payload \d+ mode bytes 40 archive (\d+) "
                          r"saved vs graphics (\d+)", cpu)
        total, gain = map(int, sizes.groups())
        assert total < archive and total + gain == archive

        tables = benchmark("--tables")
        assert f"mode bytes 40 archive {total} saved vs graphics {gain}" in tables
        wins, ties, larger = map(int, re.search(
            r"Table wins (\d+) ties (\d+) larger (\d+)", tables).groups())
        assert wins + ties + larger == 40 and wins > 0
        selected, saved = map(int, re.search(
            r"Tables selected payload \d+ mode bytes 40 archive (\d+) saved vs CPU (\d+)",
            tables).groups())
        always = int(re.search(r"Tables always archive (\d+)", tables)[1])
        assert selected + saved == total and selected < total and selected <= always

        # Shift a repeated sequence to a different offset in 32 images. The
        # other eight have independent random data and must keep their streams.
        shared = rng.randbytes(4096)
        for i in range(40):
            path = source / f"Sample {i:02d}.nes"
            image = bytearray(path.read_bytes()[:16] + rng.randbytes(16384 + (i % 2) * 8192))
            if i < 32:
                start = 16 + 7 * i
                image[start:start+len(shared)] = shared
            path.write_bytes(image)
        result = benchmark("--dictionary")
        assert "games smaller 32 " in result and "Dictionary verified 40 " in result
        prior = int(re.search(r"Tables selected payload \d+ mode bytes 40 archive (\d+)", result)[1])
        delta, cost = map(int, re.search(
            r"Payload saved (\d+) raw dictionary \d+ proposed dictionary (\d+)", result).groups())
        packed, gain = map(int, re.search(
            r"Dictionary archive (\d+) saved vs tables (\d+)", result).groups())
        assert packed + gain == prior and gain == delta - cost and gain > 0 and cost > 0

        # A one-byte change every 15 bytes prevents exact matches of length
        # 16 or more. The last eight images have no partner.
        for i in range(40):
            path = source / f"Sample {i:02d}.nes"
            image = bytearray(b"NES\x1a" + bytes([1, 0]) + bytes(10) + rng.randbytes(16384))
            if i < 32:
                if i % 2 == 0:
                    first = rng.randbytes(4096)
                    image[32:32+len(first)] = first
                else:
                    second = bytearray(first)
                    for k in range(12, len(second), 15):
                        second[k] ^= 0x80
                    image[117:117+len(second)] = second
            path.write_bytes(image)
        result = benchmark("--delta")
        assert "Delta exact games smaller 0 " in result and "Delta verified 40 " in result
        assert "Delta edited games smaller 32 " in result
        prior = int(re.search(r"Dictionary archive (\d+)", result)[1])
        total, gain = map(int, re.search(
            r"Delta selected edited archive (\d+) saved vs dictionary (\d+)", result).groups())
        payload, net = map(int, re.search(
            r"Delta edited payload saved (\d+) net saved (\d+)", result).groups())
        cost = int(re.search(r"Delta edited new templates \d+ extra dictionary bytes (\d+)", result)[1])
        assert total + gain == prior and gain == net == payload - cost and gain > 0 and cost > 0

        # Keep shifted and edited passages in half the set, then add files with
        # recurring high nibbles to exercise both new and fallback streams.
        for i in range(16, 40):
            path = source / f"Sample {i:02d}.nes"
            image = bytearray(path.read_bytes())
            for k in range(16, len(image)):
                image[k] = (image[k] & 15) | ((image[k - 1] & 15) << 4)
            path.write_bytes(image)
        result = benchmark("--neural")
        assert "Neural verified 40 " in result
        assert "Delta selected edited" in result
        prior = int(re.search(r"Delta selected edited archive (\d+)", result)[1])
        wins, ties, larger = map(int, re.search(
            r"Neural wins (\d+) ties (\d+) larger (\d+)", result).groups())
        assert wins + ties + larger == 40 and wins > 0 and larger > 0
        total, gain = map(int, re.search(
            r"Neural selected payload \d+ archive (\d+) saved vs delta (\d+)", result).groups())
        always = int(re.search(r"Neural always archive (\d+)", result)[1])
        assert total + gain == prior and gain > 0 and total < always

        # A gap between high nibbles is one of the 64-input histories. Keep
        # the edited pairs and independent data to exercise mixed archives.
        for i in range(16, 40):
            path = source / f"Sample {i:02d}.nes"
            image = bytearray(path.read_bytes()[:16] + rng.randbytes(16384))
            if i < 32:
                table = [rng.randrange(16) << 4 for _ in range(256)]
                for k in range(19, len(image)):
                    if rng.randrange(6):
                        key = (image[k - 1] & 240) + (image[k - 3] >> 4)
                        image[k] = table[key] | (image[k] & 15)
            path.write_bytes(image)
        result = benchmark("--wide")
        assert "Delta selected edited" in result and "Wide verified 40 " in result
        prior = int(re.search(r"Neural selected payload \d+ archive (\d+)", result)[1])
        wins, ties, larger = map(int, re.search(
            r"Wide wins (\d+) ties (\d+) larger (\d+)", result).groups())
        assert wins + ties + larger == 40 and wins > 0 and larger > 0
        total, gain = map(int, re.search(
            r"Wide selected payload \d+ archive (\d+) saved vs neural (\d+)", result).groups())
        always = int(re.search(r"Wide always archive (\d+)", result)[1])
        assert total + gain == prior and gain > 0 and total < always

        # No shared payload means no dictionary section, even a one-byte header.
        for path in source.glob("*.nes"):
            path.write_bytes(path.read_bytes()[:16])
        result = benchmark("--wide")
        assert "games smaller 0 " in result and "saved vs tables 0" in result
        assert "Dictionary verified 40 " in result
        assert "Delta selected fallback " in result and "saved vs dictionary 0" in result
        assert "Delta verified 40 " in result
        assert "Neural verified 40 " in result and "saved vs delta 0" in result
        assert "Wide verified 40 " in result and "saved vs neural 0" in result


if __name__ == "__main__":
    main()
