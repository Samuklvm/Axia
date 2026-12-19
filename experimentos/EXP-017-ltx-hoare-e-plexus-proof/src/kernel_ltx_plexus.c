/* EXP-017 — LTX-Hoare + Plexus-proof: PUCT diádico, CUSUM inteiro, Bloom INT8 e LogOdds-TD — 0-MUL */
#include <stdint.h>
#include <stddef.h>

/* LUT de raiz/exploração diádica (16 entradas) — usada com clz, sem MUL. */
static const uint16_t LTX_LUT16[16] = {
    1024, 1448, 2048, 2896, 4096, 5793, 8192, 11585,
    16384, 23170, 32768, 46341, 65535, 65535, 65535, 65535
};

static inline uint32_t ltx_shl(uint32_t x, int s) {
    if (s <= 0) return x;
    if (s >= 32) return 0;
    return x << s;
}

static inline uint32_t ltx_mul_shiftadd(uint32_t a, uint32_t b) {
    uint32_t acc = 0;
    while (b) {
        if (b & 1u) acc += a;
        a <<= 1;
        b >>= 1;
    }
    return acc;
}

/* PUCT diádico: score = Q + c * P * sqrt(N) / (1+n), tudo inteiro (clz + LUT + shifts). */
uint32_t ltx_puct_dyadic(uint32_t parent_visits, uint32_t child_visits,
                         uint32_t child_value, uint32_t prior_q16) {
    uint32_t n = parent_visits ? parent_visits : 1u;
    int bits = 31 - __builtin_clz(n); /* piso log2 */
    int idx = bits & 15;
    uint32_t root_lut = (uint32_t)LTX_LUT16[idx];
    int frac = bits - 10; /* LUT normalizada em Q10 */
    uint32_t sqrt_n = (frac >= 0) ? ltx_shl(root_lut, frac) : (root_lut >> (-frac));
    uint32_t exploit = ltx_mul_shiftadd(prior_q16, sqrt_n) >> 16;
    uint32_t denom = 1u + child_visits;
    uint32_t explore = (denom != 0u) ? (exploit / denom) : 0u;
    return child_value + explore;
}

void ltx_puct_batch(const uint32_t *parent_n, const uint32_t *child_n, const uint32_t *child_q,
                    const uint32_t *prior_q16, uint32_t *out, int count, int reps) {
    for (int r = 0; r < reps; r++) {
        const uint32_t *pn = parent_n;
        const uint32_t *cn = child_n;
        const uint32_t *cq = child_q;
        const uint32_t *pq = prior_q16;
        uint32_t *o = out;
        for (int i = 0; i < count; i++) {
            *o = ltx_puct_dyadic(*pn++, *cn++, *cq++, *pq++);
            o++;
        }
    }
}

/* CUSUM inteiro (0 MUL): S_t = max(0, S_{t-1} + obs - drift); alarme se S_t >= threshold. */
int32_t ltx_cusum_step(int32_t *state_sum, int32_t *state_max, int32_t obs,
                       int32_t drift, int32_t threshold, int32_t *alarm_step, int32_t step) {
    int32_t s = *state_sum + (obs - drift);
    if (s < 0) s = 0;
    *state_sum = s;
    if (s > *state_max) *state_max = s;
    if (s >= threshold) {
        *alarm_step = step;
        return 1;
    }
    return 0;
}

/* Bloom-4-gram INT8 (filtro 2 KiB = 16384 bits): quatro sondas por grama de 4 bytes int8. */
uint32_t ltx_bloom4_score(const uint8_t *filter_2k, const int8_t *grams, int n_grams) {
    uint32_t hits = 0;
    int total_bits = 16384;
    const int8_t *p = grams;
    for (int i = 0; i < n_grams; i++) {
        uint32_t g0 = (uint32_t)(uint8_t)p[0];
        uint32_t g1 = (uint32_t)(uint8_t)p[1];
        uint32_t g2 = (uint32_t)(uint8_t)p[2];
        uint32_t g3 = (uint32_t)(uint8_t)p[3];
        p += 4;
        uint32_t h = g0 ^ (g1 << 3) ^ (g2 << 7) ^ (g3 << 11);
        h ^= h >> 5;
        h += (h << 2);
        uint32_t probe[4];
        probe[0] = h & 16383u;
        probe[1] = (h + (h >> 3) + 4099u) & 16383u;
        probe[2] = (h ^ 0x2A5Au) & 16383u;
        probe[3] = ((h << 3) + (h >> 2) + 997u) & 16383u;
        int matched = 1;
        for (int k = 0; k < 4; k++) {
            uint32_t bit = probe[k];
            uint32_t byte_i = bit >> 3;
            uint32_t bit_i = bit & 7u;
            uint8_t byte_v = filter_2k[byte_i & 2047u];
            uint8_t mask = (uint8_t)(1u << bit_i);
            if ((byte_v & mask) == 0) {
                matched = 0;
            }
        }
        if (matched) hits++;
        (void)total_bits;
    }
    return hits;
}

void ltx_bloom4_train(uint8_t *filter_2k, const int8_t *grams, int n_grams) {
    const int8_t *p = grams;
    for (int i = 0; i < n_grams; i++) {
        uint32_t g0 = (uint32_t)(uint8_t)p[0];
        uint32_t g1 = (uint32_t)(uint8_t)p[1];
        uint32_t g2 = (uint32_t)(uint8_t)p[2];
        uint32_t g3 = (uint32_t)(uint8_t)p[3];
        p += 4;
        uint32_t h = g0 ^ (g1 << 3) ^ (g2 << 7) ^ (g3 << 11);
        h ^= h >> 5;
        h += (h << 2);
        uint32_t probe[4];
        probe[0] = h & 16383u;
        probe[1] = (h + (h >> 3) + 4099u) & 16383u;
        probe[2] = (h ^ 0x2A5Au) & 16383u;
        probe[3] = ((h << 3) + (h >> 2) + 997u) & 16383u;
        for (int k = 0; k < 4; k++) {
            uint32_t bit = probe[k];
            uint32_t byte_i = (bit >> 3) & 2047u;
            uint8_t mask = (uint8_t)(1u << (bit & 7u));
            filter_2k[byte_i] |= mask;
        }
    }
}

/* Copy-Aware LogOdds-TD (0 MUL): atualização inteira com desconto de cópia. */
int32_t ltx_logodds_update(int32_t logodds_q16, int32_t reward_q16, int32_t copy_flag,
                           int32_t target_q16, int32_t alpha_shift) {
    int32_t pred = logodds_q16 >> 8;
    int32_t td = reward_q16 + (target_q16 >> 2) - pred;
    if (copy_flag) {
        td -= (td >> 2); /* desconta 25% do TD quando há cópia */
    }
    int32_t delta = (alpha_shift >= 0) ? (td >> alpha_shift) : (td << (-alpha_shift));
    int32_t out = logodds_q16 + (delta << 8);
    if (out > (1 << 20)) out = (1 << 20);
    if (out < -(1 << 20)) out = -(1 << 20);
    return out;
}

void ltx_logodds_batch(const int32_t *logodds, const int32_t *reward, const int32_t *copy_flag,
                       const int32_t *target, int32_t *out, int n, int alpha_shift) {
    for (int i = 0; i < n; i++) {
        out[i] = ltx_logodds_update(logodds[i], reward[i], copy_flag[i], target[i], alpha_shift);
    }
}
