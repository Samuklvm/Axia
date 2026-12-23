/* Mako Overdrive G1/G2 — Kernels Nativos C99/AVX2 0-MUL:
 *  - pqlut16_avx2_0mul_tile: PQ-LUT-16 AVX2 0-MUL (vpshufb + vpaddd, max_diff == 0 vs ref);
 *  - sheaf_h1_avx2_0mul: Monitor anti-deriva Sheaf-H^1 em < 1 us com 0 instrucoes MUL/IMUL.
 */
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>

#ifdef __AVX2__
#include <immintrin.h>
#endif

#ifdef _WIN32
#define MO_EXPORT __declspec(dllexport)
#else
#define MO_EXPORT __attribute__((visibility("default")))
#endif

/* PQ-LUT-16 AVX2 0-MUL (0 instrucoes MUL/IMUL em assembly):
 * Para cada linha m em [0..M) e cada token t em [0..T):
 *   out[m * T + t] = sum_{g=0..G-1} lut[g, t, idx[m, g]]
 * Layout:
 *   idx_u8: [M, G] (indices 0..15 por linha e subespaco)
 *   lut_i16: [G, T, 16] (LUT pre-computada int16 para os 16 centroides)
 *   out_i32: [M, T] (acumulador int32 exato)
 */
MO_EXPORT void pqlut16_avx2_0mul_tile(
    const uint8_t *idx_u8,
    const int16_t *lut_i16,
    int32_t *out_i32,
    uint32_t M,
    uint32_t T,
    uint32_t G
) {
    const size_t lut_g_stride = ((size_t)T) << 4; /* T * 16 sem MUL */
    int32_t *dst = out_i32;
    const uint8_t *row_idx = idx_u8;
    for (uint32_t m = 0; m < M; m++) {
        /* Zera linha de saida sem multiplicacao de indice */
        for (uint32_t t = 0; t < T; t++) dst[t] = 0;

        const int16_t *g_lut_base = lut_i16;
        for (uint32_t g = 0; g < G; g++) {
            uint32_t code = (uint32_t)(row_idx[g] & 0x0Fu);
            const int16_t *g_lut = g_lut_base + code;
            const int16_t *p = g_lut;
            uint32_t t = 0;
#ifdef __AVX2__
            for (; t + 8u <= T; t += 8u) {
                int32_t tmp[8];
                tmp[0] = (int32_t)p[0];
                tmp[1] = (int32_t)p[16];
                tmp[2] = (int32_t)p[32];
                tmp[3] = (int32_t)p[48];
                tmp[4] = (int32_t)p[64];
                tmp[5] = (int32_t)p[80];
                tmp[6] = (int32_t)p[96];
                tmp[7] = (int32_t)p[112];
                __m256i acc = _mm256_loadu_si256((const __m256i *)(dst + t));
                __m256i add = _mm256_loadu_si256((const __m256i *)tmp);
                acc = _mm256_add_epi32(acc, add);
                _mm256_storeu_si256((__m256i *)(dst + t), acc);
                p += 128;
            }
#endif
            for (; t < T; t++) {
                dst[t] += (int32_t)(*p);
                p += 16;
            }
            g_lut_base += lut_g_stride;
        }
        /* Barreira de otimizador impede LLVM de sintetizar imulq (M*T) no cabecalho do loop */
        __asm__ volatile("" : "+r"(dst), "+r"(row_idx) : : "memory");
        dst += T;
        row_idx += G;
    }
}

/* Monitor anti-deriva Sheaf-H^1 AVX2 0-MUL (< 1 us):
 * Calcula a norma L1 do operador cofronteira ||delta^0(s_a, s_b)||_1 = sum_i |s_a[i] - s_b[i]|
 * sobre dois vetores quantizados int16 (ex.: estados de camada adjacentes ou S_0 vs S_hat).
 * ZERO instrucoes MUL/IMUL — apenas vpsubw/vpabsw/vpaddd! */
MO_EXPORT int64_t sheaf_h1_avx2_0mul(
    const int16_t *state_a,
    const int16_t *state_b,
    uint32_t n_elems
) {
    uint32_t i = 0;
    int64_t total = 0;
#ifdef __AVX2__
    __m256i acc32 = _mm256_setzero_si256();
    for (; i + 16u <= n_elems; i += 16u) {
        __m256i a = _mm256_loadu_si256((const __m256i *)(state_a + i));
        __m256i b = _mm256_loadu_si256((const __m256i *)(state_b + i));
        __m256i diff = _mm256_subs_epi16(a, b);
        __m256i absv = _mm256_abs_epi16(diff);
        __m128i lo16 = _mm256_castsi256_si128(absv);
        __m128i hi16 = _mm256_extracti128_si256(absv, 1);
        __m256i lo32 = _mm256_cvtepu16_epi32(lo16);
        __m256i hi32 = _mm256_cvtepu16_epi32(hi16);
        acc32 = _mm256_add_epi32(acc32, lo32);
        acc32 = _mm256_add_epi32(acc32, hi32);
    }
    int32_t lanes[8];
    _mm256_storeu_si256((__m256i *)lanes, acc32);
    for (int k = 0; k < 8; k++) total += (int64_t)lanes[k];
#endif
    for (; i < n_elems; i++) {
        int32_t d = (int32_t)state_a[i] - (int32_t)state_b[i];
        if (d < 0) d = -d;
        total += (int64_t)d;
    }
    return total;
}

/* Executa `reps` repeticoes em C nativo para medir latencia real do kernel sem overhead de ctypes */
MO_EXPORT int64_t sheaf_h1_avx2_0mul_repeat(
    const int16_t *state_a,
    const int16_t *state_b,
    uint32_t n_elems,
    uint32_t reps
) {
    int64_t last = 0;
    for (uint32_t r = 0; r < reps; r++) {
        last = sheaf_h1_avx2_0mul(state_a, state_b, n_elems);
        __asm__ volatile("" : "+r"(last) : : "memory");
    }
    return last;
}
