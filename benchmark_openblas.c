/*
 * benchmark_openblas.c — MeshForge MAX-throughput compute benchmark
 * ---------------------------------------------------------------------------
 * Measures the maximum practical FP throughput of a device using OpenBLAS's
 * hand-optimized SGEMM (C = A * B). OpenBLAS is written in tuned NEON assembly
 * and multithreads across all cores — it gives the closest number to the
 * hardware's true ceiling, which is the most useful figure for MeshForge's
 * task scheduler.
 *
 * On a Raspberry Pi 3B expect ~10–20 GFLOPS (vs ~5–10 from our own kernel and
 * a 38.4 GFLOPS theoretical peak).
 *
 * INSTALL (Raspberry Pi / Debian):
 *   sudo apt install libopenblas-dev
 *
 * COMPILE:
 *   gcc benchmark_openblas.c -O3 -o benchmark_openblas -lopenblas
 *   (if cblas.h isn't found:  add  -I/usr/include/openblas  or  pkg-config)
 *
 * RUN:   ./benchmark_openblas [N] [reps]     e.g.  ./benchmark_openblas 1024 10
 * ---------------------------------------------------------------------------
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <cblas.h>

/* Optional OpenBLAS thread controls (safe to extern-declare; no extra header). */
extern void openblas_set_num_threads(int);
extern int  openblas_get_num_threads(void);

#define DEF_N     1024
#define DEF_REPS    10
#define DEFAULT_PEAK_GFLOPS 38.4   /* Pi 3B single-precision theoretical peak */

static double now_seconds(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

static float *alloc_aligned(size_t n) {
    void *p = NULL;
    if (posix_memalign(&p, 64, n * sizeof(float)) != 0) return NULL;
    return (float *)p;
}

int main(int argc, char **argv) {
    int N    = (argc > 1) ? atoi(argv[1]) : DEF_N;
    int reps = (argc > 2) ? atoi(argv[2]) : DEF_REPS;
    if (N <= 0)    N = DEF_N;
    if (reps <= 0) reps = DEF_REPS;

    double peak = DEFAULT_PEAK_GFLOPS;
    const char *penv = getenv("PEAK");
    if (penv) { double v = atof(penv); if (v > 0) peak = v; }

    /* Let the user pin threads via THREADS=4; otherwise OpenBLAS auto-detects. */
    const char *tenv = getenv("THREADS");
    if (tenv) { int t = atoi(tenv); if (t > 0) openblas_set_num_threads(t); }

    const size_t elems = (size_t)N * N;
    float *A = alloc_aligned(elems);
    float *B = alloc_aligned(elems);
    float *C = alloc_aligned(elems);
    if (!A || !B || !C) { fprintf(stderr, "Allocation failed for N=%d\n", N); return 1; }

    for (size_t i = 0; i < elems; i++) {
        A[i] = (float)((i * 31u + 7u) % 97u) * 0.01f;
        B[i] = (float)((i * 17u + 3u) % 89u) * 0.02f;
    }

    const double flops = 2.0 * (double)N * (double)N * (double)N;

    printf("=====================================================\n");
    printf(" MeshForge MAX Compute Benchmark  (OpenBLAS SGEMM)\n");
    printf("=====================================================\n");
    printf(" Matrix size    : %d x %d\n", N, N);
    printf(" BLAS threads   : %d\n", openblas_get_num_threads());
    printf(" FLOPs / run    : %.3f GFLOP\n", flops / 1e9);
    printf("-----------------------------------------------------\n");

    /* Warm-up (not timed) — lets OpenBLAS spin up its thread pool. */
    cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                N, N, N, 1.0f, A, N, B, N, 0.0f, C, N);

    double best = 1e30, sum = 0.0;
    for (int r = 0; r < reps; r++) {
        double t0 = now_seconds();
        cblas_sgemm(CblasRowMajor, CblasNoTrans, CblasNoTrans,
                    N, N, N, 1.0f, A, N, B, N, 0.0f, C, N);
        double dt = now_seconds() - t0;
        double g = (flops / dt) / 1e9;
        if (dt < best) best = dt;
        sum += g;
        printf(" run %2d/%d : %7.3f s   %8.3f GFLOPS\n", r + 1, reps, dt, g);
    }

    /* Optional correctness check vs naive:  CHECK=1 ./benchmark_openblas 256 1 */
    if (getenv("CHECK")) {
        float *R = alloc_aligned(elems);
        memset(R, 0, elems * sizeof(float));
        for (int i = 0; i < N; i++)
            for (int k = 0; k < N; k++) {
                float a = A[(size_t)i * N + k];
                for (int j = 0; j < N; j++) R[(size_t)i * N + j] += a * B[(size_t)k * N + j];
            }
        double maxerr = 0.0;
        for (size_t i = 0; i < elems; i++) {
            double e = (double)C[i] - (double)R[i];
            if (e < 0) e = -e;
            if (e > maxerr) maxerr = e;
        }
        printf(" CHECK          : max abs error vs naive = %.3e\n", maxerr);
        free(R);
    }

    double best_g = (flops / best) / 1e9;
    printf("-----------------------------------------------------\n");
    printf(" Best throughput: %.3f GFLOPS\n", best_g);
    printf(" Avg  throughput: %.3f GFLOPS\n", sum / reps);
    printf(" Theoretical pk : %.1f GFLOPS\n", peak);
    printf(" Efficiency     : %.1f%% of peak\n", 100.0 * best_g / peak);
    printf("=====================================================\n");

    free(A); free(B); free(C);
    return 0;
}
