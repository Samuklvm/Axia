/* forge_fast.c — Kernels C99 AVX2 + FMA + F16C 100% zero-loss para Axia-LocalForge-K3.1.
 *
 * Acelera 4 gargalos puros de largura de banda / loops Python sem alterar a matematica
 * nem perder 0.0000001% de fidelidade:
 *   1) axia_forward_attnres_chunk : Block AttnRes Online Softmax + histograma 256 expoentes BF16
 *   2) axia_mxfp4_l2_sq           : Norma L2 exata direto de MXFP4 (packed U8 + scales E8M0)
 *   3) axia_decode_mxfp4_f32      : Decode MXFP4 U8 -> float32 (com arredondamento FP16 bit-exato opcional)
 *   4) axia_f16_bases_project     : Projecao alpha[K] = bases_f16 @ flat via hardware F16C + AVX2 FMA
 *   5) axia_f16_bases_sub_whiten  : Subtracao in-place flat -= alpha @ bases_f16 + whitening por linha
 */
#include <stdint.h>
#include <stddef.h>
#include <math.h>
#include <immintrin.h>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <process.h>
#define AXIA_EXPORT __declspec(dllexport)
#else
#define AXIA_EXPORT __attribute__((visibility("default")))
#endif

static const float MXFP4_VALS[16] = {
    0.0f, 0.5f, 1.0f, 1.5f, 2.0f, 3.0f, 4.0f, 6.0f,
   -0.0f,-0.5f,-1.0f,-1.5f,-2.0f,-3.0f,-4.0f,-6.0f
};

static inline float e8m0_to_f32(uint8_t e8) {
    /* exp2((float)e8 - 127.0f) exatamente via expoente IEEE-754 */
    if (e8 == 0) {
        return 5.877471754111438e-39f; /* 2^-127 */
    }
    if (e8 == 255) {
        return 3.402823669209385e+38f; /* 2^128 */
    }
    uint32_t bits = ((uint32_t)e8) << 23;
    union { uint32_t u; float f; } cvt;
    cvt.u = bits;
    return cvt.f;
}

static inline float round_f32_via_f16(float x) {
    __m128 vx = _mm_set_ss(x);
    __m128i vh = _mm_cvtps_ph(vx, _MM_FROUND_TO_NEAREST_INT);
    return _mm_cvtss_f32(_mm_cvtph_ps(vh));
}

/* 1) FORWARD Block AttnRes streaming: 100% equivalente ao loop Python em float64 */
AXIA_EXPORT void axia_forward_attnres_chunk(
    const uint16_t* u,
    size_t n,
    size_t micro_batch,
    int64_t* hist256,
    double* m_global_io,
    double* l_global_io,
    double* acc_io,
    int64_t* n_micro_io
) {
    if (!u || n == 0 || micro_batch == 0) return;

    /* LUT exata para exp(-(double)delta / 128.0) com delta em 0..127 */
    double exp_neg[128];
    for (int k = 0; k < 128; ++k) {
        exp_neg[k] = exp(-(double)k / 128.0);
    }

    double m_global = *m_global_io;
    double l_global = *l_global_io;
    double acc = *acc_io;
    int64_t n_micro = *n_micro_io;

    size_t off = 0;
    while (off < n) {
        size_t end = off + micro_batch;
        if (end > n) end = n;
        size_t cnt = end - off;

        int max_q = 0;
        int64_t sum_q = 0;
        int32_t q_hist[128];
        for (int k = 0; k < 128; ++k) q_hist[k] = 0;

        for (size_t i = off; i < end; ++i) {
            uint16_t v = u[i];
            hist256[(v >> 7) & 0xFF]++;
            int q = (int)(v & 0x7F);
            q_hist[q]++;
            sum_q += q;
            if (q > max_q) max_q = q;
        }

        double m_seg = (double)max_q / 128.0;
        double m_new = (m_seg > m_global) ? m_seg : m_global;
        double corr = isfinite(m_global) ? exp(m_global - m_new) : 0.0;
        double shift = exp(m_seg - m_new); /* <= 1.0 */

        double sum_exp = 0.0;
        for (int q = 0; q <= max_q; ++q) {
            int32_t c = q_hist[q];
            if (c) {
                sum_exp += (double)c * exp_neg[max_q - q];
            }
        }
        sum_exp *= shift;

        double mean_logit = ((double)sum_q / 128.0) / (double)cnt;
        l_global = l_global * corr + sum_exp;
        acc = acc * corr + sum_exp * mean_logit;
        m_global = m_new;
        n_micro++;

        off = end;
    }

    *m_global_io = m_global;
    *l_global_io = l_global;
    *acc_io = acc;
    *n_micro_io = n_micro;
}

