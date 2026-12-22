TaterPak @VERSION@ for Linux ARM64
Lossless Neural ROM Compression
Small potatoes. Big collections.

Use this build on 64-bit ARM Linux. Check with uname -m for aarch64.
It targets ARMv8-A and includes the codecs, musl and the C++ runtime.
No Python or shared libraries are required. The program has been tested
on ARM64 Linux in Docker. Physical Raspberry Pi and handheld tests are pending.

Extract the package on a filesystem that allows executable files. From
the extracted folder run these commands with your own game path.

    ./taterpak --version
    ./taterpak pack "/path/to/Game.nes"
    ./taterpak list TaterPak-Packed --json
    ./taterpak verify "TaterPak-Packed/Game.tpak"
    ./taterpak unpack "TaterPak-Packed/Game.tpak"

Pack creates a verified .tpak for each game in TaterPak-Packed. Unpack
writes verified files to TaterPak-Unpacked. Both folders are relative to
your current directory. Use -o DIR to choose another folder. Inputs and
existing outputs stay in place. Use verify to check an archive before relying on it.

Automatic mode uses up to two workers in this package. Use --threads 1 to
reduce memory use, or set a higher worker count on a larger system.
Compression defaults to 32 neural inputs. Choose --64 for an extra model
trial or --fast-load to favor quick startup. More workers, large discs
and the 64-input model can require additional memory. Disc preparation
may also need substantial temporary space. Set TMPDIR to a writable
directory on a disk with enough space if /tmp is memory-backed.

Pass both files of a matching BIN/CUE pair together. Supported Stellar
Xbox CSOs restore as ISO by default. Use --profile cso for exact CSO
recovery. Default archives use TPKX revision 5. With --fast-load, --block-size
can select larger blocks and write revision 6.
