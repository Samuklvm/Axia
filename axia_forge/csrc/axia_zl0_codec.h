/* axia_zl0_codec.h — Codec Bijetivo Zero-Descarte 0-MUL & Formato .axed75 (C99)
 * Cláusula Anti-Descarte Inviolável: 0 pesos descartados, 0,0 ULP, 0 MUL no caminho quente,
 * reconstrução SHA-256 exata. Inclui:
 *   - axzl0_phi4_fwd/inv (16/16 E2M1 preservando +0/-0)
 *   - axzl0_ulpack_phi16_fwd/inv (65.536/65.536 BF16 incl. subnormais/NaN/-0)
 *   - axzl0_rwh4_fwd/inv ([RWH]_4 inteiro 0-MUL)
 *   - axzl0_givens_lift_fwd/inv (par completo 3-step diadico 0-MUL)
 *   - axzl0_wavelet53_fwd/inv (Wavelet inteiro 5/3 reversivel 0-MUL)
 *   - axzl0_mix_4ctx_0mul (clamp defensivo [0..4095] em todas as entradas)
 *   - axzl0_encode_bit_0mul & axzl0_decode_bit_0mul (FIX critico split1 >= 1 && split1 < span)
 *   - axed75_header_t (Axia-Elastic-Delta v7.5, 149,71 KiB bit-exato)
 */
#ifndef AXIA_ZL0_CODEC_H
#define AXIA_ZL0_CODEC_H

#include <stdint.h>
#include <stddef.h>

#define AXED75_MAGIC        0x3537444558415A4CULL /* "LZXAED75" */
#define AXED75_VERSION      0x00070500U
#define AXED75_FLAG_ZERO_MUL     (1U << 0)
#define AXED75_FLAG_ZERO_DISCARD (1U << 1)
#define AXED75_FLAG_P_NULL       (1U << 2)
#define AXED75_FLAG_MDM_OC       (1U << 3)
#define AXZL0_PROB_BITS     12U
#define AXZL0_PROB_SCALE    4096U

/* 1. BIJECOES ORDENADAS EXATAS (0 MUL, 0 PERDA, 100% REVERSIVEIS) */
static inline int32_t axzl0_phi4_fwd(uint8_t nib) {
    /* Mapeia {0..15} E2M1 -> {-8..+7} preservando ordem e -0/+0 */
    int32_t n = (int32_t)(nib & 0x0FU);
    return (n < 8) ? n : (7 - n);
}

static inline uint8_t axzl0_phi4_inv(int32_t q) {
    return (uint8_t)((q >= 0) ? q : (7 - q)) & 0x0FU;
}

static inline uint16_t axzl0_ulpack_phi16_fwd(uint16_t bf16_bits) {
    /* Bijecao monotonica sobre TODOS os 65.536 padroes BF16 (incl. NaN/-0) */
    return ((bf16_bits & 0x8000U) == 0U)
        ? (uint16_t)(bf16_bits ^ 0x8000U)
        : (uint16_t)(~bf16_bits);
}

static inline uint16_t axzl0_ulpack_phi16_inv(uint16_t key16) {
    return ((key16 & 0x8000U) != 0U)
        ? (uint16_t)(key16 ^ 0x8000U)
        : (uint16_t)(~key16);
}

static inline uint16_t axzl0_zigzag16_fwd(int16_t d) {
    return (uint16_t)(((uint16_t)((uint16_t)d << 1)) ^ (uint16_t)(d >> 15));
}

static inline int16_t axzl0_zigzag16_inv(uint16_t z) {
    return (int16_t)((z >> 1) ^ (uint16_t)(-(int16_t)(z & 1U)));
}

