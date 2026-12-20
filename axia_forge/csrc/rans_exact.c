/* rANS bit-exato adaptativo C99 compativel byte-a-byte com shardstream_k31.py.
 * Modos: 0=order0, 1=delta; L=1<<23, SCALE_BITS=12, TOT=4096. */
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <stdlib.h>

#define RANS_L (1u << 23)
#define SCALE_BITS 12u
#define RANS_TOT (1u << SCALE_BITS)
#define RANS_MASK (RANS_TOT - 1u)

typedef struct {
    int nsyms;
    uint8_t syms[256];
    uint16_t freq[256];
    uint16_t cum[256];
    int32_t freq_by_sym[256];
    int32_t cum_by_sym[256];
} RansTable;

static void build_table(const uint8_t *data, size_t n, RansTable *t) {
    uint32_t counts[256];
    int i, k = 0;
    uint64_t total_syms = 0;
    int sum_freq = 0;
    int big = -1;
    memset(counts, 0, sizeof(counts));
    for (size_t j = 0; j < n; j++) counts[data[j]]++;
    for (i = 0; i < 256; i++) {
        t->freq_by_sym[i] = 0;
        t->cum_by_sym[i] = 0;
    }
    for (i = 0; i < 256; i++) {
        if (counts[i]) {
            int f = (int)(((uint64_t)counts[i] * RANS_TOT) / (uint64_t)n);
            if (f < 1) f = 1;
            t->syms[k] = (uint8_t)i;
            t->freq_by_sym[i] = f;
            t->cum_by_sym[i] = sum_freq;
            sum_freq += f;
            if (big < 0 || f > t->freq_by_sym[big]) big = i;
            k++;
        }
    }
    t->nsyms = k;
    {
        int diff = (int)RANS_TOT - sum_freq;
        if (diff != 0 && big >= 0) t->freq_by_sym[big] += diff;
    }
    /* recompute cum after adjustment */
    {
        int c = 0;
        for (i = 0; i < k; i++) {
            int s = t->syms[i];
            t->freq[i] = (uint16_t)t->freq_by_sym[s];
            t->cum[i] = (uint16_t)c;
            t->cum_by_sym[s] = c;
            c += t->freq[i];
        }
    }
    (void)total_syms;
}

static size_t encode_core(const uint8_t *data, size_t n, uint8_t *out, size_t out_cap) {
    RansTable t;
    uint64_t x = RANS_L;
    uint8_t *rev;
    size_t pos = 0;
    size_t olen = 0;
    size_t k;
    build_table(data, n, &t);
    rev = (uint8_t *)malloc(n * 4u + 64u);
    if (!rev) return (size_t)-1;
    for (k = n; k > 0; k--) {
        uint8_t s = data[k - 1];
        uint64_t f = (uint64_t)t.freq_by_sym[s];
        uint64_t c = (uint64_t)t.cum_by_sym[s];
        uint64_t x_max = ((uint64_t)(RANS_L >> SCALE_BITS) << 8) * f;
        while (x >= x_max) {
            rev[olen++] = (uint8_t)(x & 0xFFu);
            x >>= 8;
        }
        x = ((x / f) << SCALE_BITS) + (x % f) + c;
    }
    if (pos + 2 > out_cap) { free(rev); return (size_t)-1; }
    out[pos++] = (uint8_t)(t.nsyms & 0xFF);
    out[pos++] = (uint8_t)((t.nsyms >> 8) & 0xFF);
    for (int i = 0; i < t.nsyms; i++) {
        if (pos + 5 > out_cap) { free(rev); return (size_t)-1; }
        out[pos++] = t.syms[i];
        out[pos++] = (uint8_t)(t.cum[i] & 0xFF);
        out[pos++] = (uint8_t)((t.cum[i] >> 8) & 0xFF);
        out[pos++] = (uint8_t)(t.freq[i] & 0xFF);
        out[pos++] = (uint8_t)((t.freq[i] >> 8) & 0xFF);
    }
    if (pos + 4 > out_cap) { free(rev); return (size_t)-1; }
    out[pos++] = (uint8_t)(x & 0xFF);
    out[pos++] = (uint8_t)((x >> 8) & 0xFF);
    out[pos++] = (uint8_t)((x >> 16) & 0xFF);
    out[pos++] = (uint8_t)((x >> 24) & 0xFF);
    if (pos + olen > out_cap) { free(rev); return (size_t)-1; }
    for (size_t i = 0; i < olen; i++) out[pos + i] = rev[olen - 1 - i];
    pos += olen;
    free(rev);
    return pos;
}

