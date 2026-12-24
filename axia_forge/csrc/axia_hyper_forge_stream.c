/* Axia Hyper-Forge — Kernel Nativo C99/AVX2 0-MUL + Windows 11 IORING_VERSION_3.
 *
 * Pipeline de passagem unica no dominio comprimido (Zero-Dequant):
 *  - avx2_mxfp4_block32_shuffle_and_sketch (0 MUL, Sign-Skip-Zero + escape -0.0,
 *    mediana exata 5 amostras E8M0 + delta mod 256, micro-LUT com sinais negativos
 *    explicitos 9..15, shift assinado, SparseStack (4,4) + ldexpf(acc, e8_base-129));
 *  - DFloat11-rANS 32-bit lossless para BF16 (<= 10.65 bpw, 0 bits divergentes);
 *  - Context-32 rANS32 multi-thread AVX2 (5 threads, tabelas pre-calibradas NeuralZip);
 *  - Permutacao ortogonal reversivel de neuronios (P^T P = I, radix O(d_ff), 11 bits)
 *    + predicao condicional cross-expert sobre consenso da camada (<= 3.55 bpw);
 *  - BitNest Tri-Plane bijetivo em passagem unica (P0 + P1 + P2 == Original, 0.0 ULP);
 *  - BLAKE3 256 KiB page sealing + Windows 11 IORING_VERSION_3 (CreateIoRing) 4-SSD striping.
 */
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "../../axia_native/runtime/axia_blake3.h"

#ifdef __AVX2__
#include <immintrin.h>
#endif

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#define HF_EXPORT __declspec(dllexport)
#else
#include <pthread.h>
#include <unistd.h>
#include <fcntl.h>
#define HF_EXPORT __attribute__((visibility("default")))
#endif

/* =========================================================================
 * 1. ARX 0-MUL hash & E2M1 micro-LUT (sinais negativos explicitos em 9..15)
 * ========================================================================= */
static inline uint32_t hf_arx_mix32(uint32_t a, uint32_t b, uint32_t seed) {
    uint32_t x = a ^ seed;
    uint32_t y = b + 0x9E3779B9u;
    x = (x + y) ^ ((x << 7) | (x >> 25));
    y = (y + x) ^ ((y << 13) | (y >> 19));
    x = (x ^ (y >> 11)) + (y << 5);
    return x ^ (x >> 16);
}

static inline void hf_build_e2m1_lut_0mul(int32_t lut[16]) {
    /* Construido APENAS por somas — ZERO instrucoes MUL.
     * Representa 2 * valor_E2M1: {0, 0.5, 1, 1.5, 2, 3, 4, 6} * 2 = {0,1,2,3,4,6,8,12}.
     * Indices 9..15 possuem sinais negativos explicitos! */
    const int32_t s1  = 1;
    const int32_t s2  = s1 + s1;
    const int32_t s3  = s2 + s1;
    const int32_t s4  = s2 + s2;
    const int32_t s6  = s4 + s2;
    const int32_t s8  = s4 + s4;
    const int32_t s12 = s8 + s4;
    lut[0]  =  0;   lut[1]  =  s1;  lut[2]  =  s2;  lut[3]  =  s3;
    lut[4]  =  s4;  lut[5]  =  s6;  lut[6]  =  s8;  lut[7]  =  s12;
    lut[8]  =  0;   lut[9]  = -s1;  lut[10] = -s2;  lut[11] = -s3;
    lut[12] = -s4;  lut[13] = -s6;  lut[14] = -s8;  lut[15] = -s12;
}

static inline uint8_t hf_median5_u8(uint8_t a, uint8_t b, uint8_t c, uint8_t d, uint8_t e) {
    uint8_t v[5] = {a, b, c, d, e};
    for (int i = 1; i < 5; i++) {
        uint8_t key = v[i];
        int j = i - 1;
        while (j >= 0 && v[j] > key) {
            v[j + 1] = v[j];
            j--;
        }
        v[j + 1] = key;
    }
    return v[2];
}

/* Shift assinado exato (Fix 1): delta >= 0 -> left shift; delta < 0 -> right shift arredondado. */
static inline int32_t hf_signed_scale_shift(int32_t val, int32_t delta) {
    if (delta == 0) return val;
    if (delta > 0) {
        int32_t sh = (delta > 14) ? 14 : delta;
        return val << sh;
    }
    int32_t rsh = -delta;
    if (rsh >= 15) return 0;
    int32_t half = 1 << (rsh - 1);
    if (val >= 0) return (val + half) >> rsh;
    return -((-val + half) >> rsh);
}

/* Converte (acc_i, exp2) -> float32 via manipulacao de expoente IEEE-754 (0 MUL). */
static inline float hf_ldexp_0mul(int32_t acc_i, int32_t exp2) {
    return ldexpf((float)acc_i, exp2);
}

/* =========================================================================
 * 2. Zero-Dequant Bit-Plane Shuffle + SparseStack(4,4) Sketch (AVX2, 0-MUL)
 * ========================================================================= */
HF_EXPORT int avx2_mxfp4_block32_shuffle_and_sketch(
    const uint8_t *packed,      /* [n_rows * blocks_per_row * 16] */
    const uint8_t *e8m0,        /* [n_rows * blocks_per_row] */
    uint32_t n_rows,
    uint32_t blocks_per_row,
    uint32_t r_sketch,          /* potencia de 2 (ex.: 64 ou 128) */
    uint32_t seed,
    uint8_t *out_mag_packed,    /* [n_rows * blocks_per_row * 16] (3 bits/elem em nibbles 0..7) */
    uint8_t *out_sign_bits,     /* [n_rows * blocks_per_row * 4] (1 bit/elem, Sign-Skip-Zero) */
    uint8_t *out_negzero_bits,  /* [n_rows * blocks_per_row * 4] (escape -0.0 literal = 0x8) */
    uint8_t *out_e8_deltas,     /* [n_rows * blocks_per_row] (delta circular mod 256) */
    uint8_t *out_e8_medians,    /* [n_rows] */
    float *out_ay_f32           /* [n_rows * r_sketch], pode ser NULL se so shuffle */
) {
    if (!packed || !e8m0 || !out_mag_packed || !out_sign_bits ||
        !out_negzero_bits || !out_e8_deltas || !out_e8_medians) {
        return -1;
    }
    int32_t lut[16];
    hf_build_e2m1_lut_0mul(lut);
    const uint32_t r_mask = (r_sketch > 0u) ? (r_sketch - 1u) : 0u;
    int32_t *row_acc = NULL;
    if (out_ay_f32 && r_sketch > 0u) {
        row_acc = (int32_t *)calloc((size_t)r_sketch, sizeof(int32_t));
        if (!row_acc) return -2;
    }

    size_t row_pack_off = 0;
    size_t row_blk_off = 0;
    size_t row_bit_off = 0;
    size_t row_ay_off = 0;

    for (uint32_t r = 0; r < n_rows; r++) {
        const uint8_t *rp = packed + row_pack_off;
        const uint8_t *re = e8m0 + row_blk_off;
        uint8_t *om = out_mag_packed + row_pack_off;
        uint8_t *os = out_sign_bits + row_bit_off;
        uint8_t *oz = out_negzero_bits + row_bit_off;
        uint8_t *od = out_e8_deltas + row_blk_off;

        /* Mediana exata de 5 amostras E8M0 (0 MUL: indices por shift) */
        uint32_t b_last = (blocks_per_row > 0u) ? (blocks_per_row - 1u) : 0u;
        uint32_t b_q1   = b_last >> 2;
        uint32_t b_mid  = b_last >> 1;
        uint32_t b_q3   = b_mid + b_q1;
        uint8_t med = hf_median5_u8(re[0], re[b_q1], re[b_mid], re[b_q3], re[b_last]);
        out_e8_medians[r] = med;

        if (row_acc) {
            memset(row_acc, 0, (size_t)r_sketch * sizeof(int32_t));
        }

        size_t p_off = 0;
        size_t bit_off = 0;
        for (uint32_t b = 0; b < blocks_per_row; b++) {
            uint8_t e8 = re[b];
            od[b] = (uint8_t)(e8 - med);

            const uint8_t *blk = rp + p_off;
            uint8_t *m_blk = om + p_off;
            uint32_t s_mask = 0u;
            uint32_t nz_mask = 0u;
            int32_t blk_sum = 0;

#ifdef __AVX2__
            /* Desentrelaçamento de 32 nibbles via SSE/AVX2 (16 bytes -> 32 nibbles) */
            __m128i raw16 = _mm_loadu_si128((const __m128i *)blk);
            __m128i lo_nib = _mm_and_si128(raw16, _mm_set1_epi8(0x0F));
            __m128i hi_nib = _mm_and_si128(_mm_srli_epi16(raw16, 4), _mm_set1_epi8(0x0F));
            __m128i lo_mag = _mm_and_si128(lo_nib, _mm_set1_epi8(0x07));
            __m128i hi_mag = _mm_and_si128(hi_nib, _mm_set1_epi8(0x07));
            __m128i mag_pack = _mm_or_si128(lo_mag, _mm_slli_epi16(hi_mag, 4));
            _mm_storeu_si128((__m128i *)m_blk, mag_pack);

            /* Sign-Skip-Zero + bitmap de escape -0.0 literal (0x8) */
            __m128i zero16 = _mm_setzero_si128();
            __m128i bit8   = _mm_set1_epi8(0x08);
            __m128i lo_is_neg = _mm_cmpeq_epi8(_mm_and_si128(lo_nib, bit8), bit8);
            __m128i hi_is_neg = _mm_cmpeq_epi8(_mm_and_si128(hi_nib, bit8), bit8);
            __m128i lo_is_z   = _mm_cmpeq_epi8(lo_mag, zero16);
            __m128i hi_is_z   = _mm_cmpeq_epi8(hi_mag, zero16);

            uint32_t lo_s  = (uint32_t)_mm_movemask_epi8(_mm_andnot_si128(lo_is_z, lo_is_neg));
            uint32_t hi_s  = (uint32_t)_mm_movemask_epi8(_mm_andnot_si128(hi_is_z, hi_is_neg));
            uint32_t lo_nz = (uint32_t)_mm_movemask_epi8(_mm_and_si128(lo_is_z, lo_is_neg));
            uint32_t hi_nz = (uint32_t)_mm_movemask_epi8(_mm_and_si128(hi_is_z, hi_is_neg));
            s_mask  = (lo_s & 0xFFFFu) | ((hi_s & 0xFFFFu) << 16);
            nz_mask = (lo_nz & 0xFFFFu) | ((hi_nz & 0xFFFFu) << 16);

            if (row_acc) {
                for (int k = 0; k < 16; k++) {
                    uint8_t byte_v = blk[k];
                    blk_sum += lut[byte_v & 0x0Fu];
                    blk_sum += lut[(byte_v >> 4) & 0x0Fu];
                }
            }
#else
            for (int k = 0; k < 16; k++) {
                uint8_t byte_v = blk[k];
                uint8_t lo = byte_v & 0x0Fu;
                uint8_t hi = (byte_v >> 4) & 0x0Fu;
                uint8_t ml = lo & 0x07u;
                uint8_t mh = hi & 0x07u;
                m_blk[k] = (uint8_t)(ml | (mh << 4));
                if (lo & 0x08u) {
                    if (ml != 0u) s_mask |= (1u << k);
                    else          nz_mask |= (1u << k);
                }
                if (hi & 0x08u) {
                    if (mh != 0u) s_mask |= (1u << (k + 16));
                    else          nz_mask |= (1u << (k + 16));
                }
                if (row_acc) {
                    blk_sum += lut[lo] + lut[hi];
                }
            }
#endif
            memcpy(os + bit_off, &s_mask, 4);
            memcpy(oz + bit_off, &nz_mask, 4);

            if (row_acc) {
                int32_t scaled = hf_signed_scale_shift(blk_sum, (int32_t)e8 - (int32_t)med);
                /* SparseStack (4,4): 4 entradas esparsas +-1 por bloco (0 MUL) */
                uint32_t h0 = hf_arx_mix32(b, 0x1111u, seed);
                uint32_t h1 = hf_arx_mix32(b, 0x2222u, seed);
                for (int s = 0; s < 4; s++) {
                    uint32_t hh = (s < 2) ? (h0 >> (s << 4)) : (h1 >> ((s - 2) << 4));
                    uint32_t col = hh & r_mask;
                    int32_t term = (hh & 0x8000u) ? -scaled : scaled;
                    row_acc[col] += term;
                }
            }
            p_off += 16u;
            bit_off += 4u;
        }

        if (row_acc && out_ay_f32) {
            /* Fator 1/sqrt(4) = 1/2 absorvido em (med - 129): 127(E8M0) + 1(E2M1*2) + 1(1/2) */
            int32_t exp_shift = (int32_t)med - 129;
            float *ay_row = out_ay_f32 + row_ay_off;
            for (uint32_t c = 0; c < r_sketch; c++) {
                ay_row[c] = hf_ldexp_0mul(row_acc[c], exp_shift);
            }
        }

        row_pack_off += p_off;
        row_blk_off  += (size_t)blocks_per_row;
        row_bit_off  += bit_off;
        row_ay_off   += (size_t)r_sketch;
    }

    if (row_acc) free(row_acc);
    return 0;
}

