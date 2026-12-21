// Indexed archive and benchmark driver. Run through benchmark.py.
#include "archive.hpp"

using namespace std;
using namespace tatercrunch;
using namespace bench;

struct Comparison {
    size_t graphics = 0;
    size_t program = 0, control = 0, candidate = 0;
    size_t table_candidate = 0;
    array<size_t, 3> sizes{};
};

void report_sizes(const vector<Comparison> &stats, const vector<Entry> &index, uint64_t total,
                  bool cpu, bool structured) {
    array<uint64_t, 3> sizes{}, wins{};
    uint64_t graphics = 0, eligible = 0, payload = 0;
    uint64_t cpu_payload = 0, table_payload = 0, table_wins = 0, table_ties = 0;
    uint64_t program = 0, control = 0, candidate = 0, cpu_wins = 0, ties = 0;
    for (size_t i = 0; i < stats.size(); ++i) {
        const size_t cpu_best = min(stats[i].control, stats[i].candidate);
        cpu_payload += cpu_best;
        table_payload += stats[i].table_candidate;
        table_wins += index[i].structured;
        table_ties += stats[i].table_candidate == cpu_best;
        program += stats[i].program;
        control += stats[i].control;
        candidate += stats[i].candidate;
        cpu_wins += index[i].cpu;
        ties += stats[i].candidate == stats[i].control;
        for (int k = 0; k < 3; ++k)
            sizes[k] += stats[i].sizes[k];
        payload += index[i].packed;
        if (stats[i].graphics) {
            ++eligible;
            graphics += stats[i].graphics;
            ++wins[static_cast<unsigned>(index[i].mode)];
        }
    }
    const uint64_t common = total - payload - index.size();
    cout << "CHR bytes " << graphics << " in " << eligible << " games, unchanged "
         << stats.size() - eligible << endl;
    const char *names[] = {"original", "planar", "pixels"};
    for (int k = 0; k < 3; ++k)
        cout << names[k] << " payload " << sizes[k] << " fixed-mode archive " << common + sizes[k]
             << " chosen " << wins[k] << endl;
    const auto gfx_size = control + common + index.size();
    cout << "selected payload " << control << " mode bytes " << index.size() << " archive "
         << gfx_size << " net saved " << int64_t(common + sizes[0]) - int64_t(gfx_size) << endl;
    if (cpu) {
        cout << "PRG bytes " << program << " CPU wins " << cpu_wins << " ties " << ties
             << " larger " << index.size() - cpu_wins - ties << endl;
        cout << "CPU always archive " << candidate + common + index.size() << endl;
        const auto cpu_size = cpu_payload + common + index.size();
        cout << "CPU selected payload " << cpu_payload << " mode bytes " << index.size()
             << " archive " << cpu_size << " saved vs graphics " << gfx_size - cpu_size << endl;
        if (structured) {
            cout << "Table wins " << table_wins << " ties " << table_ties << " larger "
                 << index.size() - table_wins - table_ties << endl;
            cout << "Tables always archive " << table_payload + common + index.size() << endl;
            cout << "Tables selected payload " << payload << " mode bytes " << index.size()
                 << " archive " << total << " saved vs CPU " << cpu_size - total << endl;
        }
    }
}

