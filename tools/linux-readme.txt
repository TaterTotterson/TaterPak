TaterPak @VERSION@ for Linux @ARCH@
Lossless Neural ROM Compression
Small potatoes. Big collections.

Use this build when uname -m reports @MACHINE@.
It targets @ISA@ and includes the codecs, musl and the C++ runtime.
Standard archive operations run with the standalone executable.
Switch packages have their own requirements in the supported inputs guide.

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
recovery. Default archives without a native platform ID use TPKX revision 5.
With --fast-load, --block-size
can select larger blocks. Archives with a native platform ID use revision 7
and require an updated reader.
