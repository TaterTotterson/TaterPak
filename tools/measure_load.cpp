#include <taterpak/taterpak.hpp>
#include <chrono>
#include <iostream>

// Time the frontend API inside one process. Keep filenames out of the CSV.
int taterpak_main(int argc, char **argv) try {
    using Clock = std::chrono::steady_clock;
    if (argc < 2) {
        std::cerr << "Usage  measure_load GAME.tpak ...\n";
        return 1;
    }
    std::cout << "trial,game,archive_bytes,restored_bytes,load_ns\n";
    for (int trial = 0; trial <= 3; ++trial) {
        for (int i = 1; i < argc; ++i) {
            auto file = std::filesystem::u8path(argv[i]);
            auto start = Clock::now();
            auto game = taterpak::load(file);
            auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start);
            if (trial)
                std::cout << trial << ',' << i << ',' << game.archive.archive_bytes << ','
                          << game.archive.restored_bytes << ',' << ns.count() << '\n';
        }
    }
    return 0;
} catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 1;
}
