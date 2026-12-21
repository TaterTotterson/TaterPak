"""Exercise C clients in an isolated directory with synthetic inputs."""
import os
from pathlib import Path, PureWindowsPath
import subprocess
import sys
import tempfile


def host_path(path):
    if os.name != 'nt' and PureWindowsPath(path).drive:
        wine = os.environ.get('WINE')
        if not wine:
            raise RuntimeError('Set WINE when running Windows clients on a non-Windows host')
        path = subprocess.check_output([wine, 'winepath.exe', '-u', path], encoding='utf-8').strip()
    return Path(path)


def main(test, example):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        inputs = {"tiny.rom": b"abc", "empty.rom": b"", "game.bin": b"disc",
                  "game.cue": b'FILE "game.bin" BINARY\n'}
        block = bytes((i // 4096 + (i % 64) * 7) % 256 for i in range(512 * 1024))
        inputs["range.rom"] = block + b"R" * len(block) + block + b"tail"
        for name, data in inputs.items():
            (root / name).write_bytes(data)
        scratch = root / "temp"
        scratch.mkdir()
        subprocess.run([test], cwd=root, check=True)
        for name, data in inputs.items():
            if (root / name).read_bytes() != data:
                raise RuntimeError(f"Input changed: {name}")
        if (root / "invalid").exists():
            raise RuntimeError("Rejected input created an output directory")
        saves = list(scratch.glob(".tpak-*/tiny.rom.sav"))
        if len(saves) != 1 or saves[0].read_bytes() != b"save" or (
                set(scratch.rglob("*")) != {saves[0], saves[0].parent}):
            raise RuntimeError("Incorrect temporary file cleanup")
        for mode, expected in [("list", "index only"), ("load", "First byte in memory  61"),
                               ("play", "First byte in memory  61"), ("files", "Temporary file  ")]:
            text = subprocess.check_output([example, mode, "packs/tiny.tpak"], cwd=root, encoding="utf-8")
            if expected not in text or "tiny.rom" not in text:
                raise RuntimeError(text)
            if mode == "files":
                output = host_path(text.split(expected)[1].strip())
                if output.parent.exists():
                    raise RuntimeError(f"Frontend left its temporary directory behind: {output.parent}")


if __name__ == "__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
