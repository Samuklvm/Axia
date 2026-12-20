/* EXP-029 — MX4-BitExact-NullAblate: kernel C 0-MUL bit-exato
 *
 * - Blocos OCP MXFP4: 16 B (32 nibbles E2M1) + escala E8M0;
 * - Ativacoes E4M3 * 2^9 em int32 (max |S_b| = 88.080.384, folga 24,38x);
 * - Super-Acumulador de Kulisch i128 ancorado em E_max - 92;
 * - Sentinela E8M0 0xFF -> QNaN (nan_flag=1);
 * - Multiplicador BF16 Tier-0 via Nibble-LUT de 16 entradas (0 MUL).
 *
 * Auditoria: zero instrucoes mul/imul/pmul/vpmul/vfmadd no assembly.
 */
#include <stdint.h>
#include <stddef.h>
#include <math.h>

typedef __int128 i128;

/* E2M1 (4 bits) -> valor * 2 (int8): [0, .5, 1, 1.5, 2, 3, 4, 6] com sinal */
static const int8_t AXIA_E2M1_X2[16] = {
    0, 1, 2, 3, 4, 6, 8, 12,
    0, -1, -2, -3, -4, -6, -8, -12
};

int32_t axia_mx4_abi_version(void) { return 1; }

int32_t axia_mx4_e2m1_x2(uint8_t code) {
    return (int32_t)AXIA_E2M1_X2[code & 15u];
}

