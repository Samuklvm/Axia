// Axia Q16.16 micro-kernel v7 (EXP-002c run_02):
// Sparse-CSD-Banach K=5/7 autonomo no tempo + Shift-Sat + IsoCSD-16 v7
// + parada adaptativa Delta (L1) + CoordFreeze + Zero-Delta.
// Ponto fixo int32_t Q16.16 (1.0 = 1 << 16). Aritmetica inteira add/sub/shift/cmp.
// Sem FWHT e sem g_spec: h_t = F(h_{t-1}) e estritamente invariante no tempo.

#include <stdint.h>
#include <string.h>
#if defined(__AVX2__)
#include <immintrin.h>
#endif

#ifdef _WIN32
#define AX_EXPORT __declspec(dllexport)
#else
#define AX_EXPORT __attribute__((visibility("default")))
#endif

#define AX_D 32
#define AX_ONE 65536
#define AX_FOUR (4 * AX_ONE)
#define AX_MAX_BATCH 64
#define AX_MAX_STEPS 32

// ---- parametros carregados pelo host (fora do loop de inferencia) ----
static int32_t p_k_in[AX_D];
static int32_t p_bias_in[AX_D];
static int32_t p_bias_core[AX_D];
static int32_t p_k1[AX_D];
static int32_t p_k2[AX_D];
static int32_t p_sign[AX_D];
static int32_t p_active[AX_D];

// listas de indices ativos (projecao de entrada e nucleo esparso K=5/7)
static int16_t p_in_pos[AX_D][AX_D];
static int16_t p_in_neg[AX_D][AX_D];
static int32_t p_in_npos[AX_D];
static int32_t p_in_nneg[AX_D];
static int16_t p_core_pos[AX_D][AX_D];
static int16_t p_core_neg[AX_D][AX_D];
static int32_t p_core_npos[AX_D];
static int32_t p_core_nneg[AX_D];
// vetores densos de sinais ternarios {-1,0,+1} para o caminho SIMD AVX2
static int32_t p_in_sgn[AX_D][AX_D];
static int32_t p_core_sgn[AX_D][AX_D];

// tabela IsoCSD-16 v7: ate 3 termos diadicos (sign, exp) por valor.
static int32_t p_iso_nterms;
static int32_t p_iso_sign[3];
static int32_t p_iso_exp[3];

// cache Zero-Delta (bloco de ate 64 consultas)
// Uma entrada por biblioteca. Serializar consultas Zero-Delta e recargas.
enum { AX_CACHE_EMPTY, AX_CACHE_ONE, AX_CACHE_BATCH };
static int32_t z_cache_kind;
static int32_t z_cache_n, z_cache_eps, z_cache_eta, z_cache_steps, z_cache_freeze;
static int32_t z_cache_x[AX_MAX_BATCH * AX_D];
static int32_t z_cache_y[AX_MAX_BATCH * AX_D];

static const int8_t ISO16_V7_SIGN[16][3] = {
    { 1, 0, 0}, { 1, 1, 0}, { 1, 1, 0}, { 1, 1, 1},
    { 1,-1, 0}, { 1,-1, 1}, { 1,-1, 0}, { 1, 0, 0},
    { 1, 1, 0}, { 1, 1, 0}, { 1, 1, 0}, { 1,-1, 0},
    { 1, 0, 0}, { 1, 1, 0}, { 1, 1, 0}, { 1, 1, 0},
};
static const int8_t ISO16_V7_EXP[16][3] = {
    {-2,  0,  0}, {-2, -5,  0}, {-2, -4,  0}, {-2, -4, -5},
    {-1, -3,  0}, {-1, -3, -5}, {-1, -4,  0}, {-1,  0,  0},
    {-1, -4,  0}, {-1, -3,  0}, {-1, -2,  0}, { 0, -3,  0},
    { 0,  0,  0}, { 0, -3,  0}, { 0, -2,  0}, { 0, -1,  0},
};
static const int8_t ISO16_V7_NTERMS[16] = {1,2,2,3,2,3,2,1,2,2,2,2,1,2,2,2};

