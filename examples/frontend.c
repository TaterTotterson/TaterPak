/* A small C99 frontend. Replace the printf calls in show_game with your
   frontend's catalog, memory loader or file loader. */
#include <taterpak/taterpak.h>
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

static int show_game(const char *archive, const char *mode) {
    tpak_game *game = NULL;
    tpak_status status;
    if (!strcmp(mode, "list"))
        status = tpak_inspect(archive, &game);
    else if (!strcmp(mode, "load"))
        status = tpak_load(archive, TPAK_DEFAULT_MEMORY_LIMIT, 0, &game);
    else {
        uint64_t limit = !strcmp(mode, "files") ? 0 : TPAK_DEFAULT_MEMORY_LIMIT;
        status = tpak_open_for_play(archive, limit, NULL, 0, &game);
    }
    if (status != TPAK_OK) {
        fprintf(stderr, "%s  %s\n", archive, tpak_last_error());
        return 1;
    }
    const tpak_archive_info *info = tpak_info(game);
    printf("%s  %s\n", info->archive_path, info->verified ? "verified" : "index only");
    for (uint32_t i = 0; i < info->member_count; ++i) {
        const tpak_member *item = tpak_member_at(game, i);
        printf("  %s  %s  %" PRIu64 " bytes  %s\n", item->name, item->profile,
               item->size, item->sha256);
        if (item->path)
            printf("  Temporary file  %s\n", item->path);
        else if (item->data)
            printf("  First byte in memory  %02x\n", (unsigned)item->data[0]);
    }
    /* A running emulator must keep this handle until it unloads the game. */
    tpak_close(game);
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 3 || (strcmp(argv[1], "list") && strcmp(argv[1], "load") &&
                     strcmp(argv[1], "play") && strcmp(argv[1], "files"))) {
        fprintf(stderr, "Usage  tpak_frontend list|load|play|files ARCHIVE...\n");
        return 2;
    }
    if (tpak_abi_version() != TPAK_ABI_VERSION) {
        fputs("Incompatible libtaterpak version\n", stderr);
        return 1;
    }
    int failed = 0;
    for (int i = 2; i < argc; ++i)
        failed |= show_game(argv[i], argv[1]);
    return failed;
}
