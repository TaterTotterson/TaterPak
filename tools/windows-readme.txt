TaterPak @VERSION@ for Windows x64
Lossless Neural ROM Compression
Small potatoes. Big collections.

Extract this ZIP to a writable folder and open PowerShell there. TaterPak
is a portable command-line program. It needs no installer or extra codecs.
This unsigned package was cross-compiled with MinGW-w64. See the release
verification notes for the platforms used to test it.
Use verify to check an archive before relying on it. Default archives without a
native platform ID use TPKX revision 5.
With --fast-load, --block-size can select larger blocks. Archives with a native
platform ID use revision 7 and require an updated reader.

Replace the example game path with your own.

    .\taterpak.exe --version
    .\taterpak.exe pack "D:\Games\Game.nes"
    .\taterpak.exe list ".\TaterPak-Packed" --json
    .\taterpak.exe info ".\TaterPak-Packed\Game.tpak"
    .\taterpak.exe verify ".\TaterPak-Packed\Game.tpak"
    .\taterpak.exe unpack ".\TaterPak-Packed\Game.tpak"
    .\taterpak.exe --help

Pack writes a verified archive per game to TaterPak-Packed. Unpack writes
verified files to TaterPak-Unpacked. Both folders are relative to the
current working directory. Originals are preserved. Existing output files
are never overwritten. Use -o DIR to choose a different output folder.

Pass a folder to process its top-level files, or pass individual files.
Pass a matching BIN and CUE together. Supported Stellar Xbox CSO images
expand to Xbox ISO by default. Use --profile cso for exact CSO recovery.
Large disc images may require several times their size in free space.

The default tries 32 neural inputs. Pack with --64 to also try 64 inputs,
or --fast-load for faster startup at the cost of potentially larger files.
Use --threads 1 with pack, verify or unpack to reduce peak memory.