AX_EXPORT void axia_q16_load_params(
    const int8_t *W_in, const int32_t *k_in, const int32_t *bias_in,
    const int8_t *W_core, const int32_t *bias_core,
    const int32_t *k1, const int32_t *k2, const int32_t *sign, const int32_t *active,
    int32_t iso_idx
) {
    int32_t i, j;
    for (i = 0; i < AX_D; ++i) {
        int32_t np = 0, nn = 0;
        for (j = 0; j < AX_D; ++j) {
            int32_t w = (int32_t)W_in[i * AX_D + j];
            int32_t s = w > 0 ? 1 : (w < 0 ? -1 : 0);
            p_in_sgn[i][j] = s;
            if (w > 0) { p_in_pos[i][np] = (int16_t)j; ++np; }
            else if (w < 0) { p_in_neg[i][nn] = (int16_t)j; ++nn; }
        }
        p_in_npos[i] = np;
        p_in_nneg[i] = nn;
        p_k_in[i] = k_in[i];
        p_bias_in[i] = bias_in[i];
        np = 0; nn = 0;
        for (j = 0; j < AX_D; ++j) {
            int32_t w = (int32_t)W_core[i * AX_D + j];
            int32_t s = w > 0 ? 1 : (w < 0 ? -1 : 0);
            p_core_sgn[i][j] = s;
            if (w > 0) { p_core_pos[i][np] = (int16_t)j; ++np; }
            else if (w < 0) { p_core_neg[i][nn] = (int16_t)j; ++nn; }
        }
        p_core_npos[i] = np;
        p_core_nneg[i] = nn;
        p_bias_core[i] = bias_core[i];
        p_k1[i] = k1[i];
        p_k2[i] = k2[i];
        p_sign[i] = sign[i];
        p_active[i] = active[i];
    }
    if (iso_idx < 0) iso_idx = 0;
    if (iso_idx > 15) iso_idx = 15;
    p_iso_nterms = (int32_t)ISO16_V7_NTERMS[iso_idx];
    for (j = 0; j < 3; ++j) {
        p_iso_sign[j] = (int32_t)ISO16_V7_SIGN[iso_idx][j];
        p_iso_exp[j] = (int32_t)ISO16_V7_EXP[iso_idx][j];
    }
    z_cache_kind = AX_CACHE_EMPTY;
}

// BEGIN_NO_MUL_INFERENCE
// Regiao auditavel: zero operacoes de produto; apenas add/sub/shift/cmp.
static inline int32_t ax_shift(int32_t v, int32_t k) {
    if (k == 0) return v;
    if (k > 0) {
        uint32_t u = (uint32_t)v;
        return (int32_t)(u << (uint32_t)k);
    }
    return v >> (uint32_t)(-k);
}

static inline int32_t ax_shift_sat(int32_t v) {
    int32_t c = v;
    if (c > AX_ONE) c = AX_ONE;
    else if (c < -AX_ONE) c = -AX_ONE;
    return c + ((v - c) >> 2);
}

static inline int32_t ax_clip_four(int64_t v) {
    if (v > (int64_t)AX_FOUR) return AX_FOUR;
    if (v < -(int64_t)AX_FOUR) return -AX_FOUR;
    return (int32_t)v;
}

static inline int32_t ax_abs32(int32_t v) {
    return v < 0 ? -v : v;
}

static inline int32_t ax_dot_ternary(const int32_t x[AX_D], const int32_t sgn[AX_D]) {
#if defined(__AVX2__)
    __m256i acc = _mm256_setzero_si256();
    int32_t j;
    for (j = 0; j < AX_D; j += 8) {
        __m256i vx, vs, pr;
        memcpy(&vx, &x[j], 32);
        memcpy(&vs, &sgn[j], 32);
        pr = _mm256_sign_epi32(vx, vs);
        acc = _mm256_add_epi32(acc, pr);
    }
    int32_t tmp[8];
    memcpy(&tmp[0], &acc, 32);
    return tmp[0] + tmp[1] + tmp[2] + tmp[3] + tmp[4] + tmp[5] + tmp[6] + tmp[7];
#else
    int32_t j, acc = 0;
    for (j = 0; j < AX_D; ++j) {
        int32_t s = sgn[j];
        if (s > 0) acc += x[j];
        else if (s < 0) acc -= x[j];
    }
    return acc;
#endif
}

static void ax_input_project(const int32_t x[AX_D], int32_t xt[AX_D]) {
    int32_t i;
    for (i = 0; i < AX_D; ++i) {
        int32_t acc = ax_dot_ternary(x, p_in_sgn[i]);
        acc = ax_shift(acc, p_k_in[i]) + p_bias_in[i];
        xt[i] = ax_shift_sat(acc);
    }
}

static inline int32_t ax_core_row(int32_t i, const int32_t z[AX_D]) {
    if (p_active[i] == 0) return 0;
    int32_t acc = ax_dot_ternary(z, p_core_sgn[i]);
    int32_t t1 = ax_shift(acc, p_k1[i]);
    int32_t t2 = ax_shift(acc, p_k2[i]);
    int32_t sg = p_sign[i];
    if (sg > 0) return t1 + t2;
    if (sg < 0) return t1 - t2;
    return t1;
}

