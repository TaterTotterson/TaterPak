#include "internal.hpp"
#include <charconv>
#include <cmath>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <sstream>

using namespace std;
namespace tp = taterpak;
namespace {
string json(const string &s) {
    ostringstream out;
    out << '"';
    for (unsigned char c : s) {
        if (c == '"' || c == '\\')
            out << '\\' << c;
        else if (c < 32)
            out << "\\u00" << hex << setw(2) << setfill('0') << int(c);
        else
            out << c;
    }
    out << '"';
    return out.str();
}
void print_json(const tp::Archive &a) {
    cout << boolalpha << "{\"archive\":" << json(a.path.u8string())
         << ",\"format\":\"TPKX\",\"version\":" << a.format_revision << ",\"width\":" << a.width
         << ",\"block_size\":" << a.block_size
         << ",\"archive_bytes\":" << a.archive_bytes << ",\"restored_bytes\":" << a.restored_bytes
         << ",\"verified\":" << a.verified;
    const auto &m = a.metadata;
    cout << ",\"source_bytes\":" << a.source_bytes << ",\"content_id\":" << json(a.content_id)
         << ",\"packed_at\":" << a.packed_at << ",\"writer\":" << json(a.writer)
         << ",\"system\":" << json(m.system) << ",\"system_name\":" << json(m.system_name)
         << ",\"title\":" << json(m.title) << ",\"region\":" << json(m.region)
         << ",\"year\":" << json(m.year) << ",\"genre\":" << json(m.genre)
         << ",\"developer\":" << json(m.developer) << ",\"publisher\":" << json(m.publisher)
         << ",\"description\":" << json(m.description)
         << ",\"native_id_type\":" << json(m.native_id_type)
         << ",\"native_id\":" << json(m.native_id);
    cout << ",\"members\":[";
    bool first = true;
    for (auto &m : a.members) {
        if (!first)
            cout << ',';
        first = false;
        const bool cci = m.expanded_cso && tp::detail::lower(m.original_extension) == ".cci";
        cout << "{\"name\":" << json(m.name) << ",\"profile\":" << json(m.profile)
             << ",\"size\":" << m.size << ",\"sha256\":" << json(m.sha256) << ",\"blocks\":" << m.blocks
             << ",\"stored_size\":" << m.stored_size << ",\"expanded_cso\":" << (m.expanded_cso && !cci)
             << ",\"expanded_cci\":" << cci
             << ",\"expanded_nsz\":" << m.expanded_nsz
             << ",\"expanded_xcz\":" << m.expanded_xcz
             << ",\"reconstruction\":" << json(m.reconstruction)
             << ",\"original_extension\":" << json(m.original_extension)
             << ",\"modified_at\":" << m.modified_at << '}';
    }
    cout << "],\"outputs\":[";
    for (size_t i = 0; i < a.outputs.size(); ++i)
        cout << (i ? "," : "") << json(a.outputs[i].u8string());
    cout << "]}";
}
void display(const string &op, const tp::Archive &a) {
    auto path = a.path.u8string();
    if (op == "pack") {
        cout << "Verified " << path << "  " << a.source_bytes << " -> " << a.archive_bytes << " bytes";
        if (a.source_bytes && a.source_bytes != a.archive_bytes) {
            double delta = 100.0 - 100.0 * a.archive_bytes / a.source_bytes;
            cout << "  " << fixed << setprecision(1) << std::abs(delta)
                 << (delta > 0 ? "% smaller" : "% larger");
        }
        cout << '\n';
    } else if (op == "unpack") {
        for (auto &f : a.outputs)
            cout << "Restored and verified " << f.u8string() << '\n';
    } else if (op == "verify") {
        cout << "Verified " << path << "  SHA-256 matched for " << a.members.size() << " file(s)\n";
    } else if (op == "list") {
        for (auto &m : a.members)
            cout << path << '\t' << m.name << '\t' << m.size << '\n';
    } else {
        cout << path << "  TPKX revision " << a.format_revision << "  " << a.width << " inputs  "
             << a.archive_bytes << " bytes  " << (a.block_size >> 10) << " KiB blocks\n";
        const auto &meta = a.metadata;
        cout << "  " << meta.title << "  " << meta.system_name << "  " << meta.region << '\n'
             << "  Content ID " << a.content_id << "\n  TaterPak " << a.writer << "  Unix time "
             << a.packed_at << "  Source " << a.source_bytes << " bytes\n";
        if (!meta.year.empty() || !meta.genre.empty() || !meta.developer.empty() || !meta.publisher.empty())
            cout << "  " << meta.year << "  " << meta.genre << "  " << meta.developer << "  "
                 << meta.publisher << '\n';
        if (!meta.description.empty())
            cout << "  " << meta.description << '\n';
        if (!meta.native_id.empty())
            cout << "  " << meta.native_id_type << " " << meta.native_id << '\n';
    }
}
void help() {
    cout << "TaterPak " << tp::version << "  Lossless Neural ROM Compression\n\n"
         << "Usage  taterpak COMMAND [OPTIONS] FILE... or DIRECTORY\n\n"
         << "  pack     Create a verified .tpak per game\n"
         << "  unpack   Restore each game to a separate folder\n"
         << "  stream   Write one archive member to standard output\n"
         << "  verify   Decode privately and verify all SHA-256 checksums\n"
         << "  list     Read member names and sizes from the index\n"
         << "  info     Read archive metadata, profiles and hashes\n\n"
         << "  -o, --output DIR   Select a new destination for pack or unpack\n"
         << "  --member NAME      Select a stream member, required for multi-file archives\n"
         << "  --threads N        Set 1-32 workers for pack, verify, unpack or stream (auto up to "
         << tp::detail::auto_workers() << ")\n"
         << "  --json             Print a JSON array for integrations\n"
         << "  --64, --wide       Also try 64 inputs when packing (default 32)\n"
         << "  --fast-load        Skip neural codecs for faster game startup (pack only)\n"
         << "  --block-size SIZE  Set a power-of-two size from 512KiB to 64MiB (larger sizes require --fast-load)\n"
         << "  --quick            Skip generic neural trials on incompressible blocks\n"
         << "  --no-sector-map    Skip the alternate repeated-sector layout\n"
         << "  --switch-keys PATH Set the keys file required for Switch packing\n"
         << "  --verbose          Print profile decisions on stderr\n"
         << "  --system ID        Store an explicit system ID independent of the codec\n"
         << "  --system-name NAME --title TITLE --region REGION --year YEAR --genre GENRE\n"
         << "  --developer NAME   --publisher NAME --description TEXT\n"
         << "  --native-id-type TYPE --native-id ID  Store a verified platform ID\n"
         << "  --profile NAME     Auto expands Xbox CCIs and Stellar CSOs to ISO.\n"
         << "                     Xbox 360 converts ISOs to trimmed GoD sets before packing.\n"
         << "                     Use generic to preserve the input files.\n\n"
         << "Profiles";
    for (auto &p : tp::profiles())
        cout << ' ' << p;
    cout << "\n\nDefaults  ./TaterPak-Packed/ and ./TaterPak-Unpacked/\n"
         << "Use verify to check an archive before relying on it.\n";
}

uint32_t parse_block_size(string_view text) {
    auto number = text.substr(0, text.size() >= 3 ? text.size() - 3 : 0);
    auto suffix = text.substr(number.size());
    uint32_t size = 0;
    auto end = number.data() + number.size();
    auto parsed = from_chars(number.data(), end, size);
    auto unit = suffix == "KiB" ? 1u << 10 : suffix == "MiB" ? 1u << 20 : 0;
    if (!unit || parsed.ec != errc{} || parsed.ptr != end || size > tp::max_block_size / unit ||
        !tp::detail::valid_block_size(uint64_t(size) * unit))
        throw invalid_argument("--block-size expects a power of two from 512KiB to 64MiB");
    return size * unit;
}

int run(int argc, char **argv) {
    if (!getenv("TATERPAK_ISO2GOD") && argc > 0 && argv[0]) {
#ifdef _WIN32
        auto helper = filesystem::absolute(filesystem::u8path(argv[0])).parent_path() / "tater-iso2god.exe";
#else
        auto helper = filesystem::absolute(filesystem::u8path(argv[0])).parent_path() / "tater-iso2god";
#endif
        if (filesystem::is_regular_file(helper)) {
#ifdef _WIN32
            _putenv_s("TATERPAK_ISO2GOD", helper.u8string().c_str());
#else
            setenv("TATERPAK_ISO2GOD", helper.u8string().c_str(), 0);
#endif
        }
    }
    string op = argc > 1 ? argv[1] : "--help";
    if (op == "--version") {
        cout << "TaterPak " << tp::version << " (TPKX revisions 5, 6 and " << tp::revision << ")\n";
        return 0;
    }
    if (op == "-h" || op == "--help") {
        help();
        return 0;
    }
    if (op != "pack" && op != "unpack" && op != "stream" && op != "list" && op != "verify" && op != "info")
        throw invalid_argument("Unknown command. See taterpak --help");
    bool as_json = false, positional = false, verbose = false;
    tp::Options opts;
    tp::Paths files;
    string member;
    tp::Path folder = op == "pack" ? "TaterPak-Packed" : "TaterPak-Unpacked";
    for (int i = 2; i < argc; ++i) {
        string arg = argv[i];
        auto next = [&]() -> string {
            if (++i == argc)
                throw invalid_argument("Missing value for " + arg);
            return argv[i];
        };
        if (positional || arg.empty() || arg[0] != '-')
            files.push_back(filesystem::u8path(arg));
        else if (arg == "--")
            positional = true;
        else if (arg == "--help" || arg == "-h") {
            help();
            return 0;
        } else if (op == "stream" && arg == "--member") {
            member = next();
        } else if ((op == "pack" || op == "verify" || op == "unpack" || op == "stream") && arg == "--threads") {
            auto text = next();
            auto end = text.data() + text.size();
            auto value = from_chars(text.data(), end, opts.threads);
            if (value.ec != errc{} || value.ptr != end || !opts.threads || opts.threads > 32)
                throw invalid_argument("--threads expects a number from 1 to 32");
        } else if (op != "stream" && arg == "--json")
            as_json = true;
        else if ((op == "pack" || op == "unpack") && (arg == "-o" || arg == "--output"))
            folder = filesystem::u8path(next());
        else if (op == "pack" && (arg == "--64" || arg == "--wide"))
            opts.wide = true;
        else if (op == "pack" && arg == "--system")
            opts.metadata.system = next();
        else if (op == "pack" && arg == "--system-name")
            opts.metadata.system_name = next();
        else if (op == "pack" && arg == "--title")
            opts.metadata.title = next();
        else if (op == "pack" && arg == "--region")
            opts.metadata.region = next();
        else if (op == "pack" && arg == "--year")
            opts.metadata.year = next();
        else if (op == "pack" && arg == "--genre")
            opts.metadata.genre = next();
        else if (op == "pack" && arg == "--developer")
            opts.metadata.developer = next();
        else if (op == "pack" && arg == "--publisher")
            opts.metadata.publisher = next();
        else if (op == "pack" && arg == "--description")
            opts.metadata.description = next();
        else if (op == "pack" && arg == "--native-id-type")
            opts.metadata.native_id_type = next();
        else if (op == "pack" && arg == "--native-id")
            opts.metadata.native_id = next();
        else if (op == "pack" && arg == "--profile")
            opts.profile = next();
        else if (op == "pack" && arg == "--quick")
            opts.quick = true;
        else if (op == "pack" && arg == "--fast-load")
            opts.fast_load = true;
        else if (op == "pack" && arg == "--block-size")
            opts.block_size = parse_block_size(next());
        else if (op == "pack" && arg == "--no-sector-map")
            opts.sector_maps = false;
        else if (op == "pack" && (arg == "--switch-decrypt" || arg == "--switch-nsz"))
            continue; // Older commands can still request the now-default Switch path.
        else if (op == "pack" && arg == "--switch-keys") {
            opts.switch_keys = filesystem::u8path(next());
        } else if (op == "pack" && arg == "--verbose")
            verbose = true;
        else
            throw invalid_argument("Unknown option " + arg);
    }
    if (op == "stream") {
        if (files.size() != 1)
            throw invalid_argument("Supply one archive to stream");
        tp::stream(files.front(), cout, member, opts.threads);
        cout.flush();
        return cout ? 0 : 1;
    }
    if (files.empty())
        throw invalid_argument("Supply files or one directory");
    vector<tp::Archive> rows;
    if (op == "pack")
        rows = tp::pack(files, folder, opts);
    else if (op == "unpack")
        rows = tp::unpack(files, folder, opts.threads);
    else if (op == "verify")
        rows = tp::verify_all(files, opts.threads);
    else
        for (auto &file : tp::detail::select(files, false))
            rows.push_back(tp::inspect(file));
    if (as_json)
        cout << '[';
    for (size_t i = 0; i < rows.size(); ++i) {
        auto &a = rows[i];
        if (op == "pack")
            for (auto &m : a.members) {
                if (m.expanded_cso)
                    cerr << "Expanded " << (tp::detail::lower(m.original_extension) == ".cci" ? "Xbox CCI" : "Stellar CSO")
                         << ". Restores as " << m.name << '\n';
                if (verbose)
                    cerr << "Profile " << m.profile << "  " << m.name << "  " << m.blocks << " blocks\n";
            }
        if (as_json) {
            if (i)
                cout << ',';
            print_json(a);
        } else
            display(op, a);
    }
    if (as_json)
        cout << "]\n";
    return 0;
}
} // namespace

int taterpak_main(int argc, char **argv) {
    try {
        return run(argc, argv);
    } catch (const exception &e) {
        cerr << "taterpak: " << e.what() << '\n';
        return 1;
    }
}
