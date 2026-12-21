// In-memory comparison for one raw ROM. No NES transforms or shared model.
#include "block_codec.hpp"

using namespace blockbench;
namespace {
// Count an eight-byte source length and a four-byte length plus one selector per block.
// Only the compressed streams are materialized. This is not a .tpak writer.
void verify(const char *label, const Bytes &source, vector<Block> &blocks, double encode) {
    const auto start = Clock::now();
    parallel(int(blocks.size()), [&](int i) {
        size_t offset = i * block_size, n = min(block_size, source.size() - offset);
        Bytes restored(n);
        transform<true>(restored, blocks[i]);
        check(restored.size() == n && equal(restored.begin(), restored.end(), source.begin() + offset),
              "Round trip failed");
    });
    const double decode = seconds(start);
    uint64_t size = 8 + 5 * blocks.size();
    for (const auto &b : blocks)
        size += b.data.size();
    cout << label << " bytes=" << size << fixed << setprecision(4)
         << " saved_pct=" << 100.0 * (1.0 - double(size) / source.size())
         << " encode_s=" << encode << " decode_check_s=" << decode << " verified" << endl;
}
} // namespace

int main(int argc, char **argv) {
    check(argc == 2, "Usage: compare <raw ROM>");
    ifstream input(argv[1], ios::binary | ios::ate);
    check(bool(input), "Cannot open ROM");
    const auto length = input.tellg();
    check(length > 0 && length <= streamoff(1ULL << 30), "Expected a nonempty ROM up to 1 GiB");
    Bytes source(static_cast<size_t>(length));
    input.seekg(0);
    input.read(reinterpret_cast<char *>(source.data()), length);
    check(bool(input), "Failed to read ROM");

    init();
    const int count = int((source.size() + block_size - 1) / block_size);
    cout << "Source bytes=" << source.size() << " blocks=" << count << " block_size=" << block_size
         << " zstd=" << ZSTD_versionString() << endl;
    vector<Bytes> raw(count);
    vector<Block> best(count);
    auto start = Clock::now();
    for (int i = 0; i < count; ++i) {
        const size_t offset = i * block_size;
        raw[i].assign(source.begin() + offset, source.begin() + min(offset + block_size, source.size()));
        best[i] = {Raw, raw[i]};
    }
    double hybrid = seconds(start);
    for (Codec codec : {Zstd3, Zstd19, Neural32, Neural64}) {
        vector<Block> blocks(count);
        start = Clock::now();
        parallel(count, [&](int i) {
            blocks[i].codec = codec;
            transform<false>(raw[i], blocks[i]);
        });
        double encode = seconds(start);
        verify(names[codec], source, blocks, encode);
        start = Clock::now();
        for (int i = 0; i < count; ++i)
            if (blocks[i].data.size() < best[i].data.size())
                best[i] = std::move(blocks[i]);
        hybrid += encode + seconds(start);
        if (codec == Neural32)
            verify("Hybrid-32", source, best, hybrid);
    }
    verify("Hybrid-all", source, best, hybrid);
    array<int, Count> wins{};
    for (const auto &b : best)
        ++wins[b.codec];
    for (int i = 0; i < Count; ++i)
        cout << names[i] << " selected=" << wins[i] << endl;

    // Single-frame controls allow Zstandard to use matches across block boundaries.
    for (Codec codec : {Zstd3, Zstd19}) {
        Block frame{codec, {}};
        start = Clock::now();
        transform<false>(source, frame);
        double encode = seconds(start);
        start = Clock::now();
        Bytes restored(source.size());
        transform<true>(restored, frame);
        check(restored == source, "Whole-file round trip failed");
        double decode = seconds(start);
        cout << names[codec] << " whole bytes=" << frame.data.size()
             << " saved_pct=" << 100.0 * (1.0 - double(frame.data.size()) / source.size())
             << " encode_s=" << encode << " decode_check_s=" << decode << " verified" << endl;
    }
}