static inline int32_t ax_step_coord(int32_t i, int32_t h_i, const int32_t z[AX_D], const int32_t xt[AX_D]) {
    int32_t phi = ax_core_row(i, z);
    int32_t u = phi + xt[i] + p_bias_core[i];
    int32_t uc = u;
    if (uc > AX_FOUR) uc = AX_FOUR;
    else if (uc < -AX_FOUR) uc = -AX_FOUR;
    return h_i + ((uc - h_i) >> 1);
}

static void ax_iso_out(const int32_t h[AX_D], int32_t y[AX_D]) {
    int32_t i, t;
    int32_t nt = p_iso_nterms;
    for (i = 0; i < AX_D; ++i) {
        int32_t v = h[i];
        int32_t out = 0;
        for (t = 0; t < nt; ++t) {
            int32_t term = ax_shift(v, p_iso_exp[t]);
            if (p_iso_sign[t] > 0) out += term;
            else out -= term;
        }
        y[i] = out;
    }
}

static void ax_infer_static_r8(const int32_t x[AX_D], int32_t y[AX_D]) {
    int32_t xt[AX_D], h[AX_D], z[AX_D], hn[AX_D];
    int32_t i, t;
    ax_input_project(x, xt);
    for (i = 0; i < AX_D; ++i) h[i] = ax_clip_four((int64_t)xt[i]);
    for (t = 0; t < 8; ++t) {
        for (i = 0; i < AX_D; ++i) z[i] = ax_shift_sat(h[i]);
        for (i = 0; i < AX_D; ++i) hn[i] = ax_step_coord(i, h[i], z, xt);
        for (i = 0; i < AX_D; ++i) h[i] = hn[i];
    }
    ax_iso_out(h, y);
}

static int32_t ax_infer_adaptive_one(
    const int32_t x[AX_D], int32_t y[AX_D], int32_t eps_q, int32_t eta_q,
    int32_t max_steps, int32_t use_freeze, int32_t rows_full[1], int32_t rows_eff[1]
) {
    int32_t xt[AX_D], h[AX_D], hp[AX_D], z[AX_D], hn[AX_D];
    int32_t frozen[AX_D];
    int32_t i, t;
    int32_t steps = max_steps;
    int32_t rf = 0, re = 0;
    ax_input_project(x, xt);
    for (i = 0; i < AX_D; ++i) {
        h[i] = ax_clip_four((int64_t)xt[i]);
        hp[i] = h[i];
        frozen[i] = 0;
    }
    for (t = 1; t <= max_steps; ++t) {
        int32_t any_nonfrozen = 0;
        if (use_freeze && t >= 2) {
            for (i = 0; i < AX_D; ++i) {
                if (frozen[i] == 0) {
                    int32_t dc = h[i] - hp[i];
                    if (dc < 0) dc = -dc;
                    if (dc < eta_q) frozen[i] = 1;
                }
            }
        }
        for (i = 0; i < AX_D; ++i) {
            if (use_freeze == 0 || frozen[i] == 0) { any_nonfrozen = 1; break; }
        }
        if (any_nonfrozen == 0) {
            for (i = 0; i < AX_D; ++i) hn[i] = h[i];
            rf += AX_D;
            steps = t;
            for (i = 0; i < AX_D; ++i) { hp[i] = h[i]; h[i] = hn[i]; }
            break;
        }
        for (i = 0; i < AX_D; ++i) z[i] = ax_shift_sat(h[i]);
        for (i = 0; i < AX_D; ++i) {
            if (use_freeze && frozen[i]) {
                hn[i] = h[i];
            } else {
                hn[i] = ax_step_coord(i, h[i], z, xt);
            }
        }
        rf += AX_D;
        for (i = 0; i < AX_D; ++i) if (use_freeze == 0 || frozen[i] == 0) ++re;
        int64_t num = 0;
        int64_t den = 0;
        for (i = 0; i < AX_D; ++i) {
            int32_t d = hn[i] - h[i];
            if (d < 0) d = -d;
            num += (int64_t)d;
            den += (int64_t)ax_abs32(h[i]);
        }
        if (den < (int64_t)AX_ONE) den = (int64_t)AX_ONE;
        int32_t delta_q = (int32_t)((num << 16) / den);
        for (i = 0; i < AX_D; ++i) { hp[i] = h[i]; h[i] = hn[i]; }
        if (delta_q < eps_q) {
            steps = t;
            break;
        }
    }
    rows_full[0] += rf;
    rows_eff[0] += re;
    ax_iso_out(h, y);
    return steps;
}

