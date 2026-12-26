"""An Xbox 360 ISO is converted into a complete trimmed GoD TPAK set."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile


def main() -> None:
    cli = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        iso = root / "Game.ISO"
        iso.write_bytes(b"synthetic disc")
        converter = root / "tater-iso2god"
        converter.write_text("""#!/usr/bin/env python3
import pathlib, struct, sys
assert sys.argv[1] == '--trim'
assert pathlib.Path(sys.argv[2]).read_bytes() == b'synthetic disc'
content = pathlib.Path(sys.argv[3]) / '1234ABCD' / '00007000'
content.mkdir(parents=True)
header = bytearray(0xb000)
header[:4] = b'LIVE'
struct.pack_into('>I', header, 0x340, 0xad0e)
struct.pack_into('>I', header, 0x344, 0x7000)
struct.pack_into('>I', header, 0x360, 0x1234ABCD)
struct.pack_into('<I', header, 0x3a0, 1)
struct.pack_into('>I', header, 0x3a4, 32)
(content / 'ABCDEF01').write_bytes(header)
data = content / 'ABCDEF01.data'
data.mkdir()
(data / 'Data0000').write_bytes(b'GoD data' * 1024)
""")
        converter.chmod(converter.stat().st_mode | stat.S_IXUSR)
        env = dict(os.environ, TATERPAK_ISO2GOD=str(converter))
        for option in ("--system", "--profile"):
            out = root / option.removeprefix("--")
            subprocess.run([cli, "pack", option, "xbox360", "--fast-load", "--threads", "1",
                            "-o", out, iso], check=True, env=env, capture_output=True, text=True)
            base = out / "Game [1234ABCD]" / "00007000"
            archives = [base / "ABCDEF01.tpak", base / "ABCDEF01.data" / "Data0000.tpak"]
            assert all(archive.is_file() for archive in archives)
            for archive, member in zip(archives, ["ABCDEF01", "Data0000"]):
                info = subprocess.check_output([cli, "info", "--json", archive], text=True)
                row, = json.loads(info)
                assert row["system"] == "xbox360"
                assert [item["name"] for item in row["members"]] == [member]
                subprocess.run([cli, "verify", archive], check=True, capture_output=True)
        assert iso.read_bytes() == b"synthetic disc"
        invalid = root / "NotGoD.bin"
        invalid.write_bytes(b"ordinary data")
        rejected = subprocess.run([cli, "pack", "--system", "xbox360", "-o", root / "Invalid", invalid],
                                  env=env, capture_output=True, text=True)
        assert rejected.returncode != 0
        assert not (root / "Invalid" / "NotGoD.tpak").exists()


if __name__ == "__main__":
    main()
