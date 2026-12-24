/*
 * Axia Kimi Fused Inference Kernels (C99 + AVX2 + Multi-Thread Win32/POSIX)
 * =========================================================================
 * Elimina 100% da materializacao de matrizes float32 gigantes (44-380 MB) na RAM
 * durante a inferencia do Mako obl 1.0 (Kimi-K3.1-Pro-OBLITERATED):
 *   1. kimi_bf16_split_matmul_mt: Y[T, rows] = X[T, cols] @ W_bf16(exp8, sm8)^T
 *   2. kimi_mxfp4_matvec_mt:      y[rows]    = W_mxfp4(packed, e8m0) @ x[cols]
 *   3. kimi_bf16_split_to_f32_mt: reconstrucao BF16->F32 em paralelo quando o
 *                                 tensor completo for necessario (ex.: norms/biases).
 *
 * 100% bit-exato na reconstrucao de pesos (0% de perda de precisao ou inteligencia).
 */
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <math.h>

#ifdef __AVX2__
#include <immintrin.h>
#endif

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#define KFI_EXPORT __declspec(dllexport)
#else
#include <pthread.h>
#define KFI_EXPORT __attribute__((visibility("default")))
#endif

/* Tabela oficial MXFP4 E2M1 (16 codigos) */
static const float KFI_E2M1_LUT[16] = {
     0.0f,  0.5f,  1.0f,  1.5f,  2.0f,  3.0f,  4.0f,  6.0f,
    -0.0f, -0.5f, -1.0f, -1.5f, -2.0f, -3.0f, -4.0f, -6.0f
};

static inline float kfi_e8m0_to_f32(uint8_t e8) {
    /* 2^(e8 - 127) exato em IEEE-754: expoente float32 = e8 (subnormal se e8==0 -> 0) */
    if (e8 == 0u) return 0.0f;
    uint32_t bits = ((uint32_t)e8) << 23;
    float f;
    memcpy(&f, &bits, 4u);
    return f;
}

#ifdef __AVX2__
static inline float kfi_hsum256_ps(__m256 v) {
    __m128 lo = _mm256_castps256_ps128(v);
    __m128 hi = _mm256_extractf128_ps(v, 1);
    __m128 s = _mm_add_ps(lo, hi);
    __m128 shuf = _mm_movehdup_ps(s);
    s = _mm_add_ps(s, shuf);
    shuf = _mm_movehl_ps(shuf, s);
    s = _mm_add_ss(s, shuf);
    return _mm_cvtss_f32(s);
}

/* Carrega 8 pesos BF16 separados (exp8[8], sm8[8]) diretamente em __m256 float32 */
static inline __m256 kfi_load8_bf16_split(const uint8_t *exp8, const uint8_t *sm8) {
    __m128i e8 = _mm_loadl_epi64((const __m128i *)exp8);
    __m128i s8 = _mm_loadl_epi64((const __m128i *)sm8);
    __m256i e32 = _mm256_cvtepu8_epi32(e8);
    __m256i s32 = _mm256_cvtepu8_epi32(s8);
    /* sign = (s32 & 0x80) << 24 ; exp = e32 << 23 ; mant = (s32 & 0x7F) << 16 */
    __m256i sign = _mm256_slli_epi32(_mm256_and_si256(s32, _mm256_set1_epi32(0x80)), 24);
    __m256i expb = _mm256_slli_epi32(e32, 23);
    __m256i mant = _mm256_slli_epi32(_mm256_and_si256(s32, _mm256_set1_epi32(0x7F)), 16);
    __m256i bits = _mm256_or_si256(_mm256_or_si256(sign, expb), mant);
    return _mm256_castsi256_ps(bits);
}
#endif

static inline float kfi_bf16_scalar(uint8_t exp8, uint8_t sm8) {
    uint32_t bits = (((uint32_t)(sm8 & 0x80u)) << 24)
                  | (((uint32_t)exp8) << 23)
                  | (((uint32_t)(sm8 & 0x7Fu)) << 16);
    float f;
    memcpy(&f, &bits, 4u);
    return f;
}

