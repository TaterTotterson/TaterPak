/* Headless, single-member example. Link one libretro core and libtaterpak.
   The core must stay initialized until the game is unloaded. */
#include <libretro.h>
#include <taterpak/taterpak.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned frames;
static const char *system_dir, *save_dir;
static bool environment(unsigned command, void *data) {
    if (command == RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY ||
        command == RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY) {
        const char *dir = command == RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY ? system_dir : save_dir;
        if (!dir || !*dir)
            return false;
        *(const char **)data = dir;
        return true;
    }
    if (command == RETRO_ENVIRONMENT_GET_CAN_DUPE) {
        *(bool *)data = true;
        return true;
    }
    return command == RETRO_ENVIRONMENT_SET_PIXEL_FORMAT;
}
static void video(const void *data, unsigned width, unsigned height, size_t pitch) {
    (void)pitch;
    if (data && width && height)
        ++frames;
}
static void sample(int16_t left, int16_t right) { (void)left; (void)right; }
static size_t audio(const int16_t *data, size_t count) { (void)data; return count; }
static void poll_input(void) {}
static int16_t input(unsigned port, unsigned device, unsigned index, unsigned id) {
    (void)port; (void)device; (void)index; (void)id;
    return 0;
}

static int run(const char *archive, bool probe) {
    struct retro_system_info core = {0};
    struct retro_game_info rom = {0};
    tpak_game *game = NULL;
    retro_get_system_info(&core);
    tpak_status status = core.need_fullpath
        ? tpak_open_for_play(archive, 0, NULL, 0, &game)
        : tpak_load(archive, TPAK_DEFAULT_MEMORY_LIMIT, 0, &game);
    if (status != TPAK_OK) {
        fprintf(stderr, "%s\n", tpak_last_error());
        return 1;
    }
    int failed = 1;
    const tpak_member *member = tpak_member_at(game, 0);
    if (tpak_info(game)->member_count != 1 || !member || !member->size) {
        fputs("This example accepts one nonempty cartridge per archive\n", stderr);
        goto done;
    }
    rom.path = core.need_fullpath ? member->path : member->name;
    rom.data = member->data;
    rom.size = core.need_fullpath ? 0 : (size_t)member->size;
    if (!retro_load_game(&rom)) {
        fputs("The emulator core rejected the game\n", stderr);
        goto done;
    }
    for (unsigned i = 0; i < 60; ++i)
        retro_run();
    printf("%s  %s  %s  %u video frames\n", core.library_name, member->name,
           core.need_fullpath ? "temporary file" : "memory", frames);
    failed = !frames;
    if (probe) {
        /* Both test programs write these bytes at the start of system RAM. */
        const void *ram = retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
        if (!ram || retro_get_memory_size(RETRO_MEMORY_SYSTEM_RAM) < 4 ||
            memcmp(ram, "TPAK", 4) != 0) {
            fputs("The test program did not write its marker\n", stderr);
            failed = 1;
        } else {
            puts("Verified TPAK marker in emulated RAM");
        }
    }
    retro_unload_game();
done:
    tpak_close(game);
    return failed;
}

int main(int argc, char **argv) {
    if (argc < 2 || argc > 3 || (argc == 3 && strcmp(argv[2], "--probe"))) {
        fputs("Usage  tpak_libretro GAME.tpak [--probe]\n", stderr);
        return 2;
    }
    if (tpak_abi_version() != TPAK_ABI_VERSION || retro_api_version() != RETRO_API_VERSION)
        return 1;
    system_dir = getenv("TPAK_LIBRETRO_SYSTEM_DIR");
    save_dir = getenv("TPAK_LIBRETRO_SAVE_DIR");
    retro_set_environment(environment);
    retro_set_video_refresh(video);
    retro_set_audio_sample(sample);
    retro_set_audio_sample_batch(audio);
    retro_set_input_poll(poll_input);
    retro_set_input_state(input);
    retro_init();
    int result = run(argv[1], argc == 3);
    retro_deinit();
    return result;
}
