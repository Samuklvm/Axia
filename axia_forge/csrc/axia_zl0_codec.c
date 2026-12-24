/* axia_zl0_codec.c — Implementacao C99 0-MUL do Codec Bijetivo Zero-Descarte Axia-ZL0.
 * Compilacao: zig cc -O3 -std=c99 -mavx2 -fwrapv -shared -o axia_zl0_codec.dll axia_zl0_codec.c
 * Todas as funcoes do caminho quente (`axzl0_*_0mul`, `axzl0_phi4_*`, `axzl0_ulpack_*`,
 * `axzl0_rwh4_*`, `axzl0_givens_*`, `axzl0_wavelet53_*`) sao estritamente 0-MUL / 0-DIV.
 */
#include "axia_zl0_codec.h"

#ifdef _WIN32
#define AXZL0_EXPORT __declspec(dllexport)
#else
#define AXZL0_EXPORT __attribute__((visibility("default")))
#endif

AXZL0_EXPORT uint32_t axzl0_axed75_header_size(void) {
    return (uint32_t)sizeof(axed75_header_t);
}

AXZL0_EXPORT void axzl0_phi4_batch_fwd(const uint8_t *in_nibs, int32_t *out_q, size_t n) {
    for (size_t i = 0; i < n; ++i) {
        out_q[i] = axzl0_phi4_fwd(in_nibs[i]);
    }
}

AXZL0_EXPORT void axzl0_phi4_batch_inv(const int32_t *in_q, uint8_t *out_nibs, size_t n) {
    for (size_t i = 0; i < n; ++i) {
        out_nibs[i] = axzl0_phi4_inv(in_q[i]);
    }
}

AXZL0_EXPORT void axzl0_ulpack_phi16_batch_fwd(const uint16_t *in_bf16, uint16_t *out_key, size_t n) {
    for (size_t i = 0; i < n; ++i) {
        out_key[i] = axzl0_ulpack_phi16_fwd(in_bf16[i]);
    }
}

AXZL0_EXPORT void axzl0_ulpack_phi16_batch_inv(const uint16_t *in_key, uint16_t *out_bf16, size_t n) {
    for (size_t i = 0; i < n; ++i) {
        out_bf16[i] = axzl0_ulpack_phi16_inv(in_key[i]);
    }
}

AXZL0_EXPORT void axzl0_rwh4_batch_fwd(int32_t *buf, size_t n_quartets) {
    for (size_t q = 0; q < n_quartets; ++q) {
        axzl0_rwh4_fwd(buf + (q << 2));
    }
}

AXZL0_EXPORT void axzl0_rwh4_batch_inv(int32_t *buf, size_t n_quartets) {
    for (size_t q = 0; q < n_quartets; ++q) {
        axzl0_rwh4_inv(buf + (q << 2));
    }
}

AXZL0_EXPORT void axzl0_givens_batch_fwd(int32_t *u, int32_t *v, size_t n, uint8_t shift_a, uint8_t shift_b) {
    for (size_t i = 0; i < n; ++i) {
        axzl0_givens_lift_fwd(&u[i], &v[i], shift_a, shift_b);
    }
}

AXZL0_EXPORT void axzl0_givens_batch_inv(int32_t *u, int32_t *v, size_t n, uint8_t shift_a, uint8_t shift_b) {
    for (size_t i = 0; i < n; ++i) {
        axzl0_givens_lift_inv(&u[i], &v[i], shift_a, shift_b);
    }
}

/* Wavelet inteiro 5/3 reversivel 0-MUL in-place sobre n par (layout interleaved [even, odd]) */
AXZL0_EXPORT void axzl0_wavelet53_fwd(int32_t *x, size_t n) {
    if (n < 2U) return;
    size_t half = n >> 1;
    /* Predict step (impares) */
    for (size_t i = 0; i < half; ++i) {
        size_t o = (i << 1) + 1U;
        size_t l = (i << 1);
        size_t r = (i + 1U < half) ? ((i + 1U) << 1) : l;
        x[o] -= (x[l] + x[r]) >> 1;
    }
    /* Update step (pares) */
    for (size_t i = 0; i < half; ++i) {
        size_t e = (i << 1);
        size_t dl = (i > 0U) ? ((i << 1) - 1U) : 1U;
        size_t dr = (i << 1) + 1U;
        x[e] += (x[dl] + x[dr] + 2) >> 2;
    }
}