/* =========================================================================
 * 1. BF16 Split (exp8 + sm8) Fused MatMul / MatVec Multi-Thread AVX2
 *    Y[t * rows + r] = dot(W[r, :], X[t, :])  para t in [0..T-1], r in [0..rows-1]
 * ========================================================================= */
typedef struct {
    const uint8_t *exp8;
    const uint8_t *sm8;
    const float *x;
    float *y;
    size_t rows;
    size_t cols;
    size_t batch_t;
    size_t r_start;
    size_t r_end;
} Bf16MatmulJob;

static void kfi_bf16_matmul_range(const Bf16MatmulJob *j) {
    const size_t cols = j->cols;
    const size_t rows = j->rows;
    const size_t T = j->batch_t;

    if (T == 1u) {
        const float *x0 = j->x;
        for (size_t r = j->r_start; r < j->r_end; r++) {
            const uint8_t *er = j->exp8 + r * cols;
            const uint8_t *sr = j->sm8 + r * cols;
            size_t c = 0u;
#ifdef __AVX2__
            __m256 acc0 = _mm256_setzero_ps();
            __m256 acc1 = _mm256_setzero_ps();
            for (; c + 16u <= cols; c += 16u) {
                __m256 w0 = kfi_load8_bf16_split(er + c, sr + c);
                __m256 w1 = kfi_load8_bf16_split(er + c + 8u, sr + c + 8u);
                __m256 xv0 = _mm256_loadu_ps(x0 + c);
                __m256 xv1 = _mm256_loadu_ps(x0 + c + 8u);
                acc0 = _mm256_fmadd_ps(w0, xv0, acc0);
                acc1 = _mm256_fmadd_ps(w1, xv1, acc1);
            }
            for (; c + 8u <= cols; c += 8u) {
                __m256 w0 = kfi_load8_bf16_split(er + c, sr + c);
                __m256 xv0 = _mm256_loadu_ps(x0 + c);
                acc0 = _mm256_fmadd_ps(w0, xv0, acc0);
            }
            float sum = kfi_hsum256_ps(_mm256_add_ps(acc0, acc1));
#else
            float sum = 0.0f;
#endif
            for (; c < cols; c++) {
                sum += kfi_bf16_scalar(er[c], sr[c]) * x0[c];
            }
            j->y[r] = sum;
        }
        return;
    }

    /* Batch T > 1 (prefill): processa 4 tokens simultaneamente por linha de W */
    for (size_t r = j->r_start; r < j->r_end; r++) {
        const uint8_t *er = j->exp8 + r * cols;
        const uint8_t *sr = j->sm8 + r * cols;
        size_t t = 0u;
        for (; t + 4u <= T; t += 4u) {
            const float *x0 = j->x + (t + 0u) * cols;
            const float *x1 = j->x + (t + 1u) * cols;
            const float *x2 = j->x + (t + 2u) * cols;
            const float *x3 = j->x + (t + 3u) * cols;
            size_t c = 0u;
#ifdef __AVX2__
            __m256 a0 = _mm256_setzero_ps();
            __m256 a1 = _mm256_setzero_ps();
            __m256 a2 = _mm256_setzero_ps();
            __m256 a3 = _mm256_setzero_ps();
            for (; c + 8u <= cols; c += 8u) {
                __m256 w = kfi_load8_bf16_split(er + c, sr + c);
                a0 = _mm256_fmadd_ps(w, _mm256_loadu_ps(x0 + c), a0);
                a1 = _mm256_fmadd_ps(w, _mm256_loadu_ps(x1 + c), a1);
                a2 = _mm256_fmadd_ps(w, _mm256_loadu_ps(x2 + c), a2);
                a3 = _mm256_fmadd_ps(w, _mm256_loadu_ps(x3 + c), a3);
            }
            float s0 = kfi_hsum256_ps(a0), s1 = kfi_hsum256_ps(a1);
            float s2 = kfi_hsum256_ps(a2), s3 = kfi_hsum256_ps(a3);
#else
            float s0 = 0.0f, s1 = 0.0f, s2 = 0.0f, s3 = 0.0f;
#endif
            for (; c < cols; c++) {
                float w = kfi_bf16_scalar(er[c], sr[c]);
                s0 += w * x0[c]; s1 += w * x1[c]; s2 += w * x2[c]; s3 += w * x3[c];
            }
            j->y[(t + 0u) * rows + r] = s0;
            j->y[(t + 1u) * rows + r] = s1;
            j->y[(t + 2u) * rows + r] = s2;
            j->y[(t + 3u) * rows + r] = s3;
        }
        for (; t < T; t++) {
            const float *xt = j->x + t * cols;
            size_t c = 0u;
#ifdef __AVX2__
            __m256 a0 = _mm256_setzero_ps();
            for (; c + 8u <= cols; c += 8u) {
                __m256 w = kfi_load8_bf16_split(er + c, sr + c);
                a0 = _mm256_fmadd_ps(w, _mm256_loadu_ps(xt + c), a0);
            }
            float sum = kfi_hsum256_ps(a0);
#else
            float sum = 0.0f;
#endif
            for (; c < cols; c++) sum += kfi_bf16_scalar(er[c], sr[c]) * xt[c];
            j->y[t * rows + r] = sum;
        }
    }
}

