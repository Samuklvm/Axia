/* EXP-021 — CIC-Hankel-RG: dizimação CIC-3 (>> 3s) + Dipole Sketch 4x65536 Count-Mean-Min — 0-MUL AVX2 */
#include <stdint.h>
#include <stddef.h>
#include <immintrin.h>

void dipole_zero_avx2(int32_t *sketch, int n) {
    int i = 0;
    __m256i z = _mm256_setzero_si256();
    for (; i + 8 <= n; i += 8) {
        _mm256_storeu_si256((__m256i *)(sketch + i), z);
    }
    for (; i < n; i++) sketch[i] = 0;
}

/* Soma AVX2 real (8 lanes int32) usada para auditoria/histograma — 0 MUL. */
int32_t dipole_sketch_sum_avx2(const int32_t *sketch, int n) {
    int i = 0;
    __m256i acc = _mm256_setzero_si256();
    for (; i + 8 <= n; i += 8) {
        __m256i v = _mm256_loadu_si256((const __m256i *)(sketch + i));
        acc = _mm256_add_epi32(acc, v);
    }
    int32_t lanes[8];
    _mm256_storeu_si256((__m256i *)lanes, acc);
    int32_t total = 0;
    for (int k = 0; k < 8; k++) total += lanes[k];
    for (; i < n; i++) total += sketch[i];
    return total;
}

/* CIC-3: três integradores + três comb (dizimação por 2^decim_shift) e shift final >> out_shift. */
void cic3_decimate(const int32_t *x, int32_t *y, int n, int decim_shift, int out_shift) {
    int32_t i1 = 0, i2 = 0, i3 = 0;
    int32_t d1 = 0, d2 = 0, d3 = 0;
    int32_t mask = (1 << decim_shift) - 1;
    int out_i = 0;
    int cnt = 0;
    const int32_t *p = x;
    int32_t *o = y;
    for (int i = 0; i < n; i++) {
        int32_t v = *p++;
        i1 += v;
        i2 += i1;
        i3 += i2;
        cnt = (cnt + 1) & mask;
        if (cnt == 0) {
            int32_t c1 = i3 - d1; d1 = i3;
            int32_t c2 = c1 - d2; d2 = c1;
            int32_t c3 = c2 - d3; d3 = c2;
            *o++ = c3 >> out_shift;
            out_i++;
        }
    }
}

static inline void dipole_indices(uint32_t token, uint32_t *idx0, uint32_t *idx1, uint32_t *idx2, uint32_t *idx3) {
    uint32_t h = token + 0x9E3779B9u;
    h ^= h >> 16;
    h += h << 3;
    h ^= h >> 13;
    *idx0 = h & 0xFFFFu;
    h += h << 7;
    h ^= h >> 11;
    *idx1 = h & 0xFFFFu;
    h += 0x7F4A7C15u;
    h ^= h >> 9;
    *idx2 = h & 0xFFFFu;
    h += h << 5;
    h ^= h >> 15;
    *idx3 = h & 0xFFFFu;
}

static inline void dipole_add_token(int32_t *sketch, uint32_t token, int32_t delta) {
    uint32_t a, b, c, d;
    dipole_indices(token, &a, &b, &c, &d);
    int32_t *s0 = sketch;
    int32_t *s1 = sketch + 65536;
    int32_t *s2 = sketch + 131072;
    int32_t *s3 = sketch + 196608;
    s0[a] += delta;
    s1[b] += delta;
    s2[c] += delta;
    s3[d] += delta;
}

static inline uint64_t xorshift64(uint64_t x) {
    x ^= x << 13;
    x ^= x >> 7;
    x ^= x << 17;
    return x;
}

/* Fluxo limpo de 10M tokens: 1 em cada 8 é heavy hitter determinístico; resto é cauda longa. */
uint64_t dipole_stream_bench(int32_t *sketch, uint64_t seed, int n_tokens) {
    uint64_t x = seed ? seed : 0x123456789ABCDEF0ull;
    int32_t *sk = sketch;
    for (int i = 0; i < n_tokens; i++) {
        x = xorshift64(x);
        uint32_t tok;
        if ((i & 7) == 0) {
            uint32_t lane = (uint32_t)((i >> 3) & 3);
            if (lane == 0) tok = 7u;
            else if (lane == 1) tok = 42u;
            else if (lane == 2) tok = 1234u;
            else tok = 4090u;
        } else {
            tok = (uint32_t)(x & 4095u);
        }
        dipole_add_token(sk, tok, 1);
    }
    return x;
}

void dipole_stream_noise(int32_t *sketch, uint64_t seed, int n_tokens) {
    uint64_t x = seed ? seed : 0xFEDCBA9876543210ull;
    int32_t *sk = sketch;
    for (int i = 0; i < n_tokens; i++) {
        x = xorshift64(x);
        uint32_t tok = (uint32_t)(x & 65535u);
        dipole_add_token(sk, tok, 1);
    }
}

/* Count-Mean-Min inteiro: estimate = min(c0..c3) - (sum >> 18), sem MUL. */
int32_t dipole_cms_estimate(const int32_t *sketch, uint32_t token) {
    uint32_t a, b, c, d;
    dipole_indices(token, &a, &b, &c, &d);
    int32_t v0 = sketch[a];
    int32_t v1 = sketch[65536 + b];
    int32_t v2 = sketch[131072 + c];
    int32_t v3 = sketch[196608 + d];
    int32_t mn = v0;
    if (v1 < mn) mn = v1;
    if (v2 < mn) mn = v2;
    if (v3 < mn) mn = v3;
    int64_t sum = (int64_t)v0 + (int64_t)v1 + (int64_t)v2 + (int64_t)v3;
    int64_t mean = sum >> 18;
    int64_t est = (int64_t)mn - mean;
    if (est < 0) est = 0;
    if (est > 2147483647ll) est = 2147483647ll;
    return (int32_t)est;
}

/* Drill-down literal Verbatim-Delta: contagem exata de um token candidato no mesmo fluxo. */
int32_t dipole_exact_count(uint64_t seed, int n_tokens, uint32_t target) {
    uint64_t x = seed ? seed : 0x123456789ABCDEF0ull;
    int32_t cnt = 0;
    for (int i = 0; i < n_tokens; i++) {
        x = xorshift64(x);
        uint32_t tok;
        if ((i & 7) == 0) {
            uint32_t lane = (uint32_t)((i >> 3) & 3);
            if (lane == 0) tok = 7u;
            else if (lane == 1) tok = 42u;
            else if (lane == 2) tok = 1234u;
            else tok = 4090u;
        } else {
            tok = (uint32_t)(x & 4095u);
        }
        if (tok == target) cnt++;
    }
    return cnt;
}