/* Retorna tamanho do blob completo (modo + len + corpo) ou (size_t)-1. */
size_t axia_rans_encode_core(const uint8_t *data, size_t n, int mode,
                             uint8_t *out, size_t out_cap) {
    uint8_t *work = NULL;
    const uint8_t *src = data;
    size_t rc;
    uint8_t *tmp = NULL;
    if (out_cap < 5) return (size_t)-1;
    if (mode == 1) {
        uint8_t prev = 0;
        tmp = (uint8_t *)malloc(n ? n : 1);
        if (!tmp) return (size_t)-1;
        for (size_t i = 0; i < n; i++) {
            tmp[i] = (uint8_t)((data[i] - prev) & 0xFF);
            prev = data[i];
        }
        src = tmp;
    }
    out[0] = (uint8_t)(mode == 1 ? 1 : 0);
    out[1] = (uint8_t)(n & 0xFF);
    out[2] = (uint8_t)((n >> 8) & 0xFF);
    out[3] = (uint8_t)((n >> 16) & 0xFF);
    out[4] = (uint8_t)((n >> 24) & 0xFF);
    rc = encode_core(src, n, out + 5, out_cap - 5);
    free(tmp);
    (void)work;
    if (rc == (size_t)-1) return (size_t)-1;
    return rc + 5;
}

/* Decodifica blob completo; retorna 0 em sucesso. */
int axia_rans_decode(const uint8_t *blob, size_t blob_len, uint8_t *out,
                     size_t out_cap, size_t *out_len) {
    int mode;
    uint32_t n;
    size_t pos = 5, i;
    RansTable t;
    uint16_t lookup[RANS_TOT];
    uint64_t x;
    if (blob_len < 5) return -1;
    mode = blob[0];
    n = (uint32_t)blob[1] | ((uint32_t)blob[2] << 8) | ((uint32_t)blob[3] << 16) | ((uint32_t)blob[4] << 24);
    if (n > out_cap) return -2;
    if (pos + 2 > blob_len) return -3;
    t.nsyms = (int)((uint16_t)blob[pos] | ((uint16_t)blob[pos + 1] << 8));
    pos += 2;
    memset(t.freq_by_sym, 0, sizeof(t.freq_by_sym));
    memset(t.cum_by_sym, 0, sizeof(t.cum_by_sym));
    for (i = 0; i < (size_t)t.nsyms; i++) {
        uint8_t s;
        uint16_t c, f;
        if (pos + 5 > blob_len) return -4;
        s = blob[pos]; pos++;
        c = (uint16_t)blob[pos] | ((uint16_t)blob[pos + 1] << 8); pos += 2;
        f = (uint16_t)blob[pos] | ((uint16_t)blob[pos + 1] << 8); pos += 2;
        t.syms[i] = s; t.cum[i] = c; t.freq[i] = f;
        t.freq_by_sym[s] = f; t.cum_by_sym[s] = c;
    }
    if (pos + 4 > blob_len) return -5;
    x = (uint64_t)blob[pos] | ((uint64_t)blob[pos + 1] << 8) |
        ((uint64_t)blob[pos + 2] << 16) | ((uint64_t)blob[pos + 3] << 24);
    pos += 4;
    for (i = 0; i < (size_t)t.nsyms; i++) {
        unsigned c = t.cum[i];
        unsigned f = t.freq[i];
        uint8_t s = t.syms[i];
        for (unsigned k = 0; k < f && c + k < RANS_TOT; k++) lookup[c + k] = s;
    }
    for (i = 0; i < (size_t)n; i++) {
        uint32_t slot = (uint32_t)(x & RANS_MASK);
        uint8_t s = (uint8_t)lookup[slot];
        uint32_t f = (uint32_t)t.freq_by_sym[s];
        uint32_t c = (uint32_t)t.cum_by_sym[s];
        out[i] = s;
        x = (uint64_t)f * (x >> SCALE_BITS) + slot - c;
        while (x < RANS_L && pos < blob_len) {
            x = (x << 8) | blob[pos++];
        }
    }
    if (mode == 1) {
        uint8_t acc = 0;
        for (i = 0; i < (size_t)n; i++) {
            acc = (uint8_t)((acc + out[i]) & 0xFF);
            out[i] = acc;
        }
    }
    if (out_len) *out_len = (size_t)n;
    return 0;
}