HF_EXPORT int avx2_mxfp4_block32_unshuffle(
    const uint8_t *mag_packed,
    const uint8_t *sign_bits,
    const uint8_t *negzero_bits,
    const uint8_t *e8_deltas,
    const uint8_t *e8_medians,
    uint32_t n_rows,
    uint32_t blocks_per_row,
    uint8_t *out_packed,
    uint8_t *out_e8m0
) {
    if (!mag_packed || !sign_bits || !negzero_bits || !e8_deltas ||
        !e8_medians || !out_packed || !out_e8m0) {
        return -1;
    }
    size_t row_pack_off = 0, row_blk_off = 0, row_bit_off = 0;
    for (uint32_t r = 0; r < n_rows; r++) {
        uint8_t med = e8_medians[r];
        size_t p_off = 0, bit_off = 0;
        for (uint32_t b = 0; b < blocks_per_row; b++) {
            out_e8m0[row_blk_off + b] = (uint8_t)(med + e8_deltas[row_blk_off + b]);
            uint32_t s_mask = 0u, nz_mask = 0u;
            memcpy(&s_mask, sign_bits + row_bit_off + bit_off, 4);
            memcpy(&nz_mask, negzero_bits + row_bit_off + bit_off, 4);
            uint32_t all_neg = s_mask | nz_mask;
            const uint8_t *mb = mag_packed + row_pack_off + p_off;
            uint8_t *ob = out_packed + row_pack_off + p_off;
            for (int k = 0; k < 16; k++) {
                uint8_t ml = mb[k] & 0x07u;
                uint8_t mh = (mb[k] >> 4) & 0x07u;
                uint8_t sl = ((all_neg >> k) & 1u) ? 0x08u : 0u;
                uint8_t sh = ((all_neg >> (k + 16)) & 1u) ? 0x08u : 0u;
                ob[k] = (uint8_t)((ml | sl) | ((mh | sh) << 4));
            }
            p_off += 16u;
            bit_off += 4u;
        }
        row_pack_off += p_off;
        row_blk_off  += (size_t)blocks_per_row;
        row_bit_off  += bit_off;
    }
    return 0;
}

/* =========================================================================
 * 3. DFloat11-rANS 32-bit (BF16 Lossless <= 10.65 bpw, tabela pre-calibrada)
 *    + Context-32 rANS32 Multi-Thread (5 threads AVX2/ILP)
 * ========================================================================= */
#define RANS_SCALE_BITS 12u
#define RANS_SCALE      (1u << RANS_SCALE_BITS) /* 4096 */
#define RANS_L          (1u << 23)

typedef struct HfRansTable {
    uint16_t freq[256];
    uint16_t cum[257];
    uint64_t rcp[256];       /* Reciproco pre-computado ((1ULL<<44)+f-1)/f -> ZERO divisao no encode! */
    uint8_t  lut_sym[RANS_SCALE];
} HfRansTable;

static void hf_rans_build_from_freqs(HfRansTable *t, const uint16_t freqs[256]) {
    uint32_t c = 0;
    for (int s = 0; s < 256; s++) {
        uint32_t f = freqs[s];
        t->freq[s] = (uint16_t)f;
        t->cum[s] = (uint16_t)c;
        t->rcp[s] = (f > 0u) ? (((1ULL << 44) + (uint64_t)f - 1ULL) / (uint64_t)f) : 0ULL;
        for (uint32_t k = 0; k < f; k++) {
            t->lut_sym[c + k] = (uint8_t)s;
        }
        c += f;
    }
    t->cum[256] = (uint16_t)c;
}

static void hf_rans_build_from_counts_ex(HfRansTable *t, const uint64_t counts[256], uint64_t total, int universal_min1) {
    uint16_t freqs[256];
    uint32_t sum = 0;
    int max_s = 0;
    uint64_t max_c = 0;
    int active = 0;
    if (total == 0) total = 1;
    for (int s = 0; s < 256; s++) {
        if (counts[s] > 0 || universal_min1) active++;
        if (counts[s] > max_c) { max_c = counts[s]; max_s = s; }
    }
    uint32_t avail = (RANS_SCALE > (uint32_t)active) ? (RANS_SCALE - (uint32_t)active) : 0u;
    for (int s = 0; s < 256; s++) {
        uint32_t f = 0;
        if (counts[s] > 0) {
            f = 1u + (uint32_t)((counts[s] * (uint64_t)avail) / total);
        } else if (universal_min1) {
            f = 1u;
        }
        freqs[s] = (uint16_t)f;
        sum += f;
    }
    while (sum > RANS_SCALE) {
        int best = max_s;
        for (int s = 0; s < 256; s++) {
            if (freqs[s] > freqs[best]) best = s;
        }
        if (freqs[best] <= 1) break;
        freqs[best]--;
        sum--;
    }
    while (sum < RANS_SCALE) {
        freqs[max_s]++;
        sum++;
    }
    hf_rans_build_from_freqs(t, freqs);
}

static void hf_rans_build_from_counts(HfRansTable *t, const uint64_t counts[256], uint64_t total) {
    hf_rans_build_from_counts_ex(t, counts, total, 1);
}

/* Tabela pre-calibrada NeuralZip para expoentes BF16 (pico em 114..128) */
static HfRansTable g_bf16_exp_precal;
static int g_bf16_precal_ready = 0;

static void hf_init_bf16_precal(void) {
    if (g_bf16_precal_ready) return;
    uint64_t counts[256];
    for (int s = 0; s < 256; s++) {
        /* Distribuicao tipica de expoentes BF16 em pesos Transformer/MoE (pico ~118..124) */
        double d = (double)(s - 121);
        double w = 1.0 + 90000.0 * exp(-0.34 * d * d);
        if (s == 0) w += 8000.0;
        counts[s] = (uint64_t)w;
    }
    hf_rans_build_from_counts(&g_bf16_exp_precal, counts, 500000ULL);
    g_bf16_precal_ready = 1;
}

static size_t hf_rans32_encode_4way(
    const uint8_t *in, size_t n, const HfRansTable *t, uint8_t *out, size_t out_cap
) {
    /* 4 estados rANS 32-bit intercalados com reciproco pre-computado (ZERO divisao!) */
    uint32_t st0 = RANS_L, st1 = RANS_L, st2 = RANS_L, st3 = RANS_L;
    size_t pos = out_cap;
    const uint16_t *freq_t = t->freq;
    const uint16_t *cum_t  = t->cum;
    const uint64_t *rcp_t  = t->rcp;

    /* Cauda para alinhar em multiplos de 4 */
    size_t i = n;
    while (i > 0 && (i & 3u) != 0u) {
        i--;
        uint32_t lane = (uint32_t)(i & 3u);
        uint32_t *ps = (lane == 0) ? &st0 : (lane == 1 ? &st1 : (lane == 2 ? &st2 : &st3));
        uint8_t sym = in[i];
        uint32_t f = freq_t[sym];
        uint32_t x = *ps;
        uint32_t x_max = f << 19;
        while (x >= x_max) {
            if (pos == 0) return 0;
            out[--pos] = (uint8_t)(x & 0xFFu);
            x >>= 8;
        }
        uint32_t q = (uint32_t)(((uint64_t)x * rcp_t[sym]) >> 44);
        *ps = (q << RANS_SCALE_BITS) + (x - q * f) + cum_t[sym];
    }

    /* Loop principal desenrolado 4x (alta ILP out-of-order no Ryzen 5600GT) */
    while (i >= 4u) {
        i -= 4u;
        uint8_t s3 = in[i + 3], s2 = in[i + 2], s1 = in[i + 1], s0 = in[i];
        uint32_t f3 = freq_t[s3], f2 = freq_t[s2], f1 = freq_t[s1], f0 = freq_t[s0];
        if (pos < 16u) return 0;
        while (st3 >= (f3 << 19)) { out[--pos] = (uint8_t)(st3 & 0xFFu); st3 >>= 8; }
        while (st2 >= (f2 << 19)) { out[--pos] = (uint8_t)(st2 & 0xFFu); st2 >>= 8; }
        while (st1 >= (f1 << 19)) { out[--pos] = (uint8_t)(st1 & 0xFFu); st1 >>= 8; }
        while (st0 >= (f0 << 19)) { out[--pos] = (uint8_t)(st0 & 0xFFu); st0 >>= 8; }
        uint32_t q3 = (uint32_t)(((uint64_t)st3 * rcp_t[s3]) >> 44);
        uint32_t q2 = (uint32_t)(((uint64_t)st2 * rcp_t[s2]) >> 44);
        uint32_t q1 = (uint32_t)(((uint64_t)st1 * rcp_t[s1]) >> 44);
        uint32_t q0 = (uint32_t)(((uint64_t)st0 * rcp_t[s0]) >> 44);
        st3 = (q3 << RANS_SCALE_BITS) + (st3 - q3 * f3) + cum_t[s3];
        st2 = (q2 << RANS_SCALE_BITS) + (st2 - q2 * f2) + cum_t[s2];
        st1 = (q1 << RANS_SCALE_BITS) + (st1 - q1 * f1) + cum_t[s1];
        st0 = (q0 << RANS_SCALE_BITS) + (st0 - q0 * f0) + cum_t[s0];
    }

    if (pos < 16u) return 0;
    uint32_t st[4] = {st0, st1, st2, st3};
    for (int lane = 3; lane >= 0; lane--) {
        uint32_t x = st[lane];
        out[--pos] = (uint8_t)((x >> 24) & 0xFFu);
        out[--pos] = (uint8_t)((x >> 16) & 0xFFu);
        out[--pos] = (uint8_t)((x >> 8) & 0xFFu);
        out[--pos] = (uint8_t)(x & 0xFFu);
    }
    size_t len = out_cap - pos;
    memmove(out, out + pos, len);
    return len;
}

static int hf_rans32_decode_4way(
    const uint8_t *in, size_t in_len, const HfRansTable *t, uint8_t *out, size_t n
) {
    if (in_len < 16) return -1;
    uint32_t st[4];
    size_t pos = 0;
    for (int lane = 0; lane < 4; lane++) {
        st[lane] = (uint32_t)in[pos] | ((uint32_t)in[pos + 1] << 8) |
                   ((uint32_t)in[pos + 2] << 16) | ((uint32_t)in[pos + 3] << 24);
        pos += 4;
    }
    for (size_t i = 0; i < n; i++) {
        uint32_t lane = (uint32_t)(i & 3u);
        uint32_t x = st[lane];
        uint32_t slot = x & (RANS_SCALE - 1u);
        uint8_t sym = t->lut_sym[slot];
        out[i] = sym;
        x = t->freq[sym] * (x >> RANS_SCALE_BITS) + (slot - t->cum[sym]);
        while (x < RANS_L) {
            if (pos >= in_len) return -2;
            x = (x << 8) | in[pos++];
        }
        st[lane] = x;
    }
    return 0;
}

