#include "../benchmarks/indexed.hpp"
#include "../benchmarks/similarity.hpp"

using namespace delta;

template <class F> void rejects(F fn) {
    try {
        fn();
    } catch (const runtime_error &) {
        return;
    }
    assert(false);
}

static void test_bounds() {
    Phrases bases{Bytes(16, 42), Bytes(192, 10)};
    const auto encoded = prefix({{16, 0, {0, 5, 15}}, {64, 1, {191}}}, bases);
    Bytes raw(256), mask(256);
    assert(restore_patches(encoded, 0, bases, raw, mask) == encoded.size());
    assert(raw[16] == 42 && raw[255] == 10);
    assert(!mask[16] && mask[17] && !mask[21] && !mask[31] && !mask[63]);
    assert(mask[64] && mask[254] && !mask[255]);
    rejects(
        [&] { restore_patches(encoded, 0, bases, raw, mask); }); // overlapping existing references
    rejects([&] { prefix({{16, 0, {}}, {31, 1, {}}}, bases); });
    auto invalid = [&](Bytes bytes) {
        fill(mask.begin(), mask.end(), 0);
        rejects([&] { restore_patches(bytes, 0, bases, raw, mask); });
    };
    invalid({0});
    invalid({1, 0, 2});                      // bad ID
    invalid({1, 128, 1, 1});                 // exceeds game
    invalid({1, 1, 0, 0});                   // empty edit list
    invalid({1, 1, 0, 2, 1});                // truncated list
    invalid({1, 1, 0, 2, 1, 1});             // duplicate
    invalid({1, 1, 0, 2, 4, 1});             // out of order
    invalid({1, 1, 0, 1, 16});               // edit past last byte
    invalid({1, 128, 128, 128, 128, 16, 0}); // integer overflow
}

static void test_shifted_pair() {
    mt19937 rng(41);
    vector<Image> images(2);
    for (auto &im : images) {
        im.coded.resize(4096);
        for (auto &b : im.coded)
            b = uint8_t(rng());
        im.costs.resize(im.coded.size(), 1);
        im.covered.resize(im.coded.size(), 0);
    }
    auto &a = images[0], &b = images[1];
    copy_n(a.coded.begin() + 30, 3000, b.coded.begin() + 91);
    for (unsigned k = 12; k < 3000; k += 15)
        b.coded[91 + k] ^= 0x80;
    fill_n(b.covered.begin() + 900, 36, 1);
    auto all = seeds(images, {});
    assert(candidates(all, images, {}, false).empty());
    const auto plan = select_matches(images, {}, candidates(all, images, {}, true));
    assert(!plan.phrases.empty());
    size_t edits = 0, supplied = 0;
    for (size_t i = 0; i < images.size(); ++i) {
        const auto &im = images[i];
        auto mask = im.covered;
        auto encoded = prefix(plan.patches[i], plan.phrases);
        Bytes raw(mask.size());
        assert(restore_patches(encoded, 0, plan.phrases, raw, mask) == encoded.size());
        for (auto &p : plan.patches[i])
            edits += p.edits.size();
        for (size_t k = 0; k < raw.size(); ++k) {
            if (mask[k] && !im.covered[k]) {
                ++supplied;
                assert(raw[k] == im.coded[k]);
            }
        }
    }
    assert(supplied > 3500 && edits > 80);
    images.resize(1);
    assert(candidates(seeds(images, {}), images, {}, true).empty());
}

static void test_mixed_prefixes() {
    mt19937 rng(88);
    Bytes raw(16 + 16384 + 8192);
    memcpy(raw.data(), "NES\x1a", 4);
    raw[4] = raw[5] = 1;
    for (size_t i = 16; i < raw.size(); ++i)
        raw[i] = uint8_t(rng());
    const auto mode = chr::Mode::Pixels;
    auto coded = raw;
    coding_order(coded, mode);
    const size_t start = 16381;
    Phrases bases{Bytes(coded.begin() + 16, coded.begin() + 80),
                  Bytes(coded.begin() + start, coded.begin() + start + 192)};
    bases[1][9] ^= 1;
    bases[1][173] ^= 8;
    Bytes stream = references({{16, 0, 64, 0}});
    auto extra = prefix({{start, 1, {9, 173}}}, bases);
    stream.insert(stream.end(), extra.begin(), extra.end());
    Bytes decoded(raw.size()), mask(raw.size());
    size_t at = restore(stream, bases, decoded, mask);
    at = restore_patches(stream, at, bases, decoded, mask);
    assert(at == stream.size() && !mask[start + 9] && !mask[start + 173]);
    Model enc, dec;
    process<false>(enc, raw, stream, mode, true, true, &mask);
    stream.erase(stream.begin(), stream.begin() + at);
    process<true>(dec, decoded, stream, mode, true, true, &mask);
    assert(decoded == raw);
    Image game{coded, Bytes(coded.size(), 1), Bytes(coded.size(), 0)};
    vector<Candidate> found;
    align_existing(game, {0, start + 16}, bases[1], {2, 16}, false, found);
    assert(found.empty());
    align_existing(game, {0, start + 16}, bases[1], {2, 16}, true, found);
    assert(found.size() == 1);
    auto reuse = select_matches({game}, bases, found);
    assert(reuse.phrases.size() == 2 && reuse.patches[0][0].edits == Bytes({9, 173}));
}

int main() {
    init();
    test_bounds();
    test_shifted_pair();
    test_mixed_prefixes();
    cout << "Shifted alignments, missing bytes, mixed references and patch bounds passed.\n";
}
