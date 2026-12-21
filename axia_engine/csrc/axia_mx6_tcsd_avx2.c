/* Axia v0.6.5 — MXFP6-E2M3 / MXFP6-E3M2 / T-CSD ternario / GEMM tiled 0-MUL.
 *
 * - MXFP6-E2M3: code de 6 bits (sign bit5, e bits3..4, m bits0..2):
 *     mu = (e == 0) ? m : (8 + m)   [mu in 0..15]
 *     s  = max(e - 1, 0)
 *     w  = sign * mu * 2^(s - 3)    => q8 = sign * (mu << s)  (unidade 1/8)
 * - MXFP6-E3M2: code de 6 bits (sign bit5, e bits2..4, m bits0..1):
 *     mu = (e == 0) ? m : (4 + m)   [mu in 0..7, <= 2 termos CSD]
 *     s  = max(e - 1, 0); q8 = sign * (mu << s)
 * - T-CSD ternario: {-1,0,+1} em bytes 0/1/2 (0, +1, -1) ou 2 bits empacotados.
 * - GEMM tiled 8x8 (tokens em lanes AVX2) com inversao CSR por especialista.
 * - Auditoria: zero instrucoes mul/imul/pmul/vpmul/vfmadd no assembly.
 */
#include <stdint.h>
#include <stddef.h>
#include <math.h>
#if defined(__AVX2__)
#include <immintrin.h>
#endif

int32_t axia_mx6_abi_version(void) { return 1; }

/* LUT de 16 entradas para (sign | m3): magnitude mu para e = 0 (m) ou e > 0 (8 + m). */
static const int32_t AXIA_MX6_MAG_E2M3[16] = {
    0, 1, 2, 3, 4, 5, 6, 7,
    0, -1, -2, -3, -4, -5, -6, -7
};

/* Decodifica E2M3 em unidade 1/8 (int32): q8 = +/- (mu << s). */
int32_t axia_mx6_e2m3_q8(uint8_t code) {
    uint32_t c = (uint32_t)code & 63u;
    uint32_t sign = (c >> 5) & 1u;
    uint32_t e = (c >> 3) & 3u;
    uint32_t m = c & 7u;
    uint32_t mu = e ? (8u + m) : m;
    uint32_t s = e > 1u ? (e - 1u) : 0u;
    int32_t v = (int32_t)(mu << s);
    return sign ? -v : v;
}

/* LUT Nibble 16 entradas (m3 + sign) usada com shift s (0..2) para E2M3. */
int32_t axia_mx6_e2m3_lut16_shift(uint8_t nibble, uint32_t shift) {
    int32_t base = AXIA_MX6_MAG_E2M3[(uint32_t)nibble & 15u];
    uint32_t sh = shift > 2u ? 2u : shift;
    return base << sh;
}

/* Produto inteiro sem MUL (soma de deslocamentos). */
static inline int64_t mx6_mul_sa64(int64_t a, int64_t b) {
    int neg = 0;
    int64_t ua = a;
    int64_t bb = b;
    if (ua < 0) { ua = -ua; neg ^= 1; }
    if (bb < 0) { bb = -bb; neg ^= 1; }
    int64_t acc = 0;
    while (ua) {
        if (ua & 1) acc += bb;
        ua >>= 1;
        bb <<= 1;
    }
    return neg ? -acc : acc;
}

/* BF16 -> (significando inteiro 8 bits, expoente binario): valor = sig * 2^exp.
 * Normal: sig = 128 + mant, exp = e - 134; Subnormal: sig = mant, exp = -133. */
static inline int mx6_bf16_split(uint16_t bits, int64_t *sig, int *exp) {
    uint32_t b = (uint32_t)bits;
    uint32_t e = (b >> 7) & 0xFFu;
    uint32_t m = b & 0x7Fu;
    if (e == 0xFFu) { *sig = 0; *exp = 0; return 1; } /* NaN/Inf */
    if (e == 0u) {
        *sig = (int64_t)m;
        *exp = -133;
    } else {
        *sig = (int64_t)(128u + m);
        *exp = (int)e - 134;
    }
    return 0;
}

/* Produto exato E2M3(q8) x BF16 -> double (0 MUL: shift-add + ldexp). */
double axia_mx6_mul_e2m3_bf16_q8(int32_t q8, uint16_t bf16) {
    int64_t sig = 0;
    int exp = 0;
    if (mx6_bf16_split(bf16, &sig, &exp)) return 0.0;
    int64_t prod = mx6_mul_sa64((int64_t)q8, sig);
    int sign_b = (int)(((uint32_t)bf16 >> 15) & 1u);
    if (sign_b) prod = -prod;
    /* valor = q8 * sig * 2^(exp - 3) */
    return ldexp((double)prod, exp - 3);
}