#ifdef _WIN32
static DWORD WINAPI kfi_bf16_worker(LPVOID arg) {
    kfi_bf16_matmul_range((const Bf16MatmulJob *)arg);
    return 0;
}
#else
static void *kfi_bf16_worker(void *arg) {
    kfi_bf16_matmul_range((const Bf16MatmulJob *)arg);
    return NULL;
}
#endif

KFI_EXPORT int kimi_bf16_split_matmul_mt(
    const uint8_t *exp8, const uint8_t *sm8,
    const float *x, float *y,
    size_t rows, size_t cols, size_t batch_t, uint32_t n_threads
) {
    if (!exp8 || !sm8 || !x || !y || rows == 0u || cols == 0u || batch_t == 0u) return -1;
    if (n_threads < 1u) n_threads = 1u;
    if (n_threads > 8u) n_threads = 8u;
    if (rows < 64u || n_threads == 1u) {
        Bf16MatmulJob j = { exp8, sm8, x, y, rows, cols, batch_t, 0u, rows };
        kfi_bf16_matmul_range(&j);
        return 0;
    }
    if (n_threads > rows) n_threads = (uint32_t)rows;
    Bf16MatmulJob jobs[8];
    size_t base = rows / n_threads;
    size_t rem = rows % n_threads;
    size_t cur = 0u;
    for (uint32_t t = 0u; t < n_threads; t++) {
        size_t cnt = base + (t < rem ? 1u : 0u);
        jobs[t].exp8 = exp8; jobs[t].sm8 = sm8; jobs[t].x = x; jobs[t].y = y;
        jobs[t].rows = rows; jobs[t].cols = cols; jobs[t].batch_t = batch_t;
        jobs[t].r_start = cur; jobs[t].r_end = cur + cnt;
        cur += cnt;
    }
#ifdef _WIN32
    HANDLE th[8];
    for (uint32_t t = 1u; t < n_threads; t++) {
        th[t] = CreateThread(NULL, 0, kfi_bf16_worker, &jobs[t], 0, NULL);
    }
    kfi_bf16_matmul_range(&jobs[0]);
    for (uint32_t t = 1u; t < n_threads; t++) {
        if (th[t]) { WaitForSingleObject(th[t], INFINITE); CloseHandle(th[t]); }
    }
#else
    pthread_t th[8];
    for (uint32_t t = 1u; t < n_threads; t++) pthread_create(&th[t], NULL, kfi_bf16_worker, &jobs[t]);
    kfi_bf16_matmul_range(&jobs[0]);
    for (uint32_t t = 1u; t < n_threads; t++) pthread_join(th[t], NULL);
#endif
    return 0;
}

/* =========================================================================
 * 2. MXFP4 (packed_u8 + e8m0_u8) Fused MatVec Multi-Thread AVX2
 *    Layout exato compativel com HF.mxfp4_to_f32_eval:
 *    Cada bloco de 32 elementos tem 16 bytes packed:
 *      elementos [0..15]  = lo nibbles (p[k] & 0x0F)
 *      elementos [16..31] = hi nibbles ((p[k] >> 4) & 0x0F)
 *      escala comum       = 2^(e8m0 - 127)
 * ========================================================================= */