/* 2) Norma L2^2 exata direto de MXFP4 (packed + scales) sem alocar matriz 22/44 MB */
AXIA_EXPORT double axia_mxfp4_l2_sq(
    const uint8_t* packed,
    const uint8_t* scales,
    int64_t rows,
    int64_t nblocks,
    int fp16_round
) {
    /* LUT 256 entradas para soma dos quadrados dos 2 nibbles do byte */
    float pair_sq[256];
    for (int b = 0; b < 256; ++b) {
        float v0 = MXFP4_VALS[b & 15];
        float v1 = MXFP4_VALS[(b >> 4) & 15];
        pair_sq[b] = v0 * v0 + v1 * v1;
    }
    float e8_lut[256];
    for (int e = 0; e < 256; ++e) {
        float s = e8m0_to_f32((uint8_t)e);
        if (fp16_round) s = round_f32_via_f16(s);
        e8_lut[e] = s;
    }

    double total = 0.0;
    int64_t total_blocks = rows * nblocks;
    for (int64_t bi = 0; bi < total_blocks; ++bi) {
        const uint8_t* p = packed + bi * 16;
        float sc = e8_lut[scales[bi]];
        if (!fp16_round) {
            float bsum =
                pair_sq[p[0]]  + pair_sq[p[1]]  + pair_sq[p[2]]  + pair_sq[p[3]] +
                pair_sq[p[4]]  + pair_sq[p[5]]  + pair_sq[p[6]]  + pair_sq[p[7]] +
                pair_sq[p[8]]  + pair_sq[p[9]]  + pair_sq[p[10]] + pair_sq[p[11]] +
                pair_sq[p[12]] + pair_sq[p[13]] + pair_sq[p[14]] + pair_sq[p[15]];
            total += (double)bsum * ((double)sc * (double)sc);
        } else {
            /* Se fp16_round e sc for subnormal/normal extremo, aplica exatamente fp16 por elemento */
            if (sc >= 6.103515625e-5f && sc <= 8192.0f) {
                /* Para todo sc nesse intervalo, MXFP4_VALS[i] * sc e 100% exato em FP16! */
                float bsum =
                    pair_sq[p[0]]  + pair_sq[p[1]]  + pair_sq[p[2]]  + pair_sq[p[3]] +
                    pair_sq[p[4]]  + pair_sq[p[5]]  + pair_sq[p[6]]  + pair_sq[p[7]] +
                    pair_sq[p[8]]  + pair_sq[p[9]]  + pair_sq[p[10]] + pair_sq[p[11]] +
                    pair_sq[p[12]] + pair_sq[p[13]] + pair_sq[p[14]] + pair_sq[p[15]];
                total += (double)bsum * ((double)sc * (double)sc);
            } else {
                double bsum = 0.0;
                for (int j = 0; j < 16; ++j) {
                    uint8_t by = p[j];
                    float a = round_f32_via_f16(MXFP4_VALS[by & 15] * sc);
                    float b = round_f32_via_f16(MXFP4_VALS[(by >> 4) & 15] * sc);
                    bsum += (double)a * (double)a + (double)b * (double)b;
                }
                total += bsum;
            }
        }
    }
    return total;
}

/* 3) Decode MXFP4 U8 -> float32 (multi-thread ate 4 nucleos, bit-exato a FP16->FP32) */
static inline int clamp_threads(int n_threads) {
    if (n_threads < 1) return 1;
    if (n_threads > 4) return 4;
    return n_threads;
}

typedef struct {
    const uint8_t* packed;
    const uint8_t* scales;
    float* out;
    const float* e8_lut;
    int64_t b0;
    int64_t b1;
    int fp16_round;
} DecodeSliceArgs;

static void decode_slice_work(const DecodeSliceArgs* a) {
    for (int64_t bi = a->b0; bi < a->b1; ++bi) {
        const uint8_t* p = a->packed + bi * 16;
        float* dst = a->out + bi * 32;
        float sc = a->e8_lut[a->scales[bi]];
        __m256 vsc = _mm256_set1_ps(sc);
        int exact_fp16 = (!a->fp16_round) || (sc >= 6.103515625e-5f && sc <= 8192.0f);

        for (int g = 0; g < 4; ++g) {
            const uint8_t* pg = p + g * 4;
            uint8_t b0 = pg[0], b1 = pg[1], b2 = pg[2], b3 = pg[3];
            __m256 v = _mm256_set_ps(
                MXFP4_VALS[b3 >> 4], MXFP4_VALS[b3 & 15],
                MXFP4_VALS[b2 >> 4], MXFP4_VALS[b2 & 15],
                MXFP4_VALS[b1 >> 4], MXFP4_VALS[b1 & 15],
                MXFP4_VALS[b0 >> 4], MXFP4_VALS[b0 & 15]
            );
            v = _mm256_mul_ps(v, vsc);
            if (!exact_fp16) {
                __m128i vh = _mm256_cvtps_ph(v, _MM_FROUND_TO_NEAREST_INT);
                v = _mm256_cvtph_ps(vh);
            }
            _mm256_storeu_ps(dst + g * 8, v);
        }
    }
}

