#pragma once

#include "patches.hpp"
#include <tuple>

namespace delta {
struct Image {
    Bytes coded, costs, covered;
};

struct Location {
    uint32_t file, pos;
};

struct Seed {
    uint64_t literal;
    Location at;
};

// A single scan finds alignments even when two builds put the same routine
// at different addresses. Match the literal bytes, using a hash only to sample.
inline vector<Seed> seeds(const vector<Image> &images, const Phrases &existing) {
    vector<Seed> all;
    size_t size = 0;
    for (const auto &image : images)
        size += image.coded.size();
    all.reserve(size / 16);
    for (size_t i = 0; i < images.size() + existing.size(); ++i) {
        const bool game = i < images.size();
        const auto &bytes = game ? images[i].coded : existing[i - images.size()];
        for (size_t j = game ? 16 : 0; j + 8 <= bytes.size(); ++j) {
            uint64_t word;
            memcpy(&word, &bytes[j], sizeof(word));
            const uint64_t hash = word * 0xaf673412be05651bull;
            if (!word || ((hash ^ (hash >> 32)) & 15))
                continue;
            if (game) {
                const auto &im = images[i];
                unsigned cost = 0;
                bool used = false;
                for (size_t k = j; k < j + 8; ++k) {
                    cost += im.costs[k];
                    used |= im.covered[k] != 0;
                }
                if (used || cost < 3)
                    continue;
            }
            all.push_back({word, {uint32_t(i), uint32_t(j)}});
        }
    }
    sort(all.begin(), all.end(), [](const Seed &a, const Seed &b) {
        return tie(a.literal, a.at.file, a.at.pos) < tie(b.literal, b.at.file, b.at.pos);
    });
    return all;
}

struct Candidate {
    Location source, target;
    unsigned len;
    int score;
};

// Keep the highest-scoring extension. A short dip can bridge a changed
// operand or graphic, while unrelated bytes should quickly stop the scan.
inline unsigned extend(const Image &a, const Image &b, int x, int y, int step, unsigned limit,
                       bool allow_edits) {
    int score = 0, best = 0;
    unsigned end = 0;
    for (unsigned n = 1; n <= limit; ++n, x += step, y += step) {
        if (x < 16 || y < 16 || size_t(x) >= a.coded.size() || size_t(y) >= b.coded.size() ||
            a.covered[x] || b.covered[y])
            break;
        if (a.coded[x] == b.coded[y])
            ++score;
        else if (allow_edits)
            score -= 7;
        else
            break;
        if (score > best) {
            best = score;
            end = n;
        }
        if (best - score >= 16)
            break;
    }
    return end;
}

inline void align_games(const vector<Image> &images, Location a, Location b, bool edits,
                        vector<Candidate> &found) {
    const auto &x = images[a.file], &y = images[b.file];
    const unsigned left = extend(x, y, a.pos - 1, b.pos - 1, -1, 184, edits);
    const unsigned right = extend(x, y, a.pos + 8, b.pos + 8, 1, 184 - left, edits);
    const unsigned len = 8 + left + right;
    if (len < 16)
        return;
    a.pos -= left;
    b.pos -= left;
    int cost_a = 0, cost_b = 0, changes = 0, diff_a = 0, diff_b = 0;
    for (unsigned k = 0; k < len; ++k) {
        const auto ai = x.costs[a.pos + k], bi = y.costs[b.pos + k];
        cost_a += ai;
        cost_b += bi;
        if (x.coded[a.pos + k] != y.coded[b.pos + k]) {
            ++changes;
            diff_a += ai;
            diff_b += bi;
        }
    }
    // Pay for a template, two references and any edit positions. The actual
    // storage cost of the template is checked after dictionary compression.
    const int score = min(cost_a, cost_b) - 11 - changes - min(diff_a, diff_b) - (changes > 0);
    if (score > 0)
        found.push_back(diff_a < diff_b ? Candidate{b, a, len, score}
                                        : Candidate{a, b, len, score});
}

inline void align_existing(const Image &im, Location a, const Bytes &base, Location b, bool edits,
                           vector<Candidate> &found) {
    if (a.pos < 16 + b.pos)
        return;
    a.pos -= b.pos;
    if (base.size() > im.coded.size() - a.pos)
        return;
    int score = -6;
    unsigned changes = 0;
    for (size_t k = 0; k < base.size(); ++k) {
        if (im.covered[a.pos + k])
            return;
        if (im.coded[a.pos + k] == base[k])
            score += im.costs[a.pos + k];
        else if (!edits || ++changes > base.size() / 8)
            return;
    }
    score -= int(changes) + (changes > 0);
    if (score > 0)
        found.push_back({{b.file, 0}, a, unsigned(base.size()), score});
}

inline vector<Candidate> candidates(const vector<Seed> &all, const vector<Image> &images,
                                    const Phrases &existing, bool edits) {
    vector<Candidate> found;
    for (size_t first = 0, next; first < all.size(); first = next) {
        next = first + 1;
        while (next < all.size() && all[next].literal == all[first].literal)
            ++next;
        // Common constants and padding make ambiguous, expensive alignments.
        if (next - first > 16)
            continue;
        for (size_t i = first; i < next; ++i) {
            auto a = all[i].at;
            if (a.file >= images.size())
                break;
            for (size_t j = i + 1; j < next; ++j) {
                auto b = all[j].at;
                if (b.file == a.file)
                    continue;
                if (b.file < images.size())
                    align_games(images, a, b, edits, found);
                else
                    align_existing(images[a.file], a, existing[b.file - images.size()], b, edits,
                                   found);
            }
        }
    }
    sort(found.begin(), found.end(), [](const Candidate &a, const Candidate &b) {
        return tie(a.score, a.len, a.source.file, a.source.pos, a.target.file, a.target.pos) >
               tie(b.score, b.len, b.source.file, b.source.pos, b.target.file, b.target.pos);
    });
    return found;
}

struct Selection {
    Phrases phrases;
    vector<vector<Patch>> patches;
};

// Reserve both occurrences of a new template. Existing dictionary entries
// already have a paid-for source, so only the target needs a free span.
inline Selection select_matches(const vector<Image> &images, const Phrases &existing,
                                const vector<Candidate> &found) {
    Selection result{existing, vector<vector<Patch>>(images.size())};
    vector<vector<bool>> busy(images.size());
    for (size_t i = 0; i < images.size(); ++i)
        busy[i].resize(images[i].coded.size());
    unordered_map<string_view, uint32_t> ids;
    for (size_t i = 0; i < existing.size(); ++i)
        ids.emplace(string_view((const char *)existing[i].data(), existing[i].size()), i);
    for (const auto &candidate : found) {
        const auto src = candidate.source, dst = candidate.target;
        const auto len = candidate.len;
        auto available = [&](Location p) {
            auto start = busy[p.file].begin() + p.pos;
            return find(start, start + len, true) == start + len;
        };
        const bool pair = src.file < images.size();
        if (!available(dst) || (pair && !available(src)))
            continue;
        uint32_t id;
        if (pair) {
            const auto *start = &images[src.file].coded[src.pos];
            auto [it, inserted] =
                ids.emplace(string_view((const char *)start, len), uint32_t(result.phrases.size()));
            if (inserted)
                result.phrases.emplace_back(start, start + len);
            id = it->second;
            result.patches[src.file].push_back({src.pos, id, {}});
            fill_n(busy[src.file].begin() + src.pos, len, true);
        } else
            id = src.file - images.size();
        Patch patch{dst.pos, id, {}};
        for (unsigned k = 0; k < len; ++k)
            if (result.phrases[id][k] != images[dst.file].coded[dst.pos + k])
                patch.edits.push_back(uint8_t(k));
        result.patches[dst.file].push_back(std::move(patch));
        fill_n(busy[dst.file].begin() + dst.pos, len, true);
    }
    for (auto &list : result.patches)
        sort(list.begin(), list.end(),
             [](const Patch &a, const Patch &b) { return a.offset < b.offset; });
    return result;
}
} // namespace delta