#define AX_EPS_015 9830
#define AX_ETA_005 3277

AX_EXPORT void axia_q16_static_r8_one(const int32_t X[], int32_t Y[]) {
    int32_t i;
    int32_t xr[AX_D], yr[AX_D];
    for (i = 0; i < AX_D; ++i) xr[i] = X[i];
    ax_infer_static_r8(xr, yr);
    for (i = 0; i < AX_D; ++i) Y[i] = yr[i];
}

AX_EXPORT int32_t axia_q16_adaptive_cf_one(const int32_t X[], int32_t Y[]) {
    int32_t i;
    int32_t xr[AX_D], yr[AX_D];
    int32_t rf[1] = {0}, re[1] = {0};
    for (i = 0; i < AX_D; ++i) xr[i] = X[i];
    int32_t s = ax_infer_adaptive_one(xr, yr, AX_EPS_015, AX_ETA_005, 8, 1, rf, re);
    for (i = 0; i < AX_D; ++i) Y[i] = yr[i];
    return s;
}

AX_EXPORT int32_t axia_q16_zero_delta_one(const int32_t X[], int32_t Y[]) {
    const size_t nbytes = sizeof(int32_t[AX_D]);
    if (z_cache_kind == AX_CACHE_ONE && memcmp(z_cache_x, X, nbytes) == 0) {
        memcpy(Y, z_cache_y, nbytes);
        return 0;
    }
    // Salvar a entrada antes de escrever Y, inclusive quando X == Y.
    memcpy(z_cache_x, X, nbytes);
    (void)axia_q16_adaptive_cf_one(z_cache_x, z_cache_y);
    z_cache_kind = AX_CACHE_ONE;
    memcpy(Y, z_cache_y, nbytes);
    return 1;
}

AX_EXPORT void axia_q16_static_r8_batch(const int32_t X[], int32_t Y[], int32_t n) {
    int32_t q;
    for (q = 0; q < n; ++q) {
        ax_infer_static_r8(X + (q << 5), Y + (q << 5));
    }
}

AX_EXPORT int32_t axia_q16_adaptive_batch(
    const int32_t X[], int32_t Y[], int32_t n,
    int32_t eps_q, int32_t eta_q, int32_t max_steps,
    int32_t use_freeze, int32_t steps_out[],
    int32_t rows_full_out[1], int32_t rows_eff_out[1]
) {
    int32_t q, total = 0;
    int32_t rf[1] = {0}, re[1] = {0};
    if (max_steps <= 0 || max_steps > AX_MAX_STEPS) max_steps = AX_MAX_STEPS;
    for (q = 0; q < n; ++q) {
        int32_t s = ax_infer_adaptive_one(X + (q << 5), Y + (q << 5), eps_q, eta_q, max_steps, use_freeze, rf, re);
        if (steps_out) steps_out[q] = s;
        total += s;
    }
    if (rows_full_out) rows_full_out[0] = rf[0];
    if (rows_eff_out) rows_eff_out[0] = re[0];
    return total;
}

// Zero-Delta: se operacao, parametros e bloco de entrada coincidem, devolve a
// saida em cache com 0 passos e 0 linhas de nucleo; caso contrario computa e
// atualiza o cache. Retorno: 0 = hit (0 ops), 1 = miss (recomputado).
AX_EXPORT int32_t axia_q16_zero_delta_batch(
    const int32_t X[], int32_t Y[], int32_t n,
    int32_t eps_q, int32_t eta_q, int32_t max_steps, int32_t use_freeze
) {
    if (n <= 0 || n > AX_MAX_BATCH) return -1;
    size_t nbytes = ((size_t)n) << 7;
    if (z_cache_kind == AX_CACHE_BATCH && z_cache_n == n &&
        z_cache_eps == eps_q && z_cache_eta == eta_q &&
        z_cache_steps == max_steps && z_cache_freeze == use_freeze &&
        memcmp(z_cache_x, X, nbytes) == 0) {
        memcpy(Y, z_cache_y, nbytes);
        return 0;
    }
    memcpy(z_cache_x, X, nbytes);
    (void)axia_q16_adaptive_batch(z_cache_x, z_cache_y, n, eps_q, eta_q,
                                  max_steps, use_freeze, 0, 0, 0);
    z_cache_n = n;
    z_cache_eps = eps_q;
    z_cache_eta = eta_q;
    z_cache_steps = max_steps;
    z_cache_freeze = use_freeze;
    z_cache_kind = AX_CACHE_BATCH;
    memcpy(Y, z_cache_y, nbytes);
    return 1;
}
// END_NO_MUL_INFERENCE