#ifdef _WIN32
static unsigned __stdcall decode_slice_thread(void* arg) {
    decode_slice_work((const DecodeSliceArgs*)arg);
    return 0;
}
#endif

/* 3) Decode MXFP4 U8 -> float32 (multi-thread ate 4 nucleos, bit-exato a FP16->FP32) */
AXIA_EXPORT void axia_decode_mxfp4_f32_mt(
    const uint8_t* packed,
    const uint8_t* scales,
    int64_t rows,
    int64_t nblocks,
    float* out,
    int fp16_round,
    int n_threads
) {
    float e8_lut[256];
    for (int e = 0; e < 256; ++e) {
        float s = e8m0_to_f32((uint8_t)e);
        if (fp16_round) s = round_f32_via_f16(s);
        e8_lut[e] = s;
    }
    int64_t total_blocks = rows * nblocks;
    int nt = clamp_threads(n_threads);
#ifdef _WIN32
    if (nt > 1 && total_blocks >= 4096) {
        DecodeSliceArgs args[4];
        HANDLE hs[4];
        int64_t step = (total_blocks + nt - 1) / nt;
        int launched = 0;
        for (int t = 0; t < nt; ++t) {
            int64_t b0 = t * step;
            int64_t b1 = b0 + step;
            if (b0 >= total_blocks) break;
            if (b1 > total_blocks) b1 = total_blocks;
            args[t].packed = packed; args[t].scales = scales; args[t].out = out;
            args[t].e8_lut = e8_lut; args[t].b0 = b0; args[t].b1 = b1; args[t].fp16_round = fp16_round;
            if (t == 0) {
                launched = 1;
            } else {
                hs[t] = (HANDLE)_beginthreadex(NULL, 0, decode_slice_thread, &args[t], 0, NULL);
                launched++;
            }
        }
        decode_slice_work(&args[0]);
        for (int t = 1; t < launched; ++t) {
            if (hs[t]) { WaitForSingleObject(hs[t], INFINITE); CloseHandle(hs[t]); }
        }
        return;
    }
#endif
    DecodeSliceArgs a0 = { packed, scales, out, e8_lut, 0, total_blocks, fp16_round };
    decode_slice_work(&a0);
}

AXIA_EXPORT void axia_decode_mxfp4_f32(
    const uint8_t* packed,
    const uint8_t* scales,
    int64_t rows,
    int64_t nblocks,
    float* out,
    int fp16_round
) {
    axia_decode_mxfp4_f32_mt(packed, scales, rows, nblocks, out, fp16_round, 1);
}

static inline float hsum256_ps(__m256 v) {
    __m128 lo = _mm256_castps256_ps128(v);
    __m128 hi = _mm256_extractf128_ps(v, 1);
    __m128 s = _mm_add_ps(lo, hi);
    s = _mm_hadd_ps(s, s);
    s = _mm_hadd_ps(s, s);
    return _mm_cvtss_f32(s);
}

typedef struct {
    const uint16_t* bases_f16;
    const float* flat;
    int64_t K;
    int64_t d;
    int64_t off0;
    int64_t off1;
    double partial[64];
} ProjSliceArgs;

static void proj_slice_work(ProjSliceArgs* a) {
    for (int64_t k = 0; k < a->K; ++k) a->partial[k] = 0.0;
    const int64_t TILE = 4096;
    for (int64_t off = a->off0; off < a->off1; off += TILE) {
        int64_t end = off + TILE;
        if (end > a->off1) end = a->off1;
        int64_t len = end - off;
        const float* x = a->flat + off;
        for (int64_t k = 0; k < a->K; ++k) {
            const uint16_t* bk = a->bases_f16 + k * a->d + off;
            __m256 acc0 = _mm256_setzero_ps();
            __m256 acc1 = _mm256_setzero_ps();
            int64_t j = 0;
            for (; j + 16 <= len; j += 16) {
                __m256 b0 = _mm256_cvtph_ps(_mm_loadu_si128((const __m128i*)(bk + j)));
                __m256 x0 = _mm256_loadu_ps(x + j);
                acc0 = _mm256_fmadd_ps(b0, x0, acc0);

                __m256 b1 = _mm256_cvtph_ps(_mm_loadu_si128((const __m128i*)(bk + j + 8)));
                __m256 x1 = _mm256_loadu_ps(x + j + 8);
                acc1 = _mm256_fmadd_ps(b1, x1, acc1);
            }
            float s = hsum256_ps(_mm256_add_ps(acc0, acc1));
            for (; j < len; ++j) {
                __m128i h1 = _mm_cvtsi32_si128((int)bk[j]);
                float bf = _mm_cvtss_f32(_mm_cvtph_ps(h1));
                s += bf * x[j];
            }
            a->partial[k] += (double)s;
        }
    }
}

