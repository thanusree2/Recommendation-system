// Native recommendation backend with sequential / OpenMP / SIMD modes.
//
// Binary protocol (little-endian, stdin/stdout):
//
// INPUT
//   int32   dim
//   int32   n
//   int32   top_k
//   int32   metric       0 = cosine, 1 = dot
//   int32   has_min      0/1
//   int32   mode         0 = seq, 1 = omp, 2 = simd, 3 = omp+simd
//   int32   threads      0 = OpenMP default
//   int32   repeat       number of scoring passes to time (>= 1)
//   double  min_score
//   double  query[dim]
//   repeated n times: int32 id_len, char id[id_len], double embedding[dim]
//
// OUTPUT
//   int32 count, then count * (double score, int32 id_len, char id[])
//
// DIAGNOSTICS (stderr, text)
//   COMPUTE_MS <float>   average scoring time per repeat (excludes I/O)
//   THREADS <int>
//   MODE <int>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <iostream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "engine_core.hpp"

#ifdef _WIN32
// Windows stdio defaults to text mode, which corrupts binary protocol bytes.
#include <fcntl.h>
#include <io.h>
#endif

namespace {

template <typename T>
T read_pod(std::istream& in) {
    T value{};
    in.read(reinterpret_cast<char*>(&value), sizeof(T));
    if (!in) {
        throw std::runtime_error("unexpected end of input");
    }
    return value;
}

template <typename T>
void write_pod(std::ostream& out, const T& value) {
    out.write(reinterpret_cast<const char*>(&value), sizeof(T));
}

struct Scored {
    double score;
    std::string id;
};

}  // namespace

int main() {
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    try {
        const std::int32_t dim = read_pod<std::int32_t>(std::cin);
        const std::int32_t n = read_pod<std::int32_t>(std::cin);
        const std::int32_t top_k = read_pod<std::int32_t>(std::cin);
        const std::int32_t metric = read_pod<std::int32_t>(std::cin);
        const std::int32_t has_min = read_pod<std::int32_t>(std::cin);
        const std::int32_t mode = read_pod<std::int32_t>(std::cin);
        const std::int32_t threads = read_pod<std::int32_t>(std::cin);
        const std::int32_t repeat = read_pod<std::int32_t>(std::cin);
        const double min_score = read_pod<double>(std::cin);

        if (dim <= 0 || n < 0 || top_k < 0 || mode < 0 || mode > 3 ||
            threads < 0 || repeat < 1) {
            throw std::runtime_error("invalid header values");
        }

        const std::size_t dim_sz = static_cast<std::size_t>(dim);
        std::vector<double> query(dim_sz);
        std::cin.read(reinterpret_cast<char*>(query.data()),
                      static_cast<std::streamsize>(sizeof(double) * dim_sz));
        if (!std::cin) {
            throw std::runtime_error("unexpected end of input (query)");
        }

        std::vector<std::string> ids(static_cast<std::size_t>(n));
        std::vector<double> embeddings(static_cast<std::size_t>(n) * dim_sz);

        for (std::int32_t i = 0; i < n; ++i) {
            const std::int32_t id_len = read_pod<std::int32_t>(std::cin);
            if (id_len < 0) {
                throw std::runtime_error("invalid id length");
            }
            ids[static_cast<std::size_t>(i)].resize(static_cast<std::size_t>(id_len));
            if (id_len > 0) {
                std::cin.read(&ids[static_cast<std::size_t>(i)][0], id_len);
                if (!std::cin) {
                    throw std::runtime_error("unexpected end of input (id)");
                }
            }
            double* row = embeddings.data() + static_cast<std::size_t>(i) * dim_sz;
            std::cin.read(reinterpret_cast<char*>(row),
                          static_cast<std::streamsize>(sizeof(double) * dim_sz));
            if (!std::cin) {
                throw std::runtime_error("unexpected end of input (embedding)");
            }
        }

        const double query_norm =
            (metric == 0) ? reco::magnitude_scalar(query.data(), dim_sz) : 0.0;

        std::vector<double> scores(static_cast<std::size_t>(n), 0.0);
        const int reps = static_cast<int>(repeat);

        const auto started = std::chrono::steady_clock::now();
        double checksum = 0.0;
        for (int r = 0; r < reps; ++r) {
            reco::compute_scores(query.data(), embeddings.data(), dim_sz, n,
                                 metric, mode, threads, query_norm, scores.data());
            if (n > 0) {
                checksum += scores[0];  // prevents dead-code elimination
            }
        }
        const auto finished = std::chrono::steady_clock::now();
        const double compute_ms =
            std::chrono::duration<double, std::milli>(finished - started).count() /
            reps;

        volatile double sink = checksum;
        (void)sink;

        std::vector<Scored> scored;
        scored.reserve(static_cast<std::size_t>(n));
        for (std::int32_t i = 0; i < n; ++i) {
            const double score = scores[static_cast<std::size_t>(i)];
            if (has_min != 0 && score < min_score) {
                continue;
            }
            scored.push_back({score, ids[static_cast<std::size_t>(i)]});
        }

        const std::size_t k = std::min<std::size_t>(
            static_cast<std::size_t>(top_k), scored.size());
        std::partial_sort(
            scored.begin(), scored.begin() + static_cast<std::ptrdiff_t>(k),
            scored.end(),
            [](const Scored& a, const Scored& b) {
                if (a.score != b.score) {
                    return a.score > b.score;
                }
                return a.id < b.id;
            });

        write_pod<std::int32_t>(std::cout, static_cast<std::int32_t>(k));
        for (std::size_t i = 0; i < k; ++i) {
            write_pod<double>(std::cout, scored[i].score);
            const std::int32_t id_len =
                static_cast<std::int32_t>(scored[i].id.size());
            write_pod<std::int32_t>(std::cout, id_len);
            std::cout.write(scored[i].id.data(), id_len);
        }
        std::cout.flush();

        std::fprintf(stderr, "COMPUTE_MS %.6f\n", compute_ms);
        std::fprintf(stderr, "THREADS %d\n", reco::effective_threads(mode, threads));
        std::fprintf(stderr, "MODE %d\n", mode);
        return 0;
    } catch (const std::exception& exc) {
        std::cerr << "cpp-recommend: " << exc.what() << '\n';
        return 1;
    }
}