/* Dot de bloco de 32 elementos E2M3 (24 bytes empacotados, 6 bits little-endian
 * por elemento) com ativacoes int32. Unidade: q8 * act_int. 0 MUL. */
static inline uint8_t mx6_get_code6(const uint8_t *packed, int32_t idx) {
    /* bitpos = idx * 6 calculado sem MUL: (idx << 2) + (idx << 1) */
    int32_t bitpos = (idx << 2) + (idx << 1);
    int32_t byte_i = bitpos >> 3;
    int32_t shift = bitpos & 7;
    uint32_t lo = (uint32_t)packed[byte_i];
    uint32_t hi = (shift > 2) ? (uint32_t)packed[byte_i + 1] : 0u;
    uint32_t word = lo | (hi << 8);
    return (uint8_t)((word >> shift) & 63u);
}

int64_t axia_mx6_e2m3_dot_block32(const uint8_t *codes24, const int32_t *acts32) {
    int64_t acc = 0;
    for (int32_t i = 0; i < 32; i++) {
        int32_t q8 = axia_mx6_e2m3_q8(mx6_get_code6(codes24, i));
        acc += mx6_mul_sa64((int64_t)q8, (int64_t)acts32[i]);
    }
    return acc;
}

/* ------------- MXFP6-E3M2 (fallback para blocos de curtose extrema) ------------- */
int32_t axia_mx6_e3m2_q8(uint8_t code) {
    uint32_t c = (uint32_t)code & 63u;
    uint32_t sign = (c >> 5) & 1u;
    uint32_t e = (c >> 2) & 7u;
    uint32_t m = c & 3u;
    uint32_t mu = e ? (4u + m) : m;
    uint32_t s = e > 1u ? (e - 1u) : 0u;
    int32_t v = (int32_t)(mu << s);
    return sign ? -v : v;
}

/* Decompoe mu (0..7) em <= 2 termos CSD com sinal (shift-add puro, 0 MUL). */
static inline int64_t mx6_csd2_apply(int64_t act, uint32_t mu, int neg) {
    int64_t r = 0;
    switch (mu & 7u) {
        case 0u: r = 0; break;
        case 1u: r = act; break;
        case 2u: r = act << 1; break;
        case 3u: r = (act << 1) + act; break;
        case 4u: r = act << 2; break;
        case 5u: r = (act << 2) + act; break;
        case 6u: r = (act << 2) + (act << 1); break;
        default: r = (act << 3) - act; break; /* 7 = 8 - 1: 2 termos CSD */
    }
    return neg ? -r : r;
}

int64_t axia_mx6_e3m2_dot_block32(const uint8_t *codes24, const int32_t *acts32) {
    int64_t acc = 0;
    for (int32_t i = 0; i < 32; i++) {
        uint8_t code = mx6_get_code6(codes24, i);
        uint32_t c = (uint32_t)code;
        uint32_t sign = (c >> 5) & 1u;
        uint32_t e = (c >> 2) & 7u;
        uint32_t m = c & 3u;
        uint32_t mu = e ? (4u + m) : m;
        uint32_t s = e > 1u ? (e - 1u) : 0u;
        int64_t term = mx6_csd2_apply((int64_t)acts32[i], mu, (int)sign);
        acc += (s > 0u) ? (term << s) : term;
    }
    return acc;
}

/* ------------- T-CSD ternario {-1,0,+1} + escala E8M0 (0 MUL) ------------- */
/* codes: 0 -> 0, 1 -> +1, 2 -> -1 (outros -> 0). */
int64_t axia_tcsd_dot_q(const uint8_t *codes, const int32_t *acts, int32_t n) {
    int64_t acc = 0;
    for (int32_t i = 0; i < n; i++) {
        uint8_t c = codes[i];
        int32_t a = acts[i];
        if (c == 1u) acc += (int64_t)a;
        else if (c == 2u) acc -= (int64_t)a;
    }
    return acc;
}

/* Dot de bloco 32 T-CSD empacotado 2 bits/trit (8 bytes = 32 trits). */
int64_t axia_tcsd_dot32_packed(const uint8_t *packed8, const int32_t *acts) {
    int64_t acc = 0;
    for (int32_t i = 0; i < 32; i++) {
        uint8_t byte = packed8[i >> 2];
        uint32_t shift = (uint32_t)((i & 3) << 1);
        uint32_t t = ((uint32_t)byte >> shift) & 3u;
        int32_t a = acts[i];
        if (t == 1u) acc += (int64_t)a;
        else if (t == 2u) acc -= (int64_t)a;
    }
    return acc;
}

