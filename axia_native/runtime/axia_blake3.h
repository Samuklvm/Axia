/* Axia Native — BLAKE3 ARX puro em C99 (0 MUL), alinhado a axia_lang/merkle_abt.py. */
#ifndef AXIA_BLAKE3_H
#define AXIA_BLAKE3_H

#include <stdint.h>
#include <stddef.h>
#include <string.h>

static const uint32_t AXB3_IV[8] = {
    0x6A09E667u, 0xBB67AE85u, 0x3C6EF372u, 0xA54FF53Au,
    0x510E527Fu, 0x9B05688Cu, 0x1F83D9ABu, 0x5BE0CD19u
};
static const uint8_t AXB3_PERM[16] = {2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8};

static uint32_t axb3_rotr(uint32_t x, int n) {
    return (x >> n) | (x << (32 - n));
}

static void axb3_g(uint32_t *s, int a, int b, int c, int d, uint32_t mx, uint32_t my) {
    s[a] = s[a] + s[b] + mx;
    s[d] = axb3_rotr(s[d] ^ s[a], 16);
    s[c] = s[c] + s[d];
    s[b] = axb3_rotr(s[b] ^ s[c], 12);
    s[a] = s[a] + s[b] + my;
    s[d] = axb3_rotr(s[d] ^ s[a], 8);
    s[c] = s[c] + s[d];
    s[b] = axb3_rotr(s[b] ^ s[c], 7);
}

static void axb3_round(uint32_t *s, const uint32_t *m) {
    axb3_g(s, 0, 4, 8, 12, m[0], m[1]);
    axb3_g(s, 1, 5, 9, 13, m[2], m[3]);
    axb3_g(s, 2, 6, 10, 14, m[4], m[5]);
    axb3_g(s, 3, 7, 11, 15, m[6], m[7]);
    axb3_g(s, 0, 5, 10, 15, m[8], m[9]);
    axb3_g(s, 1, 6, 11, 12, m[10], m[11]);
    axb3_g(s, 2, 7, 8, 13, m[12], m[13]);
    axb3_g(s, 3, 4, 9, 14, m[14], m[15]);
}

static void axb3_compress(const uint32_t cv[8], const uint32_t block[16], uint64_t counter,
                          uint32_t block_len, uint32_t flags, uint32_t out[16]) {
    uint32_t s[16];
    uint32_t m[16];
    uint32_t tmp[16];
    int i, r;
    for (i = 0; i < 8; i++) s[i] = cv[i];
    for (i = 0; i < 4; i++) s[8 + i] = AXB3_IV[i];
    s[12] = (uint32_t)(counter & 0xFFFFFFFFu);
    s[13] = (uint32_t)((counter >> 32) & 0xFFFFFFFFu);
    s[14] = block_len;
    s[15] = flags;
    memcpy(m, block, sizeof(m));
    for (r = 0; r < 7; r++) {
        axb3_round(s, m);
        if (r < 6) {
            for (i = 0; i < 16; i++) tmp[i] = m[AXB3_PERM[i]];
            memcpy(m, tmp, sizeof(m));
        }
    }
    for (i = 0; i < 8; i++) {
        out[i] = s[i] ^ s[i + 8];
        out[i + 8] = s[i + 8] ^ cv[i];
    }
}

static void axb3_words(const uint8_t *block, size_t len, uint32_t w[16]) {
    uint8_t b[64];
    int i;
    memset(b, 0, sizeof(b));
    if (len > 64) len = 64;
    if (len) memcpy(b, block, len);
    for (i = 0; i < 16; i++) {
        w[i] = ((uint32_t)b[i * 4]) | ((uint32_t)b[i * 4 + 1] << 8) |
               ((uint32_t)b[i * 4 + 2] << 16) | ((uint32_t)b[i * 4 + 3] << 24);
    }
}

typedef struct {
    uint32_t cv[8];
    uint32_t block[16];
    uint64_t counter;
    uint32_t block_len;
    uint32_t flags;
} AxB3Output;