int main(int argc, char **argv) {
    const bool structured = argc == 2 && string(argv[1]) == "--tables";
    const bool cpu = structured || (argc == 2 && string(argv[1]) == "--cpu");
    const bool compare = cpu || (argc == 2 && string(argv[1]) == "--graphics");
    if (argc != 1 && !compare) {
        cerr << "Usage: predict [--graphics | --cpu | --tables]" << endl;
        return 2;
    }
    init();
    vector<fs::path> paths;
    for (auto &p : fs::directory_iterator("data"))
        if (p.is_regular_file())
            paths.push_back(p.path());
    sort(paths.begin(), paths.end());
    shuffle(paths.begin(), paths.end(), mt19937(123));
    int n = paths.size();
    assert(n >= 40);
    auto start = Clock::now();
    auto secs = [&]() { return chrono::duration<double>(Clock::now() - start).count(); };
    // Train one starting point on a deterministic subset of this collection.
    Model shared;
    for (int k = 0; k < 16; k++) {
        Bytes x = get(paths[n - k - 1]), z;
        process<false>(shared, x, z);
    }
    cout << "trained " << sizeof(shared) << " bytes in " << secs() << endl;
    vector<Bytes> payload(n);
    vector<Entry> index(n);
    atomic<int> done{0};
    vector<uint32_t> cold(n);
    vector<Comparison> stats(n);
    parallel(n, [&](int i) {
        Bytes x = get(paths[i]), c;
        Model m = shared;
        process<false>(m, x, payload[i]);
        auto winner = chr::Mode::Original;
        bool use_cpu = false, use_tables = false;
        if (compare) {
            auto &stat = stats[i];
            stat.sizes.fill(payload[i].size());
            const auto layout = chr::layout(x.data(), x.size());
            stat.graphics = layout.tiles.size();
            stat.program = layout.program.size();
            if (stat.graphics) {
                for (auto mode : {chr::Mode::Planar, chr::Mode::Pixels}) {
                    m = shared;
                    c.clear();
                    process<false>(m, x, c, mode);
                    stat.sizes[static_cast<unsigned>(mode)] = c.size();
                    if (c.size() < payload[i].size()) {
                        payload[i].swap(c);
                        winner = mode;
                    }
                }
            }
            // Hold the selected graphics mode fixed when measuring the CPU model.
            // Compare complete streams, including any later effects on graphics.
            stat.control = stat.candidate = payload[i].size();
            if (cpu && stat.program) {
                m = shared;
                c.clear();
                process<false>(m, x, c, winner, true);
                stat.candidate = c.size();
                if (c.size() < payload[i].size()) {
                    payload[i].swap(c);
                    use_cpu = true;
                }
            }
            // Compare with the actual previous winner. Table prediction is
            // independent of both CPU activation and the selected tile order.
            stat.table_candidate = payload[i].size();
            if (structured && stat.program >= 6) {
                m = shared;
                c.clear();
                process<false>(m, x, c, winner, use_cpu, true);
                stat.table_candidate = c.size();
                if (c.size() < payload[i].size()) {
                    payload[i].swap(c);
                    use_tables = true;
                }
            }
        } else {
            // Control uses the same online learning but starts from scratch per ROM.
            m = Model{};
            process<false>(m, x, c);
            cold[i] = c.size();
        }
        index[i] = {paths[i].filename().string(),
                    0,
                    uint32_t(payload[i].size()),
                    uint32_t(x.size()),
                    checksum(x),
                    winner,
                    use_cpu,
                    use_tables};
        int count = ++done;
        if (count % 300 == 0)
            cout << "encoded " << count << " in " << secs() << endl;
    });
    {
        // Temporary native layout for same-process checks only.
        write_archive("model.tpak",
                      structured ? "TBL1"
                      : cpu      ? "CPU1"
                      : compare  ? "GFX1"
                                 : "TEST",
                      shared, index, payload);
        if (compare)
            report_sizes(stats, index, fs::file_size("model.tpak"), cpu, structured);
        else
            cout << "file size " << fs::file_size("model.tpak") << " payload "
                 << accumulate(index.begin(), index.end(), 0ull,
                               [](uint64_t n, const Entry &e) { return n + e.packed; })
                 << " untrained payload " << accumulate(cold.begin(), cold.end(), 0ull) << " in "
                 << secs() << endl;
    }
    payload.clear();
    index.clear();
    ifstream input("model.tpak", ios::binary);
    char magic[4];
    input.read(magic, sizeof(magic));
    const string format(magic, sizeof(magic));
    const unsigned flag_limit = format == "TBL1"   ? 16
                                : format == "CPU1" ? 8
                                : format == "GFX1" ? 4
                                                   : 0;
    assert(flag_limit || format == "TEST");
    const int entries = readval<int>(input);
    assert(entries == n);
    auto idxpos = readval<uint64_t>(input);
    auto initmodel = readval<Model>(input);
    index = read_index(input, n, idxpos, flag_limit);
    mt19937 random(8217);
    shuffle(index.begin(), index.end(), random);
    // Save only the timing sample in the private working directory.
    {
        ofstream names("selected.txt");
        for (int k = 0; k < 40; k++)
            names << index[k].name << '\n';
    }
    vector<double> times(n);
    done = 0;
    auto check = [&](int i) {
        auto &e = index[i];
        ifstream file("model.tpak", ios::binary);
        double t = secs();
        file.seekg(e.offset);
        Bytes z(e.packed), raw(e.raw);
        file.read((char *)z.data(), z.size());
        assert(file);
        Model m = initmodel;
        process<true>(m, raw, z, e.mode, e.cpu, e.structured);
        assert(checksum(raw) == e.crc);
        times[i] = (secs() - t) * 1000;
        assert(raw == get(fs::path("data") / e.name));
        int count = ++done;
        if (count % 300 == 0 && count <= n)
            cout << "verified " << count << " in " << secs() << endl;
    };
    parallel(n, check);
    sort(times.begin(), times.end());
    cout << "verified " << n << " p50/p95 ms " << times[n / 2] << " " << times[n * 95 / 100]
         << " elapsed " << secs() << endl;
    for (int i = 0; i < 40; i++)
        check(i);
    sort(times.begin(), times.begin() + 40);
    cout << "serial sample p50/p95 ms " << times[20] << " " << times[38] << " elapsed " << secs()
         << endl;
}