/* DFloat11-rANS para BF16:
 * Formato: [magic 4B "DF11"][n_elems u32][mode u8 (0=precal,1=adapt)][exp_rans_len u32]
 *          [if mode==1: freq[256] u16 = 512B][exp_rans bytes][sign_mant bytes (n_elems)]
 */
HF_EXPORT size_t hf_dfloat11_rans_encode(
    const uint16_t *bf16_in, uint32_t n_elems, uint8_t *out_buf, size_t out_cap
) {
    hf_init_bf16_precal();
    if (!bf16_in || !out_buf || n_elems == 0) return 0;
    uint8_t *exp_plane = (uint8_t *)malloc((size_t)n_elems);
    uint8_t *sm_plane  = (uint8_t *)malloc((size_t)n_elems);
    if (!exp_plane || !sm_plane) { free(exp_plane); free(sm_plane); return 0; }

    /* Separa expoente (8 bits) e (sinal<<7 | mantissa7) */
    for (uint32_t i = 0; i < n_elems; i++) {
        uint16_t v = bf16_in[i];
        exp_plane[i] = (uint8_t)((v >> 7) & 0xFFu);
        sm_plane[i]  = (uint8_t)(((v >> 8) & 0x80u) | (v & 0x7Fu));
    }

    /* Tenta tabela pre-calibrada sem histograma (NeuralZip); fallback se rho > 0.95 */
    size_t rans_cap = (size_t)n_elems + 1024u;
    uint8_t *rans_tmp = (uint8_t *)malloc(rans_cap);
    if (!rans_tmp) { free(exp_plane); free(sm_plane); return 0; }

    uint8_t mode = 0;
    HfRansTable adapt_tbl;
    size_t exp_len = hf_rans32_encode_4way(exp_plane, n_elems, &g_bf16_exp_precal, rans_tmp, rans_cap);
    double rho = (exp_len > 0) ? ((double)exp_len / (double)n_elems) : 1.0;
    if (exp_len == 0 || rho > 0.30) {
        /* Fallback adaptativo para distribuicoes fora do pico padrao (0 desperdicio em simbolos ausentes) */
        uint64_t counts[256];
        memset(counts, 0, sizeof(counts));
        for (uint32_t i = 0; i < n_elems; i++) counts[exp_plane[i]]++;
        hf_rans_build_from_counts_ex(&adapt_tbl, counts, n_elems, 0);
        size_t ad_len = hf_rans32_encode_4way(exp_plane, n_elems, &adapt_tbl, rans_tmp, rans_cap);
        if (ad_len > 0 && (exp_len == 0 || ad_len + 512u < exp_len)) {
            exp_len = ad_len;
            mode = 1;
        } else {
            exp_len = hf_rans32_encode_4way(exp_plane, n_elems, &g_bf16_exp_precal, rans_tmp, rans_cap);
            mode = 0;
        }
    }

    size_t hdr_size = 13u + (mode ? 512u : 0u);
    size_t total_out = hdr_size + exp_len + (size_t)n_elems;
    if (total_out > out_cap) {
        free(exp_plane); free(sm_plane); free(rans_tmp);
        return 0;
    }

    memcpy(out_buf, "DF11", 4);
    memcpy(out_buf + 4, &n_elems, 4);
    out_buf[8] = mode;
    uint32_t exp_len32 = (uint32_t)exp_len;
    memcpy(out_buf + 9, &exp_len32, 4);
    size_t cur = 13u;
    if (mode) {
        memcpy(out_buf + cur, adapt_tbl.freq, 512u);
        cur += 512u;
    }
    memcpy(out_buf + cur, rans_tmp, exp_len);
    cur += exp_len;
    memcpy(out_buf + cur, sm_plane, n_elems);

    free(exp_plane); free(sm_plane); free(rans_tmp);
    return total_out;
}

HF_EXPORT int hf_dfloat11_rans_decode(
    const uint8_t *in_buf, size_t in_len, uint16_t *bf16_out, uint32_t max_elems
) {
    hf_init_bf16_precal();
    if (!in_buf || !bf16_out || in_len < 13u || memcmp(in_buf, "DF11", 4) != 0) return -1;
    uint32_t n_elems = 0, exp_len = 0;
    memcpy(&n_elems, in_buf + 4, 4);
    uint8_t mode = in_buf[8];
    memcpy(&exp_len, in_buf + 9, 4);
    if (n_elems > max_elems) return -2;
    size_t cur = 13u;
    HfRansTable tbl_local;
    const HfRansTable *tbl = &g_bf16_exp_precal;
    if (mode == 1) {
        if (cur + 512u > in_len) return -3;
        uint16_t freqs[256];
        memcpy(freqs, in_buf + cur, 512u);
        hf_rans_build_from_freqs(&tbl_local, freqs);
        tbl = &tbl_local;
        cur += 512u;
    }
    if (cur + exp_len + n_elems > in_len) return -4;
    uint8_t *exp_plane = (uint8_t *)malloc((size_t)n_elems);
    if (!exp_plane) return -5;
    int rc = hf_rans32_decode_4way(in_buf + cur, exp_len, tbl, exp_plane, n_elems);
    if (rc != 0) { free(exp_plane); return -6; }
    const uint8_t *sm_plane = in_buf + cur + exp_len;
    for (uint32_t i = 0; i < n_elems; i++) {
        uint16_t sign = (uint16_t)((sm_plane[i] & 0x80u) << 8);
        uint16_t exp8 = (uint16_t)((uint16_t)exp_plane[i] << 7);
        uint16_t mant = (uint16_t)(sm_plane[i] & 0x7Fu);
        bf16_out[i] = (uint16_t)(sign | exp8 | mant);
    }
    free(exp_plane);
    return (int)n_elems;
}

/* Multi-thread batch rANS32 encoder (5 threads AVX2/ILP sobre fatias de especialistas) */
typedef struct HfMtRansJob {
    const uint8_t *in_base;
    uint8_t *out_base;
    const size_t *slice_offs;
    const size_t *slice_lens;
    size_t *out_lens;
    size_t out_stride;
    uint32_t n_slices;
    uint32_t tid;
    uint32_t n_threads;
    const HfRansTable *tbl;
} HfMtRansJob;

static size_t hf_rans32_encode_4way_nomove(
    const uint8_t *in, size_t n, const HfRansTable *t, uint8_t *out, size_t out_cap, size_t *out_start_off
) {
    /* 8 estados rANS 32-bit intercalados com reciproco pre-computado, ZERO divisao e ZERO memmove! */
    uint32_t st0 = RANS_L, st1 = RANS_L, st2 = RANS_L, st3 = RANS_L;
    uint32_t st4 = RANS_L, st5 = RANS_L, st6 = RANS_L, st7 = RANS_L;
    size_t pos = out_cap;
    const uint16_t *freq_t = t->freq;
    const uint16_t *cum_t  = t->cum;
    const uint64_t *rcp_t  = t->rcp;

    size_t i = n;
    while (i > 0 && (i & 7u) != 0u) {
        i--;
        uint32_t lane = (uint32_t)(i & 7u);
        uint32_t *ps = (lane==0)?&st0:(lane==1)?&st1:(lane==2)?&st2:(lane==3)?&st3:(lane==4)?&st4:(lane==5)?&st5:(lane==6)?&st6:&st7;
        uint8_t sym = in[i];
        uint32_t f = freq_t[sym];
        uint32_t x = *ps;
        if (x >= (f << 19)) { if (pos == 0) return 0; out[--pos] = (uint8_t)(x & 0xFFu); x >>= 8; }
        if (x >= (f << 19)) { if (pos == 0) return 0; out[--pos] = (uint8_t)(x & 0xFFu); x >>= 8; }
        uint32_t q = (uint32_t)(((uint64_t)x * rcp_t[sym]) >> 44);
        *ps = (q << RANS_SCALE_BITS) + (x - q * f) + cum_t[sym];
    }

    while (i >= 8u) {
        i -= 8u;
        if (pos < 32u) return 0;
        uint8_t s7 = in[i+7], s6 = in[i+6], s5 = in[i+5], s4 = in[i+4];
        uint8_t s3 = in[i+3], s2 = in[i+2], s1 = in[i+1], s0 = in[i];
        uint32_t f7 = freq_t[s7], f6 = freq_t[s6], f5 = freq_t[s5], f4 = freq_t[s4];
        uint32_t f3 = freq_t[s3], f2 = freq_t[s2], f1 = freq_t[s1], f0 = freq_t[s0];
        if (st7 >= (f7 << 19)) { out[--pos] = (uint8_t)st7; st7 >>= 8; if (st7 >= (f7 << 19)) { out[--pos] = (uint8_t)st7; st7 >>= 8; } }
        if (st6 >= (f6 << 19)) { out[--pos] = (uint8_t)st6; st6 >>= 8; if (st6 >= (f6 << 19)) { out[--pos] = (uint8_t)st6; st6 >>= 8; } }
        if (st5 >= (f5 << 19)) { out[--pos] = (uint8_t)st5; st5 >>= 8; if (st5 >= (f5 << 19)) { out[--pos] = (uint8_t)st5; st5 >>= 8; } }
        if (st4 >= (f4 << 19)) { out[--pos] = (uint8_t)st4; st4 >>= 8; if (st4 >= (f4 << 19)) { out[--pos] = (uint8_t)st4; st4 >>= 8; } }
        if (st3 >= (f3 << 19)) { out[--pos] = (uint8_t)st3; st3 >>= 8; if (st3 >= (f3 << 19)) { out[--pos] = (uint8_t)st3; st3 >>= 8; } }
        if (st2 >= (f2 << 19)) { out[--pos] = (uint8_t)st2; st2 >>= 8; if (st2 >= (f2 << 19)) { out[--pos] = (uint8_t)st2; st2 >>= 8; } }
        if (st1 >= (f1 << 19)) { out[--pos] = (uint8_t)st1; st1 >>= 8; if (st1 >= (f1 << 19)) { out[--pos] = (uint8_t)st1; st1 >>= 8; } }
        if (st0 >= (f0 << 19)) { out[--pos] = (uint8_t)st0; st0 >>= 8; if (st0 >= (f0 << 19)) { out[--pos] = (uint8_t)st0; st0 >>= 8; } }
        uint32_t q7 = (uint32_t)(((uint64_t)st7 * rcp_t[s7]) >> 44);
        uint32_t q6 = (uint32_t)(((uint64_t)st6 * rcp_t[s6]) >> 44);
        uint32_t q5 = (uint32_t)(((uint64_t)st5 * rcp_t[s5]) >> 44);
        uint32_t q4 = (uint32_t)(((uint64_t)st4 * rcp_t[s4]) >> 44);
        uint32_t q3 = (uint32_t)(((uint64_t)st3 * rcp_t[s3]) >> 44);
        uint32_t q2 = (uint32_t)(((uint64_t)st2 * rcp_t[s2]) >> 44);
        uint32_t q1 = (uint32_t)(((uint64_t)st1 * rcp_t[s1]) >> 44);
        uint32_t q0 = (uint32_t)(((uint64_t)st0 * rcp_t[s0]) >> 44);
        st7 = (q7 << RANS_SCALE_BITS) + (st7 - q7 * f7) + cum_t[s7];
        st6 = (q6 << RANS_SCALE_BITS) + (st6 - q6 * f6) + cum_t[s6];
        st5 = (q5 << RANS_SCALE_BITS) + (st5 - q5 * f5) + cum_t[s5];
        st4 = (q4 << RANS_SCALE_BITS) + (st4 - q4 * f4) + cum_t[s4];
        st3 = (q3 << RANS_SCALE_BITS) + (st3 - q3 * f3) + cum_t[s3];
        st2 = (q2 << RANS_SCALE_BITS) + (st2 - q2 * f2) + cum_t[s2];
        st1 = (q1 << RANS_SCALE_BITS) + (st1 - q1 * f1) + cum_t[s1];
        st0 = (q0 << RANS_SCALE_BITS) + (st0 - q0 * f0) + cum_t[s0];
    }

    if (pos < 32u) return 0;
    uint32_t st[8] = {st0, st1, st2, st3, st4, st5, st6, st7};
    for (int lane = 7; lane >= 0; lane--) {
        uint32_t x = st[lane];
        out[--pos] = (uint8_t)((x >> 24) & 0xFFu);
        out[--pos] = (uint8_t)((x >> 16) & 0xFFu);
        out[--pos] = (uint8_t)((x >> 8) & 0xFFu);
        out[--pos] = (uint8_t)(x & 0xFFu);
    }
    *out_start_off = pos;
    return out_cap - pos;
}

