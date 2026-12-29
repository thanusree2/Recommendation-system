// Synthetic in-process benchmark for the native engine.
//
// It generates data directly in C++ so we measure the *algorithm* (no Python
// subprocess/IPC overhead) and can scale to large N. Output is CSV on stdout:
//
//   mode,threads,n,dim,compute_ms,checksum
//
// Usage: benchmark <n> <dim> <repeats> <max_threads>

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>

#include "engine_core.hpp"

namespace {

const char* mode_name(int mode) {
    switch (mode) {
        case 0: return "seq";
        case 1: return "omp";
        case 2: return "simd";
        default: return "omp_simd";
    }
}

double run_once(int mode, int threads, int n, std::size_t dim,
                const std::vector<double>& query,
                const std::vector<double>& embeddings, int metric,
                double query_norm, std::vector<double>& scores) {
    reco::compute_scores(query.data(), embeddings.data(), dim, n, metric, mode,
                         threads, query_norm, scores.data());
    return n > 0 ? scores[0] : 0.0;
}

}  // namespace

int main(int argc, char** argv) {
    const int n = (argc > 1) ? std::atoi(argv[1]) : 100000;
    const int dim = (argc > 2) ? std::atoi(argv[2]) : 256;
    const int repeats = (argc > 3) ? std::atoi(argv[3]) : 10;
    const int max_threads = (argc > 4) ? std::atoi(argv[4]) : 12;
    const int metric = (argc > 5) ? std::atoi(argv[5]) : 0;

    if (n <= 0 || dim <= 0 || repeats <= 0 || max_threads <= 0) {
        std::fprintf(stderr, "invalid arguments\n");
        return 1;
    }

    const std::size_t dim_sz = static_cast<std::size_t>(dim);
    std::mt19937_64 rng(1234567);
    std::uniform_real_distribution<double> dist(-1.0, 1.0);

    std::vector<double> query(dim_sz);
    for (double& value : query) {
        value = dist(rng);
    }
    std::vector<double> embeddings(static_cast<std::size_t>(n) * dim_sz);
    for (double& value : embeddings) {
        value = dist(rng);
    }

    const double query_norm =
        (metric == 0) ? reco::magnitude_scalar(query.data(), dim_sz) : 0.0;

    std::vector<double> scores(static_cast<std::size_t>(n), 0.0);

    for (int mode = 0; mode <= 3; ++mode) {
        std::vector<int> thread_options;
        if (mode == 1 || mode == 3) {
            for (int t = 1; t <= max_threads; t *= 2) {
                thread_options.push_back(t);
            }
            if (thread_options.empty() || thread_options.back() != max_threads) {
                thread_options.push_back(max_threads);
            }
        } else {
            thread_options.push_back(1);
        }

        for (int threads : thread_options) {
            // Warm-up (page-in memory, spin up thread pool).
            double checksum = run_once(mode, threads, n, dim_sz, query,
                                       embeddings, metric, query_norm, scores);

            const auto started = std::chrono::steady_clock::now();
            for (int r = 0; r < repeats; ++r) {
                checksum += run_once(mode, threads, n, dim_sz, query,
                                     embeddings, metric, query_norm, scores);
            }
            const auto finished = std::chrono::steady_clock::now();
            const double total_ms =
                std::chrono::duration<double, std::milli>(finished - started)
                    .count();
            const double per_run_ms = total_ms / repeats;

            std::printf("%s,%d,%d,%d,%.6f,%.6f\n", mode_name(mode), threads, n,
                        dim, per_run_ms, checksum);
        }
    }
    return 0;
}
