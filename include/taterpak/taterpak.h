#ifndef TATERPAK_H
#define TATERPAK_H

#include <stddef.h>
#include <stdint.h>

#if defined(_WIN32) && defined(TPAK_BUILD_DLL)
#define TPAK_API __declspec(dllexport)
#elif defined(_WIN32) && defined(TPAK_USE_DLL)
#define TPAK_API __declspec(dllimport)
#elif defined(__GNUC__)
#define TPAK_API __attribute__((visibility("default")))
#else
#define TPAK_API
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* The C interface, application release and archive revision have separate versions. */
#define TPAK_ABI_VERSION 2u
#define TPAK_DEFAULT_MEMORY_LIMIT (UINT64_C(64) << 20)

typedef struct tpak_game tpak_game;
typedef struct tpak_reader tpak_reader;
typedef int32_t tpak_status;
enum {
    TPAK_OK = 0,
    TPAK_INVALID_ARGUMENT = 1,
    TPAK_LIMIT_EXCEEDED = 2,
    TPAK_OUT_OF_MEMORY = 3,
    TPAK_IO_ERROR = 4,
    TPAK_FAILED = 5,
    TPAK_NEEDS_RECONSTRUCTION = 6
};

enum {
    TPAK_METADATA = 0,
    TPAK_MEMORY = 1,
    TPAK_TEMP_FILES = 2,
    TPAK_FILES = 3
};

typedef struct tpak_archive_info {
    const char *archive_path;
    uint64_t archive_bytes;
    uint64_t restored_bytes;
    uint32_t member_count;
    uint32_t revision;
    uint32_t width;
    uint32_t verified;
    uint32_t storage;
} tpak_archive_info;

typedef struct tpak_metadata {
    const char *content_id, *writer, *system, *system_name, *title, *region;
    const char *year, *genre, *developer, *publisher, *description;
    uint64_t source_bytes, packed_at;
} tpak_metadata;

typedef struct tpak_source {
    const char *original_extension;
    int64_t modified_at; /* Unix seconds, zero if unknown. */
} tpak_source;

typedef struct tpak_member {
    const char *name;
    const char *profile;
    const char *sha256;
    const char *reconstruction;
    uint64_t size;
    uint64_t stored_size;
    uint32_t blocks;
    uint32_t expanded_cso; /* Legacy flag for an expanded Xbox CSO or CCI. */
    const uint8_t *data; /* Only for TPAK_MEMORY. NULL for an empty member. */
    const char *path;    /* Only for TPAK_FILES or TPAK_TEMP_FILES. */
} tpak_member;

enum {
    TPAK_PACK_WIDE = 1u,
    TPAK_PACK_FAST_LOAD = 2u,
    TPAK_PACK_QUICK = 4u,
    TPAK_PACK_NO_SECTOR_MAP = 8u
};

typedef struct tpak_pack_options {
    const char *profile; /* NULL selects automatic detection. */
    uint32_t flags;
    uint32_t threads;
} tpak_pack_options;

TPAK_API uint32_t tpak_abi_version(void);
TPAK_API const char *tpak_version(void);
/* Borrowed diagnostic until the next status-returning call on this thread. */
TPAK_API const char *tpak_last_error(void);

/* Paths are UTF-8. Use 0 for automatic worker selection or 1-32 explicitly.
   Pass a fresh out slot. On failure *out is NULL. Close each success once. */
TPAK_API tpak_status tpak_inspect(const char *archive, tpak_game **out);
TPAK_API tpak_status tpak_verify(const char *archive, uint32_t threads, tpak_game **out);
/* Strict combined restored-byte limit. Codec workspace is additional. */
TPAK_API tpak_status tpak_load(const char *archive, uint64_t max_bytes, uint32_t threads,
                               tpak_game **out);
/* Above memory_limit, use a private directory under temp_parent (NULL for system
   temp). Zero forces file mode. Close the emulator's files before closing the game. */
TPAK_API tpak_status tpak_open_for_play(const char *archive, uint64_t memory_limit,
                                        const char *temp_parent, uint32_t threads, tpak_game **out);
/* Persistent outputs. Supply one file, optionally with its matching BIN/CUE
   companion. NULL options select the same defaults as the CLI. */
TPAK_API tpak_status tpak_pack(const char *input, const char *companion, const char *output_dir,
                               const tpak_pack_options *options, tpak_game **out);
/* A power of two in bytes from 512 KiB through 64 MiB. Zero keeps the default.
   Sizes above 512 KiB require TPAK_PACK_FAST_LOAD. */
TPAK_API tpak_status tpak_pack_with_block_size(const char *input, const char *companion,
                                              const char *output_dir, const tpak_pack_options *options,
                                              uint32_t block_size, tpak_game **out);
TPAK_API tpak_status tpak_unpack(const char *archive, const char *output_dir, uint32_t threads,
                                 tpak_game **out);

/* These read-only views, including strings and data, live until tpak_close.
   NULL handles and out-of-range zero-based member indexes return NULL. */
TPAK_API const tpak_archive_info *tpak_info(const tpak_game *game);
/* Decoded block size in bytes, or zero for a NULL handle. */
TPAK_API uint32_t tpak_archive_block_size(const tpak_game *game);
TPAK_API const tpak_metadata *tpak_get_metadata(const tpak_game *game);
/* Optional platform ID; empty string for archives without one. Borrowed until close. */
TPAK_API const char *tpak_native_id_type(const tpak_game *game);
TPAK_API const char *tpak_native_id(const tpak_game *game);
TPAK_API const tpak_source *tpak_source_at(const tpak_game *game, uint32_t index);
TPAK_API const tpak_member *tpak_member_at(const tpak_game *game, uint32_t index);
TPAK_API void tpak_close(tpak_game *game);

/* Open one direct member for positional reads without restoring the whole file.
   The member index is zero-based. Keep the archive unchanged while open.
   Serialize operations on each reader, including close. */
TPAK_API tpak_status tpak_open_reader(const char *archive, uint32_t member, tpak_reader **out);
TPAK_API uint64_t tpak_reader_size(const tpak_reader *reader);
/* TPAK_OK reports a short read at EOF, or zero bytes at/past EOF.
   On error bytes_read is zero and the destination may contain partial data. */
TPAK_API tpak_status tpak_read_at(tpak_reader *reader, uint64_t offset, void *destination,
                                 size_t length, size_t *bytes_read);
TPAK_API void tpak_reader_close(tpak_reader *reader);

#ifdef __cplusplus
}
#endif
#endif