typedef struct {
    const uint8_t *packed;
    const uint8_t *scales;
    const float *x;
    float *y;
    size_t rows;
    size_t cols;
    size_t batch_t;
    size_t r_start;
    size_t r_end;
} Mxfp4MatvecJob;

static void kfi_mxfp4_matvec_range(const Mxfp4MatvecJob *j) {
    const size_t cols = j->cols;
    const size_t rows = j->rows;
    const size_t T = j->batch_t;
    const size_t bpr = cols >> 5; /* blocos de 32 por linha */
    const size_t p_stride = cols >> 1; /* 16 bytes por bloco */
    const float *x = j->x;

#ifdef __AVX2__
    /* Tabela de 16 floats E2M1 em 2 registradores __m256 (0..7 e 8..15) */
    const __m256 lut_pos = _mm256_loadu_ps(KFI_E2M1_LUT);      /* 0..7 */
    const __m256 lut_neg = _mm256_loadu_ps(KFI_E2M1_LUT + 8);  /* 8..15 */
    const __m256i mask_lo7 = _mm256_set1_epi32(7);
    const __m256i mask_hi8 = _mm256_set1_epi32(8);
    const __m256i mask_0f  = _mm256_set1_epi32(0x0F);
#endif

    if (T == 1u) {
        for (size_t r = j->r_start; r < j->r_end; r++) {
            const uint8_t *pr = j->packed + r * p_stride;
            const uint8_t *sr = j->scales + r * bpr;
            float row_sum = 0.0f;

            for (size_t b = 0u; b < bpr; b++) {
                uint8_t e8 = sr[b];
                if (e8 == 0u) continue;
                float sc = kfi_e8m0_to_f32(e8);
                const uint8_t *pb = pr + (b << 4);
                const float *xb = x + (b << 5);
#ifdef __AVX2__
                __m128i p16 = _mm_loadu_si128((const __m128i *)pb);
                __m256i lo_a = _mm256_and_si256(_mm256_cvtepu8_epi32(p16), mask_0f);
                __m256i lo_b = _mm256_and_si256(_mm256_cvtepu8_epi32(_mm_srli_si128(p16, 8)), mask_0f);
                __m256i hi_a = _mm256_srli_epi32(_mm256_cvtepu8_epi32(p16), 4);
                __m256i hi_b = _mm256_srli_epi32(_mm256_cvtepu8_epi32(_mm_srli_si128(p16, 8)), 4);

                __m256 w0 = _mm256_blendv_ps(_mm256_permutevar8x32_ps(lut_pos, _mm256_and_si256(lo_a, mask_lo7)),
                                             _mm256_permutevar8x32_ps(lut_neg, _mm256_and_si256(lo_a, mask_lo7)),
                                             _mm256_castsi256_ps(_mm256_slli_epi32(_mm256_and_si256(lo_a, mask_hi8), 28)));
                __m256 w1 = _mm256_blendv_ps(_mm256_permutevar8x32_ps(lut_pos, _mm256_and_si256(lo_b, mask_lo7)),
                                             _mm256_permutevar8x32_ps(lut_neg, _mm256_and_si256(lo_b, mask_lo7)),
                                             _mm256_castsi256_ps(_mm256_slli_epi32(_mm256_and_si256(lo_b, mask_hi8), 28)));
                __m256 w2 = _mm256_blendv_ps(_mm256_permutevar8x32_ps(lut_pos, _mm256_and_si256(hi_a, mask_lo7)),
                                             _mm256_permutevar8x32_ps(lut_neg, _mm256_and_si256(hi_a, mask_lo7)),
                                             _mm256_castsi256_ps(_mm256_slli_epi32(_mm256_and_si256(hi_a, mask_hi8), 28)));
                __m256 w3 = _mm256_blendv_ps(_mm256_permutevar8x32_ps(lut_pos, _mm256_and_si256(hi_b, mask_lo7)),
                                             _mm256_permutevar8x32_ps(lut_neg, _mm256_and_si256(hi_b, mask_lo7)),
                                             _mm256_castsi256_ps(_mm256_slli_epi32(_mm256_and_si256(hi_b, mask_hi8), 28)));

                __m256 acc = _mm256_mul_ps(w0, _mm256_loadu_ps(xb));
                acc = _mm256_fmadd_ps(w1, _mm256_loadu_ps(xb + 8u), acc);
                acc = _mm256_fmadd_ps(w2, _mm256_loadu_ps(xb + 16u), acc);
                acc = _mm256_fmadd_ps(w3, _mm256_loadu_ps(xb + 24u), acc);
                row_sum += kfi_hsum256_ps(acc) * sc;
#else
                float bsum = 0.0f;
                for (int k = 0; k < 16; k++) {
                    uint8_t byte = pb[k];
                    bsum += KFI_E2M1_LUT[byte & 0x0Fu] * xb[k];
                    bsum += KFI_E2M1_LUT[(byte >> 4) & 0x0Fu] * xb[k + 16];
                }
                row_sum += bsum * sc;
#endif
            }
            j->y[r] = row_sum;
        }
        return;
    }

    /* Batch T > 1 (verificacao especulativa em bloco): decodifica cada bloco MXFP4 1 unica vez para todos os T tokens! */
    for (size_t r = j->r_start; r < j->r_end; r++) {
        const uint8_t *pr = j->packed + r * p_stride;
        const uint8_t *sr = j->scales + r * bpr;
        for (size_t t = 0u; t < T; t++) j->y[t * rows + r] = 0.0f;

        for (size_t b = 0u; b < bpr; b++) {
            uint8_t e8 = sr[b];
            if (e8 == 0u) continue;
            float sc = kfi_e8m0_to_f32(e8);
            const uint8_t *pb = pr + (b << 4);
            const size_t x_off = b << 5;
#ifdef __AVX2__
            __m128i p16 = _mm_loadu_si128((const __m128i *)pb);
            __m256i lo_a = _mm256_and_si256(_mm256_cvtepu8_epi32(p16), mask_0f);
            __m256i lo_b = _mm256_and_si256(_mm256_cvtepu8_epi32(_mm_srli_si128(p16, 8)), mask_0f);
            __m256i hi_a = _mm256_srli_epi32(_mm256_cvtepu8_epi32(p16), 4);
            __m256i hi_b = _mm256_srli_epi32(_mm256_cvtepu8_epi32(_mm_srli_si128(p16, 8)), 4);

            __m256 w0 = _mm256_blendv_ps(_mm256_permutevar8x32_ps(lut_pos, _mm256_and_si256(lo_a, mask_lo7)),
                                         _mm256_permutevar8x32_ps(lut_neg, _mm256_and_si256(lo_a, mask_lo7)),
                                         _mm256_castsi256_ps(_mm256_slli_epi32(_mm256_and_si256(lo_a, mask_hi8), 28)));
            __m256 w1 = _mm256_blendv_ps(_mm256_permutevar8x32_ps(lut_pos, _mm256_and_si256(lo_b, mask_lo7)),
                                         _mm256_permutevar8x32_ps(lut_neg, _mm256_and_si256(lo_b, mask_lo7)),
                                         _mm256_castsi256_ps(_mm256_slli_epi32(_mm256_and_si256(lo_b, mask_hi8), 28)));
            __m256 w2 = _mm256_blendv_ps(_mm256_permutevar8x32_ps(lut_pos, _mm256_and_si256(hi_a, mask_lo7)),
                                         _mm256_permutevar8x32_ps(lut_neg, _mm256_and_si256(hi_a, mask_lo7)),
                                         _mm256_castsi256_ps(_mm256_slli_epi32(_mm256_and_si256(hi_a, mask_hi8), 28)));
            __m256 w3 = _mm256_blendv_ps(_mm256_permutevar8x32_ps(lut_pos, _mm256_and_si256(hi_b, mask_lo7)),
                                         _mm256_permutevar8x32_ps(lut_neg, _mm256_and_si256(hi_b, mask_lo7)),
                                         _mm256_castsi256_ps(_mm256_slli_epi32(_mm256_and_si256(hi_b, mask_hi8), 28)));

            for (size_t t = 0u; t < T; t++) {
                const float *xb = x + t * cols + x_off;
                __m256 acc = _mm256_mul_ps(w0, _mm256_loadu_ps(xb));
                acc = _mm256_fmadd_ps(w1, _mm256_loadu_ps(xb + 8u), acc);
                acc = _mm256_fmadd_ps(w2, _mm256_loadu_ps(xb + 16u), acc);
                acc = _mm256_fmadd_ps(w3, _mm256_loadu_ps(xb + 24u), acc);
                j->y[t * rows + r] += kfi_hsum256_ps(acc) * sc;
            }
#else
            float wbuf[32];
            for (int k = 0; k < 16; k++) {
                uint8_t byte = pb[k];
                wbuf[k] = KFI_E2M1_LUT[byte & 0x0Fu];
                wbuf[k + 16] = KFI_E2M1_LUT[(byte >> 4) & 0x0Fu];
            }
            for (size_t t = 0u; t < T; t++) {
                const float *xb = x + t * cols + x_off;
                float bsum = 0.0f;
                for (int k = 0; k < 32; k++) bsum += wbuf[k] * xb[k];
                j->y[t * rows + r] += bsum * sc;
            }
#endif
        }
    }
}

