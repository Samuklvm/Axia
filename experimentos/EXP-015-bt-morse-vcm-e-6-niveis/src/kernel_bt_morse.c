/* EXP-015 — Bruhat-Tits T2, B8 holonomy bundle e auditoria Morse — 0-MUL AVX2 */
#include <stdint.h>
#include <stddef.h>

/* Distancia ultrametrica 2-adica: v2(x) = ctz(x), com v2(0) = 64. XOR + TZCNT (0 MUL). */
uint32_t bt_v2_u64(uint64_t x) {
    if (x == 0) return 64;
    return (uint32_t)__builtin_ctzll(x);
}

uint32_t bt_v2_many(const uint64_t *a, int n_words, int reps) {
    uint32_t acc = 0;
    for (int r = 0; r < reps; r++) {
        const uint64_t *p = a;
        for (int i = 0; i < n_words; i++) {
            uint64_t v = *p++;
            acc += (v == 0) ? 64u : (uint32_t)__builtin_ctzll(v);
        }
    }
    return acc;
}

/* Verifica a desigualdade ultrametrica forte em 4 vistas Q_2^4:
   v2(x^z) >= min(v2(x^y), v2(y^z)) para todos os trios amostrados. */
static const uint64_t *bt_advance(const uint64_t *p, const uint64_t *begin, const uint64_t *end, int words, int steps) {
    for (int s = 0; s < steps; s++) {
        p += words;
        if (p >= end) p = begin + (p - end);
    }
    return p;
}

int bt_ultrametric_check(const uint64_t *keys, int n_keys, int words, int n_triples) {
    int violations = 0;
    const uint64_t *begin = keys;
    const uint64_t *end = keys;
    for (int k = 0; k < n_keys; k++) { end += words; __asm__ volatile("" : "+r"(end)); }
    const uint64_t *pa = begin;
    const uint64_t *pb = begin;
    const uint64_t *pc = begin;
    if (n_keys > 1) pb += words;
    if (n_keys > 2) { pc += words; pc += words; }
    for (int t = 0; t < n_triples; t++) {
        for (int w = 0; w < words; w++) {
            uint64_t x = pa[w], y = pb[w], z = pc[w];
            uint32_t vxy = bt_v2_u64(x ^ y);
            uint32_t vyz = bt_v2_u64(y ^ z);
            uint32_t vxz = bt_v2_u64(x ^ z);
            uint32_t mn = vxy < vyz ? vxy : vyz;
            if (vxz < mn) { violations++; break; }
        }
        pa = bt_advance(pa, begin, end, words, 7);
        pb = bt_advance(pb, begin, end, words, 11);
        pc = bt_advance(pc, begin, end, words, 13);
        if (pb == pa) pb = bt_advance(pb, begin, end, words, 1);
        if (pc == pa || pc == pb) {
            pc = bt_advance(pc, begin, end, words, 1);
            if (pc == pa || pc == pb) pc = bt_advance(pc, begin, end, words, 1);
        }
    }
    return violations;
}

/* B8: grupo quaternionico Q8 indexado como (sinal<<2)|base, base em {1,i,j,k}.
   Tabela 16 bytes: (a<<2)|b -> (flip_sign<<2)|result_base. Sem MUL, apenas LUT + XOR. */
static const uint8_t B8_LUT[16] = {
    /* a=0 (1): 1*1=1, 1*i=i, 1*j=j, 1*k=k */
    0, 1, 2, 3,
    /* a=1 (i): i*1=i, i*i=-1, i*j=k, i*k=-j */
    1, 4, 3, 6,
    /* a=2 (j): j*1=j, j*i=-k, j*j=-1, j*k=i */
    2, 7, 4, 1,
    /* a=3 (k): k*1=k, k*i=j, k*j=-i, k*k=-1 */
    3, 2, 5, 4,
};

uint8_t b8_mul(uint8_t x, uint8_t y) {
    uint8_t idx = (uint8_t)(((x & 3u) << 2) | (y & 3u));
    uint8_t lut = B8_LUT[idx];
    uint8_t sign = (uint8_t)(((x >> 2) & 1u) ^ ((y >> 2) & 1u) ^ ((lut >> 2) & 1u));
    return (uint8_t)((sign << 2) | (lut & 3u));
}

uint8_t b8_inv(uint8_t x) {
    uint8_t base = x & 3u;
    if (base == 0) return x & 7u;
    return (uint8_t)(((x ^ 4u) & 7u));
}

uint8_t b8_mul_chain(const uint8_t *g, int n) {
    uint8_t acc = 0; /* identidade = 1 */
    for (int i = 0; i < n; i++) {
        acc = b8_mul(acc, g[i]);
    }
    return acc;
}

/* Produto de cadeia em lote para medir latencia (0 MUL). */
uint32_t b8_mul_latency(const uint8_t *g, int n, int reps) {
    uint32_t acc = 0;
    for (int r = 0; r < reps; r++) {
        uint8_t p = 0;
        const uint8_t *q = g;
        for (int i = 0; i < n; i++) p = b8_mul(p, *q++);
        acc += p;
    }
    return acc;
}
