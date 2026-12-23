/* Referencia exata C99 0-MUL para o kernel PQ-LUT-16 Tiled (Mako Overdrive G2).
 * Garante 0 instrucoes MUL no assembly e bit-exatidao (max_diff == 0) contra o shader WGSL. */
#include <stdint.h>

#ifdef _WIN32
#define AXIA_API __declspec(dllexport)
#else
#define AXIA_API __attribute__((visibility("default")))
#endif

static uint32_t ax_mul_0(uint32_t a, uint32_t b) {
    uint32_t acc = 0u;
    while (b != 0u) {
        if (b & 1u) acc += a;
        a <<= 1;
        b >>= 1;
    }
    return acc;
}

AXIA_API void axia_pqlut16_ref_0mul(
    const uint32_t *codes,
    const int32_t *lut,
    int32_t *out,
    uint32_t M,
    uint32_t T_tokens,
    uint32_t N_sub_groups
) {
    uint32_t t_groups = T_tokens >> 6;
    uint32_t tg, r, sg, s, lid;
    for (r = 0; r < M; ++r) {
        uint32_t out_row = ax_mul_0(r, T_tokens);
        for (tg = 0; tg < t_groups; ++tg) {
            uint32_t lut_tg = ax_mul_0(tg, N_sub_groups << 13);
            uint32_t tok_base = tg << 6;
            for (lid = 0; lid < 64u; ++lid) {
                int32_t acc = 0;
                for (sg = 0; sg < N_sub_groups; ++sg) {
                    uint32_t w = codes[ax_mul_0(sg, M) + r];
                    uint32_t lut_sg = lut_tg + (sg << 13);
                    for (s = 0; s < 8u; ++s) {
                        uint32_t c = (w >> (s << 2)) & 15u;
                        acc += lut[lut_sg + ((s << 10) | (c << 6) | lid)];
                    }
                }
                out[out_row + tok_base + lid] = acc;
            }
        }
    }
}
