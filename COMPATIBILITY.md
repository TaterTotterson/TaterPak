# TaterPak 1.0 compatibility

The stable compatibility commitment starts with `1.0.0`.

## Archives

Later 1.x releases will read standard revision 5 and revision 6 TPAKs written by earlier stable 1.x releases and recover their member names and bytes exactly. Default 512 KiB packs without a native platform ID still use revision 5; larger blocks without one use revision 6. Archives carrying a native platform ID use revision 7 and require an updated reader. The commitment applies to the bytes the archive exposes for restoration. An input conversion such as Stellar CSO to XISO stores the expanded image. The original CSO can be preserved by selecting the `cso` profile.

This covers the native standard, wide, quick, and fast-load packing modes and standard disc reconstruction. Encoder choices and the resulting archive bytes may vary between versions. The Switch transform remains experimental and has separate runtime dependencies. The development revisions 3 and 4 were retired before 1.0. [TPKX layout and decoder requirements](FORMAT.md)

## C library

The stable interface is the public [C header](include/taterpak/taterpak.h) at ABI 2. On the same supported platform and architecture, a 1.x shared library will continue to work with clients linked against an earlier stable 1.x SDK. Keep existing symbols, calling conventions, public struct layouts, enum values, handle ownership, and documented behavior compatible. A client using newly added entry points needs the SDK version that introduced them or later.

The ABI is identified by `tpak_abi_version()` and by the ABI version in the macOS install name or Linux SONAME. The public C++ API ships as source and a static library. Rebuild C++ clients against the headers and the library from the same release. The archive guarantee is independent of the API used to open the file.

## Release checks

The release workflow checks the tagged version, tests the release builds, and runs the packaged Windows CLI on Windows. The `compatibility` test restores four saved synthetic archives from 1.0.0. It checks expected file names and SHA-256 against an independent manifest. The files cover 32 and 64 inputs, fast-load with repeated blocks, and a BIN/CUE pair that needs sector reconstruction. Keep these fixtures through 1.x and add coverage for new archive capabilities. [Saved archives](tests/compatibility_1.0.json)

Build the [C compatibility client](tests/compatibility_client.c) once per platform against the baseline SDK. Save the executable with the release's test artifacts. On macOS and Linux, the commands below link it to a library next to the executable, then stage the candidate library for a test run. The client checks the library version, metadata, range reads, and full verification.

```sh
python3 tests/compatibility.py build-client /path/to/extracted/baseline-sdk ./baseline-client
python3 tests/compatibility.py check-client ./baseline-client /path/to/extracted/candidate-sdk 1.0.0
```

The 1.0.0 release preserves the fixture manifest and compiled clients as its compatibility baseline. On later releases, use the saved executable in the second command with the candidate's version. Test the extracted CLI and SDK packages on their target platforms and check that they carry the MIT license and the notices for bundled dependencies. Windows packages receive a native smoke test before publication.
