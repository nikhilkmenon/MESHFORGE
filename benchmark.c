/*
 * benchmark.c — MeshForge compute benchmark (single-precision GEMM, tuned)
 * ---------------------------------------------------------------------------
 * Measures realistic peak FP throughput with a packed, register-blocked,
 * OpenMP-parallel NEON micro-kernel (C = A * B). This BLIS-style design keeps
 * MR*NR accumulators live in NEON registers across the k-loop and packs A/B
 * panels into contiguous, cache-resident buffers — the combination needed to
 * push a Cortex-A53 past ~5 GFLOPS (naive/tiled code stalls at 1–3).
 *
 * Tuned for the Raspberry Pi 3B (4x Cortex-A53 @ 1.2 GHz, NEON, 32 KB L1 / 512 KB L2).
 *
 * COMPILE (Raspberry Pi 3B):
 *   gcc benchmark.c -O3 -march=armv8-a+simd -mcpu=cortex-a53 \
 *       -ffast-math -funroll-loops -fopenmp -o benchmark
 *   (NEON intrinsics also work under a plain `gcc -O3 -fopenmp` on aarch64.)
 *
 * RUN:  ./benchmark [N] [reps]        e.g.  ./benchmark 1024 5
 *
 * Pi 3B single-precision theoretical peak:
 *   4 cores * 1.2 GHz * 4 NEON lanes * 2 (FMA) = 38.4 GFLOPS
 * ---------------------------------------------------------------------------
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#ifdef _OPENMP
#include <omp.h>
#endif

#if defined(__aarch64__) || defined(__ARM_NEON) || defined(__ARM_NEON__)
#include <arm_neon.h>
#define HAVE_NEON 1
#endif

/* ----- blocking parameters (tuned for Cortex-A53 L1/L2) ----------------- */
#define MR 4      /* micro-tile rows                                         */
#define NR 8      /* micro-tile cols (2 NEON vectors)                        */
#define MC 64     /* A row panel                                             */
#define NC 128    /* B col panel                                            */
#define KC 128    /* k panel  (Apack=MC*KC=32KB, Bpack=KC*NC=64KB)          */
#define PAD 128   /* pad N up to a multiple of this so every block is full   */

#define DEF_N     1024
#define DEF_REPS     5
#define DEFAULT_PEAK_GFLOPS 38.4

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

static int max_threads(void) {
#ifdef _OPENMP
    return omp_get_max_threads();
#else
    return 1;
#endif
}
static int thread_id(void) {
#ifdef _OPENMP
    return omp_get_thread_num();
#else
    return 0;
#endif
}

/* Pack an MR x kc panel of A (row-major, leading dim ld) into MR-major order. */
static void pack_A(const float *A, int ld, int rows, int kc, float *Ap) {
    for (int ir = 0; ir < MC; ir += MR) {
        for (int k = 0; k < kc; k++) {
            for (int r = 0; r < MR; r++) {
                int gr = ir + r;
                Ap[ir * KC + k * MR + r] = (gr < rows) ? A[(size_t)gr * ld + k] : 0.0f;
            }
        }
    }
}

/* Pack a kc x NR panel of B (row-major, leading dim ld) into NR-major order. */
static void pack_B(const float *B, int ld, int kc, int cols, float *Bp) {
    for (int jr = 0; jr < NC; jr += NR) {
        for (int k = 0; k < kc; k++) {
            for (int c = 0; c < NR; c++) {
                int gc = jr + c;
                Bp[jr * KC + k * NR + c] = (gc < cols) ? B[(size_t)k * ld + gc] : 0.0f;
            }
        }
    }
}

