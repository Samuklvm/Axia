/* Axia Gen-6 (EXP-026) — HermTT-Orbit-⊢: cascata 0-MUL AVX2
 *
 * - Alinhamento de órbitas hiperoctaédricas B4 \wr S4 (384 permutações com sinal);
 * - Quantização vetorial hermitiana H(2) via LUT de quadrados 512 B + codebooks
 *   32 B / 128 B / 512 B (16 / 64 / 256 vetores int8 x 2);
 * - Núcleo Tucker-TT diádico Q8 via shift-add.
 *
 * Auditoria: zero instruções mul/imul/pmul/vpmul/vfmadd no assembly gerado.
 * Todo produto inteiro é feito por soma de deslocamentos (shift-add) ou LUT.
 */
#include <stdint.h>
#include <stddef.h>

#ifdef __AVX2__
#include <immintrin.h>
#endif

/* LUT de quadrados 256 x uint16 = 512 B (cabe inteira em L1-D). */
static const uint16_t AXIA_SQ_LUT[256] = {
      0,     1,     4,     9,    16,    25,    36,    49,    64,    81,   100,   121,   144,   169,   196,   225,
    256,   289,   324,   361,   400,   441,   484,   529,   576,   625,   676,   729,   784,   841,   900,   961,
   1024,  1089,  1156,  1225,  1296,  1369,  1444,  1521,  1600,  1681,  1764,  1849,  1936,  2025,  2116,  2209,
   2304,  2401,  2500,  2601,  2704,  2809,  2916,  3025,  3136,  3249,  3364,  3481,  3600,  3721,  3844,  3969,
   4096,  4225,  4356,  4489,  4624,  4761,  4900,  5041,  5184,  5329,  5476,  5625,  5776,  5929,  6084,  6241,
   6400,  6561,  6724,  6889,  7056,  7225,  7396,  7569,  7744,  7921,  8100,  8281,  8464,  8649,  8836,  9025,
   9216,  9409,  9604,  9801, 10000, 10201, 10404, 10609, 10816, 11025, 11236, 11449, 11664, 11881, 12100, 12321,
  12544, 12769, 12996, 13225, 13456, 13689, 13924, 14161, 14400, 14641, 14884, 15129, 15376, 15625, 15876, 16129,
  16384, 16641, 16900, 17161, 17424, 17689, 17956, 18225, 18496, 18769, 19044, 19321, 19600, 19881, 20164, 20449,
  20736, 21025, 21316, 21609, 21904, 22201, 22500, 22801, 23104, 23409, 23716, 24025, 24336, 24649, 24964, 25281,
  25600, 25921, 26244, 26569, 26896, 27225, 27556, 27889, 28224, 28561, 28900, 29241, 29584, 29929, 30276, 30625,
  30976, 31329, 31684, 32041, 32400, 32761, 33124, 33489, 33856, 34225, 34596, 34969, 35344, 35721, 36100, 36481,
  36864, 37249, 37636, 38025, 38416, 38809, 39204, 39601, 40000, 40401, 40804, 41209, 41616, 42025, 42436, 42849,
  43264, 43681, 44100, 44521, 44944, 45369, 45796, 46225, 46656, 47089, 47524, 47961, 48400, 48841, 49284, 49729,
  50176, 50625, 51076, 51529, 51984, 52441, 52900, 53361, 53824, 54289, 54756, 55225, 55696, 56169, 56644, 57121,
  57600, 58081, 58564, 59049, 59536, 60025, 60516, 61009, 61504, 62001, 62500, 63001, 63504, 64009, 64516, 65025
};

/* 24 permutações de S4 (4 bytes cada = 96 B) */
static const uint8_t AXIA_PERM4[24][4] = {
    {0,1,2,3}, {0,1,3,2}, {0,2,1,3}, {0,2,3,1}, {0,3,1,2}, {0,3,2,1},
    {1,0,2,3}, {1,0,3,2}, {1,2,0,3}, {1,2,3,0}, {1,3,0,2}, {1,3,2,0},
    {2,0,1,3}, {2,0,3,1}, {2,1,0,3}, {2,1,3,0}, {2,3,0,1}, {2,3,1,0},
    {3,0,1,2}, {3,0,2,1}, {3,1,0,2}, {3,1,2,0}, {3,2,0,1}, {3,2,1,0}
};

int32_t axia_gen6_abi_version(void) { return 6; }
uint32_t axia_gen6_sq_lut_bytes(void) { return (uint32_t)sizeof(AXIA_SQ_LUT); }
uint32_t axia_gen6_orbit_group_order(void) { return 384u; }

static inline int32_t axia_g6_abs32(int32_t v) { return v < 0 ? -v : v; }

/* Aplica permutação + XOR de sinal por bloco de 4 (B4 \wr S4). */
void axia_gen6_orbit_sign_apply(const int32_t *in, int32_t *out,
                                int32_t n_blocks, const uint8_t *perms,
                                const uint8_t *signs) {
    const int32_t *pin = in;
    int32_t *pout = out;
    const uint8_t *pp = perms;
    const uint8_t *ps = signs;
    for (int32_t b = 0; b < n_blocks; b++) {
        uint8_t s = *ps++;
        for (int32_t j = 0; j < 4; j++) {
            int32_t v = pin[*pp++];
            pout[j] = (s & (uint8_t)(1u << j)) ? -v : v;
        }
        pin += 4;
        pout += 4;
    }
}

