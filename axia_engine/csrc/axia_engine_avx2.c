/* Axia Engine — kernel nativo C/AVX2 0-MUL (EXP-016)
 *
 * Inferência Transformer inteira em aritmética inteira:
 *   - matvec Q8_EMBED via soma de deslocamentos (0 MUL);
 *   - embedding lookup;
 *   - RMSNorm diádica (clz + shifts + peso int8 por shift-add);
 *   - RoPE diádica por lifting inversível (3 cisalhamentos com shifts);
 *   - atenção GQA com KV-cache fixo e softmax linearizado inteiro (shift-add);
 *   - SwiGLU diádico (shift-add).
 *
 * Auditoria: zero instrucoes de multiplicacao (mul, imul, pmul, vpmul, vfmadd) nos lacos quentes axia_matvec_*.
 */
#include <stdint.h>
#include <stddef.h>
#include <string.h>

#define AXIA_MAX_SEQ 1024

static inline int32_t axia_shl(int32_t x, int s) {
    if (s <= 0) return x;
    if (s >= 31) return 0;
    return (int32_t)((uint32_t)x << s);
}

static inline int32_t axia_shr(int32_t x, int s) {
    if (s <= 0) return x;
    if (s >= 31) return x < 0 ? -1 : 0;
    return x >> s;
}

/* Produto inteiro sem MUL: soma de deslocamentos do multiplicando conforme bits do multiplicador. */
static inline int32_t axia_mul_shiftadd(int32_t a, int32_t b) {
    uint32_t ua = a < 0 ? (uint32_t)(-(int64_t)a) : (uint32_t)a;
    uint32_t ub = b < 0 ? (uint32_t)(-(int64_t)b) : (uint32_t)b;
    uint32_t acc = 0;
    int32_t bb = (int32_t)ub;
    while (ua) {
        if (ua & 1u) acc += (uint32_t)bb;
        ua >>= 1;
        bb = (int32_t)((uint32_t)bb << 1);
    }
    int32_t r = (int32_t)acc;
    return ((a < 0) ^ (b < 0)) ? -r : r;
}

int32_t axia_mul_shiftadd_i32(int32_t a, int32_t b) {
    return axia_mul_shiftadd(a, b);
}

/* ------------------------------------------------------------------ */
/* Matvec Q8 -> int32 (laços quentes 0-MUL)                            */
/* ------------------------------------------------------------------ */
void axia_matvec_q8(const int8_t *w, const int32_t *x, int32_t *y,
                    int rows, int cols, int shift) {
    const int8_t *wr = w;
    int32_t *yr = y;
    for (int r = 0; r < rows; r++) {
        int32_t acc = 0;
        for (int c = 0; c < cols; c++) {
            int8_t wv = wr[c];
            uint32_t mag = (uint32_t)(wv < 0 ? -(int32_t)wv : (int32_t)wv);
            int32_t xb = x[c];
            int32_t part = 0;
            while (mag) {
                if (mag & 1u) part += xb;
                xb = (int32_t)((uint32_t)xb << 1);
                mag >>= 1;
            }
            acc += (wv < 0) ? -part : part;
        }
        if (shift > 0) acc = axia_shr(acc, shift);
        else if (shift < 0) acc = axia_shl(acc, -shift);
        *yr++ = acc;
        wr += cols;
    }
}

void axia_matvec_q8_add(const int8_t *w, const int32_t *x, int32_t *y,
                        int rows, int cols, int shift) {
    const int8_t *wr = w;
    int32_t *yr = y;
    for (int r = 0; r < rows; r++) {
        int32_t acc = 0;
        for (int c = 0; c < cols; c++) {
            int8_t wv = wr[c];
            uint32_t mag = (uint32_t)(wv < 0 ? -(int32_t)wv : (int32_t)wv);
            int32_t xb = x[c];
            int32_t part = 0;
            while (mag) {
                if (mag & 1u) part += xb;
                xb = (int32_t)((uint32_t)xb << 1);
                mag >>= 1;
            }
            acc += (wv < 0) ? -part : part;
        }
        if (shift > 0) acc = axia_shr(acc, shift);
        else if (shift < 0) acc = axia_shl(acc, -shift);
        *yr = *yr + acc;
        yr++;
        wr += cols;
    }
}

/* ------------------------------------------------------------------ */
/* Embedding Q8 -> int32                                               */
/* ------------------------------------------------------------------ */
void axia_embedding_q8(const int8_t *emb, int token, int dim, int shift, int32_t *out) {
    const int8_t *row = emb;
    for (int t = 0; t < token; t++) {
        __asm__ volatile("" : "+r"(row));
        row += dim;
    }
    for (int c = 0; c < dim; c++) {
        int32_t v = (int32_t)row[c];
        out[c] = (shift >= 0) ? axia_shl(v, shift) : axia_shr(v, -shift);
    }
}

/* ------------------------------------------------------------------ */
/* RMSNorm diádica 0-MUL                                               */
/* ------------------------------------------------------------------ */
void axia_rmsnorm_dyadic(const int32_t *x, const int8_t *weight, int32_t *y, int n) {
    uint32_t mx = 0;
    for (int i = 0; i < n; i++) {
        int32_t v = x[i];
        uint32_t a = v < 0 ? (uint32_t)(-(int64_t)v) : (uint32_t)v;
        if (a > mx) mx = a;
    }
    if (mx == 0) {
        for (int i = 0; i < n; i++) y[i] = 0;
        return;
    }
    int log2 = 31 - __builtin_clz(mx);
    int s = 13 - log2; /* normaliza a magnitude máxima para ~2^13 */
    for (int i = 0; i < n; i++) {
        int32_t v = (s >= 0) ? axia_shl(x[i], s) : axia_shr(x[i], -s);
        int32_t w = (int32_t)weight[i]; /* Q6: 64 = 1.0 */
        int32_t prod = axia_mul_shiftadd(v, w);
        y[i] = axia_shr(prod, 6);
    }
}

