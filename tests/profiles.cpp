// No game data required. Exercise the reversible filters even when the
// generic candidate would have been smaller and won the normal comparison.
#include "profile_codec.hpp"
#include "gamecube.hpp"
#include <cassert>
#include <sstream>

using namespace blockbench;
static void gamecube_tests() {
    using namespace gamecube;
    array<uint8_t, region> expected;
    // Checksums of individual 32 KiB padding regions from full images.
    auto check_region = [&](const char *id, uint32_t index, uint32_t crc) {
        generate(disc_key(reinterpret_cast<const uint8_t *>(id)), index, expected.data());
        assert(crc32(0, expected.data(), region) == crc);
    };
    check_region("GC6E01\0", 1392, 0xc174b842);
    check_region("GK4E01\1", 1392, 0x860a6045);
    check_region("GO7E69\0", 43162, 0xd3d4e882);

    string disc(region, '\0');
    disc.replace(0, 6, "GK4E01");
    disc[6] = 1;
    disc.replace(28, 4, "\xc2\x33\x9f\x3d");
    const auto key = disc_key(reinterpret_cast<const uint8_t *>(disc.data()));
    for (unsigned i = 1; i <= 3; ++i) {
        generate(key, i, expected.data());
        disc.append(reinterpret_cast<const char *>(expected.data()), region);
    }
    disc[region + 1234] ^= 0x3c; // A patch divides a generated run in two.
    disc.append(region * 2, '\0');
    generate(key, 6, expected.data());
    disc.append(reinterpret_cast<const char *>(expected.data()), 777);
    disc.append("tail");
    istringstream original(disc);
    stringstream packed, restored;
    compact(original, packed);
    // One literal region, patch and tail, four merged ranges and the footer.
    assert(packed.str().size() == region + 1 + 4 + 4*8 + 16);
    restore(packed, restored);
    assert(restored.str() == disc);
}

int main() {
    init();
    gamecube_tests();
    mt19937 rng(173);
    Bytes b(6 * cd::sector + 31);
    for (auto &x : b)
        x = uint8_t(rng());
    for (size_t skip : {0u, 17u, 2351u}) {
        for (unsigned i = 0; i < 4; ++i) {
            auto p = b.data() + skip + cd::sector*i;
            p[15] = i == 2 ? 1 : 2;
            p[18] = i == 1 ? 32 : 0;
        }
        auto before = b;
        cd::filter(b, skip, false);
        assert(b != before);
        cd::filter(b, skip, true);
        assert(b == before); // Preserve even arbitrary check bytes.
    }
    for (size_t skip : {0u, 2335u, 97013u}) {
        Bytes disc(skip + 4 * cd::cdi_sector + 273);
        for (auto &x : disc)
            x = uint8_t(rng());
        for (unsigned i = 0; i < 4; ++i)
            disc[skip + i * cd::cdi_sector + 2] = (i & 1) ? 32 : 0;
        auto original = disc;
        cd::cdi_filter(disc, skip, false);
        assert(disc != original && equal(disc.begin(), disc.begin()+skip, original.begin()));
        cd::cdi_filter(disc, skip, true);
        assert(disc == original);
    }

    b.resize(4096);
    auto before = b;
    for (unsigned swap : {0u, 1u, 3u}) {
        profiles::normalize(b, swap);
        for (unsigned i = 0; i < b.size(); i++)
            assert(b[i] == before[i ^ swap]);
        profiles::normalize(b, swap);
        assert(b == before);
    }
    profiles::lanes(b, false);
    profiles::lanes(b, true);
    assert(b == before);
    Bytes encoded, restored(b.size());
    profiles::word_stream<false, 64>(b, encoded);
    profiles::word_stream<true, 64>(restored, encoded);
    assert(restored == b);
    for (uint32_t end : {0u, 512u, 4096u}) {
        const auto layout = profiles::page_layout(b.size(), profiles::nes_page | end);
        for (int mode = 0; mode < 3; ++mode) {
            encoded.clear();
            restored.assign(b.size(), 0);
            profiles::nes_stream<false, 32>(b, encoded, mode, &layout);
            profiles::nes_stream<true, 32>(restored, encoded, mode, &layout);
            assert(restored == b);
        }
    }
    // An unaligned final word and unsigned offset wrap must survive.
    b.push_back(89);
    before = b;
    profiles::offsets(b, false);
    profiles::offsets(b, true);
    assert(b == before);
    for (Machine machine : {GameBoy, Snes, Arm, V810, PowerPC, Xbox, M68k, Sega8,
                            Mos6502, SH2, MipsLE, Neo68k, SH4}) {
        for (uint8_t inputs : {32, 64}) {
            encoded.clear();
            if (inputs == 32)
                profiles::machine_stream<false, 32>(b, encoded, machine);
            else
                profiles::machine_stream<false, 64>(b, encoded, machine);
            encoded.insert(encoded.begin(), inputs);
            Block block{Codec(machine), encoded};
            restored.assign(b.size(), 0);
            profiles::decode(restored, block);
            assert(restored == before);
        }
    }
    auto check_tag = [](Bytes original, uint8_t expected) {
        Block best{}, wide{};
        Bytes data = original;
        profiles::encode(data, profiles::machine_hint + expected, true, best, wide);
        assert(best.codec == expected);
        for (auto stream : {best, wide}) {
            Bytes out(original.size(), 0);
            profiles::decode(out, stream);
            assert(original == out);
        }
    };
    check_tag(Bytes(12345, 0xff), profiles::padding);
    b.resize(8192, 0);
    check_tag(b, profiles::padding);
    for (int i = 0; i < 2048; i++) {
        uint32_t value = 37u * i;
        for (int j = 0; j < 4; ++j)
            b[4*i+j] = uint8_t(value >> (8*j));
    }
    check_tag(b, profiles::index_delta);
    b.resize(1856);
    for (size_t i = 63; i < b.size(); i += 64)
        b[i] = 0x80;
    check_tag(b, profiles::watch);
    cout << "Reversible profile tests passed" << endl;
}
