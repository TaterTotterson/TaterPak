#include <taterpak/taterpak.h>
#include "internal.hpp"

#include <cstdio>

namespace tp = taterpak;
namespace detail = taterpak::detail;
namespace fs = std::filesystem;

// The handle owns all memory returned to C callers. Build the views only
// after the C++ result and UTF-8 path storage are in their final locations.
struct tpak_game {
    tp::LoadedGame result;
    tp::Path temporary;
    std::string archive_path;
    std::vector<std::string> paths;
    std::vector<tpak_member> members;
    tpak_archive_info info{};
    tpak_metadata metadata{};
    std::vector<tpak_source> sources;

    void finish(uint32_t storage) {
        const auto &archive = result.archive;
        archive_path = archive.path.u8string();
        for (const auto &path : archive.outputs)
            paths.push_back(path.u8string());
        info = {archive_path.c_str(), archive.archive_bytes, archive.restored_bytes,
                uint32_t(archive.members.size()), archive.format_revision, archive.width,
                uint32_t(archive.verified), storage};
        const auto &p = archive.metadata;
        metadata = {archive.content_id.c_str(), archive.writer.c_str(), p.system.c_str(),
                    p.system_name.c_str(), p.title.c_str(), p.region.c_str(), p.year.c_str(),
                    p.genre.c_str(), p.developer.c_str(), p.publisher.c_str(), p.description.c_str(),
                    archive.source_bytes, archive.packed_at};
        for (size_t i = 0; i < archive.members.size(); ++i) {
            const auto &m = archive.members[i];
            sources.push_back({m.original_extension.c_str(), m.modified_at});
            const uint8_t *data = nullptr;
            if (storage == TPAK_MEMORY && !result.data.at(i).empty())
                data = result.data[i].data();
            members.push_back({m.name.c_str(), m.profile.c_str(), m.sha256.c_str(),
                               m.reconstruction.c_str(), m.size, m.stored_size, m.blocks,
                               uint32_t(m.expanded_cso), data, paths.empty() ? nullptr : paths.at(i).c_str()});
        }
    }

    ~tpak_game() noexcept {
        if (temporary.empty())
            return;
        // Never recursively delete a folder after exposing it to an emulator.
        // Additional files, such as saves, must survive the session.
        try {
            if (detail::linked_path(temporary))
                return;
            std::error_code ec;
            for (const auto &path : result.archive.outputs)
                if (fs::is_regular_file(fs::symlink_status(path, ec)))
                    fs::remove(path, ec);
            fs::remove(temporary, ec); // Only succeeds if the directory is empty.
        } catch (...) {
            // Cleanup is best effort, including files still open on Windows.
        }
    }
};

struct tpak_reader {
    tp::RangeReader reader;

    tpak_reader(const tp::Path &archive, uint32_t member) : reader(archive, member) {}
};

namespace {
thread_local char last_error[1024]{};

tpak_status failure(tpak_status code, const char *message) noexcept {
    std::snprintf(last_error, sizeof(last_error), "%s", message);
    return code;
}

tp::Path path_of(const char *s) {
    if (!s || !*s || !detail::valid_utf8(s))
        throw std::invalid_argument("Expected a nonempty UTF-8 path");
    return fs::u8path(s);
}

template <typename Work>
tpak_status status_of(Work work) noexcept {
    try {
        work();
        last_error[0] = '\0';
        return TPAK_OK;
    } catch (const detail::NeedsReconstruction &e) {
        return failure(TPAK_NEEDS_RECONSTRUCTION, e.what());
    } catch (const detail::MemoryLimit &e) {
        return failure(TPAK_LIMIT_EXCEEDED, e.what());
    } catch (const std::invalid_argument &e) {
        return failure(TPAK_INVALID_ARGUMENT, e.what());
    } catch (const std::bad_alloc &) {
        return failure(TPAK_OUT_OF_MEMORY, "Not enough memory");
    } catch (const std::system_error &e) {
        return failure(TPAK_IO_ERROR, e.what());
    } catch (const std::exception &e) {
        return failure(TPAK_FAILED, e.what());
    } catch (...) {
        return failure(TPAK_FAILED, "Unknown library error");
    }
}

template <typename Work>
tpak_status create(tpak_game **out, uint32_t threads, Work work) noexcept {
    if (!out)
        return failure(TPAK_INVALID_ARGUMENT, "An output handle is required");
    *out = nullptr;
    if (threads > 32)
        return failure(TPAK_INVALID_ARGUMENT, "Worker count must be between 0 and 32");
    return status_of([&] {
        auto game = std::make_unique<tpak_game>();
        game->finish(work(*game));
        *out = game.release();
    });
}
} // namespace

