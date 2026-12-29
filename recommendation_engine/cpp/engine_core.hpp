// Shared, header-only numerical core used by both the CLI backend
// (recommend.cpp) and the synthetic benchmark (benchmark.cpp).
//
// SIMD notes
// ----------
// dot_simd / magnitude_simd use `#pragma omp simd reduction(+:sum)`. With
// -O3 -march=native this maps to packed SSE/AVX instructions (e.g. 4 doubles
// per AVX2 register). `-fopt-info-vec-optimized` proves whether the compiler
// actually vectorized these loops instead of us merely hoping it did.
//
// Memory layout
// -------------
// Embeddings are stored in one contiguous row-major buffer: candidate i lives
// at `embeddings + i * dim`. This keeps each dot product's data in adjacent
// cache lines and avoids pointer-chasing through a vector<vector<double>>.

#pragma once

#include <cmath>
#include <cstddef>

#ifdef _OPENMP
#include <omp.h>
#endif

namespace reco {

inline double dot_scalar(const double* a, const double* b, std::size_t n) {
    double sum = 0.0;
    for (std::size_t i = 0; i < n; ++i) {
        sum += a[i] * b[i];
    }
    return sum;
}

inline double dot_simd(const double* a, const double* b, std::size_t n) {
    double sum = 0.0;
#pragma omp simd reduction(+ : sum)
    for (std::size_t i = 0; i < n; ++i) {
        sum += a[i] * b[i];
    }
    return sum;
}

inline double magnitude_scalar(const double* v, std::size_t n) {
    double sum = 0.0;
    for (std::size_t i = 0; i < n; ++i) {
        sum += v[i] * v[i];
    }
    return std::sqrt(sum);
}

inline double magnitude_simd(const double* v, std::size_t n) {
    double sum = 0.0;
#pragma omp simd reduction(+ : sum)
    for (std::size_t i = 0; i < n; ++i) {
        sum += v[i] * v[i];
    }
    return std::sqrt(sum);
}

inline double score_one(const double* query, const double* embedding,
                        std::size_t dim, int metric, double query_norm,
                        bool use_simd) {
    const double dot = use_simd ? dot_simd(query, embedding, dim)
                                : dot_scalar(query, embedding, dim);
    if (metric != 0) {  // dot-product metric
        return dot;
    }
    const double norm = use_simd ? magnitude_simd(embedding, dim)
                                 : magnitude_scalar(embedding, dim);
    if (query_norm == 0.0 || norm == 0.0) {
        return 0.0;  // zero-vector cosine defined as no affinity
    }
    return dot / (query_norm * norm);
}

// mode: 0 = sequential, 1 = OpenMP parallel, 2 = SIMD, 3 = OpenMP + SIMD.
// threads: 0 means "use OpenMP default".
inline void compute_scores(const double* query, const double* embeddings,
                           std::size_t dim, int n, int metric, int mode,
                           int threads, double query_norm, double* scores) {
    const bool use_simd = (mode == 2 || mode == 3);

    if (mode == 0 || mode == 2) {
        for (int i = 0; i < n; ++i) {
            const std::size_t offset = static_cast<std::size_t>(i) * dim;
            scores[i] = score_one(query, embeddings + offset, dim, metric,
                                  query_norm, use_simd);
        }
        return;
    }

#ifdef _OPENMP
    const int actual_threads = (threads > 0) ? threads : omp_get_max_threads();
#pragma omp parallel for schedule(static) num_threads(actual_threads)
    for (int i = 0; i < n; ++i) {
        const std::size_t offset = static_cast<std::size_t>(i) * dim;
        scores[i] = score_one(query, embeddings + offset, dim, metric,
                              query_norm, use_simd);
    }
#else
    for (int i = 0; i < n; ++i) {
        const std::size_t offset = static_cast<std::size_t>(i) * dim;
        scores[i] = score_one(query, embeddings + offset, dim, metric,
                              query_norm, use_simd);
    }
#endif
}

inline int effective_threads(int mode, int threads) {
#ifdef _OPENMP
    if (mode == 1 || mode == 3) {
        return (threads > 0) ? threads : omp_get_max_threads();
    }
#endif
    (void)mode;
    (void)threads;
    return 1;
}

}  // namespace reco
