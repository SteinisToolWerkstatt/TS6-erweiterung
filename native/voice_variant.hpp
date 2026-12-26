#pragma once
#include <cstdint>
#include <vector>

namespace voice_variant {
enum class Style { original, karlssina, thorsina };
void convert(std::vector<std::int16_t>& samples, int sampleRate, Style style);
}