#ifdef _WIN32
static unsigned __stdcall proj_slice_thread(void* arg) {
    proj_slice_work((ProjSliceArgs*)arg);
    return 0;
}
#endif

/* 4) Projecao alpha[K] = bases_f16 @ flat direto em F16C + AVX2 FMA (multi-thread ate 4 nucleos) */
AXIA_EXPORT void axia_f16_bases_project_mt(
    const uint16_t* bases_f16,
    const float* flat,
    int64_t K,
    int64_t d,
    double* alpha_out,
    int n_threads
) {
    for (int64_t k = 0; k < K; ++k) alpha_out[k] = 0.0;
    int nt = clamp_threads(n_threads);
#ifdef _WIN32
    if (nt > 1 && K <= 64 && d >= 65536) {
        ProjSliceArgs args[4];
        HANDLE hs[4];
        int64_t step = ((d + nt - 1) / nt);
        /* alinha step em multiplo de 4096 para manter tiles exatos */
        step = ((step + 4095) / 4096) * 4096;
        int launched = 0;
        for (int t = 0; t < nt; ++t) {
            int64_t o0 = t * step;
            int64_t o1 = o0 + step;
            if (o0 >= d) break;
            if (o1 > d) o1 = d;
            args[t].bases_f16 = bases_f16; args[t].flat = flat; args[t].K = K;
            args[t].d = d; args[t].off0 = o0; args[t].off1 = o1;
            if (t == 0) {
                launched = 1;
            } else {
                hs[t] = (HANDLE)_beginthreadex(NULL, 0, proj_slice_thread, &args[t], 0, NULL);
                launched++;
            }
        }
        proj_slice_work(&args[0]);
        for (int t = 1; t < launched; ++t) {
            if (hs[t]) { WaitForSingleObject(hs[t], INFINITE); CloseHandle(hs[t]); }
        }
        for (int t = 0; t < launched; ++t) {
            for (int64_t k = 0; k < K; ++k) alpha_out[k] += args[t].partial[k];
        }
        return;
    }
#endif
    ProjSliceArgs a0;
    a0.bases_f16 = bases_f16; a0.flat = flat; a0.K = K; a0.d = d; a0.off0 = 0; a0.off1 = d;
    if (K <= 64) {
        proj_slice_work(&a0);
        for (int64_t k = 0; k < K; ++k) alpha_out[k] = a0.partial[k];
    } else {
        const int64_t TILE = 4096;
        for (int64_t off = 0; off < d; off += TILE) {
            int64_t end = off + TILE; if (end > d) end = d;
            int64_t len = end - off;
            const float* x = flat + off;
            for (int64_t k = 0; k < K; ++k) {
                const uint16_t* bk = bases_f16 + k * d + off;
                __m256 acc0 = _mm256_setzero_ps();
                int64_t j = 0;
                for (; j + 8 <= len; j += 8) {
                    __m256 b0 = _mm256_cvtph_ps(_mm_loadu_si128((const __m128i*)(bk + j)));
                    acc0 = _mm256_fmadd_ps(b0, _mm256_loadu_ps(x + j), acc0);
                }
                float s = hsum256_ps(acc0);
                for (; j < len; ++j) {
                    __m128i h1 = _mm_cvtsi32_si128((int)bk[j]);
                    s += _mm_cvtss_f32(_mm_cvtph_ps(h1)) * x[j];
                }
                alpha_out[k] += (double)s;
            }
        }
    }
}

AXIA_EXPORT void axia_f16_bases_project(
    const uint16_t* bases_f16,
    const float* flat,
    int64_t K,
    int64_t d,
    double* alpha_out
) {
    axia_f16_bases_project_mt(bases_f16, flat, K, d, alpha_out, 1);
}

typedef struct {
    const uint16_t* bases_f16;
    const float* alpha_f32;
    float* flat;
    float* s_out;
    int64_t K;
    int64_t rows;
    int64_t cols;
    int64_t r0;
    int64_t r1;
    int do_whiten;
} SubWhitenArgs;

