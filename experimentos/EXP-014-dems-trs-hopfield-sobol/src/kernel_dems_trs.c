/* EXP-014 — DEMS-TRS: memória associativa densa (XNOR+popcnt), Sobol inteiro e TRS — 0-MUL AVX2 */
#include <stdint.h>
#include <stddef.h>
#if defined(__AVX2__)
#include <immintrin.h>
#endif

/* Varredura de balde: similaridade XNOR + popcnt em chaves de 64*words bits. */
uint32_t dems_scan_bucket(const uint64_t *keys, const uint64_t *query, int n_keys, int words) {
    uint32_t best = 0;
    const uint64_t *p = keys;
    for (int k = 0; k < n_keys; k++) {
        uint32_t score = 0;
        for (int w = 0; w < words; w++) {
            score += (uint32_t)__builtin_popcountll(~(p[w] ^ query[w]));
        }
        if (score > best) best = score;
        p += words;
    }
    return best;
}

uint32_t dems_scan_many(const uint64_t *keys, const uint64_t *query, int n_keys, int words, int reps) {
    uint32_t acc = 0;
    for (int r = 0; r < reps; r++) {
        acc += dems_scan_bucket(keys, query, n_keys, words);
    }
    return acc;
}

/* Retorna também o índice do melhor protótipo (para recall exato). */
int dems_best_index(const uint64_t *keys, const uint64_t *query, int n_keys, int words) {
    uint32_t best = 0;
    int best_i = 0;
    const uint64_t *p = keys;
    for (int k = 0; k < n_keys; k++) {
        uint32_t score = 0;
        for (int w = 0; w < words; w++) {
            score += (uint32_t)__builtin_popcountll(~(p[w] ^ query[w]));
        }
        if (k == 0 || score > best) { best = score; best_i = k; }
        p += words;
    }
    return best_i;
}

/* Soma 256 pistas de amostras inteiras em um YMM (8 vias) e devolve média via shift. */
void sobol_accumulate_avg(const int32_t *samples, int steps, int32_t *out256) {
    for (int lane = 0; lane < 256; lane += 8) {
        int32_t sum[8] = {0, 0, 0, 0, 0, 0, 0, 0};
        const int32_t *p = samples + lane;
        for (int s = 0; s < steps; s++) {
#if defined(__AVX2__)
            __m256i v = _mm256_loadu_si256((const __m256i *)p);
            __m256i acc = _mm256_loadu_si256((const __m256i *)sum);
            _mm256_storeu_si256((__m256i *)sum, _mm256_add_epi32(acc, v));
#else
            for (int j = 0; j < 8; j++) sum[j] += p[j];
#endif
            p += 256;
        }
        for (int j = 0; j < 8; j++) out256[lane + j] = sum[j] >> 8;
    }
}

/* Redutor TRS determinístico (BCKW): passo bitwise sem MUL. */
void trs_reduce_step(uint64_t *state, int n) {
    if (n <= 0) return;
    uint64_t prev = state[n - 1];
    for (int i = 0; i < n; i++) {
        uint64_t cur = state[i];
        uint64_t mixed = (cur ^ (cur >> 7)) + (cur << 1) + prev;
        state[i] = mixed;
        prev = cur;
    }
}