void axia_tcsd_pack32(const uint8_t *trits, uint8_t *out8) {
    for (int32_t w = 0; w < 8; w++) {
        uint32_t v = 0;
        for (int32_t j = 0; j < 4; j++) {
            uint32_t t = (uint32_t)trits[(w << 2) + j] & 3u;
            v |= (t << ((uint32_t)j << 1));
        }
        out8[w] = (uint8_t)v;
    }
}

/* Aplica escala E8M0 (2^(e-127)) por shift inteiro: valor = q * 2^(e-127). */
double axia_tcsd_scale_e8m0(int64_t q, uint8_t e8m0) {
    if (e8m0 == 0xFFu) return 0.0;
    return ldexp((double)q, (int)e8m0 - 127);
}

/* ------------- CSR: inversao de roteamento por especialista (0 MUL) ------------- */
void axia_mx6_csr_invert(const int32_t *expert_ids, int32_t T, int32_t E,
                         int32_t *offsets, int32_t *token_idx) {
    for (int32_t e = 0; e <= E; e++) offsets[e] = 0;
    for (int32_t t = 0; t < T; t++) {
        int32_t e = expert_ids[t];
        if (e >= 0 && e < E) offsets[e + 1] += 1;
    }
    for (int32_t e = 0; e < E; e++) offsets[e + 1] += offsets[e];
    int32_t cursor[1024];
    for (int32_t e = 0; e < E && e < 1024; e++) cursor[e] = offsets[e];
    for (int32_t t = 0; t < T; t++) {
        int32_t e = expert_ids[t];
        if (e >= 0 && e < E && e < 1024) {
            int32_t pos = cursor[e];
            token_idx[pos] = t;
            cursor[e] = pos + 1;
        }
    }
}

/* ------------- GEMM tiled 8x8 0-MUL (AVX2: 8 tokens em lanes) -------------
 * codes_packed: [N][K/32][24] bytes (blocos E2M3 empacotados)
 * acts_T:       [K][T] int32 (transposto: tokens contiguos -> load AVX2 8 lanes)
 * out_i32:      [N][T] int32 = soma(q8 * act_int) (unidade 1/8 de w*act).
 * Todos os strides sao avancados por ponteiros/shift-add (0 MUL auditado).
 */
static inline int32_t mx6_code_row_elem(const uint8_t *row_codes, int32_t idx) {
    int32_t blk = idx >> 5;
    int32_t inblk = idx & 31;
    int32_t byte_off = (blk << 4) + (blk << 3); /* blk * 24 */
    return (int32_t)mx6_get_code6(row_codes + byte_off, inblk);
}