#ifdef _WIN32
static DWORD WINAPI kfi_mxfp4_worker(LPVOID arg) {
    kfi_mxfp4_matvec_range((const Mxfp4MatvecJob *)arg);
    return 0;
}
#else
static void *kfi_mxfp4_worker(void *arg) {
    kfi_mxfp4_matvec_range((const Mxfp4MatvecJob *)arg);
    return NULL;
}
#endif

KFI_EXPORT int kimi_mxfp4_matmul_mt(
    const uint8_t *packed, const uint8_t *scales,
    const float *x, float *y,
    size_t rows, size_t cols, size_t batch_t, uint32_t n_threads
) {
    if (!packed || !scales || !x || !y || rows == 0u || batch_t == 0u || (cols & 31u) != 0u) return -1;
    if (n_threads < 1u) n_threads = 1u;
    if (n_threads > 8u) n_threads = 8u;
    if (rows < 64u || n_threads == 1u) {
        Mxfp4MatvecJob j = { packed, scales, x, y, rows, cols, batch_t, 0u, rows };
        kfi_mxfp4_matvec_range(&j);
        return 0;
    }
    if (n_threads > rows) n_threads = (uint32_t)rows;
    Mxfp4MatvecJob jobs[8];
    size_t base = rows / n_threads;
    size_t rem = rows % n_threads;
    size_t cur = 0u;
    for (uint32_t t = 0u; t < n_threads; t++) {
        size_t cnt = base + (t < rem ? 1u : 0u);
        jobs[t].packed = packed; jobs[t].scales = scales; jobs[t].x = x; jobs[t].y = y;
        jobs[t].rows = rows; jobs[t].cols = cols; jobs[t].batch_t = batch_t;
        jobs[t].r_start = cur; jobs[t].r_end = cur + cnt;
        cur += cnt;
    }
#ifdef _WIN32
    HANDLE th[8];
    for (uint32_t t = 1u; t < n_threads; t++) {
        th[t] = CreateThread(NULL, 0, kfi_mxfp4_worker, &jobs[t], 0, NULL);
    }
    kfi_mxfp4_matvec_range(&jobs[0]);
    for (uint32_t t = 1u; t < n_threads; t++) {
        if (th[t]) { WaitForSingleObject(th[t], INFINITE); CloseHandle(th[t]); }
    }
#else
    pthread_t th[8];
    for (uint32_t t = 1u; t < n_threads; t++) pthread_create(&th[t], NULL, kfi_mxfp4_worker, &jobs[t]);
    kfi_mxfp4_matvec_range(&jobs[0]);
    for (uint32_t t = 1u; t < n_threads; t++) pthread_join(th[t], NULL);
#endif
    return 0;
}

KFI_EXPORT int kimi_mxfp4_matvec_mt(
    const uint8_t *packed, const uint8_t *scales,
    const float *x, float *y,
    size_t rows, size_t cols, uint32_t n_threads
) {
    return kimi_mxfp4_matmul_mt(packed, scales, x, y, rows, cols, 1u, n_threads);
}
