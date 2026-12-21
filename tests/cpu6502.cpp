#include "../benchmarks/predictor.hpp"
#include <iostream>
#include <random>

using tatercrunch::Bytes;
using namespace cpu6502;

static void test_history() {
    History h;
    assert(!h.active() && h.next == Opcode);
    h.observe(0xa9); // LDA #$00. Zero is an operand here, not a reset.
    assert(h.next == Immediate);
    h.observe(0x00);
    h.observe(0x85); // STA zero page
    assert(h.next == ZeroPage);
    h.observe(0x20);
    h.observe(0xb1); // LDA (zp),Y
    assert(h.next == Indirect);
    h.observe(0x02);
    assert(!h.active());
    h.observe(0x8d); // STA $2001
    assert(h.active() && h.next == Low);
    h.observe(0x01);
    assert(h.next == High);
    h.observe(0x20);
    assert(h.ops == 0xa985b18d && h.last[High] == 0x20 && h.next == Opcode);
    h.observe(0xd0); // BNE with a negative displacement
    assert(h.next == Branch);
    h.observe(0xf3);
    assert(h.active() && h.next == Opcode);
    h.observe(0x20); // JSR
    assert(h.next == JumpLow);
    h.observe(0x00);
    assert(h.next == JumpHigh);
    h.observe(0x80);
    assert(h.active() && h.next == Opcode);
    h.observe(0x02);
    assert(!h.active() && h.ops == 0 && h.next == Opcode);
    for (int i = 0; i < 4; ++i)
        h.observe(0xea);
    assert(h.active());
    h.observe(0x00);
    assert(!h.active());
    unsigned recognized = 0;
    for (unsigned opcode = 0; opcode < 256; ++opcode) {
        History state;
        state.observe(opcode);
        recognized += state.streak;
        if (state.next != Opcode)
            state.observe(0xff);
        if (state.next != Opcode)
            state.observe(0xff);
        assert(state.next == Opcode);
    }
    assert(recognized == 150);
}

static Bytes encode(Bytes &image, chr::Mode graphics, bool cpu) {
    Bytes packed;
    tatercrunch::Model model;
    tatercrunch::process<false>(model, image, packed, graphics, cpu);
    return packed;
}

static void test_codec() {
    tatercrunch::init();
    std::mt19937 rng(6502);
    const Bytes pattern{0xa9, 0x00, 0x85, 0x20, 0xad, 0x02, 0x20,
                        0xd0, 0xf7, 0xea, 0x20, 0x51, 0x80};
    Bytes image(16 + 512 + 16384 + 8192 + 17);
    std::memcpy(image.data(), "NES\x1a", 4);
    image[4] = image[5] = 1;
    image[6] = 4;
    image[7] = 8;
    auto layout = chr::layout(image.data(), image.size());
    assert(layout.program.begin == 528 && layout.program.end == 528 + 16384);
    assert(layout.program.end == layout.tiles.begin && layout.tiles.size() == 8192);
    // Deliberately put apparent code in the trainer, graphics and trailing bytes.
    for (size_t i = 16; i < image.size(); ++i)
        image[i] = pattern[(i - 16) % pattern.size()];
    std::fill_n(image.begin() + layout.program.begin, layout.program.size(), 0xff);
    assert(encode(image, chr::Mode::Pixels, true) == encode(image, chr::Mode::Pixels, false));
    for (size_t pos = layout.program.begin; pos + pattern.size() < layout.program.end;
         pos += pattern.size()) {
        std::copy(pattern.begin(), pattern.end(), image.begin() + pos);
        image[pos + 1] = rng();
        image[pos + 11] = rng();
    }
    // Interspersed arbitrary data should never affect reversibility.
    for (size_t pos = 3030; pos < 6030; ++pos)
        image[pos] = rng();
    const auto original = image;
    for (auto mode : {chr::Mode::Original, chr::Mode::Planar, chr::Mode::Pixels}) {
        auto packed = encode(image, mode, true);
        assert(packed != encode(image, mode, false));
        assert(packed == encode(image, mode, true));
        tatercrunch::Model decoder;
        Bytes raw(image.size());
        tatercrunch::process<true>(decoder, raw, packed, mode, true);
        assert(raw == original && image == original);
    }
    // Truncated section and a zero-length PRG leave CPU prediction off.
    image[4] = 7;
    assert(encode(image, chr::Mode::Original, true) == encode(image, chr::Mode::Original, false));
    image[4] = 0;
    assert(encode(image, chr::Mode::Planar, true) == encode(image, chr::Mode::Planar, false));
}

int main() {
    test_history();
    test_codec();
    std::cout
        << "6502 state, PRG bounds, deterministic coding and mixed-mode round trips passed.\n";
}