extern "C" {
uint32_t tpak_abi_version(void) { return TPAK_ABI_VERSION; }
const char *tpak_version(void) { return tp::version; }
const char *tpak_last_error(void) { return last_error; }

tpak_status tpak_inspect(const char *archive, tpak_game **out) {
    return create(out, 0, [&](tpak_game &game) {
        game.result.archive = tp::inspect(path_of(archive));
        return TPAK_METADATA;
    });
}

tpak_status tpak_verify(const char *archive, uint32_t threads, tpak_game **out) {
    return create(out, threads, [&](tpak_game &game) {
        game.result.archive = tp::verify(path_of(archive), threads);
        return TPAK_METADATA;
    });
}

tpak_status tpak_load(const char *archive, uint64_t max_bytes, uint32_t threads, tpak_game **out) {
    return create(out, threads, [&](tpak_game &game) {
        game.result = tp::load(path_of(archive), max_bytes, threads);
        return TPAK_MEMORY;
    });
}

tpak_status tpak_open_for_play(const char *archive, uint64_t memory_limit, const char *temp_parent,
                               uint32_t threads, tpak_game **out) {
    return create(out, threads, [&](tpak_game &game) {
        const auto source = path_of(archive);
        if (memory_limit) {
            try {
                game.result = tp::load(source, memory_limit, threads);
                return TPAK_MEMORY;
            } catch (const detail::MemoryLimit &) {
                // No other failure permits a retry on disk.
            }
        }
        auto parent = temp_parent ? path_of(temp_parent) : fs::temp_directory_path();
        detail::Scratch scratch(fs::canonical(parent));
        game.result.archive = detail::unpack_game(source, scratch.path, threads);
        game.temporary.swap(scratch.path);
        return TPAK_TEMP_FILES;
    });
}

tpak_status tpak_pack(const char *input, const char *companion, const char *output_dir,
                      const tpak_pack_options *options, tpak_game **out) {
    return tpak_pack_with_block_size(input, companion, output_dir, options, 0, out);
}

tpak_status tpak_pack_with_block_size(const char *input, const char *companion, const char *output_dir,
                                      const tpak_pack_options *options, uint32_t block_size, tpak_game **out) {
    return create(out, options ? options->threads : 0, [&](tpak_game &game) {
        tp::Options config;
        if (block_size)
            config.block_size = block_size;
        if (options) {
            const auto flags = options->flags;
            constexpr uint32_t known = TPAK_PACK_WIDE | TPAK_PACK_FAST_LOAD |
                                       TPAK_PACK_QUICK | TPAK_PACK_NO_SECTOR_MAP;
            if ((flags & ~known) || ((flags & TPAK_PACK_WIDE) && (flags & TPAK_PACK_FAST_LOAD)))
                throw std::invalid_argument("Unknown or conflicting pack flags");
            if (options->profile)
                config.profile = options->profile;
            if (!detail::valid_profile(config.profile))
                throw std::invalid_argument("Unknown profile");
            config.wide = flags & TPAK_PACK_WIDE;
            config.fast_load = flags & TPAK_PACK_FAST_LOAD;
            config.quick = flags & TPAK_PACK_QUICK;
            config.sector_maps = !(flags & TPAK_PACK_NO_SECTOR_MAP);
            config.threads = options->threads;
        }
        tp::Paths files{path_of(input)};
        if (companion)
            files.push_back(path_of(companion));
        game.result.archive = detail::pack_game(files, path_of(output_dir), config);
        return TPAK_METADATA;
    });
}

tpak_status tpak_unpack(const char *archive, const char *output_dir, uint32_t threads,
                        tpak_game **out) {
    return create(out, threads, [&](tpak_game &game) {
        game.result.archive = detail::unpack_game(path_of(archive), path_of(output_dir), threads);
        return TPAK_FILES;
    });
}

const tpak_archive_info *tpak_info(const tpak_game *game) { return game ? &game->info : nullptr; }
uint32_t tpak_archive_block_size(const tpak_game *game) {
    return game ? game->result.archive.block_size : 0;
}
const tpak_metadata *tpak_get_metadata(const tpak_game *game) {
    return game ? &game->metadata : nullptr;
}
const char *tpak_native_id_type(const tpak_game *game) {
    return game ? game->result.archive.metadata.native_id_type.c_str() : nullptr;
}
const char *tpak_native_id(const tpak_game *game) {
    return game ? game->result.archive.metadata.native_id.c_str() : nullptr;
}
const tpak_source *tpak_source_at(const tpak_game *game, uint32_t index) {
    return game && index < game->sources.size() ? &game->sources[index] : nullptr;
}
const tpak_member *tpak_member_at(const tpak_game *game, uint32_t index) {
    return game && index < game->members.size() ? &game->members[index] : nullptr;
}
void tpak_close(tpak_game *game) { delete game; }

tpak_status tpak_open_reader(const char *archive, uint32_t member, tpak_reader **out) {
    if (!out)
        return failure(TPAK_INVALID_ARGUMENT, "An output reader is required");
    *out = nullptr;
    return status_of([&] { *out = new tpak_reader(path_of(archive), member); });
}

uint64_t tpak_reader_size(const tpak_reader *reader) { return reader ? reader->reader.size() : 0; }

tpak_status tpak_read_at(tpak_reader *reader, uint64_t offset, void *destination,
                         size_t length, size_t *bytes_read) {
    if (!bytes_read)
        return failure(TPAK_INVALID_ARGUMENT, "A byte count is required");
    *bytes_read = 0;
    if (!reader)
        return failure(TPAK_INVALID_ARGUMENT, "A reader is required");
    return status_of([&] { *bytes_read = reader->reader.read_at(offset, destination, length); });
}

void tpak_reader_close(tpak_reader *reader) { delete reader; }
} // extern "C"
