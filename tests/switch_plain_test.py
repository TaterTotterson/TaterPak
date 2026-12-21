"""Run a real Switch round trip when user-owned fixtures are configured."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            sha.update(chunk)
    return sha.hexdigest()


sample = os.getenv("TATERPAK_TEST_SWITCH_SAMPLE")
keys = os.getenv("TATERPAK_TEST_SWITCH_KEYS")
if not sample or not keys:
    print("skipped: set TATERPAK_TEST_SWITCH_SAMPLE and TATERPAK_TEST_SWITCH_KEYS")
    sys.exit(0)

source = Path(sample)
assert source.is_file() and Path(keys).is_file()
assert source.suffix.lower() in (".nsp", ".xci", ".nsz", ".xcz")
binary = sys.argv[1]
with tempfile.TemporaryDirectory(prefix="tpak-switch-") as temporary:
    root = Path(temporary)
    packed = root / "packed"
    subprocess.run([binary, "pack", "--switch-keys", keys, "--quick", "--fast-load", "-o", str(packed), str(source)], check=True)
    archive = packed / (source.stem + ".tpak")
    result = subprocess.run([binary, "info", "--json", str(archive)], capture_output=True, text=True, check=True)
    info = json.loads(result.stdout)[0]
    member = info["members"][0]
    assert info["version"] == 5
    assert member["reconstruction"] == "switch"
    assert member["expanded_nsz"] == (source.suffix.lower() == ".nsz")
    assert member["expanded_xcz"] == (source.suffix.lower() == ".xcz")
    subprocess.run([binary, "verify", str(archive)], check=True)
    restored = root / "restored"
    subprocess.run([binary, "unpack", "-o", str(restored), str(archive)], check=True)
    output = restored / member["name"]
    assert digest(output) == member["sha256"]
    if source.suffix.lower() in (".nsp", ".xci"):
        assert digest(output) == digest(source)
