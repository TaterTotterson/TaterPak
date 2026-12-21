#include "../benchmarks/predictor.hpp"
#include <iostream>
#include <random>

using chr::Mode;
using tatercrunch::Bytes;

static Bytes header() {
    Bytes h(16);
    std::memcpy(h.data(), "NES\x1a", 4);
    h[4] = h[5] = 1;
    return h;
}

static void test_offsets() {
    auto h = header();
    auto span = [&](size_t size) { return chr::locate(h.data(), size); };
    constexpr size_t start = 16 + 16384, end = start + 8192;
    assert(span(end).begin == start && span(end + 37).end == end);
    assert(!span(15).size() && !span(end - 1).size());
    h[6] = 4;
    assert(span(end + 512).begin == start + 512);
    assert(!span(end).size());
    h[6] = 0;
    h[5] = 0;
    assert(!span(end).size());
    h[7] = 8; // NES 2.0 bank counts above 255.
    h[9] = 0x11;
    assert(span(16 + 257 * 16384 + 256 * 8192).begin == 16 + 257 * 16384);
    h[9] = 0xff;
    h[4] = 10 << 2;      // 1024 bytes of PRG.
    h[5] = (4 << 2) | 1; // 16 * 3 bytes of CHR.
    assert(span(1088).begin == 1040 && span(1088).size() == 48);
    h[5] = 3 << 2; // Tail shorter than a full tile.
    assert(!span(1088).size());
    h[5] = 255;
    assert(!span(1088).size());
    h[4] = 255;
    assert(!span(1088).size());
    h = header();
    h[0] = 0;
    assert(!span(end).size());
}

static void test_tiles() {
    for (int i = 0; i < 128; ++i) {
        std::array<uint8_t, 16> tile{};
        tile[i / 8] = 128 >> (i % 8);
        const auto original = tile;
        chr::reorder<false>(tile.data());
        const int target = (i % 64) * 2 + i / 64;
        assert(tile[target / 8] == 128 >> (target % 8));
        chr::reorder<true>(tile.data());
        assert(tile == original);
    }
    // Both paths reconstruct the same color indices from different bit orders.
    std::mt19937 rng(34);
    for (auto mode : {Mode::Planar, Mode::Pixels}) {
        chr::TileHistory history;
        for (int t = 0; t < 100; ++t) {
            std::array<uint8_t, 16> original{};
            for (auto &v : original)
                v = rng();
            auto tile = original;
            if (mode == Mode::Pixels)
                chr::reorder<false>(tile.data());
            for (int i = 0; i < 16; ++i)
                for (int bit = 7; bit >= 0; --bit) {
                    uint32_t keys[chr::context_count];
                    history.prepare(mode, i, bit, keys);
                    for (auto key : keys)
                        assert(key < chr::table_size);
                    history.observe((tile[i] >> bit) & 1);
                }
            for (int y = 0; y < 8; ++y)
                for (int x = 0; x < 8; ++x) {
                    int color =
                        ((original[y] >> (7 - x)) & 1) + 2 * ((original[8 + y] >> (7 - x)) & 1);
                    assert(history.colors[(y + 3) * history.stride + x + 3] == color);
                }
        }
    }
}

static void test_codec() {
    tatercrunch::init();
    std::mt19937 rng(123);
    for (int test = 0; test < 5; ++test) {
        auto image = header();
        size_t size = 16 + 16384 + 8192;
        if (test == 1) {
            image[6] = 4;
            size += 512 + 33; // Trainer and miscellaneous trailing data.
        } else if (test == 2) {
            image[7] = 8;
            image[9] = 0xff;
            image[4] = 10 << 2;
            image[5] = (4 << 2) | 1;
            size = 1088;
        } else if (test == 3) {
            image[5] = 0;
            size -= 8192;
        } else if (test == 4) {
            --size; // Truncated CHR.
        }
        while (image.size() < size)
            image.push_back(rng());
        const Bytes original = image;
        Bytes baseline;
        for (Mode mode : {Mode::Original, Mode::Planar, Mode::Pixels}) {
            Bytes packed, decoded(size);
            tatercrunch::Model encoder, decoder;
            tatercrunch::process<false>(encoder, image, packed, mode);
            assert(image == original);
            tatercrunch::process<true>(decoder, decoded, packed, mode);
            assert(decoded == original);
            if (mode == Mode::Original)
                baseline = packed;
            else if (test >= 3)
                assert(packed == baseline);
            else
                assert(packed != baseline);
        }
    }
}

int main() {
    test_offsets();
    test_tiles();
    test_codec();
    std::cout << "Graphics bounds, bit order, tile histories and forced round trips passed.\n";
}
