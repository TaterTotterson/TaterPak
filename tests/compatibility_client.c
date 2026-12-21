#include <taterpak/taterpak.h>
#include <stdio.h>
#include <string.h>

#define CHECK(test) do { if (!(test)) { \
    fprintf(stderr, "Compatibility client line %d: %s\n", __LINE__, tpak_last_error()); \
    return 1; \
} } while (0)

int main(int argc, char **argv) {
    const uint64_t block = UINT64_C(512) << 10;
    tpak_game *game = NULL;
    tpak_reader *reader = NULL;
    char data[6];
    size_t count = 0;

    CHECK(argc == 3 && tpak_abi_version() == TPAK_ABI_VERSION);
    CHECK(strcmp(tpak_version(), argv[2]) == 0);
    CHECK(tpak_inspect(argv[1], &game) == TPAK_OK);
    CHECK(tpak_info(game)->revision == 5 && tpak_info(game)->member_count == 1);
    CHECK(strcmp(tpak_get_metadata(game)->title, "Baseline Range") == 0);
    CHECK(strcmp(tpak_member_at(game, 0)->name, "Range.rom") == 0);
    CHECK(strcmp(tpak_source_at(game, 0)->original_extension, ".rom") == 0);
    tpak_close(game);

    CHECK(tpak_open_reader(argv[1], 0, &reader) == TPAK_OK);
    CHECK(tpak_reader_size(reader) == 3 * block + 3);
    CHECK(tpak_read_at(reader, block - 3, data, sizeof(data), &count) == TPAK_OK);
    CHECK(count == sizeof(data) && memcmp(data, "AAABBB", count) == 0);
    CHECK(tpak_read_at(reader, 3 * block, data, sizeof(data), &count) == TPAK_OK);
    CHECK(count == 3 && memcmp(data, "end", count) == 0);
    tpak_reader_close(reader);
    CHECK(tpak_verify(argv[1], 1, &game) == TPAK_OK && tpak_info(game)->verified);
    tpak_close(game);
    printf("Compiled C client passed with library %s (ABI %u).\n", tpak_version(), tpak_abi_version());
    return 0;
}
