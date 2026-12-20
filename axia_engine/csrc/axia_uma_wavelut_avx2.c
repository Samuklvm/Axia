/* EXP-028 — UMA-WaveLUT fallback C/AVX2 0-MUL (LUT em L1-D, sem multiplicação) */
#include <stdint.h>
#include <stddef.h>
#ifdef __AVX2__
#include <immintrin.h>
#endif

int32_t axia_uma_abi_version(void) { return 1; }

/* y[i] = lut[x[i] & 1023] combinado por shifts/somas (0 MUL). */
void axia_uma_wavelut_apply(const int32_t *lut, const int32_t *x, int32_t *y,
                            int32_t n, int32_t shift) {
#ifdef __AVX2__
    const __m256i mask = _mm256_set1_epi32(1023);
    const __m256i shv = _mm256_set1_epi32(shift);
    int32_t i = 0;
    for (; i + 8 <= n; i += 8) {
        __m256i v = _mm256_loadu_si256((const __m256i *)(const void *)(x + i));
        __m256i lo = _mm256_and_si256(v, mask);
        __m256i w = _mm256_i32gather_epi32((const int *)lut, lo, 4);
        __m256i r = _mm256_srlv_epi32(v, shv);
        __m256i out = _mm256_add_epi32(w, r);
        out = _mm256_add_epi32(out, _mm256_slli_epi32(w, 1));
        _mm256_storeu_si256((__m256i *)(void *)(y + i), out);
    }
    for (; i < n; i++) {
        int32_t v = x[i];
        int32_t w = lut[v & 1023];
        y[i] = w + (v >> shift) + (w << 1);
    }
#else
    for (int32_t i = 0; i < n; i++) {
        int32_t v = x[i];
        int32_t w = lut[v & 1023];
        y[i] = w + (v >> shift) + (w << 1);
    }
#endif
}

int32_t axia_uma_wavelut_lut_sum(const int32_t *lut, const int32_t *x, int32_t n) {
    int32_t acc = 0;
    const int32_t *xp = x;
    for (int32_t i = 0; i < n; i++) {
        int32_t v = *xp++;
        acc += lut[v & 1023];
    }
    return acc;
}
