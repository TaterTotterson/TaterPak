#pragma once

#include "patches.hpp"

namespace dictionary {
inline constexpr size_t block_size = 64 * 1024;

inline double elapsed_ms(Clock::time_point start) {
    return chrono::duration<double, milli>(Clock::now() - start).count();
}

// Use independent blocks so the dictionary can be loaded in parallel. The
// existing shared weights are sufficient to reconstruct every block.
inline Bytes compress_phrases(const Phrases &phrases, const Model &shared, Bytes *costs = nullptr) {
    if (phrases.empty())
        return {};
    const auto flat = flatten(phrases);
    if (costs)
        costs->resize(flat.size());
    const unsigned count = (flat.size() + block_size - 1) / block_size;
    vector<Bytes> blocks(count);
    parallel(count, [&](int i) {
        const size_t start = i * block_size;
        Bytes raw(flat.begin() + start, flat.begin() + min(start + block_size, flat.size()));
        Bytes packed, trace;
        auto model = shared;
        process<false>(model, raw, packed, chr::Mode::Original, false, false, nullptr,
                       costs ? &trace : nullptr);
        if (costs)
            copy(trace.begin(), trace.end(), costs->begin() + start);
        auto &block = blocks[i];
        put(block, raw.size());
        put(block, packed.size());
        put(block, checksum(raw));
        block.insert(block.end(), packed.begin(), packed.end());
    });
    Bytes section;
    put(section, count);
    for (auto &block : blocks)
        section.insert(section.end(), block.begin(), block.end());
    return section;
}

inline Phrases decompress_phrases(const Bytes &section, const Model &shared) {
    size_t at = 0;
    const unsigned count = take(section, at);
    require(count && count <= section.size() / 7, "invalid dictionary block count");
    vector<Bytes> raw(count), packed(count);
    vector<uint32_t> crc(count);
    for (size_t i = 0; i < count; ++i) {
        const unsigned size = take(section, at);
        const unsigned stored = take(section, at);
        crc[i] = take(section, at);
        require(size && size <= block_size && stored >= 4 && stored <= section.size() - at,
                "invalid dictionary block");
        raw[i].resize(size);
        packed[i].assign(section.begin() + at, section.begin() + at + stored);
        at += stored;
    }
    require(at == section.size(), "extra dictionary data");
    parallel(count, [&](int i) {
        auto model = shared;
        process<true>(model, raw[i], packed[i]);
    });
    Bytes flat;
    for (size_t i = 0; i < count; ++i) {
        require(checksum(raw[i]) == crc[i], "dictionary checksum mismatch");
        flat.insert(flat.end(), raw[i].begin(), raw[i].end());
    }
    return split(flat);
}

struct Archive {
    fs::path path;
    Model shared;
    vector<Entry> index;
    Phrases phrases;

    explicit Archive(const fs::path &file) : path(file) {
        ifstream in(path, ios::binary);
        string magic(4, ' ');
        in.read(magic.data(), magic.size());
        const bool wide = magic == "NRL2";
        const bool widened = wide || magic == "NRL1";
        const bool patches = magic == "DLT1";
        const bool dict = patches || magic == "DCT1";
        require(widened || dict || magic == "TBL1", "expected NRL2, NRL1, DLT1, DCT1 or TBL1");
        const auto count = readval<int>(in);
        const auto idxpos = readval<uint64_t>(in);
        shared = readval<Model>(in);
        uint64_t next = in.tellg();
        index = read_index(in, count, idxpos,
                           wide      ? 256
                           : widened ? 128
                           : patches ? 64
                           : dict    ? 32
                                     : 16);
        require(count >= 40 && uint64_t(in.tellg()) == fs::file_size(path), "bad index");
        // The prior stages may fall back to a table archive without phrases.
        if (dict || (widened && index.front().offset > next)) {
            auto start = Clock::now();
            require(index.front().offset > next && index.front().offset < idxpos,
                    "bad dictionary section");
            Bytes section(index.front().offset - next);
            in.seekg(next);
            in.read((char *)section.data(), section.size());
            phrases = decompress_phrases(section, shared);
            next += section.size();
            cout << "dictionary load ms " << elapsed_ms(start) << endl;
        }
        for (const auto &e : index) {
            require(e.offset == next && e.packed >= 4 && e.raw >= 16, "bad stream position");
            next += e.packed;
        }
        require(next == idxpos, "bad end of payloads");
    }

    Bytes stream(ifstream &in, const Entry &e) const {
        Bytes z(e.packed);
        in.seekg(e.offset);
        in.read((char *)z.data(), z.size());
        require(bool(in), "could not read stream");
        return z;
    }