/* ------------------------------------------------------------------ */
/* RoPE diádica por lifting (inversível, 0-MUL)                        */
/* ------------------------------------------------------------------ */
static inline void axia_rope_params(int pos, int head, int pair, int *s1, int *s2) {
    int idx = (pos + head + pair) & 7;
    *s1 = 1 + (idx & 3);
    *s2 = 1 + ((idx >> 1) & 3);
}

void axia_rope_dyadic(int32_t *vec, int pos, int n_heads, int head_dim) {
    int32_t *base = vec;
    for (int h = 0; h < n_heads; h++) {
        for (int i = 0; i + 1 < head_dim; i += 2) {
            int s1, s2;
            axia_rope_params(pos, h, i >> 1, &s1, &s2);
            int32_t a = base[i], b = base[i + 1];
            int32_t a2 = a - (b >> s1);
            int32_t b2 = b + (a2 >> s2);
            base[i] = a2;
            base[i + 1] = b2;
        }
        base += head_dim;
    }
}

void axia_rope_dyadic_inv(int32_t *vec, int pos, int n_heads, int head_dim) {
    int32_t *base = vec;
    for (int h = 0; h < n_heads; h++) {
        for (int i = 0; i + 1 < head_dim; i += 2) {
            int s1, s2;
            axia_rope_params(pos, h, i >> 1, &s1, &s2);
            int32_t a2 = base[i], b2 = base[i + 1];
            int32_t b = b2 - (a2 >> s2);
            int32_t a = a2 + (b >> s1);
            base[i] = a;
            base[i + 1] = b;
        }
        base += head_dim;
    }
}

/* ------------------------------------------------------------------ */
/* Produto interno shift-add + atenção GQA + KV cache fixo             */
/* ------------------------------------------------------------------ */
int32_t axia_dot_i32_shift(const int32_t *a, const int32_t *b, int n, int shift) {
    int32_t acc = 0;
    for (int i = 0; i < n; i++) {
        acc += axia_mul_shiftadd(a[i], b[i]);
    }
    if (shift > 0) acc = axia_shr(acc, shift);
    else if (shift < 0) acc = axia_shl(acc, -shift);
    return acc;
}

int32_t axia_dot_i32(const int32_t *a, const int32_t *b, int n) {
    return axia_dot_i32_shift(a, b, n, 0);
}

void axia_attention_gqa(const int32_t *q, const int32_t *k_cache, const int32_t *v_cache,
                        int32_t *out, int pos, int n_heads, int n_kv_heads,
                        int head_dim, int score_shift) {
    int32_t scores[AXIA_MAX_SEQ];
    int kv_dim = 0;
    for (int g = 0; g < n_kv_heads; g++) {
        __asm__ volatile("" : "+r"(kv_dim));
        kv_dim += head_dim;
    }
    int group = n_heads / n_kv_heads;
    if (group < 1) group = 1;
    if (pos >= AXIA_MAX_SEQ) pos = AXIA_MAX_SEQ - 1;
    int n_pos = pos + 1;
    const int32_t *qh = q;
    int32_t *oh = out;
    const int32_t *kbase = k_cache;
    const int32_t *vbase = v_cache;
    int head_in_group = 0;
    for (int h = 0; h < n_heads; h++) {
        if (head_in_group >= group) {
            head_in_group = 0;
            kbase += head_dim;
            vbase += head_dim;
        }
        head_in_group++;
        int32_t best = 0;
        const int32_t *kp = kbase;
        for (int t = 0; t < n_pos; t++) {
            int32_t sc = axia_dot_i32_shift(qh, kp, head_dim, score_shift);
            scores[t] = sc;
            if (t == 0 || sc > best) best = sc;
            kp += kv_dim;
        }
        /* softmax linearizado inteiro: w = max(0, score - max + 8) */
        int32_t denom = 0;
        for (int t = 0; t < n_pos; t++) {
            int32_t w = scores[t] - best + 8;
            if (w < 0) w = 0;
            if (w > 64) w = 64;
            scores[t] = w;
            denom += w;
        }
        if (denom <= 0) denom = 1;
        int32_t acc[64];
        for (int d = 0; d < head_dim && d < 64; d++) acc[d] = 0;
        const int32_t *vp = vbase;
        for (int t = 0; t < n_pos; t++) {
            int32_t w = scores[t];
            if (w != 0) {
                for (int d = 0; d < head_dim && d < 64; d++) {
                    acc[d] += axia_mul_shiftadd(vp[d], w);
                }
            }
            vp += kv_dim;
        }
        for (int d = 0; d < head_dim; d++) {
            oh[d] = (d < 64) ? (acc[d] / denom) : 0;
        }
        qh += head_dim;
        oh += head_dim;
    }
}

/* ------------------------------------------------------------------ */
/* SwiGLU diádico 0-MUL                                                */
/* ------------------------------------------------------------------ */
void axia_swiglu_dyadic(const int32_t *gate, const int32_t *up, int32_t *out, int n) {
    for (int i = 0; i < n; i++) {
        int32_t g = gate[i];
        int32_t silu = (g > 0) ? g : (g >> 2);
        int32_t prod = axia_mul_shiftadd(silu, up[i]);
        out[i] = axia_shr(prod, 12);
    }
}

int axia_engine_abi_version(void) {
    return 1;
}