AXZL0_EXPORT void axzl0_wavelet53_inv(int32_t *x, size_t n) {
    if (n < 2U) return;
    size_t half = n >> 1;
    /* Undo update (pares) */
    for (size_t i = 0; i < half; ++i) {
        size_t e = (i << 1);
        size_t dl = (i > 0U) ? ((i << 1) - 1U) : 1U;
        size_t dr = (i << 1) + 1U;
        x[e] -= (x[dl] + x[dr] + 2) >> 2;
    }
    /* Undo predict (impares) */
    for (size_t i = 0; i < half; ++i) {
        size_t o = (i << 1) + 1U;
        size_t l = (i << 1);
        size_t r = (i + 1U < half) ? ((i + 1U) << 1) : l;
        x[o] += (x[l] + x[r]) >> 1;
    }
}

AXZL0_EXPORT void axzl0_mix_4ctx_batch_0mul(const axzl0_luts_t *luts,
                                            const uint16_t *p_glob, const uint16_t *p_nn,
                                            const uint16_t *p_2d,   const uint16_t *p_e8,
                                            uint16_t *out_p, size_t n) {
    for (size_t i = 0; i < n; ++i) {
        out_p[i] = axzl0_mix_4ctx_0mul(luts, p_glob[i], p_nn[i], p_2d[i], p_e8[i]);
    }
}

AXZL0_EXPORT size_t axzl0_arith_encode_bits_0mul(const axzl0_luts_t *luts,
                                                 const uint8_t *bits,
                                                 const uint16_t *probs_p12,
                                                 size_t n_bits,
                                                 uint8_t *out_buf,
                                                 size_t out_cap_bytes) {
    axzl0_arith_enc_t enc;
    axzl0_enc_init(&enc, out_buf, out_cap_bytes);
    for (size_t i = 0; i < n_bits; ++i) {
        axzl0_encode_bit_0mul(&enc, luts, probs_p12[i], bits[i] & 1U);
    }
    size_t total = axzl0_enc_finish(&enc);
    if (enc.overflow) return (size_t)-1;
    return total;
}

AXZL0_EXPORT int axzl0_arith_decode_bits_0mul(const axzl0_luts_t *luts,
                                              const uint8_t *in_buf,
                                              size_t total_bits,
                                              const uint16_t *probs_p12,
                                              size_t n_bits,
                                              uint8_t *out_bits) {
    axzl0_arith_dec_t dec;
    axzl0_dec_init(&dec, in_buf, total_bits);
    for (size_t i = 0; i < n_bits; ++i) {
        out_bits[i] = axzl0_decode_bit_0mul(&dec, luts, probs_p12[i]);
    }
    return 0;
}

/* Codificador/Decodificador adaptativo 0-MUL sobre residuos modulares E2M1 (delta em [-8..+7])
 * Codifica 100% dos residuos sem poda: arvore binaria nz -> gt1 -> sign -> magnitude (0-MUL). */
static inline uint16_t axzl0_adapt_prob_0mul(uint16_t p, uint8_t bit) {
    int32_t pi = (int32_t)p;
    if (bit) {
        pi += (4096 - pi) >> 4;
    } else {
        pi -= pi >> 4;
    }
    if (pi < 1) pi = 1;
    if (pi > 4095) pi = 4095;
    return (uint16_t)pi;
}

