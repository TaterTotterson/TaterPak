// The CLI, test driver and timing tool all parse UTF-8 arguments.
int taterpak_main(int argc, char **argv);

#ifndef _WIN32
int main(int argc, char **argv) { return taterpak_main(argc, argv); }
#else
#include <windows.h>
#include <fcntl.h>
#include <io.h>
#include <cstdio>
#include <filesystem>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace {
// A Windows console expects UTF-16. Keep pipes and files in UTF-8 and
// leave the shared console code page alone.
class ConsoleOutput final : private std::stringbuf {
    std::ostream &stream;
    HANDLE handle;
    std::streambuf *previous = nullptr;

    int sync() override {
        auto bytes = str();
        str({});
        if (bytes.empty())
            return 0;
        if (bytes.size() > INT_MAX)
            return -1;
        int count = MultiByteToWideChar(CP_UTF8, 0, bytes.data(), int(bytes.size()), nullptr, 0);
        std::wstring text(count, L'\0');
        if (!count || !MultiByteToWideChar(CP_UTF8, 0, bytes.data(), int(bytes.size()), text.data(), count))
            return -1;
        for (int pos = 0; pos < count;) {
            DWORD written = 0;
            if (!WriteConsoleW(handle, text.data() + pos, count - pos, &written, nullptr) || !written)
                return -1;
            pos += int(written);
        }
        return 0;
    }

  public:
    ConsoleOutput(std::ostream &out, DWORD id, bool text = true) : stream(out), handle(GetStdHandle(id)) {
        DWORD mode;
        if (text && GetConsoleMode(handle, &mode))
            previous = stream.rdbuf(this);
    }
    ~ConsoleOutput() override {
        if (previous) {
            stream.flush();
            stream.rdbuf(previous);
        }
    }
};
} // namespace

int wmain(int argc, wchar_t **wide) try {
    const bool binary = argc > 1 && std::wstring_view(wide[1]) == L"stream";
    if (binary && _setmode(_fileno(stdout), _O_BINARY) == -1)
        throw std::runtime_error("Cannot open standard output in binary mode");
    ConsoleOutput out(std::cout, STD_OUTPUT_HANDLE, !binary);
    ConsoleOutput err(std::cerr, STD_ERROR_HANDLE);
    std::vector<std::string> args;
    std::vector<char *> argv;
    for (int i = 0; i < argc; ++i)
        args.push_back(std::filesystem::path(wide[i]).u8string());
    for (auto &arg : args)
        argv.push_back(arg.data());
    argv.push_back(nullptr);
    return taterpak_main(argc, argv.data());
} catch (const std::exception &e) {
    std::cerr << "taterpak: " << e.what() << '\n';
    return 1;
}
#endif