static void axb3_chunk_output(const uint8_t *chunk, size_t n, uint64_t chunk_counter, AxB3Output *out) {
    uint32_t cv[8];
    uint32_t w[16];
    uint32_t comp[16];
    size_t pos = 0;
    size_t block_index = 0;
    int i;
    memcpy(cv, AXB3_IV, sizeof(cv));
    while (n - pos > 64) {
        uint32_t fl = (block_index == 0) ? 1u : 0u;
        axb3_words(chunk + pos, 64, w);
        axb3_compress(cv, w, chunk_counter, 64, fl, comp);
        for (i = 0; i < 8; i++) cv[i] = comp[i];
        pos += 64;
        block_index++;
    }
    axb3_words(chunk + pos, n - pos, w);
    memcpy(out->cv, cv, sizeof(cv));
    memcpy(out->block, w, sizeof(w));
    out->counter = chunk_counter;
    out->block_len = (uint32_t)(n - pos);
    out->flags = 2u | ((block_index == 0) ? 1u : 0u);
}

static void axb3_output_cv(const AxB3Output *o, uint32_t cv[8]) {
    uint32_t comp[16];
    int i;
    axb3_compress(o->cv, o->block, o->counter, o->block_len, o->flags, comp);
    for (i = 0; i < 8; i++) cv[i] = comp[i];
}

static void axb3_parent_output(const uint32_t left[8], const uint32_t right[8], AxB3Output *o) {
    int i;
    memcpy(o->cv, AXB3_IV, sizeof(o->cv));
    for (i = 0; i < 8; i++) o->block[i] = left[i];
    for (i = 0; i < 8; i++) o->block[8 + i] = right[i];
    o->counter = 0;
    o->block_len = 64;
    o->flags = 4u;
}

static void axb3_root_bytes(const AxB3Output *o, uint8_t *out, size_t length) {
    uint32_t comp[16];
    size_t i;
    axb3_compress(o->cv, o->block, 0, o->block_len, o->flags | 8u, comp);
    for (i = 0; i < length && i < 64; i++) {
        out[i] = (uint8_t)((comp[i / 4] >> (8 * (i % 4))) & 0xFFu);
    }
}

static void axia_blake3(const uint8_t *data, size_t total, uint8_t out[32]) {
    AxB3Output out_desc;
    uint32_t cv_stack[64][8];
    int stack_len = 0;
    uint64_t chunk_counter = 0;
    size_t pos = 0;
    int i;
    if (total <= 1024) {
        axb3_chunk_output(data, total, 0, &out_desc);
        axb3_root_bytes(&out_desc, out, 32);
        return;
    }
    while (total - pos > 1024) {
        uint32_t new_cv[8];
        uint32_t left_cv[8];
        AxB3Output ch;
        AxB3Output par;
        axb3_chunk_output(data + pos, 1024, chunk_counter, &ch);
        axb3_output_cv(&ch, new_cv);
        while ((chunk_counter & 1u) == 0u && chunk_counter != 0u && stack_len > 0) {
            stack_len--;
            memcpy(left_cv, cv_stack[stack_len], sizeof(left_cv));
            axb3_parent_output(left_cv, new_cv, &par);
            axb3_output_cv(&par, new_cv);
            chunk_counter >>= 1;
        }
        memcpy(cv_stack[stack_len], new_cv, sizeof(new_cv));
        stack_len++;
        chunk_counter++;
        pos += 1024;
    }
    axb3_chunk_output(data + pos, total - pos, (uint64_t)(pos / 1024), &out_desc);
    for (i = stack_len - 1; i >= 0; i--) {
        uint32_t right_cv[8];
        AxB3Output par;
        axb3_output_cv(&out_desc, right_cv);
        axb3_parent_output(cv_stack[i], right_cv, &par);
        out_desc = par;
    }
    axb3_root_bytes(&out_desc, out, 32);
}

static void axia_blake3_hex(const uint8_t *data, size_t total, char hex[65]) {
    static const char *H = "0123456789abcdef";
    uint8_t raw[32];
    int i;
    axia_blake3(data, total, raw);
    for (i = 0; i < 32; i++) {
        hex[i * 2] = H[(raw[i] >> 4) & 15];
        hex[i * 2 + 1] = H[raw[i] & 15];
    }
    hex[64] = '\0';
}

#endif