AXZL0_EXPORT size_t axzl0_encode_e2m1_residuals_0mul(const axzl0_luts_t *luts,
                                                     const uint8_t *orig_nibs,
                                                     const uint8_t *pred_nibs,
                                                     size_t n,
                                                     uint8_t *out_buf,
                                                     size_t out_cap_bytes) {
    axzl0_arith_enc_t enc;
    axzl0_enc_init(&enc, out_buf, out_cap_bytes);
    uint16_t p_nz[4]  = {1024U, 2048U, 2048U, 3072U};
    uint16_t p_gt1[4] = {1024U, 2048U, 2048U, 3072U};
    uint16_t p_sgn    = 2048U;
    uint16_t p_mag[3] = {2048U, 2048U, 2048U};
    uint32_t ctx = 0U;

    for (size_t i = 0; i < n; ++i) {
        int32_t q_real = axzl0_phi4_fwd(orig_nibs[i]);
        int32_t q_pred = axzl0_phi4_fwd(pred_nibs[i]);
        int32_t d = ((q_real - q_pred + 8) & 0x0F) - 8; /* [-8..+7] */
        uint8_t nz = (d != 0) ? 1U : 0U;
        uint16_t pm_nz = axzl0_mix_4ctx_0mul(luts, p_nz[ctx], p_nz[ctx], p_nz[0], p_nz[3]);
        axzl0_encode_bit_0mul(&enc, luts, pm_nz, nz);
        p_nz[ctx] = axzl0_adapt_prob_0mul(p_nz[ctx], nz);

        if (nz) {
            uint8_t neg = (d < 0) ? 1U : 0U;
            uint32_t ad = (uint32_t)(neg ? (-d) : d); /* 1..8 */
            axzl0_encode_bit_0mul(&enc, luts, p_sgn, neg);
            p_sgn = axzl0_adapt_prob_0mul(p_sgn, neg);

            uint8_t gt1 = (ad > 1U) ? 1U : 0U;
            axzl0_encode_bit_0mul(&enc, luts, p_gt1[ctx], gt1);
            p_gt1[ctx] = axzl0_adapt_prob_0mul(p_gt1[ctx], gt1);
            if (gt1) {
                uint32_t rem = ad - 2U; /* 0..6 (3 bits) */
                for (int b = 2; b >= 0; --b) {
                    uint8_t bit = (uint8_t)((rem >> b) & 1U);
                    axzl0_encode_bit_0mul(&enc, luts, p_mag[b], bit);
                    p_mag[b] = axzl0_adapt_prob_0mul(p_mag[b], bit);
                }
            }
            ctx = (ad == 1U) ? 1U : ((ad <= 2U) ? 2U : 3U);
        } else {
            ctx = 0U;
        }
    }
    size_t total = axzl0_enc_finish(&enc);
    if (enc.overflow) return (size_t)-1;
    return total;
}

AXZL0_EXPORT int axzl0_decode_e2m1_residuals_0mul(const axzl0_luts_t *luts,
                                                  const uint8_t *in_buf,
                                                  size_t total_bits,
                                                  const uint8_t *pred_nibs,
                                                  size_t n,
                                                  uint8_t *out_nibs) {
    axzl0_arith_dec_t dec;
    axzl0_dec_init(&dec, in_buf, total_bits);
    uint16_t p_nz[4]  = {1024U, 2048U, 2048U, 3072U};
    uint16_t p_gt1[4] = {1024U, 2048U, 2048U, 3072U};
    uint16_t p_sgn    = 2048U;
    uint16_t p_mag[3] = {2048U, 2048U, 2048U};
    uint32_t ctx = 0U;

    for (size_t i = 0; i < n; ++i) {
        int32_t q_pred = axzl0_phi4_fwd(pred_nibs[i]);
        uint16_t pm_nz = axzl0_mix_4ctx_0mul(luts, p_nz[ctx], p_nz[ctx], p_nz[0], p_nz[3]);
        uint8_t nz = axzl0_decode_bit_0mul(&dec, luts, pm_nz);
        p_nz[ctx] = axzl0_adapt_prob_0mul(p_nz[ctx], nz);

        int32_t d = 0;
        if (nz) {
            uint8_t neg = axzl0_decode_bit_0mul(&dec, luts, p_sgn);
            p_sgn = axzl0_adapt_prob_0mul(p_sgn, neg);

            uint8_t gt1 = axzl0_decode_bit_0mul(&dec, luts, p_gt1[ctx]);
            p_gt1[ctx] = axzl0_adapt_prob_0mul(p_gt1[ctx], gt1);
            uint32_t ad = 1U;
            if (gt1) {
                uint32_t rem = 0U;
                for (int b = 2; b >= 0; --b) {
                    uint8_t bit = axzl0_decode_bit_0mul(&dec, luts, p_mag[b]);
                    p_mag[b] = axzl0_adapt_prob_0mul(p_mag[b], bit);
                    rem |= ((uint32_t)bit << b);
                }
                ad = rem + 2U;
            }
            d = neg ? -(int32_t)ad : (int32_t)ad;
            ctx = (ad == 1U) ? 1U : ((ad <= 2U) ? 2U : 3U);
        } else {
            ctx = 0U;
        }
        out_nibs[i] = axzl0_reconstruct_e2m1(q_pred, d);
    }
    return 0;
}