/* Produto inteiro sem MUL (soma de deslocamentos). */
static inline int64_t mx4_mul_sa64(int64_t a, int64_t b) {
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

/* Dot exato de um bloco MXFP4 (32 elementos): S_b = sum(e2m1_x2 * act_int).
 * Unidade: 1024 x valor real por elemento; max |S_b| = 88.080.384. */
int32_t axia_mx4_dot_block32(const uint8_t *block16, uint8_t scale_e8m0,
                             const int32_t *act32, uint32_t *nan_flag) {
    if (nan_flag) *nan_flag = 0;
    if (scale_e8m0 == 0xFFu) {
        if (nan_flag) *nan_flag = 1u;
        return 0;
    }
    int64_t acc = 0;
    const uint8_t *bp = block16;
    const int32_t *ap = act32;
    for (int32_t i = 0; i < 16; i++) {
        uint8_t byte = *bp++;
        int32_t lo = (int32_t)(byte & 15u);
        int32_t hi = (int32_t)((byte >> 4) & 15u);
        acc += mx4_mul_sa64((int64_t)AXIA_E2M1_X2[lo], (int64_t)(*ap++));
        acc += mx4_mul_sa64((int64_t)AXIA_E2M1_X2[hi], (int64_t)(*ap++));
    }
    return (int32_t)acc;
}

/* Super-Acumulador de Kulisch i128 ancorado em E_max - 92.
 * Termos: P_i = e2m1_x2 * act_int com expoente base E_scale = scale - 127 - 10.
 * E_max = E_scale + bmax (bmax = piso(log2(max |P_i|))).
 * acc = sum_i (P_i << (92 - bmax)), isto e, valor real = acc * 2^(E_max - 92).
 * Saida: hi/lo 64 bits do i128, anchor = E_max - 92, bmax, nan_flag. */
void axia_mx4_kulisch_block32(const uint8_t *block16, uint8_t scale_e8m0,
                              const int32_t *act32, int64_t *out_hi, int64_t *out_lo,
                              int32_t *out_anchor, int32_t *out_bmax, uint32_t *nan_flag) {
    if (nan_flag) *nan_flag = 0;
    if (scale_e8m0 == 0xFFu) {
        if (nan_flag) *nan_flag = 1u;
        if (out_hi) *out_hi = 0;
        if (out_lo) *out_lo = 0;
        if (out_anchor) *out_anchor = 0;
        if (out_bmax) *out_bmax = 0;
        return;
    }
    int64_t terms[32];
    int64_t maxabs = 0;
    const uint8_t *bp = block16;
    const int32_t *ap = act32;
    for (int32_t i = 0; i < 16; i++) {
        uint8_t byte = *bp++;
        int32_t lo = (int32_t)(byte & 15u);
        int32_t hi = (int32_t)((byte >> 4) & 15u);
        int64_t p0 = mx4_mul_sa64((int64_t)AXIA_E2M1_X2[lo], (int64_t)(*ap++));
        int64_t p1 = mx4_mul_sa64((int64_t)AXIA_E2M1_X2[hi], (int64_t)(*ap++));
        terms[2 * i] = p0;
        terms[2 * i + 1] = p1;
        int64_t a0 = p0 < 0 ? -p0 : p0;
        int64_t a1 = p1 < 0 ? -p1 : p1;
        if (a0 > maxabs) maxabs = a0;
        if (a1 > maxabs) maxabs = a1;
    }
    int32_t bmax = 0;
    if (maxabs > 0) {
        int64_t t = maxabs;
        while (t >>= 1) bmax++;
    }
    int32_t shift = 92 - bmax;
    i128 acc = 0;
    for (int32_t i = 0; i < 32; i++) {
        acc += ((i128)terms[i]) << shift;
    }
    int32_t base_exp = (int32_t)scale_e8m0 - 137;
    int32_t anchor = base_exp + bmax - 92;
    uint64_t lo = (uint64_t)acc;
    int64_t hi = (int64_t)(acc >> 64);
    if (out_hi) *out_hi = hi;
    if (out_lo) *out_lo = (int64_t)lo;
    if (out_anchor) *out_anchor = anchor;
    if (out_bmax) *out_bmax = bmax;
}

/* Multiplicador bit-exato BF16 Tier-0: mantissas de 8 bits (0..255)
 * via Nibble-LUT de 16 entradas (0 MUL). */
static inline uint32_t bf16_nibble_lut_mul(uint32_t a, uint32_t b) {
    volatile uint32_t lut[16];
    lut[0] = 0;
    for (uint32_t k = 1; k < 16; k++) {
        lut[k] = lut[k - 1] + b;
    }
    uint32_t lo = lut[a & 15u];
    uint32_t hi = lut[(a >> 4) & 15u];
    return lo + (hi << 4);
}

uint32_t axia_mx4_bf16_mant_mul(uint32_t a, uint32_t b) {
    return bf16_nibble_lut_mul(a & 255u, b & 255u);
}

/* Preenche os 65.536 produtos de mantissas BF16 (a,b em 0..255). */
void axia_mx4_bf16_all_products(uint16_t *out) {
    uint16_t *op = out;
    #pragma clang loop vectorize(disable)
    for (uint32_t a = 0; a < 256u; a++) {
        #pragma clang loop vectorize(disable)
        for (uint32_t b = 0; b < 256u; b++) {
            *op++ = (uint16_t)bf16_nibble_lut_mul(a, b);
        }
    }
}

/* Lote de blocos MXFP4 reais: out_sums[b] = dot_block32(blocks16[b], scales[b], acts[b*32..]).
 * 0 MUL (shift-add); valida matrizes reais inteiras em uma unica chamada nativa. */
void axia_mx4_blocks_dot(const uint8_t *blocks16, const uint8_t *scales,
                         const int32_t *acts, int32_t n_blocks, int32_t *out_sums) {
    uint32_t nan = 0;
    for (int32_t b = 0; b < n_blocks; b++) {
        out_sums[b] = axia_mx4_dot_block32(blocks16 + (size_t)b * 16u,
                                           scales[b], acts + (size_t)b * 32u, &nan);
    }
}

#include <math.h>
/* Produto matriz-vetor real (G1-Real): ativacoes E4M3*2^9 em int32.
 * out[r] = sum_b S_b(r,b) * 2^(scale-137) em FP64 exato (0 MUL no kernel). */
void axia_mx4_matvec_f64(const uint8_t *blocks16, const uint8_t *scales,
                         const int32_t *acts, int32_t out_dim, int32_t bpr, double *out) {
    uint32_t nan = 0;
    int64_t row_base = 0;
    for (int32_t r = 0; r < out_dim; r++) {
        double acc = 0.0;
        for (int32_t b = 0; b < bpr; b++) {
            int64_t idx = row_base + (int64_t)b;
            int32_t S = axia_mx4_dot_block32(blocks16 + ((size_t)idx << 4),
                                             scales[idx], acts + ((size_t)b << 5), &nan);
            if (nan) { acc = NAN; break; }
            acc += ldexp((double)S, (int)scales[idx] - 137);
        }
        out[r] = acc;
        row_base += (int64_t)bpr;
    }
}

/* Produto matriz-vetor com ativacoes Q8 (x*256): expoente scale-136. */
void axia_mx4_matvec_q8_f64(const uint8_t *blocks16, const uint8_t *scales,
                            const int32_t *acts_q8, int32_t out_dim, int32_t bpr, double *out) {
    uint32_t nan = 0;
    int64_t row_base = 0;
    for (int32_t r = 0; r < out_dim; r++) {
        double acc = 0.0;
        for (int32_t b = 0; b < bpr; b++) {
            int64_t idx = row_base + (int64_t)b;
            int32_t S = axia_mx4_dot_block32(blocks16 + ((size_t)idx << 4),
                                             scales[idx], acts_q8 + ((size_t)b << 5), &nan);
            if (nan) { acc = NAN; break; }
            acc += ldexp((double)S, (int)scales[idx] - 136);
        }
        out[r] = acc;
        row_base += (int64_t)bpr;
    }
}

/* Dequantiza uma linha de pesos MXFP4 -> double (uso em embeddings). */
void axia_mx4_row_f64(const uint8_t *blocks16_row, const uint8_t *scales_row,
                      int32_t bpr, double *out) {
    for (int32_t b = 0; b < bpr; b++) {
        const uint8_t *blk = blocks16_row + (size_t)b * 16u;
        int e = (int)scales_row[b] - 128;
        for (int32_t i = 0; i < 16; i++) {
            uint8_t byte = blk[i];
            out[b * 32 + 2 * i] = ldexp((double)AXIA_E2M1_X2[byte & 15u], e);
            out[b * 32 + 2 * i + 1] = ldexp((double)AXIA_E2M1_X2[(byte >> 4) & 15u], e);
        }
    }
}

/* Dot de bloco MXFP4 com ativacoes inteiras arbitrarias (Q fixo, int32).
 * S = sum E2M1_X2 * a; 0 MUL (mx4_mul_sa64 = soma de deslocamentos). */
int64_t axia_mx4_dot_block32_q(const uint8_t *block16, const int32_t *act32) {
    int64_t acc = 0;
    const uint8_t *bp = block16;
    const int32_t *ap = act32;
    for (int32_t i = 0; i < 16; i++) {
        uint8_t byte = *bp++;
        int32_t lo = (int32_t)(byte & 15u);
        int32_t hi = (int32_t)((byte >> 4) & 15u);
        acc += mx4_mul_sa64((int64_t)AXIA_E2M1_X2[lo], (int64_t)(*ap++));
        acc += mx4_mul_sa64((int64_t)AXIA_E2M1_X2[hi], (int64_t)(*ap++));
    }
    return acc;
}

/* Matvec real com ativacoes em ponto fixo Q (x ~= a * 2^extra_exp):
 * out[r] = sum_b S_b * 2^(scales[idx] - 128 + extra_exp). 0 MUL. */
void axia_mx4_matvec_qfix_f64(const uint8_t *blocks16, const uint8_t *scales,
                              const int32_t *acts_q, int32_t out_dim, int32_t bpr,
                              int32_t extra_exp, double *out) {
    int64_t row_base = 0;
    for (int32_t r = 0; r < out_dim; r++) {
        double acc = 0.0;
        for (int32_t b = 0; b < bpr; b++) {
            int64_t idx = row_base + (int64_t)b;
            int64_t S = axia_mx4_dot_block32_q(blocks16 + ((size_t)idx << 4),
                                               acts_q + ((size_t)b << 5));
            acc += ldexp((double)S, (int)scales[idx] - 128 + (int)extra_exp);
        }
        out[r] = acc;
        row_base += (int64_t)bpr;
    }
}
