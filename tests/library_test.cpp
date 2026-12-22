#include <taterpak/taterpak.hpp>
#include <algorithm>
#include <fstream>
#include <iostream>
#include <iterator>
#include <random>
#include <stdexcept>

namespace fs = std::filesystem;
namespace tp = taterpak;

void check(bool ok, const char *why) {
    if (!ok)
        throw std::runtime_error(why);
}

template <class F> void rejected(F fn) {
    try {
        fn();
    } catch (const std::exception &) {
        return;
    }
    throw std::runtime_error("Invalid request was accepted");
}

int taterpak_main(int argc, char **argv) try {
    if (argc == 4 && std::string(argv[1]) == "--check-load") {
        auto path = fs::u8path(argv[2]);
        auto size = tp::inspect(path).restored_bytes;
        if (size)
            rejected([&] { tp::load(path, size - 1); });
        auto game = tp::load(path, size);
        check(game.archive.verified && game.archive.outputs.empty(), "Load must verify privately");
        check(game.data.size() == game.archive.members.size(), "Unexpected member count");
        for (size_t i = 0; i < game.data.size(); ++i) {
            auto file = fs::u8path(argv[3]) / fs::u8path(game.archive.members[i].name);
            std::ifstream ref(file, std::ios::binary);
            check(bool(ref), "Cannot read comparison file");
            std::vector<std::uint8_t> bytes(std::istreambuf_iterator<char>(ref), {});
            check(bytes == game.data[i], "In-memory data differs from restored file");
        }
        return 0;
    }
    // The separate process exposes the library detector to synthetic profile tests.
    if (argc > 1) {
        for (int i = 1; i < argc; ++i)
            std::cout << tp::detect(fs::u8path(argv[i])) << '\n';
        return 0;
    }
    auto root = fs::temp_directory_path() / ("tpak-api-" + std::to_string(std::random_device{}()));
    check(fs::create_directory(root), "Cannot create private test directory");
    struct Cleanup {
        fs::path root;
        ~Cleanup() {
            std::error_code ec;
            fs::remove_all(root, ec);
        }
    } cleanup{root};
    auto rom = root / "Game.rom";
    {
        std::ofstream file(rom, std::ios::binary);
        file << "abc";
    }
    check(tp::detect(rom) == "generic", "Generic detection");
    auto bulk = root / "bulk";
    check(fs::create_directory(bulk), "Cannot create bulk input directory");
    fs::copy_file(rom, bulk / "Game.rom");
    auto nup = bulk / "Other.nup";
    auto nup_bytes = std::string("NUP\1\x80\0\1\0\x80\0\0\0", 12) + std::string(4096, '\0');
    {
        std::ofstream file(nup, std::ios::binary);
        file << nup_bytes;
    }
    auto bulk_rows = tp::pack({bulk}, root / "bulk-packs");
    check(bulk_rows.size() == 2 && fs::exists(root / "bulk-packs/Game.tpak"),
          "Bulk packing skipped Switch 2");
    auto nup_game = tp::load(root / "bulk-packs/Other.tpak");
    check(nup_game.archive.metadata.system == "switch2" &&
              nup_game.archive.members.at(0).name == "Other.nup" &&
              nup_game.data.at(0) == std::vector<std::uint8_t>(nup_bytes.begin(), nup_bytes.end()),
          "Bulk packing did not preserve the NUP member");
    auto nup_rows = tp::pack({nup}, root / "nup-packs");
    check(nup_rows.size() == 1 && fs::exists(root / "nup-packs/Other.tpak"),
          "Explicit Switch 2 input was rejected");
    auto rows = tp::pack({rom}, root / "packs");
    auto path = root / "packs/Game.tpak";
    check(rows.size() == 1 && rows.front().verified && fs::exists(path), "Missing verified output");
    auto info = tp::inspect(path);
    check(!info.verified && info.width == 32 && info.members.size() == 1, "Index read failed");
    check(info.members[0].sha256 == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
          "Wrong SHA-256");
    check(tp::verify(path).verified, "Failed SHA-256 verification");
    auto game = tp::load(path, 3, 1);
    check(game.archive.verified && game.data.at(0) == std::vector<std::uint8_t>{'a', 'b', 'c'},
          "Failed in-memory restore");
    rejected([&] { tp::load(path, 2); });
    rejected([&] { tp::load(path, 3, 33); });
    rejected([&] { tp::unpack({path}, root / "invalid", 33); });
    tp::Options invalid;
    invalid.threads = 33;
    rejected([&] { tp::pack({rom}, root / "invalid", invalid); });
    check(!fs::exists(root / "invalid"), "Bad thread count left an output directory");
    auto broken = root / "broken.tpak";
    fs::copy_file(path, broken);
    fs::resize_file(broken, fs::file_size(broken) - 1);
    rejected([&] { tp::load(broken); });
    rejected([&] { tp::pack({rom}, root / "packs"); });
    auto dest = root / "restored";
    auto result = tp::unpack({path}, dest);
    check(result.front().outputs.size() == 1 && fs::file_size(dest / "Game.rom") == 3, "Restore failed");
    rejected([&] { tp::unpack({path}, dest); });
    rejected([&] { tp::verify(rom); });
    check(tp::verify(path).verified, "API unusable after exception");
    std::cout << "Library test passed\n";
    return 0;
} catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 1;
}