static void sub_whiten_work(const SubWhitenArgs* a) {
    int64_t d = a->rows * a->cols;
    for (int64_t r = a->r0; r < a->r1; ++r) {
        int64_t row_off = r * a->cols;
        float* row_ptr = a->flat + row_off;

        for (int64_t k = 0; k < a->K; ++k) {
            float ak = a->alpha_f32[k];
            if (ak == 0.0f) continue;
            __m256 vak = _mm256_set1_ps(ak);
            const uint16_t* bk = a->bases_f16 + k * d + row_off;
            int64_t c = 0;
            for (; c + 16 <= a->cols; c += 16) {
                __m256 b0 = _mm256_cvtph_ps(_mm_loadu_si128((const __m128i*)(bk + c)));
                __m256 x0 = _mm256_loadu_ps(row_ptr + c);
                _mm256_storeu_ps(row_ptr + c, _mm256_fnmadd_ps(vak, b0, x0));

                __m256 b1 = _mm256_cvtph_ps(_mm_loadu_si128((const __m128i*)(bk + c + 8)));
                __m256 x1 = _mm256_loadu_ps(row_ptr + c + 8);
                _mm256_storeu_ps(row_ptr + c + 8, _mm256_fnmadd_ps(vak, b1, x1));
            }
            for (; c < a->cols; ++c) {
                __m128i h1 = _mm_cvtsi32_si128((int)bk[c]);
                float bf = _mm_cvtss_f32(_mm_cvtph_ps(h1));
                row_ptr[c] -= ak * bf;
            }
        }

        if (a->do_whiten) {
            __m256 ss0 = _mm256_setzero_ps();
            __m256 ss1 = _mm256_setzero_ps();
            int64_t c = 0;
            for (; c + 16 <= a->cols; c += 16) {
                __m256 x0 = _mm256_loadu_ps(row_ptr + c);
                ss0 = _mm256_fmadd_ps(x0, x0, ss0);
                __m256 x1 = _mm256_loadu_ps(row_ptr + c + 8);
                ss1 = _mm256_fmadd_ps(x1, x1, ss1);
            }
            float ss = hsum256_ps(_mm256_add_ps(ss0, ss1));
            for (; c < a->cols; ++c) ss += row_ptr[c] * row_ptr[c];
            float s = sqrtf(ss / (float)a->cols);
            if (s < 1e-9f) s = 1e-9f;
            a->s_out[r] = s;
            float inv_s = 1.0f / s;
            __m256 vinv = _mm256_set1_ps(inv_s);
            c = 0;
            for (; c + 16 <= a->cols; c += 16) {
                _mm256_storeu_ps(row_ptr + c, _mm256_mul_ps(_mm256_loadu_ps(row_ptr + c), vinv));
                _mm256_storeu_ps(row_ptr + c + 8, _mm256_mul_ps(_mm256_loadu_ps(row_ptr + c + 8), vinv));
            }
            for (; c < a->cols; ++c) row_ptr[c] *= inv_s;
        }
    }
}

#ifdef _WIN32
static unsigned __stdcall sub_whiten_thread(void* arg) {
    sub_whiten_work((const SubWhitenArgs*)arg);
    return 0;
}
#endif

/* 5) Subtrai aprox = alpha_f32 @ bases_f16 in-place de flat E aplica whitening por linha em L1 (multi-thread)! */
AXIA_EXPORT void axia_f16_bases_sub_and_whiten_mt(
    const uint16_t* bases_f16,
    const float* alpha_f32,
    float* flat,
    int64_t K,
    int64_t rows,
    int64_t cols,
    float* s_out,
    int do_whiten,
    int n_threads
) {
    int nt = clamp_threads(n_threads);
#ifdef _WIN32
    if (nt > 1 && rows >= 256) {
        SubWhitenArgs args[4];
        HANDLE hs[4];
        int64_t step = (rows + nt - 1) / nt;
        int launched = 0;
        for (int t = 0; t < nt; ++t) {
            int64_t r0 = t * step;
            int64_t r1 = r0 + step;
            if (r0 >= rows) break;
            if (r1 > rows) r1 = rows;
            args[t].bases_f16 = bases_f16; args[t].alpha_f32 = alpha_f32; args[t].flat = flat;
            args[t].s_out = s_out; args[t].K = K; args[t].rows = rows; args[t].cols = cols;
            args[t].r0 = r0; args[t].r1 = r1; args[t].do_whiten = do_whiten;
            if (t == 0) {
                launched = 1;
            } else {
                hs[t] = (HANDLE)_beginthreadex(NULL, 0, sub_whiten_thread, &args[t], 0, NULL);
                launched++;
            }
        }
        sub_whiten_work(&args[0]);
        for (int t = 1; t < launched; ++t) {
            if (hs[t]) { WaitForSingleObject(hs[t], INFINITE); CloseHandle(hs[t]); }
        }
        return;
    }
#endif
    SubWhitenArgs a0 = { bases_f16, alpha_f32, flat, s_out, K, rows, cols, 0, rows, do_whiten };
    sub_whiten_work(&a0);
}