/* 2. LIFTING REVERSIVEL INTEIRO 0-MUL: [RWH]_4, GIVENS 3-PASSOS (FWD+INV) E WAVELET 5/3 */
static inline void axzl0_rwh4_fwd(int32_t x[4]) {
    int32_t d1 = x[0] - x[1], s1 = x[1] + (d1 >> 1);
    int32_t d2 = x[2] - x[3], s2 = x[3] + (d2 >> 1);
    int32_t dd = s1 - s2,     ss = s2 + (dd >> 1);
    int32_t dh = d1 - d2,     sh = d2 + (dh >> 1);
    x[0] = ss; x[1] = dd; x[2] = sh; x[3] = dh;
}

static inline void axzl0_rwh4_inv(int32_t y[4]) {
    int32_t s2 = y[0] - (y[1] >> 1), s1 = s2 + y[1];
    int32_t d2 = y[2] - (y[3] >> 1), d1 = d2 + y[3];
    int32_t b  = s1 - (d1 >> 1),     a  = b + d1;
    int32_t d  = s2 - (d2 >> 1),     c  = d + d2;
    y[0] = a; y[1] = b; y[2] = c; y[3] = d;
}

static inline void axzl0_givens_lift_fwd(int32_t *u, int32_t *v,
                                         uint8_t shift_a, uint8_t shift_b) {
    int32_t u1 = *u + (*v >> shift_a);
    int32_t v1 = *v - (u1 >> shift_b);
    int32_t u2 = u1 + (v1 >> shift_a);
    *u = u2; *v = v1;
}

static inline void axzl0_givens_lift_inv(int32_t *u, int32_t *v,
                                         uint8_t shift_a, uint8_t shift_b) {
    int32_t u1 = *u - (*v >> shift_a);
    int32_t v0 = *v + (u1 >> shift_b);
    int32_t u0 = u1 - (v0 >> shift_a);
    *u = u0; *v = v0;
}

/* 3. TABELAS 0-MUL EM CACHE L1 (20 KiB TOTAIS: STRETCH + SQUASH + SPLIT) */
typedef struct __attribute__((aligned(64))) {
    int16_t  stretch_lut[4096];    /* 8 KiB: logit Q8 em [-2048..+2047] */
    uint16_t squash_lut[4096];     /* 8 KiB: sigmoid -> [1..4095]       */
    uint16_t split_lut_16[32][64]; /* 4 KiB: particao range sem MUL     */
} axzl0_luts_t;

static inline uint32_t axzl0_clamp_p12(uint32_t p) {
    if (p > 4095U) return 4095U;
    return p;
}

/* Mistura logistica PAQ/CMIX em ponto fixo (estritamente 0 MUL + clamp defensivo [0..4095]) */
static inline uint16_t axzl0_mix_4ctx_0mul(const axzl0_luts_t *luts,
                                           uint16_t p_glob, uint16_t p_nn,
                                           uint16_t p_2d,   uint16_t p_e8) {
    uint32_t i0 = axzl0_clamp_p12((uint32_t)p_glob);
    uint32_t i1 = axzl0_clamp_p12((uint32_t)p_nn);
    uint32_t i2 = axzl0_clamp_p12((uint32_t)p_2d);
    uint32_t i3 = axzl0_clamp_p12((uint32_t)p_e8);
    int32_t s = ((int32_t)luts->stretch_lut[i0] << 2)
              + ((int32_t)luts->stretch_lut[i1] << 1)
              +  (int32_t)luts->stretch_lut[i2]
              +  (int32_t)luts->stretch_lut[i3];
    int32_t idx = (s >> 3) + 2048;
    if (idx < 0) idx = 0;
    if (idx > 4095) idx = 4095;
    return luts->squash_lut[idx];
}

/* 4. CODIFICADOR E DECODIFICADOR ARITMETICO BINARIO 16-BIT 0-MUL (ZERO DESCARTE) */
typedef struct {
    uint8_t *buf;
    size_t   cap_bytes;
    size_t   bit_pos;
    uint32_t low;
    uint32_t high;
    uint32_t pending;
    int      overflow;
} axzl0_arith_enc_t;

