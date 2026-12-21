#include "../benchmarks/indexed.hpp"

using namespace dictionary;

static void test_arithmetic() {
    for (unsigned state = 0; state <= 65535; ++state)
        for (int bit : {0, 1})
            assert(update_counts(state, bit) == next_counts(state, bit));
    // Four running sums, reduced in the order required by the scalar decoder.
    mt19937 rng(802);
    for (int trial = 0; trial < 1024; ++trial) {
        Vec a{}, b{}, expected{};
        float lanes[4]{};
        const float step = logit[uint16_t(rng())];
        for (size_t i = 0; i < a.size(); ++i) {
            a[i] = logit[uint16_t(rng())];
            b[i] = logit[uint16_t(rng())];
            lanes[i % 4] += a[i] * b[i];
            expected[i] = a[i] + step * b[i];
        }
        assert(dot(a, b) == (lanes[0] + lanes[1]) + (lanes[2] + lanes[3]));
        add(a, b, step);
        assert(a == expected);
    }
}

template <class Extension> static void test_inputs() {
    auto extra = make_unique<Extension>();
    cpu6502::History history;
    Bytes past(24, 255);
    auto p = past.data() + past.size();
    extra->setup(p, false, history, true, 15);
    assert(extra->role == NeuralExtension::roles - 1);
    extra->prepare(p, 0, 255, 127, 31, 15, 1, nullptr);
    assert(extra->bits[3] == &extra->neighborhoods[3][0][1023]);
    assert(extra->bits[7] == &extra->neighborhoods[3][0][1535]);
    if constexpr (is_same_v<Extension, WideExtension>) {
        for (int j = 0; j < 8; ++j) {
            assert(extra->local[j] == &extra->spatial[j][0][511]);
            assert(extra->local[j + 8] == &extra->spatial[j][0][1023]);
        }
    }
    Vec x{};
    x[0] = 1;
    Model model;
    model.input[0][0] = 1.f;
    model.out[0] = 1.f;
    // Extensions start at zero. A first observation supplies evidence, and
    // a second can change the new weights attached to the original neurons.
    auto first = model.predict(x, 0, 255, 255, 127, 1, 0, extra.get());
    assert(first.prob == model.predict(x, 0, 255, 255, 127, 1).prob);
    model.update(first, x, 1, extra.get());
    extra->prepare(p, 0, 255, 127, 31, 15, 1, nullptr);
    assert(extra->values[15] > 0);
    auto next = model.predict(x, 0, 255, 255, 127, 1, 0, extra.get());
    model.update(next, x, 1, extra.get());
    assert(extra->hidden[0][15] > 0);
    assert(extra->output_role[extra->role][0] > 0);
    if constexpr (is_same_v<Extension, WideExtension>) {
        assert(extra->connections[0].history[2] > 0);
        assert(extra->connections[0].nearby[15] > 0);
        assert(extra->by_role_bit[extra->role][0].nearby[15] > 0);
    }
    history.next = cpu6502::JumpHigh;
    extra->setup(p, true, history, false, 0);
    assert(extra->role == cpu6502::Count);
    extra->prepare(p, 7, 1, 0, 16, 0, 0, nullptr);
    assert(extra->combined[8] == 0);
}

template <unsigned inputs> static void test_streams(ostream &streams) {
    mt19937 rng(2026);
    constexpr size_t start = 16 + 512, tiles = start + 16384;
    Bytes input(tiles + 8192 + 35);
    memcpy(input.data(), "NES\x1a", 4);
    input[4] = input[5] = 1;
    input[6] = 4;
    for (size_t k = 16; k < input.size(); k++)
        input[k] = uint8_t(rng());
    for (size_t k = start; k < tiles; k += 4) {
        input[k] = 0xa9;
        input[k + 2] = 0x85;
    }
    const auto original = input;
    for (auto mode : {chr::Mode::Original, chr::Mode::Pixels, chr::Mode::Planar})
        for (bool cpu : {false, true})
            for (bool structured : {false, true}) {
                auto coded = original;
                coding_order(coded, mode);
                // Prefill complete references, plus a sparse patch over a tile boundary.
                Bytes mask(input.size());
                fill_n(mask.begin() + 16, 64, 1);
                fill_n(mask.begin() + tiles - 13, 192, 1);
                mask[tiles + 7] = 0;
                mask.back() = 1;
                Bytes decoded(input.size());
                for (size_t i = 0; i < mask.size(); ++i)
                    if (mask[i])
                        decoded[i] = coded[i];
                Model encoder, decoder, repeat, control;
                Bytes z, again, prior, cost, spent;
                process<false, inputs>(encoder, input, z, mode, cpu, structured, &mask, &cost);
                process<false>(control, input, prior, mode, cpu, structured, &mask);
                assert(z != prior && input == original);
                process<true, inputs>(decoder, decoded, z, mode, cpu, structured, &mask, &spent);
                assert(decoded == original && cost == spent);
                assert(!memcmp(&encoder, &decoder, sizeof(Model)));
                assert(accumulate(cost.begin(), cost.end(), 4ull) == z.size());
                for (size_t i = 0; i < mask.size(); ++i)
                    assert(!mask[i] || cost[i] == 0);
                // A new stream must not inherit any state from the previous decode.
                process<false, inputs>(repeat, input, again, mode, cpu, structured, &mask);
                assert(z == again);
                writeval(streams, uint32_t(z.size()));
                streams.write(reinterpret_cast<const char *>(z.data()), z.size());
            }
}

int main(int argc, char **argv) {
    init();
    test_arithmetic();
    test_inputs<NeuralExtension>();
    test_inputs<WideExtension>();
    // The smoke test compares these streams across optimized and scalar builds.
    ostringstream streams;
    test_streams<32>(streams);
    test_streams<64>(streams);
    if (argc == 2) {
        ofstream out(argv[1], ios::binary);
        out << streams.str();
        out.close();
        assert(out);
    }
    Entry e{};
    e.set_flags(254, 256);
    assert(e.flags() == 254 && e.wide && e.neural && e.delta && e.dictionary);
    e.set_flags(128, 256);
    assert(e.flags() == 128 && e.wide && !e.neural);
    e.set_flags(126, 128);
    assert(e.flags() == 126 && !e.wide && e.neural && e.delta && e.dictionary);
    e.set_flags(62, 64);
    assert(!e.neural);
    cout << "Widened neural inputs, context boundaries and independent round trips passed.\n";
}