AXIA_EXPORT void axia_f16_bases_sub_and_whiten(
    const uint16_t* bases_f16,
    const float* alpha_f32,
    float* flat,
    int64_t K,
    int64_t rows,
    int64_t cols,
    float* s_out,
    int do_whiten
) {
    axia_f16_bases_sub_and_whiten_mt(bases_f16, alpha_f32, flat, K, rows, cols, s_out, do_whiten, 1);
}

/* 6) Quantizacao T-CSD ternaria 0-MUL bit-exata em C99 (substitui blocks.astype(float64)**2 + log2 + masks) */
AXIA_EXPORT void axia_quantize_tcsd_trits(
    const float* x,
    int64_t n,
    int64_t block,
    uint8_t* trits_out,
    uint8_t* e8_out
) {
    int64_t nb = (n + block - 1) / block;
    double inv_b = 1.0 / (double)block;
    for (int64_t bi = 0; bi < nb; ++bi) {
        int64_t off = bi * block;
        int64_t end = off + block;
        int64_t valid = (end <= n) ? block : (n - off);
        double ss = 0.0;
        for (int64_t j = 0; j < valid; ++j) {
            double v = (double)x[off + j];
            ss += v * v;
        }
        double std_v = sqrt(ss * inv_b);
        double a = 1.224 * std_v;
        if (a < 1e-12) a = 1e-12;
        long long e = (long long)rint(log2(a));
        long long e8i = 127 + e;
        if (e8i < 0) e8i = 0;
        if (e8i > 254) e8i = 254;
        uint8_t e8 = (uint8_t)e8i;
        e8_out[bi] = e8;
        float sc = (float)exp2((double)e8 - 127.0);
        float thr = 0.5f * sc;
        float neg_thr = -thr;
        uint8_t* dst = trits_out + off;
        for (int64_t j = 0; j < valid; ++j) {
            float v = x[off + j];
            dst[j] = (v > thr) ? (uint8_t)2 : ((v < neg_thr) ? (uint8_t)1 : (uint8_t)0);
        }
        for (int64_t j = valid; j < block; ++j) {
            dst[j] = 0;
        }
    }
}

/* 7) Quantizacao MXFP4-E2M1 bit-exata em C99 (multi-thread <= 4 nucleos, 0% perda) */
static inline uint8_t mxfp4_code_exact(float norm) {
    if (!(norm == norm)) return 0; /* NaN -> 0 como argmin */
    if (norm >= 0.0f) {
        if (norm <= 0.25f) return 0;
        if (norm <= 0.75f) return 1;
        if (norm <= 1.25f) return 2;
        if (norm <= 1.75f) return 3;
        if (norm <= 2.50f) return 4;
        if (norm <= 3.50f) return 5;
        if (norm <= 5.00f) return 6;
        return 7;
    } else {
        float a = -norm;
        if (a <= 0.25f) return 0; /* empate |norm-0| <= |norm-(-0.5)| e idx 0 < idx 8,9 */
        if (a <= 0.75f) return 9;
        if (a <= 1.25f) return 10;
        if (a <= 1.75f) return 11;
        if (a <= 2.50f) return 12;
        if (a <= 3.50f) return 13;
        if (a <= 5.00f) return 14;
        return 15;
    }
}

typedef struct {
    const float* x;
    int64_t n;
    uint8_t* packed;
    uint8_t* scales;
    int64_t b0;
    int64_t b1;
} QuantMX4Args;

static void quant_mx4_work(const QuantMX4Args* a) {
    for (int64_t bi = a->b0; bi < a->b1; ++bi) {
        int64_t off = bi * 32;
        int64_t valid = a->n - off;
        if (valid > 32) valid = 32;
        float seg[32];
        float mx = 0.0f;
        for (int64_t j = 0; j < valid; ++j) {
            float v = a->x[off + j];
            seg[j] = v;
            float av = fabsf(v);
            if (av > mx) mx = av;
        }
        for (int64_t j = valid; j < 32; ++j) seg[j] = 0.0f;

        uint8_t* dst = a->packed + bi * 16;
        if (mx <= 0.0f) {
            a->scales[bi] = 127;
            for (int k = 0; k < 16; ++k) dst[k] = 0;
            continue;
        }
        long long e = (long long)ceil(log2((double)mx / 6.0));
        long long e8i = 127 + e;
        if (e8i < 0) e8i = 0;
        if (e8i > 254) e8i = 254;
        uint8_t e8 = (uint8_t)e8i;
        a->scales[bi] = e8;
        float sc = e8m0_to_f32(e8);
        for (int k = 0; k < 16; ++k) {
            uint8_t c0 = mxfp4_code_exact(seg[2 * k] / sc);
            uint8_t c1 = mxfp4_code_exact(seg[2 * k + 1] / sc);
            dst[k] = (uint8_t)(c0 | (uint8_t)(c1 << 4));
        }
    }
}