/* MR x NR micro-kernel: C += Ap(packed) * Bp(packed), accumulating over kc. */
static inline void micro_kernel(const float *Ap, const float *Bp, float *C, int ldc, int kc) {
#ifdef HAVE_NEON
    float32x4_t c00 = vdupq_n_f32(0), c01 = vdupq_n_f32(0);
    float32x4_t c10 = vdupq_n_f32(0), c11 = vdupq_n_f32(0);
    float32x4_t c20 = vdupq_n_f32(0), c21 = vdupq_n_f32(0);
    float32x4_t c30 = vdupq_n_f32(0), c31 = vdupq_n_f32(0);
    for (int k = 0; k < kc; k++) {
        float32x4_t b0 = vld1q_f32(Bp + k * NR);
        float32x4_t b1 = vld1q_f32(Bp + k * NR + 4);
        float32x4_t a;
        a = vdupq_n_f32(Ap[k * MR + 0]); c00 = vfmaq_f32(c00, a, b0); c01 = vfmaq_f32(c01, a, b1);
        a = vdupq_n_f32(Ap[k * MR + 1]); c10 = vfmaq_f32(c10, a, b0); c11 = vfmaq_f32(c11, a, b1);
        a = vdupq_n_f32(Ap[k * MR + 2]); c20 = vfmaq_f32(c20, a, b0); c21 = vfmaq_f32(c21, a, b1);
        a = vdupq_n_f32(Ap[k * MR + 3]); c30 = vfmaq_f32(c30, a, b0); c31 = vfmaq_f32(c31, a, b1);
    }
    vst1q_f32(C + 0 * ldc,     vaddq_f32(vld1q_f32(C + 0 * ldc),     c00));
    vst1q_f32(C + 0 * ldc + 4, vaddq_f32(vld1q_f32(C + 0 * ldc + 4), c01));
    vst1q_f32(C + 1 * ldc,     vaddq_f32(vld1q_f32(C + 1 * ldc),     c10));
    vst1q_f32(C + 1 * ldc + 4, vaddq_f32(vld1q_f32(C + 1 * ldc + 4), c11));
    vst1q_f32(C + 2 * ldc,     vaddq_f32(vld1q_f32(C + 2 * ldc),     c20));
    vst1q_f32(C + 2 * ldc + 4, vaddq_f32(vld1q_f32(C + 2 * ldc + 4), c21));
    vst1q_f32(C + 3 * ldc,     vaddq_f32(vld1q_f32(C + 3 * ldc),     c30));
    vst1q_f32(C + 3 * ldc + 4, vaddq_f32(vld1q_f32(C + 3 * ldc + 4), c31));
#else
    float acc[MR][NR];
    memset(acc, 0, sizeof(acc));
    for (int k = 0; k < kc; k++)
        for (int r = 0; r < MR; r++) {
            float a = Ap[k * MR + r];
            for (int c = 0; c < NR; c++) acc[r][c] += a * Bp[k * NR + c];
        }
    for (int r = 0; r < MR; r++)
        for (int c = 0; c < NR; c++) C[r * ldc + c] += acc[r][c];
#endif
}

/* C = A * B, all NxN row-major with N a multiple of PAD (so blocks are full). */
static void sgemm(const float *A, const float *B, float *C, int N, float **Apacks, float *Bpack) {
#ifdef _OPENMP
    #pragma omp parallel
#endif
    {
        float *Ap = Apacks[thread_id()];
        for (int jc = 0; jc < N; jc += NC) {
            for (int pc = 0; pc < N; pc += KC) {
#ifdef _OPENMP
                #pragma omp single
#endif
                pack_B(&B[(size_t)pc * N + jc], N, KC, NC, Bpack); /* implicit barrier after single */
#ifdef _OPENMP
                #pragma omp for schedule(static)
#endif
                for (int ic = 0; ic < N; ic += MC) {
                    pack_A(&A[(size_t)ic * N + pc], N, MC, KC, Ap);
                    for (int jr = 0; jr < NC; jr += NR)
                        for (int ir = 0; ir < MC; ir += MR)
                            micro_kernel(Ap + ir * KC, Bpack + jr * KC,
                                         &C[(size_t)(ic + ir) * N + (jc + jr)], N, KC);
                } /* implicit barrier after omp for → Bpack safe to repack */
            }
        }
    }
}