/* Codificador/Decodificador ULPack BF16 bit-exato 0-MUL (Exp-Golomb / bitplane sobre ZigZag) */
AXZL0_EXPORT size_t axzl0_encode_bf16_ulpack_0mul(const axzl0_luts_t *luts,
                                                  const uint16_t *orig_bf16,
                                                  const uint16_t *pred_bf16,
                                                  size_t n,
                                                  uint8_t *out_buf,
                                                  size_t out_cap_bytes) {
    axzl0_arith_enc_t enc;
    axzl0_enc_init(&enc, out_buf, out_cap_bytes);
    uint16_t p_nz = 2048U;
    uint16_t p_cls[17];
    uint16_t p_raw[16];
    for (int k = 0; k < 17; ++k) p_cls[k] = 2048U;
    for (int k = 0; k < 16; ++k) p_raw[k] = 2048U;

    for (size_t i = 0; i < n; ++i) {
        uint16_t k_real = axzl0_ulpack_phi16_fwd(orig_bf16[i]);
        uint16_t k_pred = axzl0_ulpack_phi16_fwd(pred_bf16[i]);
        int16_t delta = (int16_t)(k_real - k_pred);
        uint16_t z = axzl0_zigzag16_fwd(delta);
        uint8_t nz = (z != 0U) ? 1U : 0U;
        axzl0_encode_bit_0mul(&enc, luts, p_nz, nz);
        p_nz = axzl0_adapt_prob_0mul(p_nz, nz);
        if (nz) {
            /* Unary bit-length k = floor(log2(z)) em [0..15] */
            int k = 0;
            uint16_t tmp = z;
            while (tmp > 1U) { tmp >>= 1; k++; }
            for (int j = 0; j < k; ++j) {
                axzl0_encode_bit_0mul(&enc, luts, p_cls[j], 1U);
                p_cls[j] = axzl0_adapt_prob_0mul(p_cls[j], 1U);
            }
            if (k < 15) {
                axzl0_encode_bit_0mul(&enc, luts, p_cls[k], 0U);
                p_cls[k] = axzl0_adapt_prob_0mul(p_cls[k], 0U);
            }
            for (int b = k - 1; b >= 0; --b) {
                uint8_t bit = (uint8_t)((z >> b) & 1U);
                axzl0_encode_bit_0mul(&enc, luts, p_raw[b], bit);
                p_raw[b] = axzl0_adapt_prob_0mul(p_raw[b], bit);
            }
        }
    }
    size_t total = axzl0_enc_finish(&enc);
    if (enc.overflow) return (size_t)-1;
    return total;
}

AXZL0_EXPORT int axzl0_decode_bf16_ulpack_0mul(const axzl0_luts_t *luts,
                                               const uint8_t *in_buf,
                                               size_t total_bits,
                                               const uint16_t *pred_bf16,
                                               size_t n,
                                               uint16_t *out_bf16) {
    axzl0_arith_dec_t dec;
    axzl0_dec_init(&dec, in_buf, total_bits);
    uint16_t p_nz = 2048U;
    uint16_t p_cls[17];
    uint16_t p_raw[16];
    for (int k = 0; k < 17; ++k) p_cls[k] = 2048U;
    for (int k = 0; k < 16; ++k) p_raw[k] = 2048U;

    for (size_t i = 0; i < n; ++i) {
        uint16_t k_pred = axzl0_ulpack_phi16_fwd(pred_bf16[i]);
        uint8_t nz = axzl0_decode_bit_0mul(&dec, luts, p_nz);
        p_nz = axzl0_adapt_prob_0mul(p_nz, nz);
        uint16_t z = 0U;
        if (nz) {
            int k = 0;
            while (k < 15) {
                uint8_t b = axzl0_decode_bit_0mul(&dec, luts, p_cls[k]);
                p_cls[k] = axzl0_adapt_prob_0mul(p_cls[k], b);
                if (b == 0U) break;
                k++;
            }
            z = (uint16_t)(1U << k);
            for (int b = k - 1; b >= 0; --b) {
                uint8_t bit = axzl0_decode_bit_0mul(&dec, luts, p_raw[b]);
                p_raw[b] = axzl0_adapt_prob_0mul(p_raw[b], bit);
                z |= (uint16_t)((uint16_t)bit << b);
            }
        }
        int16_t delta = axzl0_zigzag16_inv(z);
        uint16_t k_real = (uint16_t)(k_pred + (uint16_t)delta);
        out_bf16[i] = axzl0_ulpack_phi16_inv(k_real);
    }
    return 0;
}