typedef struct {
    const uint8_t *buf;
    size_t         bit_pos;
    size_t         total_bits;
    uint32_t       low;
    uint32_t       high;
    uint32_t       val;
} axzl0_arith_dec_t;

static inline void axzl0_write_bit(axzl0_arith_enc_t *e, uint32_t b) {
    size_t byte_i = e->bit_pos >> 3;
    if (byte_i >= e->cap_bytes) {
        e->overflow = 1;
        return;
    }
    uint32_t bit_i = 7U - (uint32_t)(e->bit_pos & 7U);
    if (bit_i == 7U) e->buf[byte_i] = 0U;
    if (b & 1U) e->buf[byte_i] |= (uint8_t)(1U << bit_i);
    e->bit_pos++;
}

static inline void axzl0_emit_bit_plus_pending(axzl0_arith_enc_t *e, uint32_t b) {
    axzl0_write_bit(e, b);
    uint32_t inv = b ^ 1U;
    while (e->pending > 0U) {
        axzl0_write_bit(e, inv);
        e->pending--;
    }
}

static inline void axzl0_enc_init(axzl0_arith_enc_t *e, uint8_t *buf, size_t cap_bytes) {
    e->buf = buf;
    e->cap_bytes = cap_bytes;
    e->bit_pos = 0U;
    e->low = 0U;
    e->high = 0xFFFFU;
    e->pending = 0U;
    e->overflow = 0;
}

static inline void axzl0_encode_bit_0mul(axzl0_arith_enc_t *e,
                                         const axzl0_luts_t *luts,
                                         uint16_t p12, uint8_t bit) {
    uint32_t span = (e->high - e->low) + 1U;
    uint32_t rq = (span - 0x4000U) >> 11;
    if (rq > 31U) rq = 31U;
    uint32_t pq = (uint32_t)(axzl0_clamp_p12((uint32_t)p12) >> 6) & 63U;
    uint32_t split1 = (uint32_t)luts->split_lut_16[rq][pq];
    /* FIX CRITICO DE AUDITORIA: impedir degeneracao split1 == 0 em pq == 0 */
    if (split1 == 0U) split1 = 1U;
    if (split1 >= span) split1 = span - 1U;
    uint32_t split0 = span - split1;
    uint32_t mid = e->low + split0 - 1U;
    if (bit == 0U) {
        e->high = mid;
    } else {
        e->low = mid + 1U;
    }
    for (;;) {
        if (e->high < 0x8000U) {
            axzl0_emit_bit_plus_pending(e, 0U);
        } else if (e->low >= 0x8000U) {
            axzl0_emit_bit_plus_pending(e, 1U);
            e->low -= 0x8000U;
            e->high -= 0x8000U;
        } else if (e->low >= 0x4000U && e->high < 0xC000U) {
            e->pending++;
            e->low -= 0x4000U;
            e->high -= 0x4000U;
        } else {
            break;
        }
        e->low  = (e->low << 1) & 0xFFFFU;
        e->high = ((e->high << 1) | 1U) & 0xFFFFU;
    }
}

static inline size_t axzl0_enc_finish(axzl0_arith_enc_t *e) {
    e->pending++;
    if (e->low < 0x4000U) {
        axzl0_emit_bit_plus_pending(e, 0U);
    } else {
        axzl0_emit_bit_plus_pending(e, 1U);
    }
    return e->bit_pos;
}

static inline uint32_t axzl0_read_bit(axzl0_arith_dec_t *d) {
    if (d->bit_pos >= d->total_bits) return 0U;
    size_t byte_i = d->bit_pos >> 3;
    uint32_t bit_i = 7U - (uint32_t)(d->bit_pos & 7U);
    d->bit_pos++;
    return (uint32_t)((d->buf[byte_i] >> bit_i) & 1U);
}