int main(int argc, char **argv) {
    int Nreq = (argc > 1) ? atoi(argv[1]) : DEF_N;
    int reps = (argc > 2) ? atoi(argv[2]) : DEF_REPS;
    if (Nreq <= 0) Nreq = DEF_N;
    if (reps <= 0) reps = DEF_REPS;

    int N = ((Nreq + PAD - 1) / PAD) * PAD; /* pad up so all blocks are full */

    double peak = DEFAULT_PEAK_GFLOPS;
    const char *penv = getenv("PEAK");
    if (penv) { double v = atof(penv); if (v > 0) peak = v; }

    const size_t elems = (size_t)N * N;
    float *A = alloc_aligned(elems);
    float *B = alloc_aligned(elems);
    float *C = alloc_aligned(elems);
    if (!A || !B || !C) { fprintf(stderr, "Allocation failed for N=%d\n", N); return 1; }

    for (size_t i = 0; i < elems; i++) {
        A[i] = (float)((i * 31u + 7u) % 97u) * 0.01f;
        B[i] = (float)((i * 17u + 3u) % 89u) * 0.02f;
    }

    int nthreads = max_threads();
    float **Apacks = malloc(sizeof(float *) * nthreads);
    for (int t = 0; t < nthreads; t++) Apacks[t] = alloc_aligned((size_t)MC * KC);
    float *Bpack = alloc_aligned((size_t)KC * NC);

    const double flops = 2.0 * (double)N * (double)N * (double)N;

    printf("=====================================================\n");
    printf(" MeshForge Compute Benchmark  (packed NEON GEMM)\n");
    printf("=====================================================\n");
    printf(" Kernel         : %s micro-kernel (%dx%d), packed panels\n",
#ifdef HAVE_NEON
           "NEON", MR, NR);
#else
           "scalar (no NEON on this build)", MR, NR);
#endif
    printf(" Matrix size    : %d x %d", N, N);
    if (N != Nreq) printf("  (requested %d, padded to a multiple of %d)", Nreq, PAD);
    printf("\n");
    printf(" Parallelism    : %s, %d thread(s)\n",
#ifdef _OPENMP
           "OpenMP", nthreads);
#else
           "single-threaded (compile with -fopenmp)", nthreads);
#endif
    printf(" FLOPs / run    : %.3f GFLOP\n", flops / 1e9);
    printf("-----------------------------------------------------\n");

    /* Warm-up (not timed). */
    memset(C, 0, elems * sizeof(float));
    sgemm(A, B, C, N, Apacks, Bpack);

    double best = 1e30, sum = 0.0;
    for (int r = 0; r < reps; r++) {
        memset(C, 0, elems * sizeof(float));
        double t0 = now_seconds();
        sgemm(A, B, C, N, Apacks, Bpack);
        double dt = now_seconds() - t0;
        double g = (flops / dt) / 1e9;
        if (dt < best) best = dt;
        sum += g;
        printf(" run %d/%d : %7.3f s   %8.3f GFLOPS\n", r + 1, reps, dt, g);
    }

    /* Optional correctness check vs a naive reference: CHECK=1 ./benchmark 256 1 */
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

    double checksum = 0.0;
    for (size_t i = 0; i < elems; i += (elems / 1024 + 1)) checksum += C[i];

    double best_g = (flops / best) / 1e9;
    printf("-----------------------------------------------------\n");
    printf(" Best throughput: %.3f GFLOPS\n", best_g);
    printf(" Avg  throughput: %.3f GFLOPS\n", sum / reps);
    printf(" Theoretical pk : %.1f GFLOPS\n", peak);
    printf(" Efficiency     : %.1f%% of peak\n", 100.0 * best_g / peak);
    printf(" (checksum %.3e)\n", checksum);
    printf("=====================================================\n");

    for (int t = 0; t < nthreads; t++) free(Apacks[t]);
    free(Apacks); free(Bpack); free(A); free(B); free(C);
    return 0;
}