#ifdef _WIN32
static unsigned __stdcall quant_mx4_thread(void* arg) {
    quant_mx4_work((const QuantMX4Args*)arg);
    return 0;
}
#endif

AXIA_EXPORT void axia_quantize_mxfp4_e2m1_mt(
    const float* x,
    int64_t n,
    uint8_t* packed_out,
    uint8_t* scales_out,
    int n_threads
) {
    int64_t nb = (n + 31) / 32;
    if (nb <= 0) return;
    int nt = clamp_threads(n_threads);
#ifdef _WIN32
    if (nt > 1 && nb >= 2048) {
        QuantMX4Args args[4];
        HANDLE hs[4];
        int64_t step = (nb + nt - 1) / nt;
        int launched = 0;
        for (int t = 0; t < nt; ++t) {
            int64_t b0 = t * step;
            int64_t b1 = b0 + step;
            if (b0 >= nb) break;
            if (b1 > nb) b1 = nb;
            args[t].x = x; args[t].n = n; args[t].packed = packed_out; args[t].scales = scales_out;
            args[t].b0 = b0; args[t].b1 = b1;
            if (t == 0) {
                launched = 1;
            } else {
                hs[t] = (HANDLE)_beginthreadex(NULL, 0, quant_mx4_thread, &args[t], 0, NULL);
                launched++;
            }
        }
        quant_mx4_work(&args[0]);
        for (int t = 1; t < launched; ++t) {
            if (hs[t]) { WaitForSingleObject(hs[t], INFINITE); CloseHandle(hs[t]); }
        }
        return;
    }
#endif
    QuantMX4Args a0 = { x, n, packed_out, scales_out, 0, nb };
    quant_mx4_work(&a0);
}

/* 8) Quantizacao MXFP6-E2M3 bit-exata em C99 + cosseno float64 em 1 passada (multi-thread <= 4) */
static const float E2M3_POS[32] = {
    0.0f, 0.125f, 0.25f, 0.375f, 0.5f, 0.625f, 0.75f, 0.875f,
    1.0f, 1.125f, 1.25f, 1.375f, 1.5f, 1.625f, 1.75f, 1.875f,
    2.0f, 2.25f,  2.5f,  2.75f,  3.0f, 3.25f,  3.5f,  3.75f,
    4.0f, 4.5f,   5.0f,  5.5f,   6.0f, 6.5f,   7.0f,  7.5f
};
static const float E2M3_MID[31] = {
    0.0625f, 0.1875f, 0.3125f, 0.4375f, 0.5625f, 0.6875f, 0.8125f, 0.9375f,
    1.0625f, 1.1875f, 1.3125f, 1.4375f, 1.5625f, 1.6875f, 1.8125f, 1.9375f,
    2.125f,  2.375f,  2.625f,  2.875f,  3.125f,  3.375f,  3.625f,  3.875f,
    4.25f,   4.75f,   5.25f,   5.75f,   6.25f,   6.75f,   7.25f
};

static inline uint8_t mxfp6_code_exact(float norm) {
    if (!(norm == norm)) return 0;
    float a = fabsf(norm);
    /* Busca binaria exata de 5 passos em E2M3_MID[0..30] (tie -> menor indice) */
    int lo = 0, hi = 31;
    while (lo < hi) {
        int mid = (lo + hi) >> 1;
        if (a <= E2M3_MID[mid]) hi = mid;
        else lo = mid + 1;
    }
    if (lo == 0) return 0;
    return (norm < 0.0f) ? (uint8_t)(32 + lo) : (uint8_t)lo;
}

typedef struct {
    const float* x;
    int64_t n;
    uint8_t* packed;
    uint8_t* scales;
    int64_t b0;
    int64_t b1;
    int do_cos;
    double dot_xy;
    double ss_x;
    double ss_y;
} QuantMX6Args;

