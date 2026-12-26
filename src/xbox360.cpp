#include "internal.hpp"

#include <cerrno>
#include <cctype>
#include <cstdlib>
#include <iomanip>
#include <sstream>
#include <system_error>
#ifdef _WIN32
#include <windows.h>
#else
#include <fcntl.h>
#include <spawn.h>
#include <sys/wait.h>
#include <unistd.h>
extern char **environ;
#endif

namespace taterpak::detail {
namespace {
uint32_t be32(const uint8_t *bytes) {
    return (uint32_t(bytes[0]) << 24) | (uint32_t(bytes[1]) << 16) |
           (uint32_t(bytes[2]) << 8) | bytes[3];
}
uint64_t be64(const uint8_t *bytes) {
    return (uint64_t(be32(bytes)) << 32) | be32(bytes + 4);
}
bool hexadecimal(const string &s) {
    return !s.empty() && all_of(s.begin(), s.end(), [](unsigned char c) { return isxdigit(c) != 0; });
}
string conversion_error(const Path &log) {
    ifstream in(log, ios::binary);
    if (!in)
        return "Xbox 360 ISO conversion failed";
    in.seekg(0, ios::end);
    auto size = in.tellg();
    if (size <= 0)
        return "Xbox 360 ISO conversion failed";
    auto count = min(streamoff(400), streamoff(size));
    in.seekg(-count, ios::end);
    string details(size_t(count), '\0');
    in.read(details.data(), count);
    for (char &c : details)
        if (c == '\n' || c == '\r' || c == '\t')
            c = ' ';
    return "Xbox 360 ISO conversion failed: " + details;
}
#ifdef _WIN32
wstring quote_windows(const wstring &arg) {
    wstring result = L"\"";
    size_t slashes = 0;
    for (wchar_t c : arg) {
        if (c == L'\\') {
            ++slashes;
            continue;
        }
        result.append(slashes * (c == L'"' ? 2 : 1), L'\\');
        slashes = 0;
        if (c == L'"')
            result += L'\\';
        result += c;
    }
    result.append(slashes * 2, L'\\');
    return result + L'"';
}
#endif

void run_converter(const Path &source, const Path &dest, const Path &log) {
    auto configured = getenv("TATERPAK_ISO2GOD");
    Path exe = configured && *configured ? fs::u8path(configured) : fs::u8path("tater-iso2god");
    if (configured && *configured)
        require(exe.is_absolute(), "TATERPAK_ISO2GOD must be an absolute path");
#ifdef _WIN32
    wstring command;
    for (const auto &arg : vector<Path>{exe, fs::u8path("--trim"), source, dest})
        command += (command.empty() ? L"" : L" ") + quote_windows(arg.wstring());
    SECURITY_ATTRIBUTES security{sizeof(SECURITY_ATTRIBUTES), nullptr, TRUE};
    HANDLE output = CreateFileW(log.c_str(), GENERIC_WRITE, FILE_SHARE_READ, &security,
                                CREATE_ALWAYS, FILE_ATTRIBUTE_TEMPORARY, nullptr);
    require(output != INVALID_HANDLE_VALUE, "Could not create Xbox 360 converter log");
    STARTUPINFOW startup{};
    startup.cb = sizeof(startup);
    startup.dwFlags = STARTF_USESTDHANDLES;
    startup.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
    startup.hStdOutput = output;
    startup.hStdError = output;
    PROCESS_INFORMATION process{};
    BOOL started = CreateProcessW(nullptr, command.data(), nullptr, nullptr, TRUE,
                                  CREATE_NO_WINDOW, nullptr, nullptr, &startup, &process);
    CloseHandle(output);
    require(started, "Xbox 360 ISO converter could not be started");
    DWORD status = 1;
    auto waited = WaitForSingleObject(process.hProcess, INFINITE);
    auto code = GetExitCodeProcess(process.hProcess, &status);
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    if (waited != WAIT_OBJECT_0 || !code || status != 0)
        throw runtime_error(conversion_error(log));
#else
    auto program = exe.u8string();
    auto input = source.u8string();
    auto output = dest.u8string();
    vector<char *> argv{program.data(), const_cast<char *>("--trim"), input.data(), output.data(), nullptr};
    posix_spawn_file_actions_t actions;
    int error = posix_spawn_file_actions_init(&actions);
    require(!error, "Could not start Xbox 360 ISO converter");
    error = posix_spawn_file_actions_addopen(&actions, STDOUT_FILENO, log.c_str(),
                                            O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (!error)
        error = posix_spawn_file_actions_adddup2(&actions, STDOUT_FILENO, STDERR_FILENO);
    pid_t pid = 0;
    if (!error)
        error = posix_spawnp(&pid, program.c_str(), &actions, nullptr, argv.data(), environ);
    posix_spawn_file_actions_destroy(&actions);
    require(!error, error == ENOENT ? "tater-iso2god is not installed" : "Could not start Xbox 360 ISO converter");
    int status = 0;
    if (waitpid(pid, &status, 0) != pid || !WIFEXITED(status) || WEXITSTATUS(status) != 0)
        throw runtime_error(conversion_error(log));
#endif
}
} // namespace

Paths convert_xbox360_iso(const Path &source, const Path &scratch, string &title_id) {
    require(suffix(source) == ".iso" && fs::is_regular_file(source) && !linked_path(source),
            "Expected a regular Xbox 360 ISO");
    auto staged = scratch / "source.iso";
    auto before_size = fs::file_size(source);
    auto before_time = fs::last_write_time(source);
    require(before_size > 0 && before_size <= limit, "Invalid Xbox 360 ISO size");
    fs::copy_file(source, staged, fs::copy_options::none);
    require(fs::file_size(source) == before_size && fs::last_write_time(source) == before_time &&
                fs::file_size(staged) == before_size, "Xbox 360 ISO changed during staging");
    auto converted = scratch / "god";
    fs::create_directory(converted);
    run_converter(staged, converted, scratch / "iso2god.log");

    vector<Path> titles;
    for (auto &entry : fs::directory_iterator(converted)) {
        require(entry.is_directory() && !linked_path(entry.path()), "Invalid GoD output folder");
        titles.push_back(entry.path());
    }
    require(titles.size() == 1 && name(titles[0]).size() == 8 && hexadecimal(name(titles[0])),
            "Converter did not produce one Xbox 360 title");
    title_id = name(titles[0]);
    auto content = titles[0] / "00007000";
    size_t contents = 0;
    for (auto &entry : fs::directory_iterator(titles[0])) {
        require(entry.path() == content && entry.is_directory() && !linked_path(content),
                "Converter produced an unexpected content type");
        ++contents;
    }
    require(contents == 1, "Converter did not produce a GoD content folder");
    Path header, data;
    contents = 0;
    for (auto &entry : fs::directory_iterator(content)) {
        auto p = entry.path();
        require(!linked_path(p), "Converter produced a linked path");
        if (entry.is_regular_file() && hexadecimal(name(p)) && name(p).size() <= 37)
            header = p;
        else if (entry.is_directory() && p.extension() == ".data")
            data = p;
        else
            throw runtime_error("Converter produced an unexpected GoD member");
        ++contents;
    }
    require(contents == 2 && !header.empty() && data == fs::u8path(header.u8string() + ".data"),
            "Converter produced an incomplete GoD set");
    auto in = input(header);
    auto bytes = read(in, 0x3a9);
    require(fs::file_size(header) >= 0xad0e && fs::file_size(header) <= (1u << 20) &&
                view(bytes).substr(0, 4) == "LIVE" && be32(bytes.data() + 0x340) == 0xad0e &&
                be32(bytes.data() + 0x344) == 0x7000,
            "Converter produced an invalid GoD header");
    auto id = be32(bytes.data() + 0x360);
    ostringstream expected;
    expected << uppercase << hex << setw(8) << setfill('0') << id;
    require(id != 0 && lower(title_id) == lower(expected.str()), "GoD title ID does not match its folder");
    auto parts = be32(bytes.data() + 0x39d);
    auto total = be64(bytes.data() + 0x3a1);
    require(parts > 0 && parts < 512 && total > 0, "Invalid GoD part count");
    Paths files{header};
    uint64_t size = 0;
    for (unsigned i = 0; i < parts; ++i) {
        ostringstream part;
        part << "Data" << setw(4) << setfill('0') << i;
        auto p = data / part.str();
        require(fs::is_regular_file(p) && !linked_path(p), "GoD part missing");
        auto n = fs::file_size(p);
        require(n > 0 && n <= (1u << 30), "Invalid GoD part size");
        size += n;
        files.push_back(p);
    }
    size_t seen = 0;
    for (auto &entry : fs::directory_iterator(data)) {
        require(entry.is_regular_file() && !linked_path(entry.path()), "Invalid GoD data directory");
        ++seen;
    }
    require(seen == parts && size == total, "GoD data parts do not match the header");
    return files;
}

bool xbox360_god_member(const Path &file) {
    if (!fs::is_regular_file(file) || linked_path(file))
        return false;
    Path header = file;
    auto filename = name(file);
    if (filename.size() == 8 && filename.substr(0, 4) == "Data" &&
        all_of(filename.begin() + 4, filename.end(), [](unsigned char c) { return isdigit(c) != 0; }) &&
        suffix(file.parent_path()) == ".data") {
        auto data = file.parent_path().u8string();
        header = fs::u8path(data.substr(0, data.size() - 5));
    }
    if (lower(name(header.parent_path())) != "00007000" || !hexadecimal(name(header)) || name(header).size() > 37 ||
        !fs::is_regular_file(header) || linked_path(header) ||
        fs::file_size(header) < 0xad0e || fs::file_size(header) > (1u << 20))
        return false;
    auto in = input(header);
    auto bytes = read(in, 0x3a9);
    if (view(bytes).substr(0, 4) != "LIVE" || be32(bytes.data() + 0x340) != 0xad0e ||
        be32(bytes.data() + 0x344) != 0x7000 || be32(bytes.data() + 0x360) == 0)
        return false;
    auto parts = be32(bytes.data() + 0x39d);
    if (parts == 0 || parts >= 512 || be64(bytes.data() + 0x3a1) == 0)
        return false;
    if (file == header)
        return true;
    auto part = unsigned(stoi(filename.substr(4)));
    return part < parts && file.parent_path() == fs::u8path(header.u8string() + ".data");
}
} // namespace taterpak::detail
