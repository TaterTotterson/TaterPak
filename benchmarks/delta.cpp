// Compare additional exact matches with sparse edits on top of the selected
// dictionary. Use benchmark.py to run inside a private staging directory.
#include "indexed.hpp"
#include "similarity.hpp"

using namespace delta;

namespace {
constexpr auto baseline = "dictionary.tpak";
constexpr auto result_path = "delta.tpak";

vector<Image> trace(const Archive &base) {
    vector<Image> images(base.index.size());
    parallel(images.size(), [&](int i) {
        auto &im = images[i];
        im.coded = base.extract(i, &im.costs, nullptr, &im.covered);
        im.covered.resize(im.coded.size(), 0);
        coding_order(im.coded, base.index[i].mode);
    });
    return images;
}

// Keep all existing IDs stable. Estimate the compressed cost of each added
// template (including its length field) and discard unprofitable pairs.
void prune(Selection &plan, const Archive &base, const vector<Image> &images) {
    const auto first = base.phrases.size();
    if (first == plan.phrases.size())
        return;
    vector<int64_t> gain(plan.phrases.size());
    for (size_t i = 0; i < images.size(); ++i) {
        for (const auto &p : plan.patches[i]) {
            auto start = images[i].costs.begin() + p.offset;
            auto &value = gain[p.id];
            value += accumulate(start, start + plan.phrases[p.id].size(), int64_t(0)) - 6;
            if (!p.edits.empty()) {
                value -= 1 + int(p.edits.size());
                for (auto j : p.edits)
                    value -= start[j]; // supplied by the game stream
            }
        }
    }
    Bytes costs;
    compress_phrases(plan.phrases, base.shared, &costs);
    vector<uint32_t> remap(plan.phrases.size(), UINT32_MAX);
    Phrases kept;
    size_t at = 0;
    for (size_t id = 0; id < plan.phrases.size(); ++id) {
        auto &p = plan.phrases[id];
        auto end = at + 1 + p.size();
        if (id < first ||
            gain[id] > accumulate(costs.begin() + at, costs.begin() + end, int64_t(0))) {
            remap[id] = kept.size();
            kept.push_back(std::move(p));
        }
        at = end;
    }
    plan.phrases = std::move(kept);
    for (auto &list : plan.patches) {
        list.erase(remove_if(list.begin(), list.end(),
                             [&](Patch &p) {
                                 p.id = remap[p.id];
                                 return p.id == UINT32_MAX;
                             }),
                   list.end());
    }
}

struct Trial {
    string name;
    vector<Bytes> wins; // empty entries keep the previous stream verbatim
    Bytes section;
    int64_t net = 0;
};

Trial encode(const Archive &base, const vector<Image> &images, const vector<Seed> &all,
             bool edits) {
    Trial trial{edits ? "edited" : "exact", vector<Bytes>(images.size()), {}};
    auto plan = select_matches(images, base.phrases, candidates(all, images, base.phrases, edits));
    prune(plan, base, images);
    trial.section = compress_phrases(plan.phrases, base.shared);
    const int64_t prior_section = int64_t(base.index.front().offset) - 16 - sizeof(Model);
    const int64_t extra = int64_t(trial.section.size()) - prior_section;
    cout << "Delta " << trial.name << " new templates " << plan.phrases.size() - base.phrases.size()
         << " extra dictionary bytes " << extra << endl;
    parallel(images.size(), [&](int i) {
        const auto &list = plan.patches[i];
        if (list.empty())
            return;
        auto e = base.index[i];
        const auto &im = images[i];
        ifstream file(base.path, ios::binary);
        Bytes blob = base.stream(file, e), scratch(e.raw), mask;
        const auto prior = base.prefill(e, blob, scratch, mask);
        blob.resize(prior);
        auto refs = prefix(list, plan.phrases);
        blob.insert(blob.end(), refs.begin(), refs.end());
        // Parse the actual references to build the copy mask. Check every
        // supplied byte in coding order before asking the range coder to skip it.
        mask.resize(e.raw, 0);
        size_t consumed = restore_patches(blob, prior, plan.phrases, scratch, mask);
        require(consumed == blob.size(), "incorrect patch length");
        for (size_t j = 0; j < e.raw; ++j)
            require(!mask[j] || scratch[j] == im.coded[j], "template does not match");
        Bytes raw = get(fs::path("data") / e.name);
        auto model = base.shared;
        process<false>(model, raw, blob, e.mode, e.cpu, e.structured, &mask);
        if (blob.size() < e.packed)
            trial.wins[i] = std::move(blob);
    });

    size_t wins = 0, patches = 0, changed = 0, differences = 0, covered = 0, overhead = 0;
    int64_t saved = 0;
    for (size_t i = 0; i < images.size(); ++i) {
        if (trial.wins[i].empty())
            continue;
        ++wins;
        saved += base.index[i].packed - trial.wins[i].size();
        overhead += prefix(plan.patches[i], plan.phrases).size();
        for (const auto &p : plan.patches[i]) {
            ++patches;
            changed += !p.edits.empty();
            differences += p.edits.size();
            covered += plan.phrases[p.id].size() - p.edits.size();
        }
    }
    trial.net = saved - extra;
    cout << "Delta " << trial.name << " games smaller " << wins << " patches " << patches
         << " edited " << changed << " changed positions " << differences << " supplied " << covered
         << " reference bytes " << overhead << endl;
    cout << "Delta " << trial.name << " payload saved " << saved << " net saved " << trial.net
         << endl;
    return trial;
}

void build(const Archive &base) {
    cout << "Tracing dictionary streams for cross-game alignments" << endl;
    const auto images = trace(base);
    const auto all = seeds(images, base.phrases);
    cout << "Delta sampled positions " << all.size() << endl;
    auto best = encode(base, images, all, false);
    auto edited = encode(base, images, all, true);
    if (edited.net > best.net)
        best = std::move(edited);
    if (best.net <= 0) {
        best.name = "fallback";
        best.net = 0;
        fs::copy_file(base.path, result_path);
    } else {
        auto index = base.index;
        ifstream file(base.path, ios::binary);
        for (size_t i = 0; i < index.size(); ++i) {
            auto &e = index[i];
            auto &payload = best.wins[i];
            if (payload.empty()) {
                payload = base.stream(file, e);
            } else {
                e.delta = true;
                e.packed = payload.size();
            }
        }
        write_archive(result_path, "DLT1", base.shared, index, best.wins, best.section);
    }
    const auto total = fs::file_size(result_path);
    require(total + best.net == fs::file_size(base.path), "delta size accounting mismatch");
    cout << "Delta selected " << best.name << " archive " << total << " saved vs dictionary "
         << best.net << endl;
}

} // namespace

int main() {
    init();
    const Archive base(baseline);
    build(base);
    verify(base, Archive(result_path), Stage::Delta);
}
