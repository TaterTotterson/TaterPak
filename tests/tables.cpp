#include "../benchmarks/predictor.hpp"
#include <iostream>
#include <random>

using tatercrunch::Bytes;

static void test_strides() {
    // Put the same values at each column in several record layouts.
    for (const int width : {1, 2, 3, 6, 16, 32, 64, 128, 256}) {
        std::mt19937 rng(504 + width);
        Bytes row(width);
        for (auto &v : row)
            v = uint8_t(rng());
        if (width > 1) {
            row[0] = 0;
            row[1] = 128;
        }
        Bytes history;
        for (int row_number = 0; row_number < 80; ++row_number)
            history.insert(history.end(), row.begin(), row.end());
        tables::Stride detector;
        int result = 0;
        for (size_t n = 0; n < history.size(); ++n)
            result = detector.update(history.data() + n, n);
        assert(result == width);
    }
}

static void test_numbers() {
    assert(tables::linear(254, 251) == 1);
    assert(tables::linear(2, 7) == 253);
    const uint8_t up[] = {0xe0, 0x3f, 0xf4, 0x3f, 0x08};
    const uint8_t down[] = {0x30, 0x00, 0x10, 0x00, 0xf0};
    assert(tables::high_byte(up + 5) == 0x40);
    assert(tables::high_byte(down + 5) == 0xff);

    // A constant guess of 0xff turns a correct one into a zero residual.
    tables::Model data;
    const Bytes fill(6, 255);
    for (int n = 0; n < 5; ++n)
        assert(!data.prepare(fill.data() + n, n));
    assert(data.counts.empty());
    assert(data.prepare(fill.data() + 5, 5));
    for (int bit = 7, prefix = 1; bit >= 0; --bit) {
        data.predict(bit, prefix, 31, tatercrunch::logit);
        data.observe(bit, 31, 1, 32768);
        assert(*data.node[0] == 1);
        assert(*data.node[5] == 256);
        prefix = prefix * 2 + 1;
    }
}

static Bytes encode(Bytes &image, chr::Mode graphics, bool cpu, bool structured) {
    tatercrunch::Model m;
    Bytes packed;
    tatercrunch::process<false>(m, image, packed, graphics, cpu, structured);
    return packed;
}

static void test_mixed_streams() {
    std::mt19937 rng(642);
    const size_t start = 16 + 512;
    Bytes image(start + 16384 + 8192 + 41);
    std::memcpy(image.data(), "NES\x1a", 4);
    image[4] = 1;
    image[5] = 1;
    image[6] = 4; // Trainer, followed by program, graphics and a partial trailing block.
    for (size_t i = 16; i < image.size(); ++i)
        image[i] = uint8_t(rng());
    for (int i = 0; i < 2048; ++i) {
        const size_t p = start + 8 * i;
        const unsigned value = 0xfe31 + i * 11;
        image[p] = uint8_t(value);
        image[p + 1] = uint8_t(value >> 8);
        image[p + 2] = uint8_t(i);
        image[p + 3] = 0x42;
    }
    const auto original = image;
    for (const auto mode : {chr::Mode::Original, chr::Mode::Planar, chr::Mode::Pixels}) {
        for (const bool cpu : {false, true}) {
            auto packed = encode(image, mode, cpu, true);
            assert(packed != encode(image, mode, cpu, false));
            assert(packed == encode(image, mode, cpu, true));
            tatercrunch::Model decoder;
            Bytes decoded(image.size());
            tatercrunch::process<true>(decoder, decoded, packed, mode, cpu, true);
            assert(decoded == original && image == original);
        }
    }

    // With absent, truncated or very short PRG sections, even patterned
    // graphics/trainer/trailing bytes must not activate the extra predictor.
    for (int size : {0, 5, 7}) {
        image[4] = size == 5 ? 2 : size;
        image[7] = 8;
        image[9] = size == 5 ? 0x0f : 0; // 2^0 * (2*2+1) = 5
        assert(encode(image, chr::Mode::Pixels, true, true) ==
               encode(image, chr::Mode::Pixels, true, false));
    }
}

int main() {
    tatercrunch::init();
    test_strides();
    test_numbers();
    test_mixed_streams();
    std::cout << "Record widths, wrapping numbers, residuals and table round trips passed.\n";
}