    // The old and new prefixes can coexist. Both refer to the same in-memory
    // dictionary, and neither may overwrite a byte supplied by the other.
    size_t prefill(const Entry &e, const Bytes &z, Bytes &raw, Bytes &mask) const {
        if (!e.dictionary && !e.delta)
            return 0;
        mask.assign(e.raw, 0);
        size_t at = e.dictionary ? restore(z, phrases, raw, mask) : 0;
        if (e.delta)
            at = delta::restore_patches(z, at, phrases, raw, mask);
        require(z.size() - at >= 4, "missing range stream");
        return at;
    }

    Bytes extract(int i, Bytes *costs = nullptr, double *ms = nullptr,
                  Bytes *covered = nullptr) const {
        ifstream in(path, ios::binary);
        auto start = Clock::now();
        const auto &e = index[i];
        auto z = stream(in, e);
        Bytes raw(e.raw), mask;
        const auto offset = prefill(e, z, raw, mask);
        z.erase(z.begin(), z.begin() + offset);
        auto model = shared;
        const auto *known = mask.empty() ? nullptr : &mask;
        // The highest enabled predictor wins. Lower flags record the prior choice.
        if (e.wide)
            process<true, 64>(model, raw, z, e.mode, e.cpu, e.structured, known, costs);
        else if (e.neural)
            process<true, 32>(model, raw, z, e.mode, e.cpu, e.structured, known, costs);
        else
            process<true>(model, raw, z, e.mode, e.cpu, e.structured, known, costs);
        require(checksum(raw) == e.crc, "game checksum mismatch");
        if (ms)
            *ms = elapsed_ms(start);
        if (covered)
            *covered = std::move(mask);
        return raw;
    }
};

enum class Stage { Dictionary = 16, Delta = 32, Neural = 64, Wide = 128 };

inline void verify(const Archive &base, const Archive &result, Stage stage) {
    string label, previous, active;
    switch (stage) {
    case Stage::Dictionary:
        label = "Dictionary";
        previous = "Tables";
        active = "dictionary";
        break;
    case Stage::Delta:
        label = "Delta";
        previous = "Dictionary";
        active = "delta";
        break;
    case Stage::Neural:
        label = "Neural";
        previous = "Delta";
        active = "neural";
        break;
    case Stage::Wide:
        label = "Wide";
        previous = "Neural";
        active = "wide";
        break;
    }
    const unsigned flag = static_cast<unsigned>(stage);
    const size_t n = base.index.size();
    require(result.index.size() == n && !memcmp(&base.shared, &result.shared, sizeof(Model)),
            "archive header changed");
    require(result.phrases.size() >= base.phrases.size() &&
                equal(base.phrases.begin(), base.phrases.end(), result.phrases.begin()),
            "existing templates changed");
    vector<int> order(n);
    iota(order.begin(), order.end(), 0);
    shuffle(order.begin(), order.end(), mt19937(8217));
    parallel(n, [&](int k) {
        int i = order[k];
        const auto &a = base.index[i], &b = result.index[i];
        require(a.name == b.name && a.raw == b.raw && a.crc == b.crc &&
                    a.flags() == (b.flags() & (flag - 1)),
                "unexpected index change");
        if (b.flags() & flag) {
            require(b.packed < a.packed, "selected stream grew");
        } else {
            ifstream x(base.path, ios::binary), y(result.path, ios::binary);
            require(base.stream(x, a) == result.stream(y, b), "archive fallback changed");
        }
        require(result.extract(i) == get(fs::path("data") / a.name), "byte comparison failed");
    });
    cout << label << " verified " << n << " in shuffled order" << endl;
    array<double, 40> control{}, changed{};
    int hits = 0;
    for (int k = 0; k < 40; ++k) {
        int i = order[k];
        hits += bool(result.index[i].flags() & flag);
        Bytes a, b;
        if (k % 2 == 0) {
            a = base.extract(i, nullptr, &control[k]);
            b = result.extract(i, nullptr, &changed[k]);
        } else {
            b = result.extract(i, nullptr, &changed[k]);
            a = base.extract(i, nullptr, &control[k]);
        }
        require(a == b, "paired extraction mismatch");
    }
    sort(control.begin(), control.end());
    sort(changed.begin(), changed.end());
    cout << "Paired sample 40, " << active << " active " << hits << endl
         << previous << " p50/p95 ms " << control[20] << " " << control[38] << endl
         << label << " p50/p95 ms " << changed[20] << " " << changed[38] << endl;
}
} // namespace dictionary