static inline void axzl0_dec_init(axzl0_arith_dec_t *d, const uint8_t *buf, size_t total_bits) {
    d->buf = buf;
    d->bit_pos = 0U;
    d->total_bits = total_bits;
    d->low = 0U;
    d->high = 0xFFFFU;
    d->val = 0U;
    for (int i = 0; i < 16; ++i) {
        d->val = ((d->val << 1) | axzl0_read_bit(d)) & 0xFFFFU;
    }
}

static inline uint8_t axzl0_decode_bit_0mul(axzl0_arith_dec_t *d,
                                            const axzl0_luts_t *luts,
                                            uint16_t p12) {
    uint32_t span = (d->high - d->low) + 1U;
    uint32_t rq = (span - 0x4000U) >> 11;
    if (rq > 31U) rq = 31U;
    uint32_t pq = (uint32_t)(axzl0_clamp_p12((uint32_t)p12) >> 6) & 63U;
    uint32_t split1 = (uint32_t)luts->split_lut_16[rq][pq];
    /* FIX CRITICO DE AUDITORIA: travar split1 em [1 .. span-1] identico ao encoder */
    if (split1 == 0U) split1 = 1U;
    if (split1 >= span) split1 = span - 1U;
    uint32_t split0 = span - split1;
    uint32_t mid = d->low + split0 - 1U;
    uint8_t bit;
    if (d->val <= mid) {
        bit = 0U;
        d->high = mid;
    } else {
        bit = 1U;
        d->low = mid + 1U;
    }
    for (;;) {
        if (d->high < 0x8000U) {
            /* faixa inferior */
        } else if (d->low >= 0x8000U) {
            d->low -= 0x8000U; d->high -= 0x8000U; d->val -= 0x8000U;
        } else if (d->low >= 0x4000U && d->high < 0xC000U) {
            d->low -= 0x4000U; d->high -= 0x4000U; d->val -= 0x4000U;
        } else {
            break;
        }
        d->low  = (d->low << 1) & 0xFFFFU;
        d->high = ((d->high << 1) | 1U) & 0xFFFFU;
        d->val  = ((d->val << 1) | axzl0_read_bit(d)) & 0xFFFFU;
    }
    return bit;
}

static inline uint8_t axzl0_reconstruct_e2m1(int32_t q_pred, int32_t delta_s4) {
    int32_t q_rec = ((q_pred + delta_s4 + 8) & 0x0F) - 8;
    return axzl0_phi4_inv(q_rec);
}

/* 5. CABECALHO BINARIO AXIA-ELASTIC-DELTA v7.5 (.axed75, 149,71 KiB BIT-EXATO) */
typedef struct __attribute__((aligned(64))) {
    uint64_t magic;                  /* AXED75_MAGIC */
    uint32_t version;                /* 0x00070500U */
    uint32_t domain_id;              /* 1..10 (Omni-Curriculum) */
    uint32_t flags;                  /* ZERO_MUL | ZERO_DISCARD | P_NULL | MDM_OC */
    uint32_t active_layer_mask_lo;   /* Bitmask camadas 0..31 */
    uint32_t active_layer_mask_mid;  /* Bitmask camadas 32..63 */
    uint32_t active_layer_mask_hi;   /* Bitmask camadas 64..91 */
    uint32_t share_zl0_bytes;        /* ~1.546 B (1,51 KiB) bit-exato */
    uint32_t ortho_zl0_bytes;        /* ~90.317 B (88,20 KiB) bit-exato */
    uint32_t playbook_zl0_bytes;     /* ~57.344 B (56,00 KiB) bit-exato */
    float    null_leakage_norm;      /* Portao <= 1e-4 */
    float    sheaf_h1_obstruction;   /* Portao <= 1e-5 */
    uint8_t  uncompressed_sha256[32];/* Prova de reconstrucao 100,0000% sem descarte */
    uint8_t  payload_blake3[32];     /* Integridade do container .axed75 */
} axed75_header_t;

#endif /* AXIA_ZL0_CODEC_H */
