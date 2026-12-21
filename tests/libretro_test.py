"""Run synthetic cartridges through memory and filename-based libretro cores."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def game_boy():
    rom = bytearray(32768)
    rom[0x100:0x104] = bytes.fromhex("00 c3 50 01")  # NOP, JP $0150
    rom[0x104:0x10c] = bytes.fromhex("ce ed 66 66 cc 0d 00 0b")  # detection prefix
    rom[0x134:0x13e] = b"TPAK PROBE"
    # DI, LD HL,$C000, four writes to emulated work RAM, then loop forever.
    program = bytearray.fromhex("f3 21 00 c0")
    for byte in b"TPAK":
        program.extend((0x36, byte, 0x23))
    program.extend((0x18, 0xfe))
    rom[0x150:0x150 + len(program)] = program
    rom[0x14d] = (-25 - sum(rom[0x134:0x14d])) & 255
    rom[0x14e:0x150] = (sum(rom) & 65535).to_bytes(2, "big")
    return rom


def pc_engine():
    rom = bytearray(8192)
    # SEI, CSH, CLD. Map RAM bank $F8 to $2000, write the marker, then spin.
    program = bytearray.fromhex("78 d4 d8 a9 f8 53 02")
    for offset, byte in enumerate(b"TPAK"):
        program.extend((0xa9, byte, 0x8d, offset, 0x20))
    program.extend((0x80, 0xfe))
    rom[:len(program)] = program
    rom[-2:] = b"\x00\xe0"  # reset vector
    return rom


if __name__ == "__main__":
    cli, frontend = [Path(arg).resolve() for arg in sys.argv[1:3]]
    filename, cartridge, route = {
        "gambatte": ("Probe.gb", game_boy, "memory"),
        "mednafen_pce_fast": ("Probe.pce", pc_engine, "temporary file"),
    }[sys.argv[3]]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        inputs = root / "inputs"
        scratch = root / "scratch"
        for folder in (inputs, scratch, root / "system", root / "saves"):
            folder.mkdir()
        env = dict(os.environ, TMPDIR=str(scratch), TMP=str(scratch), TEMP=str(scratch),
                   TPAK_LIBRETRO_SYSTEM_DIR=str(root / "system"),
                   TPAK_LIBRETRO_SAVE_DIR=str(root / "saves"))
        source = inputs / filename
        source.write_bytes(cartridge())
        for mode, flags in [("default", []), ("wide", ["--64"]), ("fast", ["--fast-load"])]:
            subprocess.run([cli, "pack", source, "-o", mode, *flags], cwd=root, check=True)
        inputs.rename(root / "offline")
        for mode in ("default", "wide", "fast"):
            output = subprocess.check_output([frontend, root / mode / "Probe.tpak", "--probe"],
                                             cwd=root / mode, env=env, text=True)
            print(output, end="")
            if f"{filename}  {route}  60 video frames" not in output or any(scratch.iterdir()):
                raise RuntimeError("Wrong playback route, frame count or temporary file cleanup")
            if list((root / mode).iterdir()) != [root / mode / "Probe.tpak"]:
                raise RuntimeError("Unexpected file created beside the archive")
