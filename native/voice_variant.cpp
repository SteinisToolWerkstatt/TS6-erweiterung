#include "voice_variant.hpp"
#include <algorithm>
#include <cmath>
#include <vector>
#include "world/cheaptrick.h"
#include "world/d4c.h"
#include "world/dio.h"
#include "world/stonemask.h"
#include "world/synthesis.h"

namespace voice_variant {
namespace {
constexpr double frameMs = 5.0;
struct Tuning {
    double sourceHz;
    double targetHz;
    double formantRatio;
};
constexpr Tuning karlssina{128.0, 224.0, 1.21};
constexpr Tuning thorsina{108.0, 207.0, 1.23};

struct Matrix {
    std::vector<double> data;
    std::vector<double*> row;
    Matrix(int height, int width) : data(height * width), row(height) {
        for (int i = 0; i < height; ++i) row[i] = data.data() + i * width;
    }
};

std::vector<double> convertBlock(const std::int16_t* pcm, int count, int sampleRate, const Tuning& tuning) {
    std::vector<double> input(count);
    for (int i = 0; i < count; ++i) input[i] = pcm[i] / 32768.0;
    if (count < sampleRate / 20) return input;
    DioOption dio;
    InitializeDioOption(&dio);
    dio.frame_period = frameMs;
    const int frames = GetSamplesForDIO(sampleRate, count, frameMs);
    std::vector<double> times(frames), coarse(frames), pitch(frames);
    Dio(input.data(), count, sampleRate, &dio, times.data(), coarse.data());
    StoneMask(input.data(), count, sampleRate, times.data(), coarse.data(), frames, pitch.data());
    if (std::none_of(pitch.begin(), pitch.end(), [](double hz) { return hz > 0; })) return input;

    CheapTrickOption analysis;
    InitializeCheapTrickOption(sampleRate, &analysis);
    const int bins = analysis.fft_size / 2 + 1;
    Matrix envelope(frames, bins), noise(frames, bins);
    CheapTrick(input.data(), count, sampleRate, times.data(), pitch.data(), frames, &analysis, envelope.row.data());
    D4COption excitation;
    InitializeD4COption(&excitation);
    D4C(input.data(), count, sampleRate, times.data(), pitch.data(), frames, analysis.fft_size,
        &excitation, noise.row.data());

    // Warp the vowel resonances. Taper the shift above 3.2 kHz to retain consonant cues.
    std::vector<double> sourceBin(bins), breath(bins);
    for (int j = 0; j < bins; ++j) {
        double hz = static_cast<double>(j) * sampleRate / analysis.fft_size;
        double taper = std::clamp((6800.0 - hz) / 3600.0, 0.0, 1.0);
        sourceBin[j] = j / (1.0 + (tuning.formantRatio - 1.0) * taper);
        breath[j] = 0.12 * std::clamp((hz - 700.0) / 2600.0, 0.0, 1.0);
    }
    for (int i = 0; i < frames; ++i) {
        if (pitch[i] <= 0) continue;
        // Keep the rise and fall of the name while lifting the deepest syllables a little more.
        pitch[i] = tuning.targetHz * std::pow(pitch[i] / tuning.sourceHz, 0.86);
        auto spectrum = envelope.row[i];
        for (int j = bins - 1; j > 0; --j) {
            int lo = std::min(static_cast<int>(sourceBin[j]), bins - 2);
            spectrum[j] = spectrum[lo] + (spectrum[lo + 1] - spectrum[lo]) * (sourceBin[j] - lo);
            // Replace a little periodic energy with noise in the upper harmonics.
            double& aperiodicity = noise.row[i][j];
            aperiodicity += (1.0 - aperiodicity) * breath[j];
        }
    }
    std::vector<double> result(count), voiced(frames);
    Synthesis(pitch.data(), frames, envelope.row.data(), noise.row.data(), analysis.fft_size,
              frameMs, sampleRate, count, result.data());
    // Keep unvoiced consonants from the original, blending through their boundaries.
    for (int i = 0; i < frames; ++i) {
        for (int j = -2; j <= 2; ++j) {
            if (pitch[std::clamp(i + j, 0, frames - 1)] > 0) voiced[i] += (3 - std::abs(j)) / 9.0;
        }
    }
    double peak = 0;
    for (int i = 0; i < count; ++i) {
        double frame = i * (1000.0 / (frameMs * sampleRate));
        int lo = std::min(static_cast<int>(frame), frames - 1);
        double w = voiced[lo] + (voiced[std::min(lo + 1, frames - 1)] - voiced[lo]) * (frame - lo);
        result[i] = w * result[i] + (1 - w) * input[i];
        peak = std::max(peak, std::abs(result[i]));
    }
    if (peak > 0.98) for (double& value : result) value *= 0.98 / peak;
    return result;
}
}

void convert(std::vector<std::int16_t>& samples, int sampleRate, Style style) {
    if (style == Style::original) return;
    const Tuning& tuning = style == Style::karlssina ? karlssina : thorsina;
    const int blockSize = 8 * sampleRate;
    const int overlap = sampleRate / 20;
    std::vector<std::int16_t> result(samples.size());
    for (int start = 0; start < static_cast<int>(samples.size()); start += blockSize - overlap) {
        const int count = std::min(blockSize, static_cast<int>(samples.size()) - start);
        auto block = convertBlock(samples.data() + start, count, sampleRate, tuning);
        for (int i = 0; i < count; ++i) {
            double value = block[i] * 32768.0;
            if (start && i < overlap) {
                double weight = static_cast<double>(i) / overlap;
                value = weight * value + (1 - weight) * result[start + i];
            }
            result[start + i] = static_cast<std::int16_t>(std::lround(std::clamp(value, -32768.0, 32767.0)));
        }
        if (start + count == static_cast<int>(samples.size())) break;
    }
    samples.swap(result);
}
}
