/* EXP-027 — Q-TPDA: 384 classes contíguas + máscara L1-D de 15,62 KiB (16.000 B)
 * Classificação e verificação de transições 100% 0-MUL (AVX2 inteiro).
 */
#include <stdint.h>
#include <stddef.h>
#ifdef __AVX2__
#include <immintrin.h>
#endif

#define QTPDA_CLASSES 384
#define QTPDA_MASK_BYTES 16000
#define QTPDA_ROW_BYTES 32
#define QTPDA_MASK_REGION (QTPDA_CLASSES * QTPDA_ROW_BYTES)

uint32_t axia_qtpda_table_bytes(void) { return (uint32_t)QTPDA_MASK_BYTES; }
int32_t axia_qtpda_num_classes(void) { return (int32_t)QTPDA_CLASSES; }
uint32_t axia_qtpda_mask_region_bytes(void) { return (uint32_t)QTPDA_MASK_REGION; }

int32_t axia_qtpda_abi_version(void) { return 1; }

static inline int32_t qtpda_cls(int32_t token) {
    int32_t v = token & 511;
    if (v >= 384) v -= 384;
    return v;
}

int32_t axia_qtpda_classify(int32_t token) {
    return qtpda_cls(token);
}

/* 1 = transição permitida, 0 = bloqueada pela máscara L1-D */
int32_t axia_qtpda_check(const uint8_t *table, int32_t prev_class, int32_t next_class) {
    int32_t p = qtpda_cls(prev_class);
    int32_t n = qtpda_cls(next_class) & 255;
    const uint8_t *row = table + (p << 5);
    uint8_t byte = row[n >> 3];
    return (byte >> (n & 7)) & 1;
}

/* Classifica lote de tokens e conta violações; grava posições bloqueadas em out_blocked. */
int32_t axia_qtpda_run(const uint8_t *table, const int32_t *tokens, int32_t n,
                       int32_t *out_classes, int32_t *out_blocked) {
    int32_t violations = 0;
    int32_t prev = -1;
    const int32_t *tp = tokens;
    int32_t *cp = out_classes;
#ifdef __AVX2__
    int32_t i = 0;
    const __m256i mask511 = _mm256_set1_epi32(511);
    const __m256i lim = _mm256_set1_epi32(384);
    const __m256i sub384 = _mm256_set1_epi32(384);
    const __m256i zero = _mm256_setzero_si256();
    for (; i + 8 <= n; i += 8) {
        __m256i v = _mm256_loadu_si256((const __m256i *)(const void *)tp);
        __m256i c = _mm256_and_si256(v, mask511);
        __m256i gt = _mm256_cmpgt_epi32(c, _mm256_sub_epi32(lim, _mm256_set1_epi32(1)));
        __m256i adj = _mm256_and_si256(gt, sub384);
        c = _mm256_sub_epi32(c, adj);
        _mm256_storeu_si256((__m256i *)(void *)cp, c);
        tp += 8;
        cp += 8;
    }
    (void)zero;
    for (; i < n; i++) {
        *cp++ = qtpda_cls(*tp++);
    }
#else
    for (int32_t i = 0; i < n; i++) {
        *cp++ = qtpda_cls(*tp++);
    }
#endif
    const int32_t *cl = out_classes;
    for (int32_t i = 0; i < n; i++) {
        int32_t c = cl[i];
        if (prev >= 0) {
            if (!axia_qtpda_check(table, prev, c)) {
                *out_blocked++ = i;
                violations++;
            }
        }
        prev = c;
    }
    return violations;
}
