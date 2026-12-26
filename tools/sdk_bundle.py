"""Bundle the native C SDK from a Release build with static codecs."""
import argparse
import ctypes
import gzip
import hashlib
import io
from pathlib import Path
import platform
import re
import subprocess
import tarfile

from linux_bundle import TARGETS, check_elf_machine
from source_bundle import RELEASE, ROOT


def mac_files(lib, prefix):
    subprocess.run(["codesign", "--verify", "--strict", lib], check=True)
    deps = subprocess.check_output(["otool", "-L", lib], text=True).splitlines()[1:]
    if (deps[0].split()[0] != "@rpath/" + lib.name or
            any(not d.strip().startswith("/usr/lib/") for d in deps[1:])):
        raise ValueError("Check the macOS install name and static codec configuration")
    notices = {
        "flac": (prefix / "opt/flac/COPYING.Xiph").read_bytes(),
        "libogg": (prefix / "opt/libogg/COPYING").read_bytes(),
        "zstd": (prefix / "opt/zstd/LICENSE").read_bytes(),
    }
    header = (prefix / "include/lz4.h").read_bytes()
    notices["lz4"] = header[:header.index(b"*/") + 2] + b"\n"
    if b"Redistribution" not in notices["lz4"]:
        raise ValueError("Missing LZ4 license")
    build = subprocess.check_output(["vtool", "-show-build", lib], text=True)
    minimum = re.search(r"minos\s+([\d.]+)", build)[1]
    return notices, f"Apple silicon, macOS {minimum} or later. Uses system libraries."


def linux_files(lib, target):
    check_elf_machine(lib, target)
    dynamic = subprocess.check_output(["readelf", "-d", lib], text=True)
    needed = set(re.findall(r"NEEDED.*?\[(.*?)\]", dynamic))
    allowed = {"libcrypto.so.3", "libz.so.1", "libc.so.6", "libm.so.6",
               "libstdc++.so.6", "libgcc_s.so.1", target.loader}
    if (not needed or needed - allowed or f"Library soname: [{lib.name}]" not in dynamic
            or "RUNPATH" in dynamic or "RPATH" in dynamic):
        raise ValueError("Check the Linux SONAME, search paths and static codec configuration")
    notices = {}
    for package in ("libflac-dev", "libogg-dev", "libzstd-dev", "liblz4-dev"):
        notices[package] = (Path("/usr/share/doc") / package / "copyright").read_bytes()
    os_name = platform.freedesktop_os_release()["PRETTY_NAME"]
    return notices, f"Built on {os_name} {target.label}. Requires " + ", ".join(sorted(needed)) + "."


def write_bundle(target, files, library_alias=None):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as stream, \
            tarfile.open(fileobj=stream, mode="w") as tar:
        for path, data in sorted(files.items()):
            item = tarfile.TarInfo(f"{target}/{path}")
            item.size = len(data)
            item.mode = 0o755 if path.startswith("lib/") or path in ("taterpak", "tater-iso2god") else 0o644
            tar.addfile(item, io.BytesIO(data))
        if library_alias:
            link, binary = library_alias
            alias = tarfile.TarInfo(f"{target}/lib/{link}")
            alias.type, alias.linkname, alias.mode = tarfile.SYMTYPE, binary, 0o755
            tar.addfile(alias)
    output = ROOT / "dist" / f"{target}.tar.gz"
    output.parent.mkdir(exist_ok=True)
    with output.open("xb") as dst:
        dst.write(buf.getvalue())
    print(hashlib.sha256(buf.getvalue()).hexdigest(), output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--brew-prefix", type=Path, default=Path("/opt/homebrew"))
    args = parser.parse_args()
    header = (ROOT / "include/taterpak/taterpak.h").read_text()
    abi = int(re.search(r"^#define TPAK_ABI_VERSION (\d+)u$", header, re.MULTILINE)[1])
    system = platform.system()
    machine = platform.machine()
    if system == "Darwin" and machine == "arm64":
        system, arch, link, binary = "macos", "arm64", "libtaterpak.dylib", f"libtaterpak.{abi}.dylib"
        notices, requirements = mac_files(args.build / binary, args.brew_prefix)
    elif system == "Linux":
        arch = next((name for name, target in TARGETS.items() if target.machine == machine), None)
        if arch is None:
            raise ValueError(f"Unsupported Linux SDK architecture {machine}")
        system, link, binary = "linux", "libtaterpak.so", f"libtaterpak.so.{abi}"
        notices, requirements = linux_files(args.build / binary, TARGETS[arch])
    else:
        raise ValueError("Expected a macOS ARM64, Linux ARM64 or Linux x86-64 build")
    library = ctypes.CDLL(str((args.build / binary).resolve()))
    library.tpak_version.restype = ctypes.c_char_p
    if library.tpak_version().decode() != RELEASE or library.tpak_abi_version() != abi:
        raise ValueError("Header and binary versions must match")
    target = f"TaterPak-{RELEASE}-{system}-{arch}-sdk"
    readme = f"""TaterPak {RELEASE} C SDK
{requirements}

Compile the example from the extracted SDK directory.

cc -std=c99 -Iinclude examples/frontend.c -Llib -ltaterpak -Wl,-rpath,"$PWD/lib" -o frontend
./frontend list /path/to/Game.tpak
./frontend load /path/to/Game.tpak

Recompile if you move the SDK. See C-API.md for file playback, lifetime
rules and the optional libretro example. The CLI is available separately.

TaterPak is MIT licensed. See LICENSE and the bundled notices in licenses/.
"""
    files = {p: (ROOT / p).read_bytes() for p in (
        "LICENSE", "C-API.md", "COMPATIBILITY.md", "FORMAT.md", "include/taterpak/taterpak.h", "examples/frontend.c",
        "examples/libretro_frontend.c")}
    files.update({f"licenses/{key}.txt": value for key, value in notices.items()})
    files["README.txt"] = readme.encode()
    files[f"lib/{binary}"] = (args.build / binary).read_bytes()
    write_bundle(target, files, (link, binary))
    if system == "macos":
        cli = (args.build / "taterpak").resolve()
        subprocess.run(["codesign", "--verify", "--strict", cli], check=True)
        deps = subprocess.check_output(["otool", "-L", cli], text=True).splitlines()[1:]
        if any(not dep.strip().startswith("/usr/lib/") for dep in deps):
            raise ValueError("The macOS CLI must link only system libraries")
        if not subprocess.check_output([cli, "--version"], text=True).startswith(f"TaterPak {RELEASE} "):
            raise ValueError("Header and CLI versions must match")
        cli_files = {name: data for name, data in files.items() if name.startswith("licenses/") or name == "LICENSE"}
        cli_files["taterpak"] = cli.read_bytes()
        converter = args.build / "tater-iso2god"
        subprocess.run([converter, "--version"], check=True, capture_output=True)
        cli_files["tater-iso2god"] = converter.read_bytes()
        cli_files["licenses/iso2god.txt"] = (ROOT / "third_party/iso2god/LICENSE").read_bytes()
        cli_files["README.txt"] = (
            f"TaterPak {RELEASE} CLI\n{requirements}\n\n"
            "Open Terminal in the extracted directory. Run ./taterpak --help.\n"
            "See https://github.com/TaterTotterson/TaterPak for usage and SDK documentation.\n"
            "See LICENSE and the bundled notices in licenses/.\n"
        ).encode()
        write_bundle(f"TaterPak-{RELEASE}-macos-arm64", cli_files)


if __name__ == "__main__":
    main()
