// Compare a cross-game dictionary with the actual TBL1 archive in the same
// temporary directory. These native files are only for the local benchmark.
#include "indexed.hpp"

using namespace dictionary;

namespace {
constexpr auto baseline = "model.tpak";
constexpr auto candidate = "dictionary.tpak";

// The range coder may emit a byte on either side of a phrase boundary.
// Estimate each phrase's benefit, then decide using actual encoded lengths.
void prune(Plan &plan, const Model &shared) {
    vector<int64_t> benefit(plan.phrases.size());
    for (const auto &list : plan.refs)
        for (const auto &r : list)
            benefit[r.id] += int64_t(r.cost) - 4; // approximate gap and ID cost
    Bytes costs;
    compress_phrases(plan.phrases, shared, &costs);
    vector<uint32_t> remap(plan.phrases.size(), UINT32_MAX);
    Phrases keep;
    size_t at = 0;
    for (size_t i = 0; i < plan.phrases.size(); ++i) {
        auto end = at + plan.phrases[i].size() + 1;
        auto price = accumulate(costs.begin() + at, costs.begin() + end, int64_t(0));
        if (benefit[i] > price) {
            remap[i] = keep.size();
            keep.push_back(std::move(plan.phrases[i]));
        }
        at = end;
    }
    plan.phrases = std::move(keep);
    for (auto &list : plan.refs) {
        size_t n = 0;
        for (auto r : list) {
            r.id = remap[r.id];
            if (r.id != UINT32_MAX)
                list[n++] = r;
        }
        list.resize(n);
    }
}

struct Trial {
    Plan plan;
    Bytes section;
    int64_t estimate = INT64_MIN;
    string setting;

    explicit Trial(size_t n) : plan(n) {}
};

Trial choose(const Archive &base) {
    vector<Sample> samples(base.index.size());
    cout << "Measuring range-coded bytes across " << samples.size() << " games" << endl;
    parallel(samples.size(), [&](int i) {
        auto &s = samples[i];
        s.coded = base.extract(i, &s.costs);
        coding_order(s.coded, base.index[i].mode);
    });
    Trial best(samples.size());
    auto evaluate = [&](Plan plan, const string &setting) {
        Trial trial(samples.size());
        trial.setting = setting;
        const size_t initial = plan.phrases.size();
        prune(plan, base.shared);
        trial.section = compress_phrases(plan.phrases, base.shared);
        trial.estimate = -int64_t(trial.section.size());
        for (const auto &list : plan.refs) {
            int64_t gain = -int64_t(references(list).size());
            for (const auto &r : list)
                gain += r.cost;
            trial.estimate += max<int64_t>(0, gain);
        }
        cout << "Scan " << setting << " candidates " << initial << " kept " << plan.phrases.size()
             << " section " << trial.section.size() << " estimated net saved " << trial.estimate
             << endl;
        if (trial.estimate > best.estimate) {
            trial.plan = plan;
            best = std::move(trial);
        }
        return plan;
    };
    auto mixed = evaluate(discover(samples, 64), "64");
    for (unsigned period : {32, 16}) {
        auto fine = evaluate(discover(samples, period), to_string(period));
        fill_gaps(mixed, fine);
    }
    evaluate(std::move(mixed), "mixed");
    return best;
}

void build(const Archive &base) {
    const auto trial = choose(base);
    auto index = base.index;
    vector<Bytes> payload(index.size());
    parallel(index.size(), [&](int i) {
        const auto &list = trial.plan.refs[i];
        auto &e = index[i];
        if (!list.empty()) {
            auto raw = get(fs::path("data") / e.name);
            Bytes z, mask(e.raw);
            for (const auto &r : list)
                fill_n(mask.begin() + r.offset, r.length, 1);
            auto model = base.shared;
            process<false>(model, raw, z, e.mode, e.cpu, e.structured, &mask);
            auto prefix = references(list);
            if (prefix.size() + z.size() < e.packed) {
                prefix.insert(prefix.end(), z.begin(), z.end());
                payload[i] = std::move(prefix);
                e.packed = payload[i].size();
                e.dictionary = true;
                return;
            }
        }
        ifstream in(base.path, ios::binary);
        payload[i] = base.stream(in, e);
    });
    size_t wins = 0, saved = 0, covered = 0, refs = 0, count = 0;
    for (size_t i = 0; i < index.size(); ++i) {
        if (!index[i].dictionary)
            continue;
        ++wins;
        saved += base.index[i].packed - index[i].packed;
        refs += references(trial.plan.refs[i]).size();
        for (const auto &r : trial.plan.refs[i]) {
            covered += r.length;
            ++count;
        }
    }
    cout << "Scan selected " << trial.setting << " games smaller " << wins << " references "
         << count << " covering " << covered << " reference bytes " << refs << endl;
    cout << "Payload saved " << saved << " raw dictionary " << flatten(trial.plan.phrases).size()
         << " proposed dictionary " << trial.section.size() << endl;
    const bool improved = saved > trial.section.size();
    if (improved)
        write_archive(candidate, "DCT1", base.shared, index, payload, trial.section);
    else
        fs::copy_file(base.path, candidate);
    const auto net = improved ? saved - trial.section.size() : 0;
    const auto total = fs::file_size(candidate);
    require(total + net == fs::file_size(base.path), "size accounting mismatch");
    cout << "Dictionary archive " << total << " saved vs tables " << net << endl;
}

} // namespace

int main() {
    init();
    const Archive base(baseline);
    build(base);
    verify(base, Archive(candidate), Stage::Dictionary);
}
