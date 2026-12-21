#include "../benchmarks/dictionary.hpp"

using namespace dictionary;

template <typename F> static void rejects(F fn) {
    try {
        fn();
    } catch (const runtime_error &) {
        return;
    }
    assert(false);
}

static void test_references() {
    Bytes values;
    for (uint32_t n : {0u, 1u, 127u, 128u, 16384u, UINT32_MAX})
        put(values, n);
    size_t at = 0;
    for (uint32_t n : {0u, 1u, 127u, 128u, 16384u, UINT32_MAX})
        assert(take(values, at) == n);
    assert(at == values.size());
    rejects([&] { take(values, at); });
    at = 0;
    rejects([&] { take({128, 128, 128, 128, 16}, at); });

    Phrases phrases{Bytes(16, 2), Bytes(192, 7)};
    assert(split(flatten(phrases)) == phrases);
    rejects([] { split({15}); });
    rejects([] { split({16, 0}); });
    auto prefix = references({{16, 1, 192, 0}, {512, 0, 16, 0}, {528, 0, 16, 0}});
    auto input = prefix;
    input.resize(prefix.size() + 4);
    Bytes raw(544), mask(544);
    assert(restore(input, phrases, raw, mask) == prefix.size());
    assert(count(mask.begin(), mask.end(), 1) == 224);
    assert(raw[15] == 0 && raw[16] == 7 && raw[207] == 7 && raw[208] == 0);
    assert(raw[511] == 0 && raw[512] == 2 && raw[543] == 2);
    rejects([&] { restore(prefix, phrases, raw, mask); }); // missing range stream
    rejects([&] { restore({0}, phrases, raw, mask); });
    rejects([&] { restore({1, 0, 1}, phrases, raw, mask); });                // negative ID
    rejects([&] { restore({1, 0, 4}, phrases, raw, mask); });                // high ID
    rejects([&] { restore({1, 254, 15, 0}, phrases, raw, mask); });          // gap past end
    rejects([&] { restore({1, 1, 0, 0, 0, 0, 0, 0}, phrases, raw, mask); }); // run exceeds count
    rejects([&] { restore({2, 1, 2, 0, 0, 0, 0, 0}, phrases, raw, mask); }); // run exceeds IDs
    auto run = references({{16, 0, 16, 0}, {32, 1, 192, 0}});
    assert(run == Bytes({2, 1, 0, 0}));
    run.resize(8);
    assert(restore(run, phrases, raw, mask) == 4);
    assert(raw[16] == 2 && raw[31] == 2 && raw[32] == 7 && raw[223] == 7);
    raw.pop_back();
    mask.pop_back();
    rejects([&] { restore(input, phrases, raw, mask); });
}

static void test_discovery() {
    mt19937 rng(654);
    Sample a;
    a.coded.resize(16);
    for (int i = 0; i < 8192; ++i)
        a.coded.push_back(uint8_t(rng()));
    auto repeated = a.coded;
    a.coded.insert(a.coded.end(), repeated.begin() + 16, repeated.end());
    a.costs.resize(a.coded.size(), 1);
    assert(discover({a}, 16).phrases.empty());
    Sample b = a;
    b.coded.insert(b.coded.begin() + 16, 7, 0xab);
    b.costs.resize(b.coded.size(), 1);
    for (unsigned period : {16, 32, 64}) {
        auto plan = discover({a, b}, period);
        assert(!plan.phrases.empty());
        size_t total = 0;
        for (const auto &r : plan.refs[1]) {
            const auto &p = plan.phrases.at(r.id);
            assert(r.offset >= 16 && r.length == p.size());
            assert(equal(p.begin(), p.end(), b.coded.begin() + r.offset));
            total += p.size();
        }
        assert(total > 12000);
    }
    fill(b.costs.begin(), b.costs.end(), 0);
    assert(discover({a, b}, 16).phrases.empty());
}

static void test_gaps() {
    Plan coarse(2), fine(2);
    coarse.phrases = {Bytes(32, 0x11)};
    coarse.refs[0] = {{32, 0, 32, 20}};
    coarse.refs[1] = {{48, 0, 32, 20}};
    fine.phrases = {Bytes(16, 0x22), Bytes(16, 0x33), Bytes(32, 0x11)};
    // A match at 32 overlaps the first game's longer phrase. It cannot justify
    // a new dictionary entry for the second game alone. Existing IDs can recur.
    for (auto &list : fine.refs)
        list = {{16, 0, 16, 10}, {32, 1, 16, 10}, {80, 0, 16, 10}};
    fine.refs[1].push_back({96, 2, 32, 20});
    fill_gaps(coarse, fine);
    assert(coarse.phrases.size() == 2 && coarse.phrases[1] == fine.phrases[0]);
    assert(coarse.refs[0].size() == 3 && coarse.refs[1].size() == 4);
    for (auto &list : coarse.refs) {
        assert(list[0].id == 1 && list[1].id == 0 && list[2].id == 1);
        for (size_t i = 1; i < list.size(); ++i)
            assert(list[i].offset >= list[i - 1].offset + list[i - 1].length);
    }
    assert(coarse.refs[1].back().id == 0);
}

static void test_predictors() {
    mt19937 rng(987);
    Bytes raw(16 + 16384 + 8192);
    memcpy(raw.data(), "NES\x1a", 4);
    raw[4] = raw[5] = 1;
    for (size_t i = 16; i < raw.size(); ++i)
        raw[i] = uint8_t(rng());
    const auto source = raw;
    for (auto mode : {chr::Mode::Original, chr::Mode::Planar, chr::Mode::Pixels}) {
        for (bool cpu : {false, true}) {
            for (bool tables : {false, true}) {
                auto coded = raw;
                coding_order(coded, mode);
                Bytes mask(raw.size()), decoded(raw.size());
                // Include the first PRG byte, a span across the PRG/CHR boundary,
                // a partial tile, and the very last byte.
                for (auto offset : {16, 16391, 17003, 24576}) {
                    fill_n(mask.begin() + offset, 16, 1);
                    copy_n(coded.begin() + offset, 16, decoded.begin() + offset);
                }
                Model encoder, decoder, control;
                Bytes z, costs, consumed, baseline;
                process<false>(control, raw, baseline, mode, cpu, tables);
                process<false>(encoder, raw, z, mode, cpu, tables, &mask, &costs);
                assert(z.size() < baseline.size());
                assert(accumulate(costs.begin(), costs.end(), 4ull) == z.size());
                for (size_t i = 0; i < mask.size(); ++i)
                    assert(!mask[i] || !costs[i]);
                process<true>(decoder, decoded, z, mode, cpu, tables, &mask, &consumed);
                assert(decoded == source && raw == source && costs == consumed);
                assert(!memcmp(&encoder, &decoder, sizeof(Model)));
                assert(!memcmp(&control, &decoder, sizeof(Model)));
            }
        }
    }
}

int main() {
    init();
    test_references();
    test_discovery();
    test_gaps();
    test_predictors();
    cout << "Cross-game discovery, reference bounds and masked predictor round trips passed.\n";
}