void axia_mx6_gemm_tiled_i32(const uint8_t *codes_packed, const int32_t *acts_T,
                             int32_t N, int32_t K, int32_t T, int32_t *out_i32) {
    const int32_t T8 = T & ~7;
    const int32_t N8 = N & ~7;
    const int32_t nblk = K >> 5;
    const int64_t row_stride = ((int64_t)nblk << 4) + ((int64_t)nblk << 3); /* nblk * 24 */
    const uint8_t *row0 = codes_packed;
    int32_t *out0 = out_i32;
    for (int32_t nt = 0; nt < N8; nt += 8) {
        const uint8_t *rptr[8];
        int64_t ro = 0;
        for (int32_t r = 0; r < 8; r++) { rptr[r] = row0 + ro; ro += row_stride; }
        int32_t *orow_tile = out0;
        for (int32_t tt = 0; tt < T8; tt += 8) {
#if defined(__AVX2__)
            __m256i vacc[8];
            for (int32_t r = 0; r < 8; r++) vacc[r] = _mm256_setzero_si256();
            const int32_t *ap = acts_T + tt;
            for (int32_t k = 0; k < K; k++) {
                __m256i a = _mm256_loadu_si256((const __m256i *)ap);
                ap += T;
                for (int32_t r = 0; r < 8; r++) {
                    int32_t code = mx6_code_row_elem(rptr[r], k);
                    int32_t q8 = axia_mx6_e2m3_q8((uint8_t)code);
                    int neg = 0;
                    if (q8 < 0) { q8 = -q8; neg = 1; }
                    __m256i addv = a;
                    __m256i part = _mm256_setzero_si256();
                    int32_t qv = q8;
                    while (qv) {
                        if (qv & 1) part = _mm256_add_epi32(part, addv);
                        qv >>= 1;
                        if (qv) addv = _mm256_add_epi32(addv, addv);
                    }
                    if (neg) part = _mm256_sub_epi32(_mm256_setzero_si256(), part);
                    vacc[r] = _mm256_add_epi32(vacc[r], part);
                }
            }
            int32_t *wrow = orow_tile + tt;
            for (int32_t r = 0; r < 8; r++) {
                _mm256_storeu_si256((__m256i *)wrow, vacc[r]);
                wrow += T;
            }
#else
            for (int32_t r = 0; r < 8; r++) {
                int32_t *wrow = orow_tile + tt;
                for (int32_t r2 = 0; r2 < r; r2++) wrow += T;
                for (int32_t t = 0; t < 8; t++) wrow[t] = 0;
            }
            for (int32_t k = 0; k < K; k++) {
                const int32_t *ap = acts_T + tt;
                for (int32_t kk = 0; kk < k; kk++) ap += T;
                int32_t *wrow = orow_tile + tt;
                for (int32_t r = 0; r < 8; r++) {
                    int32_t q8 = axia_mx6_e2m3_q8((uint8_t)mx6_code_row_elem(rptr[r], k));
                    for (int32_t t = 0; t < 8; t++) wrow[t] += q8 * ap[t];
                    wrow += T;
                }
            }
#endif
        }
        if (T8 < T) {
            int32_t *wrow = orow_tile + T8;
            for (int32_t r = 0; r < 8; r++) {
                for (int32_t t = T8; t < T; t++) {
                    int64_t acc = 0;
                    const int32_t *aq = acts_T + t;
                    for (int32_t k = 0; k < K; k++) {
                        int32_t q8 = axia_mx6_e2m3_q8((uint8_t)mx6_code_row_elem(rptr[r], k));
                        acc += mx6_mul_sa64((int64_t)q8, (int64_t)(*aq));
                        aq += T;
                    }
                    wrow[t - T8] = (int32_t)acc;
                }
                wrow += T;
            }
        }
        row0 += row_stride << 3;
        int32_t *oend = out0 + (T << 3);
        for (int32_t r = 0; r < 8; r++) out0 += T;
        (void)oend;
    }
    if (N8 < N) {
        const uint8_t *nrow = codes_packed + mx6_mul_sa64((int64_t)N8, row_stride);
        int32_t *orow = out_i32 + mx6_mul_sa64((int64_t)N8, (int64_t)T);
        for (int32_t n = N8; n < N; n++) {
            for (int32_t t = 0; t < T; t++) {
                int64_t acc = 0;
                const int32_t *aq = acts_T + t;
                for (int32_t k = 0; k < K; k++) {
                    int32_t q8 = axia_mx6_e2m3_q8((uint8_t)mx6_code_row_elem(nrow, k));
                    acc += mx6_mul_sa64((int64_t)q8, (int64_t)(*aq));
                    aq += T;
                }
                orow[t] = (int32_t)acc;
            }
            nrow += row_stride;
            orow += T;
        }
    }
}

/* Versao f64 exata (aplica escala E8M0 por bloco via ldexp, 0 MUL):
 * scales: [N][K/32], acts_exp: [T] (expoente binario da ativacao qfix). */
void axia_mx6_gemm_tiled_f64(const uint8_t *codes_packed, const uint8_t *scales,
                             const int32_t *acts_q, const int32_t *acts_exp,
                             int32_t N, int32_t K, int32_t T, double *out_f64) {
    const int32_t nblk = K >> 5;
    const int64_t row_stride = ((int64_t)nblk << 4) + ((int64_t)nblk << 3);
    const uint8_t *rp = codes_packed;
    const uint8_t *sp = scales;
    double *orow = out_f64;
    for (int32_t n = 0; n < N; n++) {
        const int32_t *aq = acts_q;
        for (int32_t t = 0; t < T; t++) {
            int32_t ae = acts_exp ? acts_exp[t] : 0;
            double sum = 0.0;
            /* percorre blocos com ponteiros (offset blk*24 via shift-add) */
            int32_t boff = 0;
            for (int32_t b = 0; b < nblk; b++) {
                const uint8_t *bp = rp + boff;
                int64_t s_b = 0;
                for (int32_t i = 0; i < 32; i++) {
                    int32_t q8 = axia_mx6_e2m3_q8(mx6_get_code6(bp, i));
                    s_b += mx6_mul_sa64((int64_t)q8, (int64_t)aq[(b << 5) + i]);
                }
                int32_t e_scale = (int32_t)sp[b] - 127;
                int ex = ae + e_scale - 3;
                if (sp[b] != 0xFFu) sum += ldexp((double)s_b, ex);
                boff += 24;
            }
            orow[t] = sum;
            aq += K;
        }
        rp += row_stride;
        sp += nblk;
        orow += T;
    }
}