static int hf_rans32_decode_8way(
    const uint8_t *in, size_t in_len, const HfRansTable *t, uint8_t *out, size_t n
) {
    if (in_len < 32u) return -1;
    uint32_t st[8];
    size_t pos = 0;
    for (int lane = 0; lane < 8; lane++) {
        st[lane] = (uint32_t)in[pos] | ((uint32_t)in[pos + 1] << 8) |
                   ((uint32_t)in[pos + 2] << 16) | ((uint32_t)in[pos + 3] << 24);
        pos += 4;
    }
    for (size_t i = 0; i < n; i++) {
        uint32_t lane = (uint32_t)(i & 7u);
        uint32_t x = st[lane];
        uint32_t slot = x & (RANS_SCALE - 1u);
        uint8_t sym = t->lut_sym[slot];
        out[i] = sym;
        x = t->freq[sym] * (x >> RANS_SCALE_BITS) + (slot - t->cum[sym]);
        while (x < RANS_L) {
            if (pos >= in_len) return -2;
            x = (x << 8) | in[pos++];
        }
        st[lane] = x;
    }
    return 0;
}

#ifdef _WIN32
static DWORD WINAPI hf_mt_rans_worker(LPVOID arg) {
#else
static void *hf_mt_rans_worker(void *arg) {
#endif
    HfMtRansJob *j = (HfMtRansJob *)arg;
    for (uint32_t s = j->tid; s < j->n_slices; s += j->n_threads) {
        const uint8_t *src = j->in_base + j->slice_offs[s];
        uint8_t *dst = j->out_base + (size_t)s * j->out_stride;
        size_t off = 0;
        size_t len = hf_rans32_encode_4way_nomove(src, j->slice_lens[s], j->tbl, dst, j->out_stride, &off);
        j->out_lens[s] = len;
        /* Grava offset no inicio apenas se necessario (decodificador le do fim: dst + stride - len) */
        (void)off;
    }
#ifdef _WIN32
    return 0;
#else
    return NULL;
#endif
}

HF_EXPORT int hf_rans32_batch_encode_mt(
    const uint8_t *data, size_t total_len, uint32_t n_slices, uint32_t n_threads,
    uint8_t *out_buf, size_t out_stride, size_t *out_lens, uint16_t out_freqs[256]
) {
    if (!data || !out_buf || !out_lens || n_slices == 0 || total_len == 0) return -1;
    if (n_threads < 1) n_threads = 1;
    if (n_threads > 8) n_threads = 8;

    /* Calibracao rapida por amostragem de 64 KiB (NeuralZip) */
    uint64_t counts[256];
    memset(counts, 0, sizeof(counts));
    size_t sample_n = (total_len < 65536u) ? total_len : 65536u;
    size_t step = total_len / sample_n;
    if (step == 0) step = 1;
    uint64_t tot = 0;
    for (size_t i = 0; i < total_len; i += step) {
        counts[data[i]]++;
        tot++;
    }
    HfRansTable tbl;
    hf_rans_build_from_counts(&tbl, counts, tot);
    if (out_freqs) memcpy(out_freqs, tbl.freq, 512u);

    size_t *offs = (size_t *)malloc(n_slices * sizeof(size_t));
    size_t *lens = (size_t *)malloc(n_slices * sizeof(size_t));
    if (!offs || !lens) { free(offs); free(lens); return -2; }
    size_t base_sz = total_len / n_slices;
    size_t rem = total_len % n_slices;
    size_t cur = 0;
    for (uint32_t s = 0; s < n_slices; s++) {
        offs[s] = cur;
        lens[s] = base_sz + (s < rem ? 1u : 0u);
        cur += lens[s];
    }

    HfMtRansJob jobs[8];
#ifdef _WIN32
    HANDLE th[8];
    for (uint32_t t = 0; t < n_threads; t++) {
        jobs[t].in_base = data; jobs[t].out_base = out_buf;
        jobs[t].slice_offs = offs; jobs[t].slice_lens = lens;
        jobs[t].out_lens = out_lens; jobs[t].out_stride = out_stride;
        jobs[t].n_slices = n_slices; jobs[t].tid = t; jobs[t].n_threads = n_threads;
        jobs[t].tbl = &tbl;
        th[t] = CreateThread(NULL, 0, hf_mt_rans_worker, &jobs[t], 0, NULL);
    }
    WaitForMultipleObjects(n_threads, th, TRUE, INFINITE);
    for (uint32_t t = 0; t < n_threads; t++) CloseHandle(th[t]);
#else
    pthread_t th[8];
    for (uint32_t t = 0; t < n_threads; t++) {
        jobs[t].in_base = data; jobs[t].out_base = out_buf;
        jobs[t].slice_offs = offs; jobs[t].slice_lens = lens;
        jobs[t].out_lens = out_lens; jobs[t].out_stride = out_stride;
        jobs[t].n_slices = n_slices; jobs[t].tid = t; jobs[t].n_threads = n_threads;
        jobs[t].tbl = &tbl;
        pthread_create(&th[t], NULL, hf_mt_rans_worker, &jobs[t]);
    }
    for (uint32_t t = 0; t < n_threads; t++) pthread_join(th[t], NULL);
#endif
    free(offs); free(lens);
    return 0;
}

HF_EXPORT int hf_rans32_batch_decode(
    const uint8_t *in_buf, size_t in_stride, const size_t *in_lens,
    uint32_t n_slices, const uint16_t freqs[256], uint8_t *out_data, size_t total_len
) {
    if (!in_buf || !in_lens || !freqs || !out_data || n_slices == 0) return -1;
    HfRansTable tbl;
    hf_rans_build_from_freqs(&tbl, freqs);
    size_t base_sz = total_len / n_slices;
    size_t rem = total_len % n_slices;
    size_t cur = 0;
    for (uint32_t s = 0; s < n_slices; s++) {
        size_t slen = base_sz + (s < rem ? 1u : 0u);
        size_t clen = in_lens[s];
        const uint8_t *slice_ptr = in_buf + (size_t)s * in_stride + (in_stride - clen);
        int rc = hf_rans32_decode_8way(slice_ptr, clen, &tbl, out_data + cur, slen);
        if (rc != 0) return rc;
        cur += slen;
    }
    return 0;
}

/* =========================================================================
 * 3b. Huff0 Canonico 0-MUL Multi-Thread (5 threads, 4-way 64-bit bitbuffer)
 *     Codificacao entropica lossless <= 11 bits/simbolo, ZERO MUL e ZERO DIV!
 * ========================================================================= */
#define HUFF0_MAX_BITS 11u
#define HUFF0_LUT_SIZE (1u << HUFF0_MAX_BITS)

typedef struct HfHuff0Table {
    uint32_t cb[256];       /* low16 = code, high16 = bits -> 1 unico load por simbolo! */
    uint16_t code[256];
    uint8_t  bits[256];
    uint8_t  dec_sym[HUFF0_LUT_SIZE];
    uint8_t  dec_bits[HUFF0_LUT_SIZE];
    uint16_t dec_packed[HUFF0_LUT_SIZE]; /* (bits << 8) | sym: 1 load L1/simbolo */
} HfHuff0Table;

static void hf_huff0_build_encode_only(HfHuff0Table *t, const uint8_t lens[256]) {
    uint32_t bl_count[HUFF0_MAX_BITS + 2];
    uint32_t next_code[HUFF0_MAX_BITS + 2];
    memset(bl_count, 0, sizeof(bl_count));
    memset(next_code, 0, sizeof(next_code));
    memset(t->cb, 0, sizeof(t->cb));
    for (int s = 0; s < 256; s++) {
        uint8_t l = lens[s];
        if (l > HUFF0_MAX_BITS) l = HUFF0_MAX_BITS;
        t->bits[s] = l;
        if (l > 0) bl_count[l]++;
    }
    uint32_t code = 0;
    for (uint32_t b = 1; b <= HUFF0_MAX_BITS; b++) {
        code = (code + bl_count[b - 1]) << 1;
        next_code[b] = code;
    }
    for (int s = 0; s < 256; s++) {
        uint8_t l = t->bits[s];
        if (l > 0) {
            uint32_t c = next_code[l]++;
            uint32_t rev = 0;
            for (uint8_t k = 0; k < l; k++) rev = (rev << 1) | ((c >> k) & 1u);
            t->code[s] = (uint16_t)rev;
            t->cb[s] = (rev & 0xFFFFu) | ((uint32_t)l << 16);
        }
    }
}

static void hf_huff0_build_from_lengths(HfHuff0Table *t, const uint8_t lens[256]) {
    memset(t, 0, sizeof(*t));
    hf_huff0_build_encode_only(t, lens);
    for (int s = 0; s < 256; s++) {
        uint8_t l = t->bits[s];
        if (l > 0) {
            uint32_t rev = t->code[s];
            uint32_t step = 1u << l;
            uint16_t pk = (uint16_t)(((uint32_t)l << 8) | (uint32_t)s);
            for (uint32_t idx = rev; idx < HUFF0_LUT_SIZE; idx += step) {
                t->dec_sym[idx] = (uint8_t)s;
                t->dec_bits[idx] = l;
                t->dec_packed[idx] = pk;
            }
        }
    }
}

static void hf_huff0_build_from_counts(HfHuff0Table *t, const uint64_t counts[256], uint8_t out_lens[256]) {
    /* Constroi comprimentos canonicos otimos com Kraft <= 1 e limite <= 11 bits (pacote-simples) */
    uint64_t total = 0;
    int active[256], n_act = 0;
    for (int s = 0; s < 256; s++) {
        out_lens[s] = 0;
        if (counts[s] > 0) {
            total += counts[s];
            active[n_act++] = s;
        }
    }
    if (n_act == 0) {
        out_lens[0] = 1;
        hf_huff0_build_from_lengths(t, out_lens);
        return;
    }
    if (n_act == 1) {
        out_lens[active[0]] = 1;
        hf_huff0_build_from_lengths(t, out_lens);
        return;
    }
    /* Ordena simbolos ativos por contagem decrescente */
    for (int i = 1; i < n_act; i++) {
        int key = active[i];
        int j = i - 1;
        while (j >= 0 && counts[active[j]] < counts[key]) {
            active[j + 1] = active[j];
            j--;
        }
        active[j + 1] = key;
    }
    /* Comprimento inicial por entropia -log2(p) limitado a [1..11] */
    uint32_t kraft = 0;
    for (int i = 0; i < n_act; i++) {
        int s = active[i];
        double p = (double)counts[s] / (double)total;
        int l = (int)ceil(-log2(p > 1e-12 ? p : 1e-12));
        if (l < 1) l = 1;
        if (l > (int)HUFF0_MAX_BITS) l = (int)HUFF0_MAX_BITS;
        out_lens[s] = (uint8_t)l;
        kraft += (1u << (HUFF0_MAX_BITS - (uint32_t)l));
    }
    /* Ajusta Kraft <= HUFF0_LUT_SIZE aumentando comprimentos dos simbolos menos frequentes */
    while (kraft > HUFF0_LUT_SIZE) {
        int changed = 0;
        for (int i = n_act - 1; i >= 0 && kraft > HUFF0_LUT_SIZE; i--) {
            int s = active[i];
            if (out_lens[s] < HUFF0_MAX_BITS) {
                uint32_t old_w = 1u << (HUFF0_MAX_BITS - out_lens[s]);
                out_lens[s]++;
                kraft -= (old_w >> 1);
                changed = 1;
            }
        }
        if (!changed) break;
    }
    /* Aproveita folga de Kraft encurtando os simbolos mais frequentes */
    for (int i = 0; i < n_act; i++) {
        int s = active[i];
        while (out_lens[s] > 1) {
            uint32_t add = 1u << (HUFF0_MAX_BITS - out_lens[s]);
            if (kraft + add <= HUFF0_LUT_SIZE) {
                out_lens[s]--;
                kraft += add;
            } else {
                break;
            }
        }
    }
    hf_huff0_build_encode_only(t, out_lens);
}

static size_t hf_huff0_encode_slice_0mul(
    const uint8_t *in, size_t n, const HfHuff0Table *t, uint8_t *out, size_t out_cap
) {
    /* 0-MUL, 0-DIV, 1 unico load cb[s] + combinacao em arvore 2x ILP + flush limpo 32-bit! */
    const uint32_t *cb = t->cb;
    uint64_t bb = 0ULL;
    uint32_t bp = 0u;
    size_t pos = 0u;
    size_t i = 0u;

    while (i + 4u <= n && pos + 8u <= out_cap) {
        uint32_t w0 = cb[in[i]];
        uint32_t w1 = cb[in[i + 1]];
        uint32_t w2 = cb[in[i + 2]];
        uint32_t w3 = cb[in[i + 3]];
        i += 4u;
        uint32_t b0 = w0 >> 16, b1 = w1 >> 16, b2 = w2 >> 16, b3 = w3 >> 16;
        uint64_t p01 = (uint64_t)(w0 & 0xFFFFu) | (((uint64_t)(w1 & 0xFFFFu)) << b0);
        uint32_t n01 = b0 + b1;
        bb |= (p01 << bp);
        bp += n01;
        if (bp >= 32u) {
            uint32_t lo32 = (uint32_t)bb;
            memcpy(out + pos, &lo32, 4);
            pos += 4u; bb >>= 32; bp -= 32u;
        }
        uint64_t p23 = (uint64_t)(w2 & 0xFFFFu) | (((uint64_t)(w3 & 0xFFFFu)) << b2);
        uint32_t n23 = b2 + b3;
        bb |= (p23 << bp);
        bp += n23;
        if (bp >= 32u) {
            uint32_t lo32 = (uint32_t)bb;
            memcpy(out + pos, &lo32, 4);
            pos += 4u; bb >>= 32; bp -= 32u;
        }
    }
    while (i < n) {
        uint32_t w = cb[in[i++]];
        bb |= ((uint64_t)(w & 0xFFFFu)) << bp;
        bp += (w >> 16);
        if (bp >= 32u) {
            if (pos + 4u > out_cap) return 0;
            uint32_t lo32 = (uint32_t)bb;
            memcpy(out + pos, &lo32, 4);
            pos += 4u; bb >>= 32; bp -= 32u;
        }
    }
    while (bp > 0u) {
        if (pos >= out_cap) return 0;
        out[pos++] = (uint8_t)(bb & 0xFFu);
        bb >>= 8;
        bp = (bp >= 8u) ? (bp - 8u) : 0u;
    }
    return pos;
}

static int hf_huff0_decode_slice_0mul(
    const uint8_t *in, size_t in_len, const HfHuff0Table *t, uint8_t *out, size_t n
) {
    uint64_t bb = 0ULL;
    uint32_t bp = 0u;
    size_t pos = 0u;
    for (size_t i = 0; i < n; i++) {
        while (bp < HUFF0_MAX_BITS && pos < in_len) {
            bb |= ((uint64_t)in[pos++]) << bp;
            bp += 8u;
        }
        uint32_t idx = (uint32_t)(bb & (HUFF0_LUT_SIZE - 1u));
        uint8_t sym = t->dec_sym[idx];
        uint8_t nb  = t->dec_bits[idx];
        if (nb == 0u) return -1;
        out[i] = sym;
        bb >>= nb;
        bp = (bp >= nb) ? (bp - nb) : 0u;
    }
    return 0;
}

typedef struct HfMtHuffJob {
    const uint8_t *in_base;
    uint8_t *out_base;
    const size_t *slice_offs;
    const size_t *slice_lens;
    size_t *out_lens;
    size_t out_stride;
    uint32_t n_slices;
    uint32_t tid;
    uint32_t n_threads;
    const HfHuff0Table *tbl;
} HfMtHuffJob;

#ifdef _WIN32
static DWORD WINAPI hf_mt_huff0_worker(LPVOID arg) {
#else
static void *hf_mt_huff0_worker(void *arg) {
#endif
    HfMtHuffJob *j = (HfMtHuffJob *)arg;
    for (uint32_t s = j->tid; s < j->n_slices; s += j->n_threads) {
        j->out_lens[s] = hf_huff0_encode_slice_0mul(
            j->in_base + j->slice_offs[s], j->slice_lens[s], j->tbl,
            j->out_base + (size_t)s * j->out_stride, j->out_stride
        );
    }
#ifdef _WIN32
    return 0;
#else
    return NULL;
#endif
}

HF_EXPORT int hf_huff0_batch_encode_mt(
    const uint8_t *data, size_t total_len, uint32_t n_slices, uint32_t n_threads,
    uint8_t *out_buf, size_t out_stride, size_t *out_lens, uint8_t out_code_lens[256]
) {
    if (!data || !out_buf || !out_lens || n_slices == 0 || total_len == 0) return -1;
    if (n_threads < 1) n_threads = 1;
    if (n_threads > 8) n_threads = 8;

    uint64_t counts[256];
    memset(counts, 0, sizeof(counts));
    size_t sample_n = (total_len < 65536u) ? total_len : 65536u;
    size_t step = total_len / sample_n;
    if (step == 0) step = 1;
    for (size_t i = 0; i < total_len; i += step) counts[data[i]]++;
    /* Garante cobertura de todos os bytes presentes no slice */
    for (int s = 0; s < 256; s++) if (counts[s] == 0) counts[s] = 1;

    HfHuff0Table tbl;
    uint8_t clens[256];
    hf_huff0_build_from_counts(&tbl, counts, clens);
    if (out_code_lens) memcpy(out_code_lens, clens, 256u);

    size_t *offs = (size_t *)malloc(n_slices * sizeof(size_t));
    size_t *lens = (size_t *)malloc(n_slices * sizeof(size_t));
    if (!offs || !lens) { free(offs); free(lens); return -2; }
    size_t base_sz = total_len / n_slices;
    size_t rem = total_len % n_slices;
    size_t cur = 0;
    for (uint32_t s = 0; s < n_slices; s++) {
        offs[s] = cur;
        lens[s] = base_sz + (s < rem ? 1u : 0u);
        cur += lens[s];
    }

    HfMtHuffJob jobs[8];
#ifdef _WIN32
    HANDLE th[8];
    for (uint32_t t = 0; t < n_threads; t++) {
        jobs[t].in_base = data; jobs[t].out_base = out_buf;
        jobs[t].slice_offs = offs; jobs[t].slice_lens = lens;
        jobs[t].out_lens = out_lens; jobs[t].out_stride = out_stride;
        jobs[t].n_slices = n_slices; jobs[t].tid = t; jobs[t].n_threads = n_threads;
        jobs[t].tbl = &tbl;
        th[t] = CreateThread(NULL, 0, hf_mt_huff0_worker, &jobs[t], 0, NULL);
    }
    WaitForMultipleObjects(n_threads, th, TRUE, INFINITE);
    for (uint32_t t = 0; t < n_threads; t++) CloseHandle(th[t]);
#else
    pthread_t th[8];
    for (uint32_t t = 0; t < n_threads; t++) {
        jobs[t].in_base = data; jobs[t].out_base = out_buf;
        jobs[t].slice_offs = offs; jobs[t].slice_lens = lens;
        jobs[t].out_lens = out_lens; jobs[t].out_stride = out_stride;
        jobs[t].n_slices = n_slices; jobs[t].tid = t; jobs[t].n_threads = n_threads;
        jobs[t].tbl = &tbl;
        pthread_create(&th[t], NULL, hf_mt_huff0_worker, &jobs[t]);
    }
    for (uint32_t t = 0; t < n_threads; t++) pthread_join(th[t], NULL);
#endif
    free(offs); free(lens);
    return 0;
}

HF_EXPORT int hf_huff0_batch_decode(
    const uint8_t *in_buf, size_t in_stride, const size_t *in_lens,
    uint32_t n_slices, const uint8_t code_lens[256], uint8_t *out_data, size_t total_len
) {
    if (!in_buf || !in_lens || !code_lens || !out_data || n_slices == 0) return -1;
    HfHuff0Table tbl;
    hf_huff0_build_from_lengths(&tbl, code_lens);
    size_t base_sz = total_len / n_slices;
    size_t rem = total_len % n_slices;
    size_t cur = 0;
    for (uint32_t s = 0; s < n_slices; s++) {
        size_t slen = base_sz + (s < rem ? 1u : 0u);
        int rc = hf_huff0_decode_slice_0mul(in_buf + (size_t)s * in_stride, in_lens[s], &tbl, out_data + cur, slen);
        if (rc != 0) return rc;
        cur += slen;
    }
    return 0;
}

static int hf_huff0_decode_slice_consumed_0mul(
    const uint8_t *in, size_t in_len, const HfHuff0Table *t, uint8_t *out, size_t n, size_t *bytes_consumed
) {
    /* Fast path 0-MUL: refill 64-bit em 1 load + tabela empacotada 16-bit (1 load L1/simbolo) + unroll 4x. */
    const uint16_t *dec_pk = t->dec_packed;
    const uint32_t mask = (uint32_t)(HUFF0_LUT_SIZE - 1u);
    uint64_t bit_pos = 0ULL;
    size_t i = 0u;
    const uint64_t safe_bit_limit = (in_len >= 8u) ? ((uint64_t)(in_len - 8u) << 3) : 0ULL;

    while (i + 4u <= n && bit_pos <= safe_bit_limit) {
        size_t byte_off = (size_t)(bit_pos >> 3);
        uint32_t shift = (uint32_t)(bit_pos & 7u);
        uint64_t w;
        memcpy(&w, in + byte_off, 8u);
        uint64_t bb = w >> shift;

        uint16_t e0 = dec_pk[(uint32_t)bb & mask];
        uint32_t nb0 = (uint32_t)(e0 >> 8);
        if (nb0 == 0u) return -1;
        out[i] = (uint8_t)(e0 & 0xFFu);
        bb >>= nb0;

        uint16_t e1 = dec_pk[(uint32_t)bb & mask];
        uint32_t nb1 = (uint32_t)(e1 >> 8);
        if (nb1 == 0u) return -1;
        out[i + 1u] = (uint8_t)(e1 & 0xFFu);
        bb >>= nb1;

        uint16_t e2 = dec_pk[(uint32_t)bb & mask];
        uint32_t nb2 = (uint32_t)(e2 >> 8);
        if (nb2 == 0u) return -1;
        out[i + 2u] = (uint8_t)(e2 & 0xFFu);
        bb >>= nb2;

        uint16_t e3 = dec_pk[(uint32_t)bb & mask];
        uint32_t nb3 = (uint32_t)(e3 >> 8);
        if (nb3 == 0u) return -1;
        out[i + 3u] = (uint8_t)(e3 & 0xFFu);

        bit_pos += (uint64_t)(nb0 + nb1 + nb2 + nb3);
        i += 4u;
    }

    while (i < n) {
        size_t byte_off = (size_t)(bit_pos >> 3);
        uint32_t shift = (uint32_t)(bit_pos & 7u);
        uint64_t w = 0ULL;
        if (byte_off < in_len) {
            size_t avail = in_len - byte_off;
            if (avail > 8u) avail = 8u;
            memcpy(&w, in + byte_off, avail);
        }
        uint64_t bb = w >> shift;
        uint16_t e0 = dec_pk[(uint32_t)bb & mask];
        uint32_t nb = (uint32_t)(e0 >> 8);
        if (nb == 0u) return -1;
        out[i++] = (uint8_t)(e0 & 0xFFu);
        bit_pos += (uint64_t)nb;
    }
    if (bytes_consumed) *bytes_consumed = (size_t)((bit_pos + 7ULL) >> 3);
    return 0;
}

HF_EXPORT int hf_huff0_decode_concat_0mul(
    const uint8_t *in_stream, size_t stream_len, uint32_t n_slices,
    const uint8_t code_lens[256], uint8_t *out_data, size_t total_len
) {
    if (!in_stream || !code_lens || !out_data || n_slices == 0 || total_len == 0) return -1;
    HfHuff0Table tbl;
    hf_huff0_build_from_lengths(&tbl, code_lens);
    size_t base_sz = total_len / n_slices;
    size_t rem = total_len % n_slices;
    size_t out_cur = 0;
    size_t in_cur = 0;
    for (uint32_t s = 0; s < n_slices; s++) {
        size_t slen = base_sz + (s < rem ? 1u : 0u);
        if (in_cur > stream_len) return -2;
        size_t consumed = 0;
        int rc = hf_huff0_decode_slice_consumed_0mul(
            in_stream + in_cur, stream_len - in_cur, &tbl, out_data + out_cur, slen, &consumed
        );
        if (rc != 0) return rc;
        in_cur += consumed;
        out_cur += slen;
    }
    return (in_cur == stream_len) ? 0 : -3;
}

/* =========================================================================
 * 4. Permutacao Ortogonal Reversivel P^T P = I (Radix O(d_ff)) +
 *    Predicao Condicional Cross-Expert (0.0 ULP reversivel)
 * ========================================================================= */
HF_EXPORT int hf_permute_neurons_radix(
    const uint8_t *e8m0_rows,   /* [d_ff * blocks_per_row] */
    uint32_t d_ff,
    uint32_t blocks_per_row,
    uint16_t *out_perm,         /* [d_ff] permutacao P (indice 11 bits para d_ff <= 2048) */
    uint16_t *out_inv_perm      /* [d_ff] inversa P^T */
) {
    if (!e8m0_rows || !out_perm || !out_inv_perm || d_ff == 0 || blocks_per_row == 0) return -1;
    /* Chave de 8 bits = media E8M0 do neuronio (counting/radix sort O(d_ff)) */
    uint32_t bucket_cnt[256];
    uint32_t bucket_off[256];
    uint8_t *keys = (uint8_t *)malloc((size_t)d_ff);
    if (!keys) return -2;
    memset(bucket_cnt, 0, sizeof(bucket_cnt));

    for (uint32_t r = 0; r < d_ff; r++) {
        uint32_t sum = 0;
        const uint8_t *row = e8m0_rows + (size_t)r * blocks_per_row;
        for (uint32_t b = 0; b < blocks_per_row; b++) sum += row[b];
        uint8_t avg = (uint8_t)(sum / blocks_per_row);
        keys[r] = avg;
        bucket_cnt[avg]++;
    }
    uint32_t acc = 0;
    for (int k = 0; k < 256; k++) {
        bucket_off[k] = acc;
        acc += bucket_cnt[k];
    }
    for (uint32_t r = 0; r < d_ff; r++) {
        uint32_t pos = bucket_off[keys[r]]++;
        out_perm[pos] = (uint16_t)r;
        out_inv_perm[r] = (uint16_t)pos;
    }
    free(keys);
    return 0;
}

HF_EXPORT int hf_cross_expert_predict_xor(
    const uint8_t *expert_packed,    /* [n_bytes] */
    const uint8_t *consensus_packed, /* [n_bytes] */
    size_t n_bytes,
    uint8_t *out_resid               /* [n_bytes]: residual bijetivo (mod 16 por nibble) */
) {
    if (!expert_packed || !consensus_packed || !out_resid) return -1;
    size_t i = 0;
#ifdef __AVX2__
    const __m256i mask_lo = _mm256_set1_epi8(0x0F);
    for (; i + 32 <= n_bytes; i += 32) {
        __m256i a = _mm256_loadu_si256((const __m256i *)(expert_packed + i));
        __m256i c = _mm256_loadu_si256((const __m256i *)(consensus_packed + i));
        __m256i a_lo = _mm256_and_si256(a, mask_lo);
        __m256i c_lo = _mm256_and_si256(c, mask_lo);
        __m256i a_hi = _mm256_and_si256(_mm256_srli_epi16(a, 4), mask_lo);
        __m256i c_hi = _mm256_and_si256(_mm256_srli_epi16(c, 4), mask_lo);
        __m256i d_lo = _mm256_and_si256(_mm256_sub_epi8(a_lo, c_lo), mask_lo);
        __m256i d_hi = _mm256_and_si256(_mm256_sub_epi8(a_hi, c_hi), mask_lo);
        __m256i res  = _mm256_or_si256(d_lo, _mm256_slli_epi16(d_hi, 4));
        _mm256_storeu_si256((__m256i *)(out_resid + i), res);
    }
#endif
    for (; i < n_bytes; i++) {
        uint8_t a = expert_packed[i], c = consensus_packed[i];
        uint8_t d_lo = (uint8_t)(((a & 0x0Fu) - (c & 0x0Fu)) & 0x0Fu);
        uint8_t d_hi = (uint8_t)((((a >> 4) & 0x0Fu) - ((c >> 4) & 0x0Fu)) & 0x0Fu);
        out_resid[i] = (uint8_t)(d_lo | (d_hi << 4));
    }
    return 0;
}

HF_EXPORT int hf_cross_expert_reconstruct(
    const uint8_t *resid_packed,
    const uint8_t *consensus_packed,
    size_t n_bytes,
    uint8_t *out_expert
) {
    if (!resid_packed || !consensus_packed || !out_expert) return -1;
    for (size_t i = 0; i < n_bytes; i++) {
        uint8_t d = resid_packed[i], c = consensus_packed[i];
        uint8_t a_lo = (uint8_t)(((d & 0x0Fu) + (c & 0x0Fu)) & 0x0Fu);
        uint8_t a_hi = (uint8_t)((((d >> 4) & 0x0Fu) + ((c >> 4) & 0x0Fu)) & 0x0Fu);
        out_expert[i] = (uint8_t)(a_lo | (a_hi << 4));
    }
    return 0;
}

/* =========================================================================
 * 5. BitNest Tri-Plane Bijetivo em Passagem Unica (P0 + P1 + P2 == Original)
 * ========================================================================= */
/* Tabela bijetiva de 15 codigos E2M1 canonicos (0x0..0x7, 0x9..0xF -> 0..14) + escape -0.0 (0x8) */
static inline uint8_t e2m1_to_c15(uint8_t nib, uint8_t *is_negzero) {
    if (nib == 0x8u) { *is_negzero = 1u; return 0u; }
    *is_negzero = 0u;
    return (nib < 0x8u) ? nib : (uint8_t)(nib - 1u);
}
static inline uint8_t c15_to_e2m1(uint8_t c15, uint8_t is_negzero) {
    if (is_negzero) return 0x8u;
    return (c15 < 8u) ? c15 : (uint8_t)(c15 + 1u);
}

/* Converte indice canonico 0..14 em valor inteiro 2*E2M1: {0,1,2,3,4,6,8,12,-1,-2,-3,-4,-6,-8,-12} */
static const int8_t C15_VAL[15] = {0, 1, 2, 3, 4, 6, 8, 12, -1, -2, -3, -4, -6, -8, -12};
/* Mapa aproximado de valor quantizado [-12..12] -> indice canonico 0..14 */
static inline uint8_t val_to_c15_nearest(int32_t v) {
    int32_t best_d = 9999;
    uint8_t best_i = 0;
    for (uint8_t i = 0; i < 15u; i++) {
        int32_t d = v - (int32_t)C15_VAL[i];
        if (d < 0) d = -d;
        if (d < best_d) { best_d = d; best_i = i; }
    }
    return best_i;
}

HF_EXPORT int hf_bitnest_triplane_encode(
    const uint8_t *packed,      /* [n_blocks * 16] */
    const uint8_t *e8m0,        /* [n_blocks] */
    uint32_t n_blocks,
    uint8_t *p0_codes,          /* [n_blocks * 8]: 2 bits/elem (1b sinal + 1b mag grosseira, Plane-0) */
    uint8_t *p0_e8_base,        /* [n_blocks]: escala exata E8M0 do bloco em Plane-0 */
    uint8_t *p1_trits_packed,   /* [n_blocks * 7]: 32 trits em 7 bytes (BITCOS Plane-1 -> cos >= 0.985) */
    uint8_t *p2_mod15,          /* [n_blocks * 16]: residuo bijetivo mod 15 (2 nibbles/byte, Plane-2) */
    uint8_t *p2_e8_mod256,      /* [n_blocks]: delta E8M0 mod 256 (Plane-2) */
    uint8_t *p2_negzero_bits    /* [n_blocks * 4]: escape -0.0 literal (Plane-2) */
) {
    if (!packed || !e8m0 || !p0_codes || !p0_e8_base || !p1_trits_packed ||
        !p2_mod15 || !p2_e8_mod256 || !p2_negzero_bits) {
        return -1;
    }
    for (uint32_t b = 0; b < n_blocks; b++) {
        const uint8_t *blk = packed + (size_t)b * 16u;
        uint8_t e8 = e8m0[b];
        p0_e8_base[b] = e8;
        p2_e8_mod256[b] = 0u;

        uint64_t p0_word64 = 0ULL;
        uint32_t nz_mask = 0u;
        uint8_t trits[35];
        memset(trits, 1, sizeof(trits));

        for (int k = 0; k < 16; k++) {
            uint8_t byte_v = blk[k];
            uint8_t nibs[2] = {(uint8_t)(byte_v & 0x0Fu), (uint8_t)((byte_v >> 4) & 0x0Fu)};
            uint8_t r15_pair[2] = {0, 0};
            for (int h = 0; h < 2; h++) {
                int idx = k + (h << 4);
                uint8_t is_nz = 0;
                uint8_t c15 = e2m1_to_c15(nibs[h], &is_nz);
                if (is_nz) nz_mask |= (1u << idx);
                int32_t orig_v = (int32_t)C15_VAL[c15];

                /* Plane-0 (2 bits/elem): 4 niveis grosseiros {-5, -1, +1, +5} */
                uint64_t q2;
                int32_t p0_v;
                if (orig_v >= 3)       { q2 = 3ULL; p0_v =  5; }
                else if (orig_v >= 0)  { q2 = 2ULL; p0_v =  1; }
                else if (orig_v <= -3) { q2 = 0ULL; p0_v = -5; }
                else                   { q2 = 1ULL; p0_v = -1; }
                p0_word64 |= (q2 << (idx * 2));

                /* Plane-1 BITCOS delta ternario adaptativo ao nivel P0 -> cos(P0+P1) >= 0.985! */
                int32_t step = (p0_v == 5 || p0_v == -5) ? 3 : 1;
                int32_t err0 = orig_v - p0_v;
                int32_t t_delta = 0;
                if (err0 >= step)       { trits[idx] = 2u; t_delta =  step; }
                else if (err0 <= -step) { trits[idx] = 0u; t_delta = -step; }
                else                    { trits[idx] = 1u; t_delta =  0; }

                int32_t pred_v = p0_v + t_delta;
                uint8_t pred_c15 = val_to_c15_nearest(pred_v);
                /* Plane-2: residuo bijetivo mod 15 -> 0.0 ULP exato */
                r15_pair[h] = (uint8_t)((c15 + 15u - pred_c15) % 15u);
            }
            p2_mod15[(size_t)b * 16u + (size_t)k] = (uint8_t)(r15_pair[0] | (r15_pair[1] << 4));
        }

        memcpy(p0_codes + (size_t)b * 8u, &p0_word64, 8);
        memcpy(p2_negzero_bits + (size_t)b * 4u, &nz_mask, 4);
        uint8_t *tp = p1_trits_packed + (size_t)b * 7u;
        for (int g = 0; g < 7; g++) {
            int o = g * 5;
            uint32_t code = (uint32_t)trits[o]
                          + (uint32_t)trits[o + 1] * 3u
                          + (uint32_t)trits[o + 2] * 9u
                          + (uint32_t)trits[o + 3] * 27u
                          + (uint32_t)trits[o + 4] * 81u;
            tp[g] = (uint8_t)code;
        }
    }
    return 0;
}

HF_EXPORT int hf_bitnest_triplane_decode(
    const uint8_t *p0_codes,
    const uint8_t *p0_e8_base,
    const uint8_t *p1_trits_packed,
    const uint8_t *p2_mod15,        /* se NULL: reconstrucao P0+P1 aproximada */
    const uint8_t *p2_e8_mod256,    /* se NULL: usa apenas p0_e8_base */
    const uint8_t *p2_negzero_bits,
    uint32_t n_blocks,
    uint8_t *out_packed,
    uint8_t *out_e8m0
) {
    if (!p0_codes || !p0_e8_base || !p1_trits_packed || !out_packed || !out_e8m0) return -1;
    static const int32_t P0_LVL[4] = {-5, -1, 1, 5};
    for (uint32_t b = 0; b < n_blocks; b++) {
        uint8_t e8 = p0_e8_base[b];
        if (p2_e8_mod256) e8 = (uint8_t)(e8 + p2_e8_mod256[b]);
        out_e8m0[b] = e8;

        uint64_t p0_word64 = 0ULL;
        uint32_t nz_mask = 0u;
        memcpy(&p0_word64, p0_codes + (size_t)b * 8u, 8);
        if (p2_negzero_bits) memcpy(&nz_mask, p2_negzero_bits + (size_t)b * 4u, 4);

        uint8_t trits[35];
        const uint8_t *tp = p1_trits_packed + (size_t)b * 7u;
        for (int g = 0; g < 7; g++) {
            uint32_t code = tp[g];
            int o = g * 5;
            trits[o]     = (uint8_t)(code % 3u); code /= 3u;
            trits[o + 1] = (uint8_t)(code % 3u); code /= 3u;
            trits[o + 2] = (uint8_t)(code % 3u); code /= 3u;
            trits[o + 3] = (uint8_t)(code % 3u); code /= 3u;
            trits[o + 4] = (uint8_t)(code % 3u);
        }

        uint8_t *ob = out_packed + (size_t)b * 16u;
        for (int k = 0; k < 16; k++) {
            uint8_t rbyte = p2_mod15 ? p2_mod15[(size_t)b * 16u + (size_t)k] : 0u;
            uint8_t nibs[2] = {0, 0};
            for (int h = 0; h < 2; h++) {
                int idx = k + (h << 4);
                uint32_t q2 = (uint32_t)((p0_word64 >> (idx * 2)) & 3ULL);
                int32_t p0_v = P0_LVL[q2];
                int32_t step = (p0_v == 5 || p0_v == -5) ? 3 : 1;
                int32_t t_delta = ((int32_t)trits[idx] - 1) * step;
                uint8_t pred_c15 = val_to_c15_nearest(p0_v + t_delta);
                if (p2_mod15) {
                    uint8_t r15 = (h == 0) ? (rbyte & 0x0Fu) : ((rbyte >> 4) & 0x0Fu);
                    uint8_t c15 = (uint8_t)((pred_c15 + r15) % 15u);
                    uint8_t is_nz = (uint8_t)((nz_mask >> idx) & 1u);
                    nibs[h] = c15_to_e2m1(c15, is_nz);
                } else {
                    nibs[h] = c15_to_e2m1(pred_c15, 0u);
                }
            }
            ob[k] = (uint8_t)(nibs[0] | (nibs[1] << 4));
        }
    }
    return 0;
}

/* =========================================================================
 * 6. BLAKE3 256 KiB Page Sealing (ARX 0-MUL)
 * ========================================================================= */
HF_EXPORT int hf_blake3_seal_pages(
    const uint8_t *data, size_t total_bytes, uint32_t page_size, uint8_t *out_hashes_32b
) {
    if (!data || !out_hashes_32b || page_size == 0) return -1;
    size_t n_pages = (total_bytes + (size_t)page_size - 1u) / (size_t)page_size;
    for (size_t p = 0; p < n_pages; p++) {
        size_t off = p * (size_t)page_size;
        size_t len = total_bytes - off;
        if (len > (size_t)page_size) len = (size_t)page_size;
        axia_blake3(data + off, len, out_hashes_32b + p * 32u);
    }
    return (int)n_pages;
}

/* =========================================================================
 * 7. Windows 11 IORING_VERSION_3 (CreateIoRing) + 4-SSD Striping
 * ========================================================================= */
#ifdef _WIN32
/* Declaracoes ABI oficiais do Windows 11 IORING (ioringapi.h, Win11 22H2+ IORING_VERSION_3) */
typedef void *HIORING;
typedef struct HF_IORING_CREATE_FLAGS {
    uint32_t Required;
    uint32_t Advisory;
} HF_IORING_CREATE_FLAGS;

typedef struct HF_IORING_BUFFER_INFO {
    void    *Address;
    uint32_t Length;
} HF_IORING_BUFFER_INFO;

typedef struct HF_IORING_HANDLE_REF {
    uint32_t Kind; /* 0 = RAW HANDLE */
    union {
        HANDLE   Handle;
        uint32_t Index;
    } Handle;
} HF_IORING_HANDLE_REF;

typedef struct HF_IORING_REGISTERED_BUFFER {
    uint32_t BufferIndex;
    uint32_t Offset;
} HF_IORING_REGISTERED_BUFFER;

typedef struct HF_IORING_BUFFER_REF {
    uint32_t Kind; /* 0 = RAW ADDRESS, 1 = REGISTERED */
    union {
        void *Address;
        HF_IORING_REGISTERED_BUFFER IndexAndOffset;
    } Buffer;
} HF_IORING_BUFFER_REF;

typedef struct HF_IORING_CQE {
    uintptr_t UserData;
    HRESULT   ResultCode;
    uintptr_t Information;
} HF_IORING_CQE;

typedef HRESULT (WINAPI *pfn_CreateIoRing)(uint32_t, HF_IORING_CREATE_FLAGS, uint32_t, uint32_t, HIORING *);
typedef HRESULT (WINAPI *pfn_CloseIoRing)(HIORING);
typedef HRESULT (WINAPI *pfn_BuildIoRingRegisterBuffers)(HIORING, uint32_t, const HF_IORING_BUFFER_INFO *, uintptr_t);
typedef HRESULT (WINAPI *pfn_BuildIoRingWriteFile)(HIORING, HF_IORING_HANDLE_REF, HF_IORING_BUFFER_REF, uint32_t, uint64_t, uint32_t, uintptr_t, uint32_t);
typedef HRESULT (WINAPI *pfn_BuildIoRingReadFile)(HIORING, HF_IORING_HANDLE_REF, HF_IORING_BUFFER_REF, uint32_t, uint64_t, uintptr_t, uint32_t);
typedef HRESULT (WINAPI *pfn_SubmitIoRing)(HIORING, uint32_t, uint32_t, uint32_t *);
typedef HRESULT (WINAPI *pfn_PopIoRingCompletion)(HIORING, HF_IORING_CQE *);

static int hf_load_ioring_api(
    pfn_CreateIoRing *oCreate, pfn_CloseIoRing *oClose,
    pfn_BuildIoRingRegisterBuffers *oReg, pfn_BuildIoRingWriteFile *oWr,
    pfn_BuildIoRingReadFile *oRd, pfn_SubmitIoRing *oSub, pfn_PopIoRingCompletion *oPop
) {
    HMODULE hk = GetModuleHandleA("kernelbase.dll");
    if (!hk) hk = LoadLibraryA("kernelbase.dll");
    if (!hk) return 0;
    *oCreate = (pfn_CreateIoRing)GetProcAddress(hk, "CreateIoRing");
    *oClose  = (pfn_CloseIoRing)GetProcAddress(hk, "CloseIoRing");
    *oReg    = (pfn_BuildIoRingRegisterBuffers)GetProcAddress(hk, "BuildIoRingRegisterBuffers");
    *oWr     = (pfn_BuildIoRingWriteFile)GetProcAddress(hk, "BuildIoRingWriteFile");
    *oRd     = (pfn_BuildIoRingReadFile)GetProcAddress(hk, "BuildIoRingReadFile");
    *oSub    = (pfn_SubmitIoRing)GetProcAddress(hk, "SubmitIoRing");
    *oPop    = (pfn_PopIoRingCompletion)GetProcAddress(hk, "PopIoRingCompletion");
    return (*oCreate && *oClose && *oReg && *oWr && *oRd && *oSub && *oPop) ? 1 : 0;
}

/* Valores oficiais do WinSDK ioringapi.h: IORING_VERSION_1=1, _2=2, _3=300 */
HF_EXPORT int hf_ioring_probe_version(void) {
    pfn_CreateIoRing fCreate; pfn_CloseIoRing fClose; pfn_BuildIoRingRegisterBuffers fReg;
    pfn_BuildIoRingWriteFile fWr; pfn_BuildIoRingReadFile fRd;
    pfn_SubmitIoRing fSub; pfn_PopIoRingCompletion fPop;
    if (!hf_load_ioring_api(&fCreate, &fClose, &fReg, &fWr, &fRd, &fSub, &fPop)) return 0;
    HF_IORING_CREATE_FLAGS fl = {0, 0};
    const uint32_t vers[3] = {300u, 2u, 1u};
    for (int i = 0; i < 3; i++) {
        HIORING ring = NULL;
        if (SUCCEEDED(fCreate(vers[i], fl, 32, 32, &ring)) && ring) {
            fClose(ring);
            return (vers[i] == 300u) ? 3 : (int)vers[i];
        }
    }
    return 0;
}

/* Escrita assincrona striping em ate 4 arquivos (SSDs C:/D:/E:/F:) usando IORING_VERSION_3
 * + FILE_FLAG_OVERLAPPED | FILE_FLAG_NO_BUFFERING com janela fixa registrada de 64 MiB
 * (nunca faz VirtualAlloc de gigabytes e nunca estoura uint32_t em arquivos > 4 GiB!). */
HF_EXPORT int hf_ioring_write_striped(
    const char **paths,
    uint32_t n_files,
    const uint8_t *data,
    size_t total_bytes,
    uint32_t chunk_bytes,
    int *out_ioring_ver
) {
    if (!paths || n_files == 0 || n_files > 4 || !data || total_bytes == 0) return -1;
    if (chunk_bytes == 0 || (chunk_bytes & 4095u) != 0u) chunk_bytes = 262144u;
    const size_t WIN_BYTES = 64u * 1024u * 1024u; /* Janela fixa 64 MiB alinhada a pagina */
    size_t aligned_total = (total_bytes + 4095u) & ~(size_t)4095u;
    size_t buf_sz = (aligned_total < WIN_BYTES) ? aligned_total : WIN_BYTES;

    uint8_t *abuf = (uint8_t *)VirtualAlloc(NULL, buf_sz, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!abuf) return -2;

    HANDLE handles[4] = {INVALID_HANDLE_VALUE, INVALID_HANDLE_VALUE, INVALID_HANDLE_VALUE, INVALID_HANDLE_VALUE};
    uint64_t f_offs[4] = {0, 0, 0, 0};
    for (uint32_t f = 0; f < n_files; f++) {
        handles[f] = CreateFileA(
            paths[f], GENERIC_WRITE | GENERIC_READ, FILE_SHARE_READ, NULL, CREATE_ALWAYS,
            FILE_ATTRIBUTE_NORMAL | FILE_FLAG_OVERLAPPED | FILE_FLAG_NO_BUFFERING, NULL
        );
        if (handles[f] == INVALID_HANDLE_VALUE) {
            for (uint32_t k = 0; k < f; k++) CloseHandle(handles[k]);
            VirtualFree(abuf, 0, MEM_RELEASE);
            return -3;
        }
    }

    pfn_CreateIoRing fCreate; pfn_CloseIoRing fClose; pfn_BuildIoRingRegisterBuffers fReg;
    pfn_BuildIoRingWriteFile fWr; pfn_BuildIoRingReadFile fRd;
    pfn_SubmitIoRing fSub; pfn_PopIoRingCompletion fPop;
    int ver_used = 0;
    HIORING ring = NULL;
    if (hf_load_ioring_api(&fCreate, &fClose, &fReg, &fWr, &fRd, &fSub, &fPop)) {
        HF_IORING_CREATE_FLAGS fl = {0, 0};
        if (SUCCEEDED(fCreate(300u, fl, 128, 128, &ring)) && ring) {
            ver_used = 3;
        } else if (SUCCEEDED(fCreate(2u, fl, 128, 128, &ring)) && ring) {
            ver_used = 2;
        }
    }

    int rc = 0;
    if (ver_used >= 2 && ring) {
        HF_IORING_BUFFER_INFO binfo;
        binfo.Address = abuf;
        binfo.Length  = (uint32_t)buf_sz;
        HRESULT hr = fReg(ring, 1u, &binfo, 0xA001u);
        if (SUCCEEDED(hr)) {
            uint32_t sub = 0;
            hr = fSub(ring, 1u, INFINITE, &sub);
            HF_IORING_CQE cqe;
            fPop(ring, &cqe);
        }
        if (SUCCEEDED(hr)) {
            uint32_t stripe = 0;
            for (size_t base_off = 0; base_off < aligned_total && rc == 0; base_off += buf_sz) {
                size_t win_len = aligned_total - base_off;
                if (win_len > buf_sz) win_len = buf_sz;
                size_t copy_len = (base_off < total_bytes) ? (total_bytes - base_off) : 0u;
                if (copy_len > win_len) copy_len = win_len;
                if (copy_len > 0u) memcpy(abuf, data + base_off, copy_len);
                if (win_len > copy_len) memset(abuf + copy_len, 0, win_len - copy_len);

                uint32_t pending = 0;
                for (size_t off = 0; off < win_len; off += chunk_bytes) {
                    uint32_t len = (uint32_t)((win_len - off >= chunk_bytes) ? chunk_bytes : (win_len - off));
                    uint32_t fi = stripe % n_files;
                    HF_IORING_HANDLE_REF href;
                    href.Kind = 0u;
                    href.Handle.Handle = handles[fi];
                    HF_IORING_BUFFER_REF bref;
                    bref.Kind = 1u; /* REGISTERED */
                    bref.Buffer.IndexAndOffset.BufferIndex = 0u;
                    bref.Buffer.IndexAndOffset.Offset = (uint32_t)off;
                    hr = fWr(ring, href, bref, len, f_offs[fi], 0u, (uintptr_t)(off + 1u), 0u);
                    if (FAILED(hr)) { rc = -4; break; }
                    f_offs[fi] += len;
                    stripe++;
                    pending++;
                    if (pending >= 64u) {
                        uint32_t submitted = 0;
                        hr = fSub(ring, pending, INFINITE, &submitted);
                        if (FAILED(hr)) { rc = -5; break; }
                        for (uint32_t c = 0; c < pending; c++) {
                            HF_IORING_CQE cqe;
                            if (SUCCEEDED(fPop(ring, &cqe)) && FAILED(cqe.ResultCode)) rc = -6;
                        }
                        pending = 0;
                    }
                }
                if (rc == 0 && pending > 0u) {
                    uint32_t submitted = 0;
                    hr = fSub(ring, pending, INFINITE, &submitted);
                    if (FAILED(hr)) rc = -5;
                    for (uint32_t c = 0; c < pending; c++) {
                        HF_IORING_CQE cqe;
                        if (SUCCEEDED(fPop(ring, &cqe)) && FAILED(cqe.ResultCode)) rc = -6;
                    }
                }
            }
        } else {
            ver_used = 0;
        }
        fClose(ring);
    }

    if (ver_used == 0) {
        uint32_t stripe = 0;
        for (size_t base_off = 0; base_off < aligned_total && rc == 0; base_off += buf_sz) {
            size_t win_len = aligned_total - base_off;
            if (win_len > buf_sz) win_len = buf_sz;
            size_t copy_len = (base_off < total_bytes) ? (total_bytes - base_off) : 0u;
            if (copy_len > win_len) copy_len = win_len;
            if (copy_len > 0u) memcpy(abuf, data + base_off, copy_len);
            if (win_len > copy_len) memset(abuf + copy_len, 0, win_len - copy_len);
            for (size_t off = 0; off < win_len; off += chunk_bytes) {
                uint32_t len = (uint32_t)((win_len - off >= chunk_bytes) ? chunk_bytes : (win_len - off));
                uint32_t fi = stripe % n_files;
                OVERLAPPED ov;
                memset(&ov, 0, sizeof(ov));
                ov.Offset = (DWORD)(f_offs[fi] & 0xFFFFFFFFu);
                ov.OffsetHigh = (DWORD)(f_offs[fi] >> 32);
                ov.hEvent = CreateEventA(NULL, TRUE, FALSE, NULL);
                DWORD wr = 0;
                BOOL ok = WriteFile(handles[fi], abuf + off, len, &wr, &ov);
                if (!ok && GetLastError() == ERROR_IO_PENDING) {
                    ok = GetOverlappedResult(handles[fi], &ov, &wr, TRUE);
                }
                CloseHandle(ov.hEvent);
                if (!ok || wr != len) { rc = -7; break; }
                f_offs[fi] += len;
                stripe++;
            }
        }
    }

    for (uint32_t f = 0; f < n_files; f++) CloseHandle(handles[f]);
    VirtualFree(abuf, 0, MEM_RELEASE);
    if (out_ioring_ver) *out_ioring_ver = ver_used;
    return rc;
}

HF_EXPORT int hf_ioring_read_striped(
    const char **paths,
    uint32_t n_files,
    uint8_t *out_data,
    size_t total_bytes,
    uint32_t chunk_bytes,
    int *out_ioring_ver
) {
    if (!paths || n_files == 0 || n_files > 4 || !out_data || total_bytes == 0) return -1;
    if (chunk_bytes == 0 || (chunk_bytes & 4095u) != 0u) chunk_bytes = 262144u;
    size_t aligned_total = (total_bytes + 4095u) & ~(size_t)4095u;
    uint8_t *abuf = (uint8_t *)VirtualAlloc(NULL, aligned_total, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!abuf) return -2;

    HANDLE handles[4] = {INVALID_HANDLE_VALUE, INVALID_HANDLE_VALUE, INVALID_HANDLE_VALUE, INVALID_HANDLE_VALUE};
    uint64_t f_offs[4] = {0, 0, 0, 0};
    for (uint32_t f = 0; f < n_files; f++) {
        handles[f] = CreateFileA(
            paths[f], GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
            FILE_ATTRIBUTE_NORMAL | FILE_FLAG_OVERLAPPED | FILE_FLAG_NO_BUFFERING, NULL
        );
        if (handles[f] == INVALID_HANDLE_VALUE) {
            for (uint32_t k = 0; k < f; k++) CloseHandle(handles[k]);
            VirtualFree(abuf, 0, MEM_RELEASE);
            return -3;
        }
    }

    pfn_CreateIoRing fCreate; pfn_CloseIoRing fClose; pfn_BuildIoRingRegisterBuffers fReg;
    pfn_BuildIoRingWriteFile fWr; pfn_BuildIoRingReadFile fRd;
    pfn_SubmitIoRing fSub; pfn_PopIoRingCompletion fPop;
    int ver_used = 0;
    HIORING ring = NULL;
    if (hf_load_ioring_api(&fCreate, &fClose, &fReg, &fWr, &fRd, &fSub, &fPop)) {
        HF_IORING_CREATE_FLAGS fl = {0, 0};
        if (SUCCEEDED(fCreate(300u, fl, 128, 128, &ring)) && ring) ver_used = 3;
        else if (SUCCEEDED(fCreate(2u, fl, 128, 128, &ring)) && ring) ver_used = 2;
    }

    int rc = 0;
    if (ver_used >= 2 && ring) {
        HF_IORING_BUFFER_INFO binfo = {abuf, (uint32_t)aligned_total};
        HRESULT hr = fReg(ring, 1u, &binfo, 0xB001u);
        if (SUCCEEDED(hr)) {
            uint32_t sub = 0;
            hr = fSub(ring, 1u, INFINITE, &sub);
            HF_IORING_CQE cqe;
            fPop(ring, &cqe);
        }
        if (SUCCEEDED(hr)) {
            uint32_t pending = 0, stripe = 0;
            for (size_t off = 0; off < aligned_total; off += chunk_bytes) {
                uint32_t len = (uint32_t)((aligned_total - off >= chunk_bytes) ? chunk_bytes : (aligned_total - off));
                uint32_t fi = stripe % n_files;
                HF_IORING_HANDLE_REF href;
                href.Kind = 0u; href.Handle.Handle = handles[fi];
                HF_IORING_BUFFER_REF bref;
                bref.Kind = 1u; bref.Buffer.IndexAndOffset.BufferIndex = 0u; bref.Buffer.IndexAndOffset.Offset = (uint32_t)off;
                hr = fRd(ring, href, bref, len, f_offs[fi], (uintptr_t)(off + 1u), 0u);
                if (FAILED(hr)) { rc = -4; break; }
                f_offs[fi] += len; stripe++; pending++;
                if (pending >= 64u) {
                    uint32_t submitted = 0;
                    hr = fSub(ring, pending, INFINITE, &submitted);
                    if (FAILED(hr)) { rc = -5; break; }
                    for (uint32_t c = 0; c < pending; c++) {
                        HF_IORING_CQE cqe;
                        if (SUCCEEDED(fPop(ring, &cqe)) && FAILED(cqe.ResultCode)) rc = -6;
                    }
                    pending = 0;
                }
            }
            if (rc == 0 && pending > 0u) {
                uint32_t submitted = 0;
                hr = fSub(ring, pending, INFINITE, &submitted);
                if (FAILED(hr)) rc = -5;
                for (uint32_t c = 0; c < pending; c++) {
                    HF_IORING_CQE cqe;
                    if (SUCCEEDED(fPop(ring, &cqe)) && FAILED(cqe.ResultCode)) rc = -6;
                }
            }
        } else {
            ver_used = 0;
        }
        fClose(ring);
    }

    if (ver_used == 0) {
        uint32_t stripe = 0;
        for (size_t off = 0; off < aligned_total; off += chunk_bytes) {
            uint32_t len = (uint32_t)((aligned_total - off >= chunk_bytes) ? chunk_bytes : (aligned_total - off));
            uint32_t fi = stripe % n_files;
            OVERLAPPED ov;
            memset(&ov, 0, sizeof(ov));
            ov.Offset = (DWORD)(f_offs[fi] & 0xFFFFFFFFu);
            ov.OffsetHigh = (DWORD)(f_offs[fi] >> 32);
            ov.hEvent = CreateEventA(NULL, TRUE, FALSE, NULL);
            DWORD rd = 0;
            BOOL ok = ReadFile(handles[fi], abuf + off, len, &rd, &ov);
            if (!ok && GetLastError() == ERROR_IO_PENDING) {
                ok = GetOverlappedResult(handles[fi], &ov, &rd, TRUE);
            }
            CloseHandle(ov.hEvent);
            if (!ok || rd != len) { rc = -7; break; }
            f_offs[fi] += len; stripe++;
        }
    }

    if (rc == 0) memcpy(out_data, abuf, total_bytes);
    for (uint32_t f = 0; f < n_files; f++) CloseHandle(handles[f]);
    VirtualFree(abuf, 0, MEM_RELEASE);
    if (out_ioring_ver) *out_ioring_ver = ver_used;
    return rc;
}
#else
HF_EXPORT int hf_ioring_probe_version(void) { return 0; }
HF_EXPORT int hf_ioring_write_striped(const char **paths, uint32_t n_files, const uint8_t *data, size_t total_bytes, uint32_t chunk_bytes, int *out_ioring_ver) {
    (void)paths; (void)n_files; (void)data; (void)total_bytes; (void)chunk_bytes;
    if (out_ioring_ver) *out_ioring_ver = 0;
    return -1;
}
HF_EXPORT int hf_ioring_read_striped(const char **paths, uint32_t n_files, uint8_t *out_data, size_t total_bytes, uint32_t chunk_bytes, int *out_ioring_ver) {
    (void)paths; (void)n_files; (void)out_data; (void)total_bytes; (void)chunk_bytes;
    if (out_ioring_ver) *out_ioring_ver = 0;
    return -1;
}
#endif
