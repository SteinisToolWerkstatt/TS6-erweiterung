#include "voice_variant.hpp"
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

int main(int argc, char** argv) {
    if (argc != 2) return 2;
    const std::string voice = argv[1];
    if (voice != "Karlssina" && voice != "Thorsina") return 2;
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    std::vector<std::int16_t> pcm;
    std::int16_t block[8192];
    while (const size_t n = std::fread(block, sizeof(block[0]), 8192, stdin)) {
        pcm.insert(pcm.end(), block, block+n);
        if (pcm.size() > 22050u * 180) return 3;
    }
    if (std::ferror(stdin) || pcm.empty()) return 3;
    bool karl = voice == "Karlssina";
    voice_variant::convert(pcm, karl ? 16000 : 22050,
        karl ? voice_variant::Style::karlssina : voice_variant::Style::thorsina);
    return std::fwrite(pcm.data(), sizeof(pcm[0]), pcm.size(), stdout) == pcm.size() ? 0 : 4;
}
