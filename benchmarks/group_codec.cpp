// Block worker for the benchmark and TaterCrunch. Read length-prefixed blocks.
// The caller handles the collection index, duplicate detection and round-trip check.
#include "profile_codec.hpp"
#include "gamecube.hpp"

using namespace blockbench;

namespace {
uint32_t word() {
    uint32_t n = 0;
    cin.read(reinterpret_cast<char *>(&n), sizeof(n));
    check(bool(cin), "Truncated block length");
    return n;
}
Bytes read_bytes(size_t n) {
    check(n > 0 && n <= block_size, "Invalid block length");
    Bytes b(n);
    cin.read(reinterpret_cast<char *>(b.data()), n);
    check(bool(cin), "Truncated block");
    return b;
}
void write_bytes(const Bytes &b) {
    cout.write(reinterpret_cast<const char *>(b.data()), b.size());
}
void emit(const Block &block) {
    writeval(cout, uint8_t(block.codec));
    writeval(cout, uint32_t(block.data.size()));
    write_bytes(block.data);
}

struct Job {
    uint32_t hint = 0;
    Bytes raw;
    Block best{}, wide{};
};

// Choose short phrases whose boundaries follow inserted or removed data.
// Only the caller's exact byte comparison decides whether phrases are shared.
void cuts(bool fine) {
    mt19937 rng(1);
    array<uint32_t, 256> gear{};
    for (auto &g : gear)
        g = rng();
    array<unsigned char, 65536> buf;
    const unsigned minimum = fine ? 32 : 128;
    const unsigned mask = fine ? 127 : 511;
    const unsigned maximum = fine ? 1024 : 4096;
    uint32_t hash = 0, length = 0;
    while (cin) {
        cin.read(reinterpret_cast<char *>(buf.data()), buf.size());
        for (streamsize i = 0; i < cin.gcount(); ++i) {
            hash = (hash << 1) + gear[buf[i]];
            ++length;
            if (length >= minimum && (!(hash & mask) || length >= maximum)) {
                writeval(cout, length);
                length = 0;
            }
        }
    }
    if (length)
        writeval(cout, length);
}
} // namespace

int main(int argc, char **argv) {
#ifdef TATERPAK_STRICT_MATH
    check(strict_math::supported(), "TaterCrunch requires little endian, round to nearest");
#endif
    const string op = argc >= 2 ? argv[1] : "";
    if (op == "gc-restore") {
        check(argc == 3, "Expected a seekable GameCube member");
        ifstream member(argv[2], ios::binary);
        check(bool(member), "Cannot open GameCube member");
        gamecube::restore(member, cout);
        return cout.flush() ? 0 : 1;
    }
    const bool quick = argc == 3 && string(argv[2]) == "quick";
    check(argc == 2 || (quick && (op == "32" || op == "64")), "Invalid worker options");
    const bool decode = op == "decode";
    const bool profile = op == "profile32" || op == "profile64";
    const bool wide = op == "64" || op == "profile64";
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (op == "gc-compact") {
        gamecube::compact(cin, cout);
        return cout.flush() ? 0 : 1;
    }
    if (op == "cuts" || op == "fine") {
        cuts(op == "fine");
        return cout ? 0 : 1;
    }
    check(decode || op == "32" || wide || profile, "Invalid worker operation");
    init();
    // Bounded batches allow streaming a large collection without holding it all in RAM.
    const int workers = clamp(int(thread::hardware_concurrency()) - 6, 1, 22);
    size_t done = 0;
    auto start = Clock::now();
    while (cin.peek() != EOF) {
        vector<Job> jobs;
        while (jobs.size() < 128 && cin.peek() != EOF) {
            auto &j = jobs.emplace_back();
            const auto n = word();
            check(n && n <= block_size, "Invalid raw size");
            if (decode) {
                j.raw.resize(n);
                auto code = cin.get();
                check((code >= Raw && code <= profiles::ps1) ||
                      (code >= GameBoy && code <= profiles::cdi), "Unknown codec");
                j.best = {Codec(code), read_bytes(word())};
            } else {
                if (profile)
                    j.hint = word();
                j.raw = read_bytes(n);
            }
        }
        atomic<size_t> next{0};
        vector<thread> pool;
        for (int k = 0; k < workers; k++)
            pool.emplace_back([&] {
                for (size_t i; (i = next.fetch_add(1)) < jobs.size();) {
                    auto &j = jobs[i];
                    if (decode) {
                        try {
                            const auto expected = j.raw.size();
                            profiles::decode(j.raw, j.best);
                            check(j.raw.size() == expected, "Bad decoded length");
                        } catch (const exception &) {
                            check(false, "Invalid compressed stream");
                        }
                        continue;
                    }
                    if (profile) {
                        profiles::encode(j.raw, j.hint, wide, j.best, j.wide);
                        continue;
                    }
                    j.best = {Zstd3, {}};
                    transform<false>(j.raw, j.best);
                    if (j.best.data.size() >= j.raw.size()) {
                        j.best = {Raw, j.raw};
                        if (quick)
                            continue;
                    }
                    for (auto method : {Zstd19, Neural32}) {
                        Block b{method, {}};
                        transform<false>(j.raw, b);
                        if (b.data.size() < j.best.data.size())
                            j.best = std::move(b);
                    }
                    if (wide) {
                        j.wide.codec = Neural64;
                        transform<false>(j.raw, j.wide);
                    }
                }
            });
        for (auto &t : pool)
            t.join();
        for (const auto &j : jobs) {
            if (decode) {
                write_bytes(j.raw);
            } else {
                emit(j.best);
                if (wide && !j.wide.data.empty() && j.wide.data.size() < j.best.data.size())
                    emit(j.wide);
                else
                    writeval(cout, uint8_t(255));
            }
        }
        check(bool(cout), "Output failed");
        done += jobs.size();
#ifdef TATERPAK_STRICT_MATH
        if (done < 128)
            continue;
#endif
        cerr << op << " " << done << " blocks in " << fixed << setprecision(2) << seconds(start)
             << " s" << endl;
    }
}
