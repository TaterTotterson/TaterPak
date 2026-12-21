#pragma once

#include "dictionary.hpp"

namespace delta {
using namespace dictionary;

// A shared template supplies the matching bytes. Sparse exceptions are left
// in the ordinary range stream, where their game-specific contexts still work.
struct Patch {
    uint32_t offset, id;
    Bytes edits; // positions within a template of at most 192 bytes
};

inline Bytes prefix(const vector<Patch> &patches, const Phrases &phrases) {
    Bytes out;
    if (patches.empty())
        return out;
    put(out, patches.size());
    uint32_t end = 16;
    for (const auto &p : patches) {
        require(p.offset >= end, "overlapping patches");
        put(out, 2 * (p.offset - end) + !p.edits.empty());
        put(out, p.id);
        if (!p.edits.empty()) {
            put(out, p.edits.size());
            out.insert(out.end(), p.edits.begin(), p.edits.end());
        }
        end = p.offset + phrases.at(p.id).size();
    }
    return out;
}

inline size_t restore_patches(const Bytes &input, size_t at, const Phrases &phrases, Bytes &coded,
                              Bytes &mask) {
    const size_t count = take(input, at);
    require(mask.size() == coded.size() && coded.size() >= 16 && count &&
                count <= (coded.size() - 16) / 16,
            "invalid patch count");
    size_t end = 16;
    for (size_t i = 0; i < count; ++i) {
        const auto tag = take(input, at);
        const auto id = take(input, at);
        require(id < phrases.size() && (tag >> 1) <= coded.size() - end, "invalid patch location");
        const auto &base = phrases[id];
        const auto start = end + (tag >> 1);
        require(base.size() <= coded.size() - start, "patch exceeds ROM");
        end = start + base.size();
        require(none_of(mask.begin() + start, mask.begin() + end, [](uint8_t x) { return x != 0; }),
                "patch overlaps dictionary reference");
        copy(base.begin(), base.end(), coded.begin() + start);
        fill_n(mask.begin() + start, base.size(), 1);
        if (tag & 1) {
            const auto changes = take(input, at);
            require(changes && changes < base.size() && changes <= input.size() - at,
                    "bad edit count");
            int last = -1;
            for (size_t k = 0; k < changes; ++k) {
                const auto pos = input[at++];
                require(pos < base.size() && pos > last, "bad edit position");
                mask[start + pos] = 0;
                last = pos;
            }
        }
    }
    return at;
}
} // namespace delta