/* Alinhamento de órbita: busca exaustiva nas 384 permutações com sinal
 * minimizando distância L1 ao bloco de referência. 0 MUL (só somas/abs). */
void axia_gen6_orbit_align4(const int32_t *block, const int32_t *ref,
                            int32_t *out, uint8_t *best_code) {
    int32_t best_err = 0x7fffffff;
    int32_t best_p = 0;
    int32_t best_s = 0;
    for (int32_t p = 0; p < 24; p++) {
        const uint8_t *perm = AXIA_PERM4[p];
        int32_t a0 = block[perm[0]], a1 = block[perm[1]];
        int32_t a2 = block[perm[2]], a3 = block[perm[3]];
        int32_t r0 = ref[0], r1 = ref[1], r2 = ref[2], r3 = ref[3];
        /* escolha de sinal ótima por coordenada para L1: alinhar sinais */
        int32_t s = 0;
        int32_t e = 0;
        int32_t av[4]; av[0] = a0; av[1] = a1; av[2] = a2; av[3] = a3;
        int32_t rv[4]; rv[0] = r0; rv[1] = r1; rv[2] = r2; rv[3] = r3;
        for (int32_t j = 0; j < 4; j++) {
            int32_t v = av[j];
            int32_t r = rv[j];
            if ((v < 0) != (r < 0)) {
                v = -v;
                s |= (int32_t)(1u << j);
            }
            e += axia_g6_abs32(v - r);
        }
        if (e < best_err) {
            best_err = e;
            best_p = p;
            best_s = s;
        }
    }
    const uint8_t *perm = AXIA_PERM4[best_p];
    for (int32_t j = 0; j < 4; j++) {
        int32_t v = block[perm[j]];
        out[j] = (best_s & (1 << j)) ? -v : v;
    }
    *best_code = (uint8_t)((best_p << 4) | best_s);
}

/* Quantização H(2) ML: distância hermitiana |dx+i dy|^2 = LUT[dx]+LUT[dy]. */
void axia_gen6_h2_quant(const int8_t *pairs, int32_t *indices, int32_t n_pairs,
                        const int8_t *codebook, int32_t n_entries) {
    const int8_t *pp = pairs;
    int32_t *ip = indices;
    for (int32_t i = 0; i < n_pairs; i++) {
        int32_t x = (int32_t)pp[0];
        int32_t y = (int32_t)pp[1];
        pp += 2;
        int32_t best = 0x7fffffff;
        int32_t best_idx = 0;
        const int8_t *cp = codebook;
        for (int32_t c = 0; c < n_entries; c++) {
            int32_t dx = axia_g6_abs32(x - (int32_t)cp[0]);
            int32_t dy = axia_g6_abs32(y - (int32_t)cp[1]);
            cp += 2;
            int32_t dist = (int32_t)AXIA_SQ_LUT[dx] + (int32_t)AXIA_SQ_LUT[dy];
            if (dist < best) {
                best = dist;
                best_idx = c;
            }
        }
        *ip++ = best_idx;
    }
}

void axia_gen6_h2_dequant(const int32_t *indices, int8_t *out, int32_t n_pairs,
                          const int8_t *codebook) {
    const int32_t *ip = indices;
    int8_t *op = out;
    for (int32_t i = 0; i < n_pairs; i++) {
        const int8_t *cp = codebook + (*ip++) * 2;
        op[0] = cp[0];
        op[1] = cp[1];
        op += 2;
    }
}

/* Produto inteiro sem MUL (soma de deslocamentos). */
static inline int32_t axia_g6_mul_sa(int32_t a, int32_t b) {
    uint32_t ua = a < 0 ? (uint32_t)(-(int64_t)a) : (uint32_t)a;
    int32_t acc = 0;
    int32_t bb = b;
    while (ua) {
        if (ua & 1u) acc += bb;
        ua >>= 1;
        bb <<= 1;
    }
    return a < 0 ? -acc : acc;
}

/* Núcleo Tucker-TT diádico: matvec Q8 inteiro 0-MUL. */
void axia_gen6_tt_matvec_q8(const int8_t *w, const int32_t *x, int32_t *y,
                            int32_t rows, int32_t cols, int32_t shift) {
    const int8_t *wr = w;
    int32_t *yr = y;
    for (int32_t r = 0; r < rows; r++) {
        int32_t acc = 0;
        const int32_t *xp = x;
        for (int32_t c = 0; c < cols; c++) {
            int32_t wv = (int32_t)(*wr++);
            int32_t xv = *xp++;
            if (wv) acc += axia_g6_mul_sa(wv, xv);
        }
        if (shift > 0) acc >>= shift;
        else if (shift < 0) acc <<= -shift;
        *yr++ = acc;
    }
}

/* Soma vetorial de órbitas: aplica média de 4 vizinhos (só adds/shifts). */
void axia_gen6_orbit_pool(const int32_t *in, int32_t *out, int32_t n) {
    const int32_t *p = in;
    int32_t *q = out;
    for (int32_t i = 0; i < n; i++) {
        int32_t a = p[0] + p[1] + p[2] + p[3];
        *q++ = a >> 2;
        p += 4;
    }
}
