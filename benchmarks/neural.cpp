// Reuse every dictionary and patch choice. The only change to each candidate
// is the probability model for its range stream.
#include "indexed.hpp"

using namespace dictionary;

namespace {
template <unsigned inputs> void compare_predictor() {
    static_assert(inputs == 32 || inputs == 64);
    constexpr bool wide = inputs == 64;
    constexpr auto label = wide ? "Wide" : "Neural";
    constexpr auto baseline = wide ? "neural.tpak" : "delta.tpak";
    constexpr auto result_path = wide ? "wide.tpak" : "neural.tpak";
    using Extension = conditional_t<wide, WideExtension, NeuralExtension>;
    constexpr size_t counters = (wide ? 2 : 1) * (1u << 20) * sizeof(uint32_t);
    cout << "Extra per-game state bytes " << sizeof(Extension) + counters << endl;
    const Archive base(baseline);
    const auto n = base.index.size();
    auto index = base.index;
    vector<Bytes> streams(n);
    vector<uint32_t> sizes(n);
    atomic<int> done{0};
    const auto start = Clock::now();
    parallel(n, [&](int i) {
        auto &e = index[i];
        ifstream file(base.path, ios::binary);
        auto previous = base.stream(file, e);
        Bytes mask, scratch(e.raw);
        const auto prefix = base.prefill(e, previous, scratch, mask);
        auto &candidate = streams[i];
        candidate.assign(previous.begin(), previous.begin() + prefix);
        auto raw = get(fs::path("data") / e.name);
        require(raw.size() == e.raw && checksum(raw) == e.crc, "staged game changed");
        auto model = base.shared;
        process<false, inputs>(model, raw, candidate, e.mode, e.cpu, e.structured,
                               mask.empty() ? nullptr : &mask);
        sizes[i] = candidate.size();
        if (candidate.size() < previous.size()) {
            if constexpr (wide)
                e.wide = true;
            else
                e.neural = true;
            e.packed = candidate.size();
        } else {
            candidate = std::move(previous);
        }
        auto count = ++done;
        if (count % 300 == 0)
            cout << label << " tested " << count << " in " << elapsed_ms(start) / 1000 << " s"
                 << endl;
    });

    uint64_t saved = 0, wins = 0, ties = 0, total = 0;
    for (size_t i = 0; i < n; ++i) {
        const auto prior = base.index[i].packed;
        wins += sizes[i] < prior;
        ties += prior == sizes[i];
        saved += prior - index[i].packed;
        total += prior;
    }
    const auto old_size = fs::file_size(base.path);
    if (wins) {
        // Copy the complete compressed section, including its original checksums.
        constexpr size_t header = 16 + sizeof(Model);
        Bytes section(index.front().offset - header);
        ifstream file(base.path, ios::binary);
        file.seekg(header);
        if (!section.empty())
            file.read((char *)section.data(), section.size());
        require(bool(file), "missing dictionary bytes");
        write_archive(result_path, wide ? "NRL2" : "NRL1", base.shared, index, streams, section);
    } else {
        fs::copy_file(base.path, result_path);
    }
    const auto measured = fs::file_size(result_path);
    require(measured + saved == old_size, "neural archive size mismatch");
    cout << label << " wins " << wins << " ties " << ties << " larger " << n - wins - ties << endl;
    cout << label << " always archive "
         << old_size - total + accumulate(sizes.begin(), sizes.end(), 0ull) << endl;
    cout << label << " selected payload " << total - saved << " archive " << measured
         << (wide ? " saved vs neural " : " saved vs delta ") << saved << endl;
    verify(base, Archive(result_path), wide ? Stage::Wide : Stage::Neural);
}
} // namespace

int main(int argc, char **argv) {
    init();
    if (argc == 1)
        compare_predictor<32>();
    else if (argc == 2 && string(argv[1]) == "--wide")
        compare_predictor<64>();
    else {
        cerr << "Usage: neural [--wide]" << endl;
        return 2;
    }
}