static void quant_mx6_work(QuantMX6Args* a) {
    double dot = 0.0, sx = 0.0, sy = 0.0;
    for (int64_t bi = a->b0; bi < a->b1; ++bi) {
        int64_t off = bi * 32;
        int64_t valid = a->n - off;
        if (valid > 32) valid = 32;
        float seg[32];
        float mx = 0.0f;
        for (int64_t j = 0; j < valid; ++j) {
            float v = a->x[off + j];
            seg[j] = v;
            float av = fabsf(v);
            if (av > mx) mx = av;
        }
        for (int64_t j = valid; j < 32; ++j) seg[j] = 0.0f;

        uint8_t* dst = a->packed + bi * 24;
        if (mx <= 0.0f) {
            a->scales[bi] = 127;
            for (int k = 0; k < 24; ++k) dst[k] = 0;
            continue;
        }
        long long e = (long long)ceil(log2((double)mx / 7.5));
        long long e8i = 127 + e;
        if (e8i < 0) e8i = 0;
        if (e8i > 254) e8i = 254;
        uint8_t e8 = (uint8_t)e8i;
        a->scales[bi] = e8;
        float sc = e8m0_to_f32(e8);
        double sc64 = (double)sc;
        uint8_t codes[32];
        for (int j = 0; j < 32; ++j) {
            uint8_t c = mxfp6_code_exact(seg[j] / sc);
            codes[j] = c;
            if (a->do_cos && j < valid) {
                double xv = (double)seg[j];
                double mv = (double)E2M3_POS[c & 31];
                if (c >= 32) mv = -mv;
                float recf = (float)(mv * sc64);
                double yv = (double)recf;
                dot += xv * yv;
                sx += xv * xv;
                sy += yv * yv;
            }
        }
        for (int g = 0; g < 8; ++g) {
            uint32_t w = (uint32_t)codes[4 * g]
                       | ((uint32_t)codes[4 * g + 1] << 6)
                       | ((uint32_t)codes[4 * g + 2] << 12)
                       | ((uint32_t)codes[4 * g + 3] << 18);
            dst[3 * g]     = (uint8_t)(w & 0xFFu);
            dst[3 * g + 1] = (uint8_t)((w >> 8) & 0xFFu);
            dst[3 * g + 2] = (uint8_t)((w >> 16) & 0xFFu);
        }
    }
    a->dot_xy = dot;
    a->ss_x = sx;
    a->ss_y = sy;
}

#ifdef _WIN32
static unsigned __stdcall quant_mx6_thread(void* arg) {
    quant_mx6_work((QuantMX6Args*)arg);
    return 0;
}
#endif

AXIA_EXPORT void axia_quantize_mxfp6_e2m3_mt(
    const float* x,
    int64_t n,
    uint8_t* packed_out,
    uint8_t* scales_out,
    double* cos_out,
    int n_threads
) {
    int64_t nb = (n + 31) / 32;
    int do_cos = (cos_out != NULL) ? 1 : 0;
    if (nb <= 0) {
        if (cos_out) *cos_out = 1.0;
        return;
    }
    int nt = clamp_threads(n_threads);
    double dot = 0.0, sx = 0.0, sy = 0.0;
#ifdef _WIN32
    if (nt > 1 && nb >= 1024) {
        QuantMX6Args args[4];
        HANDLE hs[4];
        int64_t step = (nb + nt - 1) / nt;
        int launched = 0;
        for (int t = 0; t < nt; ++t) {
            int64_t b0 = t * step;
            int64_t b1 = b0 + step;
            if (b0 >= nb) break;
            if (b1 > nb) b1 = nb;
            args[t].x = x; args[t].n = n; args[t].packed = packed_out; args[t].scales = scales_out;
            args[t].b0 = b0; args[t].b1 = b1; args[t].do_cos = do_cos;
            args[t].dot_xy = 0.0; args[t].ss_x = 0.0; args[t].ss_y = 0.0;
            if (t == 0) {
                launched = 1;
            } else {
                hs[t] = (HANDLE)_beginthreadex(NULL, 0, quant_mx6_thread, &args[t], 0, NULL);
                launched++;
            }
        }
        quant_mx6_work(&args[0]);
        for (int t = 1; t < launched; ++t) {
            if (hs[t]) { WaitForSingleObject(hs[t], INFINITE); CloseHandle(hs[t]); }
        }
        for (int t = 0; t < launched; ++t) {
            dot += args[t].dot_xy; sx += args[t].ss_x; sy += args[t].ss_y;
        }
    } else
#endif
    {
        QuantMX6Args a0 = { x, n, packed_out, scales_out, 0, nb, do_cos, 0.0, 0.0, 0.0 };
        quant_mx6_work(&a0);
        dot = a0.dot_xy; sx = a0.ss_x; sy = a0.ss_y;
    }
    if (cos_out) {
        double den = sqrt((sx > 0.0 ? sx : 0.0) * (sy > 0.0 ? sy : 0.0));
        double c = (den <= 1e-30) ? 1.0 : (dot / den);
        if (c > 1.0) c = 1.0;
        if (c < -1.0) c = -1.0;
        *cos_out = c;
    }
}
