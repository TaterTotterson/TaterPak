# Using libtaterpak in a frontend

The [C99 header](include/taterpak/taterpak.h) exposes one game per handle. A game contains a single member or a matching BIN/CUE pair. TaterPak 1.0 uses C ABI 2. Check `tpak_abi_version() == TPAK_ABI_VERSION` before using a shared library and use a library release that includes every entry point your app calls. [C ABI compatibility policy](COMPATIBILITY.md#c-library)

## Try the SDK

The library, header and examples are available under the [MIT License](LICENSE). Include the license with your distribution and retain the notices for any bundled third-party components.

Extract the SDK for your platform. See its README.txt for system requirements. In the extracted directory, build the [C example](examples/frontend.c) and give it one or more local archives.

```sh
cc -std=c99 -Iinclude examples/frontend.c -Llib -ltaterpak -Wl,-rpath,"$PWD/lib" -o frontend
./frontend list /path/to/Games/*.tpak
./frontend load /path/to/Game.tpak
./frontend play /path/to/Game.tpak
./frontend files /path/to/Game.tpak
```

The example prints metadata and closes each handle. A temporary filename printed by `files` expires before the example exits. For a running emulator, keep the handle open through unloading.

When embedding the source tree, enable C and C++ in your CMake project. Use `add_subdirectory(TaterPak)` followed by `target_link_libraries(my_frontend PRIVATE TaterPak::c)`. This selects the shared library by default. Configure with `-DTATERPAK_SHARED_C=OFF` to link the static library and its C++ dependencies. The self-contained Linux CLI configuration also selects static linking.

## Choose a loading method

| Operation | Purpose | Successful result |
| --- | --- | --- |
| `tpak_inspect` | Scan an archive without decoding it | Index metadata and expected hashes, `verified == 0` |
| `tpak_verify` | Check the complete payload and restored hashes | Verified metadata |
| `tpak_load` | Require in-memory data up to a strict combined byte limit | Verified member buffers |
| `tpak_open_for_play` | Use memory when the game fits, or request files | Verified buffers or private temporary paths |
| `tpak_open_reader`, `tpak_read_at` | Read parts of a member without unpacking it | A reader for one directly stored member |
| `tpak_pack` | Create a new .tpak in a separate directory | Verified metadata with the published archive path |
| `tpak_unpack` | Restore to a separate directory | Verified persistent paths |

For a catalog, enumerate the .tpak files in your application and call `tpak_inspect` once per archive. Copy the fields your catalog needs before closing. Inspect checks the index digest. Only a successful full decode checks the payload. No separate verification pass is required before loading.

This function opens one nonempty cartridge for a memory-based core. The caller owns the returned handle and passes `tpak_member_at(game, 0)->data` and `size` to its loader.

```c
#include <taterpak/taterpak.h>
#include <stdio.h>

tpak_game *open_cartridge(const char *path) {
    tpak_game *game = NULL;
    if (tpak_load(path, TPAK_DEFAULT_MEMORY_LIMIT, 2, &game) != TPAK_OK) {
        fprintf(stderr, "%s\n", tpak_last_error());
        return NULL;
    }
    const tpak_member *rom = tpak_member_at(game, 0);
    if (tpak_info(game)->member_count != 1 || !rom || !rom->size) {
        tpak_close(game);
        return NULL;
    }
    return game;
}
```

The default example limit is 64 MiB. The limit covers the sum of restored member sizes, including both files of a pair. Metadata, worker memory and temporary reconstruction files are additional. Use one worker to reduce memory on small devices.

Members made with the Switch transform require Python and PyCryptodome for standalone verification and extraction. Switch packing requires a readable `prod.keys` file. The C++ API and CLI can supply a custom keys path.

- `tpak_load` returns `TPAK_LIMIT_EXCEEDED` if the restored bytes exceed the limit. A zero limit accepts only an empty payload. Empty members have a null data pointer.
- `tpak_open_for_play(path, limit, temp_parent, workers, &game)` with a positive limit chooses files only when the game exceeds that limit. Integrity failures and allocation failures return errors. Zero forces files. Choose this mode only when the core can consume a filename. The memory limit does not cap disk usage.
- Check `tpak_info(game)->storage` for `TPAK_MEMORY` or `TPAK_TEMP_FILES`. Use `member->data` for memory or `member->path` for files. For BIN/CUE games, identify the cue sheet by name and keep both members together. TaterPak preserves the cue text and never follows its references. Use trusted cue sheets with external players.
- A null temporary parent selects the system temporary directory. Otherwise pass an existing writable directory. Each session gets a unique subdirectory. Unload the core and close its files first, then call `tpak_close(game)` once. Cleanup removes temporary members by name and tries to remove the empty directory. Extra files such as saves remain. Use a separate persistent save directory because the OS can purge temporary storage. A crash or locked file can leave a temporary directory behind.

## Read a large member on demand

Use the zero-based member index from `tpak_inspect`. A `tpak_reader` owns its archive file until `tpak_reader_close`. Keep the archive unchanged and serialize all calls on each reader. Separate readers can be used independently. `tpak_reader_size` reports the logical member size. A read across the end of a member returns `TPAK_OK` and a short byte count. At or beyond the end it returns zero bytes. On error, discard the destination contents.

```c
tpak_reader *reader = NULL;
if (tpak_open_reader("Game.tpak", 0, &reader) == TPAK_OK) {
    unsigned char sector[2048];
    size_t got = 0;
    if (tpak_read_at(reader, 16 * sizeof(sector), sector, sizeof(sector), &got) == TPAK_OK
        && got == sizeof(sector)) {
        /* Pass the sector to the emulator. */
    }
    tpak_reader_close(reader);
}
```

Opening checks the index and scans the compressed payload once. Reads validate each compressed record against that scan and decode only the blocks they need. The reader keeps the last decoded block in memory. Memory also goes toward the block references and codec workspace. Use `tpak_verify` for a full restored SHA-256 check. If opening returns `TPAK_NEEDS_RECONSTRUCTION`, use `tpak_open_for_play` or `tpak_unpack` for that member's archive.

## Read portable metadata

After `tpak_inspect`, call `tpak_get_metadata(game)` for a borrowed view of the title, system, region, optional catalog text, content ID, source size, writer and packing time. Call `tpak_native_id_type(game)` and `tpak_native_id(game)` for the optional platform ID; these return empty strings when no ID was stored. Call `tpak_source_at(game, i)` for the original extension and modification time. These views remain valid until `tpak_close`. Use `tpak_verify` to verify the payload.

## Create and restore archives

Pass a file and an optional matching same-directory BIN/CUE companion to `tpak_pack`. Pass null options for automatic detection and the default 32-input predictor. A zero-initialized `tpak_pack_options` has the same defaults. Choose a profile name or combine `TPAK_PACK_QUICK` and `TPAK_PACK_NO_SECTOR_MAP` with one of `TPAK_PACK_WIDE` or `TPAK_PACK_FAST_LOAD`. Wide and fast-load are mutually exclusive. Supported Stellar Xbox CSOs and Repackinator CCIs expand to ISO by default. To pack a split CCI, pass any numbered part as the input with its siblings in the same folder. Select profile `generic` to preserve an input file byte for byte.

Use `tpak_pack_with_block_size` to choose a power of two from 512 KiB through 64 MiB, specified in bytes. Pass zero for the default. Larger sizes require the `TPAK_PACK_FAST_LOAD` flag. They write revision 6 without a native ID or revision 7 with one. `tpak_archive_block_size` reports the block size from any archive handle. Both functions are additions to C ABI 2. The C++ equivalent is `Options::block_size`, with the result reported in `Archive::block_size`.

The pack and unpack functions require a separate output directory and refuse existing destinations. They never remove source files. Persistent outputs survive `tpak_close`. As with the CLI, publication is exclusive per file. A pair can be partially published if the second move fails.

## Ownership and diagnostics

Paths and names use UTF-8. Pass a fresh output slot for each call. A failed call returns a nonzero status and sets the output handle to null. Read or copy `tpak_last_error()` before the next status-returning operation on this thread. The C boundary catches C++ exceptions. Worker count 0 selects automatic parallelism, and 1 through 32 select an explicit limit.

The handle owns the index, strings, member views and byte buffers. Never free them individually or access them after closing the handle. Member indexes start at zero. An invalid index returns null. `tpak_close(NULL)` is safe. Synchronize closing with any other users of the same handle.

## Test a real libretro core

The [headless example](examples/libretro_frontend.c) accepts one cartridge and calls the core for 60 frames with no input. It chooses the loading method from `need_fullpath`. Bring your own compatible core and `libretro.h`. The SDK includes neither cores nor game files.

From the source tree with Python 3.10 or newer, configure one core at a time using its absolute path and the directory containing the header.

```sh
cmake -S . -B build/retro -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON \
  -DTATERPAK_LIBRETRO_INCLUDE=/path/to/headers \
  -DTATERPAK_LIBRETRO_CORE=/path/to/gambatte_libretro.so
cmake --build build/retro --parallel 4
ctest --test-dir build/retro -V -R 'gambatte|mednafen_pce_fast'
```

Use `mednafen_pce_fast_libretro.so` to exercise filename loading. The optional tests generate small Game Boy or PC Engine programs, pack each in all three modes, move the source directory aside and check for 60 video frames and a marker written to emulated RAM. They also check temporary cleanup. Both cores passed on Ubuntu 22.04 ARM64. The headless example is a loading test and does not implement controls, save persistence or a display.

To run your own cartridge, set `TPAK_LIBRETRO_SYSTEM_DIR` and `TPAK_LIBRETRO_SAVE_DIR` to existing directories before launching `./build/retro/tpak_libretro Game.tpak`. The tested PC Engine core requires the system directory even for cartridges. The tests supply both directories automatically.

## Rebuild the SDK

On Apple silicon with Homebrew or Ubuntu 22.04 on ARM64 or x86-64, install the development packages from the source README and use a fresh Release build with `-DTATERPAK_STATIC_CODECS=ON` and `-DTATERPAK_SHARED_C=ON`. Run `python3 -B tools/sdk_bundle.py build/native` with the corresponding build directory. This packages the shared library, header, examples and codec notices under `dist`. The Linux SDKs use the system C++ runtime, zlib and OpenSSL 3.
