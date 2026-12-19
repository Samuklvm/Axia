/* EXP-013 — QCM-Morph (EP-Delta Q4.12) + SFO-J3 (Singer/Fano) — 0-MUL AVX2 */
#include <stdint.h>
#include <stddef.h>
#if defined(__AVX2__)
#include <immintrin.h>
#endif

void qcm_morph_step(const int32_t *rho, const int32_t *seed, int32_t *out, int n) {
    int i = 0;
#if defined(__AVX2__)
    for (; i + 8 <= n; i += 8) {
        __m256i r = _mm256_loadu_si256((const __m256i *)(rho + i));
        __m256i s = _mm256_loadu_si256((const __m256i *)(seed + i));
        __m256i d = _mm256_sub_epi32(s, r);
        __m256i h = _mm256_srai_epi32(d, 1);
        __m256i o = _mm256_add_epi32(r, h);
        _mm256_storeu_si256((__m256i *)(out + i), o);
    }
#endif
    for (; i < n; i++) {
        int32_t d = seed[i] - rho[i];
        out[i] = rho[i] + (d >> 1);
    }
}

/* Operador de acoplamento EP-Delta: 3*x[i] + x[i-1] + x[i+1] (x3 = x+x+x, sem MUL) */
void qcm_coupling_apply(const int32_t *x, int32_t *out, int n) {
    if (n <= 0) return;
    if (n == 1) { int32_t v = x[0]; out[0] = v + v + v + v + v; return; }
    int32_t first = x[0] + x[0] + x[0] + x[n - 1] + x[1];
    int32_t last = x[n - 1] + x[n - 1] + x[n - 1] + x[n - 2] + x[0];
    out[0] = first;
    int i = 1;
#if defined(__AVX2__)
    for (; i + 8 <= n - 1; i += 8) {
        __m256i v = _mm256_loadu_si256((const __m256i *)(x + i));
        __m256i l = _mm256_loadu_si256((const __m256i *)(x + i - 1));
        __m256i r = _mm256_loadu_si256((const __m256i *)(x + i + 1));
        __m256i v3 = _mm256_add_epi32(_mm256_add_epi32(v, v), v);
        __m256i o = _mm256_add_epi32(_mm256_add_epi32(v3, l), r);
        _mm256_storeu_si256((__m256i *)(out + i), o);
    }
#endif
    for (; i < n - 1; i++) {
        int32_t v = x[i];
        out[i] = v + v + v + x[i - 1] + x[i + 1];
    }
    out[n - 1] = last;
}

uint32_t sfo_popcount_and(const uint64_t *a, const uint64_t *b, int words) {
    uint32_t acc = 0;
    for (int i = 0; i < words; i++) {
        acc += (uint32_t)__builtin_popcountll(a[i] & b[i]);
    }
    return acc;
}

/* Repete a verificação bit-paralela para medir latência em ns sem overhead Python. */
uint32_t sfo_popcount_and_many(const uint64_t *a, const uint64_t *b, int words, int reps) {
    uint32_t acc = 0;
    for (int r = 0; r < reps; r++) {
        for (int i = 0; i < words; i++) {
            acc += (uint32_t)__builtin_popcountll(a[i] & b[i]);
        }
    }
    return acc;
}

/* Fano/incidência: XOR de bitsets + popcnt (sem MUL) */
int sfo_xor_weight(const uint64_t *a, const uint64_t *b, int words) {
    int acc = 0;
    for (int i = 0; i < words; i++) {
        acc += __builtin_popcountll(a[i] ^ b[i]);
    }
    return acc;
}
