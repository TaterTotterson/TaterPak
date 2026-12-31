#include <taterpak/taterpak.h>
#include <stdio.h>
#include <string.h>

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "Line %d failed  %s  %s\n", __LINE__, #expr, tpak_last_error()); \
    return 1; \
} } while (0)

static int matches(const char *path, const char *text) {
    char buf[256];
    FILE *file = fopen(path, "rb");
    if (!file) return 0;
    size_t n = fread(buf, 1, sizeof(buf), file);
    int ok = !ferror(file) && n == strlen(text) && !memcmp(buf, text, n);
    fclose(file);
    return ok;
}

static int check_range(tpak_reader *reader, FILE *source, long offset, size_t length) {
    unsigned char actual[128], expected[128];
    size_t count = 0;
    CHECK(length <= sizeof(actual) && !fseek(source, offset, SEEK_SET));
    size_t wanted = fread(expected, 1, length, source);
    CHECK(!ferror(source));
    CHECK(tpak_read_at(reader, (uint64_t)offset, actual, length, &count) == TPAK_OK);
    CHECK(count == wanted && !memcmp(actual, expected, count));
    return 0;
}

int main(void) {
    const char *archive = "packs/tiny.tpak";
    const char *cue = "FILE \"game.bin\" BINARY\n";
    tpak_game *game = NULL, *other = NULL;
    tpak_pack_options options = {NULL, 0, 1};
    CHECK(tpak_abi_version() == TPAK_ABI_VERSION && *tpak_version());
    tpak_close(NULL);
    CHECK(!tpak_info(NULL) && !tpak_member_at(NULL, 0));
    CHECK(!tpak_get_metadata(NULL) && !tpak_source_at(NULL, 0));
    CHECK(!tpak_native_id_type(NULL) && !tpak_native_id(NULL));
    CHECK(tpak_inspect(NULL, &game) == TPAK_INVALID_ARGUMENT && !game && *tpak_last_error());
    CHECK(tpak_inspect("\xc0\x80", &game) == TPAK_INVALID_ARGUMENT);
    CHECK(tpak_verify(archive, 33, &game) == TPAK_INVALID_ARGUMENT);
    CHECK(tpak_inspect(archive, NULL) == TPAK_INVALID_ARGUMENT);
    CHECK(tpak_pack(".", NULL, "invalid", NULL, &game) != TPAK_OK);
    CHECK(tpak_pack("tiny.rom", "game.cue", "invalid", NULL, &game) == TPAK_INVALID_ARGUMENT);
    options.flags = TPAK_PACK_WIDE | TPAK_PACK_FAST_LOAD;
    CHECK(tpak_pack("tiny.rom", NULL, "invalid", &options, &game) == TPAK_INVALID_ARGUMENT);
    options.flags = 128;
    CHECK(tpak_pack("tiny.rom", NULL, "invalid", &options, &game) == TPAK_INVALID_ARGUMENT);
    options.flags = 0;
    options.profile = "unknown-profile";
    CHECK(tpak_pack("tiny.rom", NULL, "invalid", &options, &game) == TPAK_INVALID_ARGUMENT);

    CHECK(tpak_pack("tiny.rom", NULL, "packs", NULL, &game) == TPAK_OK && !*tpak_last_error());
    const tpak_archive_info *info = tpak_info(game);
    CHECK(info && info->verified && info->storage == TPAK_METADATA && info->revision == 5);
    CHECK(tpak_archive_block_size(game) == (512u << 10) && !tpak_archive_block_size(NULL));
    CHECK(info->width == 32 && info->restored_bytes == 3 && info->archive_bytes > 3);
    CHECK(info->member_count == 1 && !tpak_member_at(game, 1));
    CHECK(tpak_inspect(info->archive_path, &other) == TPAK_OK);
    tpak_close(game);
    CHECK(!tpak_info(other)->verified && tpak_info(other)->storage == TPAK_METADATA);
    const tpak_member *item = tpak_member_at(other, 0);
    const tpak_metadata *meta = tpak_get_metadata(other);
    CHECK(meta && !strcmp(meta->title, "tiny") && !strcmp(meta->content_id, item->sha256));
    CHECK(!strcmp(tpak_native_id_type(other), "") && !strcmp(tpak_native_id(other), ""));
    CHECK(meta->packed_at && !strcmp(meta->writer, tpak_version()) && meta->source_bytes == 3);
    CHECK(!tpak_source_at(other, 1));
    CHECK(!strcmp(tpak_source_at(other, 0)->original_extension, ".rom"));
    CHECK(!strcmp(item->name, "tiny.rom") && !item->data && !item->path && item->size == 3);
    CHECK(!strcmp(item->sha256, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"));
    tpak_close(other);
    CHECK(tpak_pack("tiny.rom", NULL, "packs", NULL, &game) != TPAK_OK && !game);
    CHECK(tpak_verify(archive, 1, &game) == TPAK_OK && tpak_info(game)->verified);
    CHECK(!tpak_member_at(game, 0)->data && !tpak_member_at(game, 0)->path);
    tpak_close(game);
    CHECK(tpak_load(archive, 2, 0, &game) == TPAK_LIMIT_EXCEEDED && !game && *tpak_last_error());
    CHECK(tpak_load(archive, 3, 0, &game) == TPAK_OK && !*tpak_last_error());
    CHECK(tpak_info(game)->verified && tpak_info(game)->storage == TPAK_MEMORY);
    CHECK(!memcmp(tpak_member_at(game, 0)->data, "abc", 3));
    tpak_close(game);
    CHECK(tpak_open_for_play(archive, 3, "missing", 1, &game) == TPAK_OK);
    CHECK(tpak_info(game)->storage == TPAK_MEMORY && !tpak_member_at(game, 0)->path);
    tpak_close(game);

    CHECK(tpak_open_for_play(archive, 2, "temp", 0, &game) == TPAK_OK);
    CHECK(tpak_open_for_play(archive, 0, "temp", 0, &other) == TPAK_OK);
    CHECK(tpak_info(game)->storage == TPAK_TEMP_FILES && tpak_info(game)->verified);
    item = tpak_member_at(game, 0);
    CHECK(!item->data && matches(item->path, "abc"));
    CHECK(strcmp(item->path, tpak_member_at(other, 0)->path));
    char save[4096];
    CHECK(strlen(item->path) + 5 <= sizeof(save));
    snprintf(save, sizeof(save), "%s.sav", item->path);
    FILE *file = fopen(save, "wb");
    CHECK(file && fputs("save", file) >= 0 && !fclose(file));
    tpak_close(game);
    CHECK(matches(save, "save") && matches(tpak_member_at(other, 0)->path, "abc"));
    tpak_close(other);
    CHECK(tpak_unpack("packs", "invalid", 0, &game) != TPAK_OK && !game);
    CHECK(tpak_unpack(archive, "restored", 0, &game) == TPAK_OK);
    CHECK(tpak_info(game)->storage == TPAK_FILES && matches(tpak_member_at(game, 0)->path, "abc"));
    tpak_close(game);
    CHECK(tpak_unpack(archive, "restored", 0, &game) != TPAK_OK && !game);
    CHECK(matches("restored/tiny.rom", "abc") && matches("tiny.rom", "abc"));

    options.profile = NULL;
    CHECK(tpak_pack_with_block_size("range.rom", NULL, "invalid", NULL, 1u << 20, &game) == TPAK_INVALID_ARGUMENT);
    options.flags = TPAK_PACK_FAST_LOAD;
    CHECK(tpak_pack_with_block_size("range.rom", NULL, "large-blocks", &options, 1u << 20, &game) == TPAK_OK);
    CHECK(tpak_info(game)->revision == 6 && tpak_archive_block_size(game) == (1u << 20));
    CHECK(tpak_member_at(game, 0)->blocks == 2);
    tpak_close(game);
    {
        tpak_reader *reader = NULL;
        FILE *source = fopen("range.rom", "rb");
        CHECK(source && tpak_open_reader("large-blocks/range.tpak", 0, &reader) == TPAK_OK);
        CHECK(!check_range(reader, source, (1L << 20) - 40, 128));
        CHECK(!check_range(reader, source, (3L << 19) - 10, 128));
        tpak_reader_close(reader);
        CHECK(!fclose(source));
    }

    options.profile = "generic";
    options.flags = TPAK_PACK_WIDE;
    CHECK(tpak_pack("game.cue", "game.bin", "packs", &options, &game) == TPAK_OK);
    CHECK(tpak_info(game)->member_count == 2 && tpak_info(game)->width == 64);
    uint64_t total = strlen(cue) + 4;
    CHECK(tpak_info(game)->restored_bytes == total);
    tpak_close(game);
    CHECK(tpak_load("packs/game.tpak", total - 1, 1, &game) == TPAK_LIMIT_EXCEEDED && !game);
    CHECK(tpak_load("packs/game.tpak", total, 1, &game) == TPAK_OK);
    CHECK(tpak_open_for_play("packs/game.tpak", total - 1, "temp", 1, &other) == TPAK_OK);
    for (uint32_t i = 0; i < 2; ++i) {
        item = tpak_member_at(game, i);
        const char *expected = !strcmp(item->name, "game.bin") ? "disc" : cue;
        CHECK(item->size == strlen(expected) && !memcmp(item->data, expected, item->size));
        CHECK(matches(tpak_member_at(other, i)->path, expected));
    }
    tpak_close(game);
    tpak_close(other);
    options.flags = TPAK_PACK_FAST_LOAD;
    CHECK(tpak_pack("empty.rom", NULL, "packs", &options, &game) == TPAK_OK);
    tpak_close(game);
    CHECK(tpak_load("packs/empty.tpak", 0, 0, &game) == TPAK_OK);
    CHECK(tpak_info(game)->storage == TPAK_MEMORY && !tpak_member_at(game, 0)->data);
    tpak_close(game);

    options.profile = "generic";
    CHECK(tpak_pack("range.rom", NULL, "packs", &options, &game) == TPAK_OK);
    tpak_close(game);
    tpak_reader *reader = NULL;
    CHECK(tpak_open_reader("packs/range.tpak", 1, &reader) == TPAK_INVALID_ARGUMENT && !reader);
    CHECK(tpak_open_reader("packs/range.tpak", 0, &reader) == TPAK_OK && reader);
    const long block = 512 * 1024;
    CHECK(tpak_reader_size(reader) == (uint64_t)(3 * block + 4));
    FILE *source = fopen("range.rom", "rb");
    CHECK(source);
    CHECK(!check_range(reader, source, 2 * block - 8, 40));
    CHECK(!check_range(reader, source, 13, 20));
    CHECK(!check_range(reader, source, 3 * block - 3, 16));
    CHECK(!check_range(reader, source, block - 51, 120));
    CHECK(!check_range(reader, source, 3 * block + 4, 1));
    CHECK(!fclose(source));
    tpak_reader_close(reader);
    CHECK(tpak_open_reader("packs/game.tpak", 1, &reader) == TPAK_OK);
    CHECK(tpak_inspect("packs/game.tpak", &game) == TPAK_OK);
    const char *member = tpak_member_at(game, 1)->name;
    source = fopen(member, "rb");
    CHECK(source && !check_range(reader, source, 0, 128) && !fclose(source));
    tpak_close(game);
    tpak_reader_close(reader);

    /* Damage only the payload digest. The index remains readable. */
    file = fopen(archive, "rb");
    FILE *bad = fopen("bad.tpak", "wb");
    CHECK(file && bad);
    int byte = fgetc(file), next;
    while ((next = fgetc(file)) != EOF) {
        CHECK(fputc(byte, bad) != EOF);
        byte = next;
    }
    CHECK(fputc(byte ^ 1, bad) != EOF && !fclose(file) && !fclose(bad));
    CHECK(tpak_inspect("bad.tpak", &game) == TPAK_OK && !tpak_info(game)->verified);
    tpak_close(game);
    CHECK(tpak_open_reader("bad.tpak", 0, &reader) == TPAK_FAILED && !reader);
    CHECK(tpak_load("bad.tpak", 3, 0, &game) == TPAK_FAILED && !game);
    char diagnostic[1024];
    snprintf(diagnostic, sizeof(diagnostic), "%s", tpak_last_error());
    CHECK(tpak_open_for_play("bad.tpak", 3, "missing", 0, &game) == TPAK_FAILED && !game);
    CHECK(*diagnostic && !strcmp(diagnostic, tpak_last_error()));
    CHECK(tpak_open_for_play("bad.tpak", 0, "temp", 0, &game) != TPAK_OK && !game);
    return 0;
}
