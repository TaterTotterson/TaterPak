#pragma once

#include "archive.hpp"
#include <stdexcept>
#include <string_view>
#include <unordered_map>

namespace dictionary {
using namespace std;
using namespace tatercrunch;
using namespace bench;

inline void require(bool ok, const char *what) {
    if (!ok)
        throw runtime_error(what);
}

inline void put(Bytes &out, uint32_t n) {
    while (n >= 128) {
        out.push_back(uint8_t(n | 128));
        n >>= 7;
    }
    out.push_back(uint8_t(n));
}

inline uint32_t take(const Bytes &input, size_t &at) {
    uint32_t n = 0;
    for (unsigned shift = 0; shift <= 28; shift += 7) {
        require(at < input.size(), "truncated dictionary reference");
        const auto byte = input[at++];
        require(shift != 28 || byte <= 15, "dictionary integer overflow");
        n |= uint32_t(byte & 127) << shift;
        if (!(byte & 128))
            return n;
    }
    throw runtime_error("invalid dictionary reference");
}

// Match the actual byte order consumed by the range coder, including CHR tiles.
inline void coding_order(Bytes &bytes, chr::Mode mode) {
    if (mode != chr::Mode::Pixels)
        return;
    auto span = chr::locate(bytes.data(), bytes.size());
    for (size_t i = span.begin; i < span.end; i += 16)
        chr::reorder<false>(&bytes[i]);
}

struct Sample {
    Bytes coded, costs;
};

struct Match {
    uint32_t offset, id;
    unsigned length, cost;
};

using Phrases = vector<Bytes>;
using Matches = vector<vector<Match>>;

// A rolling fingerprint moves the cut points with the data when bytes are
// inserted or deleted. Only exact byte comparisons establish a shared phrase.
template <class Fn> void scan(const Sample &sample, unsigned period, Fn add) {
    static const auto gear = [] {
        array<uint32_t, 256> values{};
        mt19937 rng(1);
        for (auto &v : values)
            v = rng();
        return values;
    }();
    size_t start = 16; // keep each complete iNES header in its own stream
    uint32_t hash = 0;
    unsigned cost = 0;
    for (size_t i = start; i < sample.coded.size(); ++i) {
        hash = (hash << 1) + gear[sample.coded[i]];
        cost += sample.costs[i];
        const size_t length = i + 1 - start;
        if (length < 16)
            continue;
        if ((hash & (period - 1)) && length < min(192u, 4 * period) && i + 1 < sample.coded.size())
            continue;
        // Small range-code costs rarely repay a gap and phrase ID.
        if (cost > 4) {
            string_view chunk(reinterpret_cast<const char *>(&sample.coded[start]), length);
            add(chunk, uint32_t(start), cost);
        }
        start = i + 1;
        cost = 0;
    }
}

struct Plan {
    Phrases phrases;
    Matches refs;
    explicit Plan(size_t files) : refs(files) {}
};

inline Plan discover(const vector<Sample> &samples, unsigned period) {
    struct Stats {
        uint32_t last = UINT32_MAX, id = UINT32_MAX;
        bool shared = false;
    };
    // Views refer to the immutable samples and are discarded before returning.
    unordered_map<string_view, Stats> seen;
    size_t bytes = 0;
    for (const auto &s : samples)
        bytes += s.coded.size();
    seen.reserve(bytes / (period + 16));
    for (size_t f = 0; f < samples.size(); ++f) {
        scan(samples[f], period, [&](string_view key, uint32_t, unsigned) {
            auto &s = seen[key];
            if (s.last != UINT32_MAX && s.last != f)
                s.shared = true;
            s.last = f;
        });
    }
    Plan plan(samples.size());
    for (size_t f = 0; f < samples.size(); ++f) {
        scan(samples[f], period, [&](string_view key, uint32_t offset, unsigned cost) {
            auto &s = seen.at(key);
            if (!s.shared)
                return;
            // First-use order keeps neighboring phrases close in the dictionary.
            if (s.id == UINT32_MAX) {
                s.id = uint32_t(plan.phrases.size());
                plan.phrases.emplace_back(key.begin(), key.end());
            }
            plan.refs[f].push_back({offset, s.id, unsigned(key.size()), cost});
        });
    }
    return plan;
}

// Add shorter matches in the gaps left by a coarser scan. Retain a new
// phrase only when it still has non-overlapping uses in two distinct files.
inline void fill_gaps(Plan &coarse, const Plan &fine) {
    struct Use {
        size_t first = SIZE_MAX;
        bool shared = false;
    };
    vector<Use> uses(fine.phrases.size());
    Matches extra(fine.refs.size());
    for (size_t i = 0; i < fine.refs.size(); ++i) {
        const auto &used = coarse.refs[i];
        size_t j = 0;
        for (const auto &r : fine.refs[i]) {
            while (j < used.size() && used[j].offset + used[j].length <= r.offset)
                ++j;
            if (j < used.size() && used[j].offset < r.offset + r.length)
                continue;
            auto &use = uses[r.id];
            if (use.first == SIZE_MAX)
                use.first = i;
            else if (use.first != i)
                use.shared = true;
            extra[i].push_back(r);
        }
    }
    // The same literal may appear at multiple scan sizes.
    unordered_map<string_view, uint32_t> ids;
    auto view = [](const Bytes &p) { return string_view((const char *)p.data(), p.size()); };
    for (size_t i = 0; i < coarse.phrases.size(); ++i)
        ids.emplace(view(coarse.phrases[i]), uint32_t(i));
    for (size_t i = 0; i < extra.size(); ++i) {
        auto &list = coarse.refs[i];
        const size_t before = list.size();
        for (auto r : extra[i]) {
            const auto &p = fine.phrases[r.id];
            if (!uses[r.id].shared && !ids.count(view(p)))
                continue;
            auto [it, inserted] = ids.emplace(view(p), uint32_t(coarse.phrases.size()));
            if (inserted)
                coarse.phrases.push_back(p);
            r.id = it->second;
            list.push_back(r);
        }
        inplace_merge(list.begin(), list.begin() + before, list.end(),
                      [](const Match &a, const Match &b) { return a.offset < b.offset; });
    }
}

// References are relative to the end of the previous span and next phrase ID.
// The low bit of the gap signals a run of adjacent, consecutive phrases.
inline Bytes references(const vector<Match> &refs) {
    Bytes out;
    if (refs.empty())
        return out;
    put(out, uint32_t(refs.size()));
    uint32_t end = 16, next = 0;
    for (size_t i = 0; i < refs.size();) {
        const auto &ref = refs[i];
        size_t j = i + 1;
        while (j < refs.size() && refs[j].id == refs[j - 1].id + 1 &&
               refs[j].offset == refs[j - 1].offset + refs[j - 1].length)
            ++j;
        const bool run = j > i + 1;
        put(out, 2 * (ref.offset - end) + run);
        const int64_t delta = int64_t(ref.id) - next;
        put(out, uint32_t(delta < 0 ? -2 * delta - 1 : 2 * delta));
        if (run)
            put(out, uint32_t(j - i - 2));
        end = refs[j - 1].offset + refs[j - 1].length;
        next = refs[j - 1].id + 1;
        i = j;
    }
    return out;
}

inline size_t restore(const Bytes &input, const Phrases &phrases, Bytes &coded, Bytes &mask) {
    size_t at = 0, end = 16;
    int64_t next = 0;
    const auto count = take(input, at);
    require(count && count <= coded.size() / 16 && mask.size() == coded.size(),
            "bad reference count");
    for (unsigned i = 0; i < count;) {
        const auto tag = take(input, at);
        const auto gap = tag >> 1;
        const auto zigzag = take(input, at);
        const int64_t id = next + (zigzag & 1 ? -int64_t(zigzag / 2) - 1 : int64_t(zigzag / 2));
        const uint64_t run = tag & 1 ? 2ull + take(input, at) : 1;
        require(run <= count - i && id >= 0 && size_t(id) + run <= phrases.size(),
                "unknown phrase or invalid run");
        require(gap <= coded.size() - end, "bad reference gap");
        end += gap;
        for (size_t j = 0; j < run; ++j) {
            const auto &phrase = phrases[id + j];
            require(phrase.size() <= coded.size() - end, "phrase exceeds ROM");
            copy(phrase.begin(), phrase.end(), coded.begin() + end);
            fill_n(mask.begin() + end, phrase.size(), 1);
            end += phrase.size();
        }
        next = id + run;
        i += run;
    }
    require(input.size() - at >= 4, "missing range stream");
    return at;
}

inline Bytes flatten(const Phrases &phrases) {
    Bytes flat;
    for (const auto &p : phrases) {
        require(p.size() >= 16 && p.size() <= 192, "invalid phrase length");
        flat.push_back(uint8_t(p.size()));
        flat.insert(flat.end(), p.begin(), p.end());
    }
    return flat;
}

inline Phrases split(const Bytes &flat) {
    Phrases phrases;
    for (size_t i = 0; i < flat.size();) {
        const size_t n = flat[i++];
        require(n >= 16 && n <= 192 && n <= flat.size() - i, "bad dictionary length");
        phrases.emplace_back(flat.begin() + i, flat.begin() + i + n);
        i += n;
    }
    return phrases;
}
} // namespace dictionary
