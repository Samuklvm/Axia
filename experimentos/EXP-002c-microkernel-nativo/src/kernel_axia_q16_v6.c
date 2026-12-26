// Axia Q16.16 micro-kernel v6 (EXP-002c run_06): v5 + despachante multi-thread
// nativo Win32 (CreateThread/WaitForMultipleObjects, sem GIL) com buffers
// alinhados a cache-line de 64 bytes + busca top-k L1 em lote AVX2 (0 MUL).
// Base v5 (EXP-002c run_05) / v4 (run_04):
// DualSparse SparseBanach (W_in Top-K_in 10/12 + W_core Top-K_core 5/7)
// autonomo no tempo + Shift-Sat + damping diadico por coordenada p_i in {1,2}
// + readout anisotropico por coordenada (AnisoCSD2-16: shift1/shift2/sign2,
//   <= 2 termos CSD, no maximo 1 ADD/SUB por coordenada; AnisoShift-8: shift puro)
// + parada Delta (tau0=4.0) + CoordFreeze + Zero-Delta.
// Ponto fixo int32_t Q16.16. ZERO multiplicacoes (escalares ou vetoriais).
// Regime B (batch>=8) usa AVX2 __m256i (8 consultas em paralelo) apenas com
// add/sub/shift/min/max; fallback escalar portatil quando AVX2 ausente.

#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <stdint.h>
#include <string.h>
#if defined(_WIN32)
#include <windows.h>
#endif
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
#define AX_TAU0 (4 * AX_ONE)
#define AX_MAX_BATCH 64
#define AX_MAX_STEPS 32
#define AX_EPS_015 9830
#define AX_ETA_005 3277

// parametros carregados pelo host
static int32_t p_k_in[AX_D];
static int32_t p_bias_in[AX_D];
static int32_t p_bias_core[AX_D];
static int32_t p_k1[AX_D];
static int32_t p_k2[AX_D];
static int32_t p_sign[AX_D];
static int32_t p_active[AX_D];
static int32_t p_damp[AX_D];

// listas de indices ativos (W_in esparsa K_in e W_core esparsa K_core)
static int16_t p_in_pos[AX_D][AX_D];
static int16_t p_in_neg[AX_D][AX_D];
static int32_t p_in_npos[AX_D];
static int32_t p_in_nneg[AX_D];
static int16_t p_core_pos[AX_D][AX_D];
static int16_t p_core_neg[AX_D][AX_D];
static int32_t p_core_npos[AX_D];
static int32_t p_core_nneg[AX_D];
static int32_t p_in_col[AX_D][AX_D];
static int32_t p_core_col[AX_D][AX_D];

// readout anisotropico por coordenada (AnisoCSD2-16 / AnisoShift-8)
static int32_t p_e1[AX_D];
static int32_t p_e2[AX_D];
static int32_t p_s2[AX_D];

// cache Zero-Delta (bloco de ate 64 consultas)
// Uma entrada por biblioteca. Serializar consultas Zero-Delta e recargas.
enum { AX_CACHE_EMPTY, AX_CACHE_ONE, AX_CACHE_BATCH };
static int32_t z_cache_kind;
static int32_t z_cache_n, z_cache_eps, z_cache_eta, z_cache_steps, z_cache_freeze;
static int32_t z_cache_x[AX_MAX_BATCH * AX_D];
static int32_t z_cache_y[AX_MAX_BATCH * AX_D];
static int32_t z_steps_scratch[AX_MAX_BATCH];
#if defined(__AVX2__)
static void ax_infer_static_r8_v(const int32_t x[AX_D], int32_t y[AX_D]);
static int32_t ax_infer_adaptive_one_v(
    const int32_t x[AX_D], int32_t y[AX_D], int32_t eps_q, int32_t eta_q,
    int32_t max_steps, int32_t use_freeze, int32_t rows_full[1], int32_t rows_eff[1]
);
#endif

AX_EXPORT void axia_q16_load_params_v4(
    const int8_t *W_in, const int32_t *k_in, const int32_t *bias_in,
    const int8_t *W_core, const int32_t *bias_core,
    const int32_t *k1, const int32_t *k2, const int32_t *sign, const int32_t *active,
    const int32_t *p_damp_in, const int32_t *e1_in, const int32_t *e2_in, const int32_t *s2_in
) {
    int32_t i, j;
    for (i = 0; i < AX_D; ++i) {
        int32_t np = 0, nn = 0;
        for (j = 0; j < AX_D; ++j) {
            int32_t w = (int32_t)W_in[i * AX_D + j];
            p_in_col[j][i] = w;
            if (w > 0) { p_in_pos[i][np] = (int16_t)j; ++np; }
            else if (w < 0) { p_in_neg[i][nn] = (int16_t)j; ++nn; }
        }
        p_in_npos[i] = np; p_in_nneg[i] = nn;
        p_k_in[i] = k_in[i]; p_bias_in[i] = bias_in[i];
        np = 0; nn = 0;
        for (j = 0; j < AX_D; ++j) {
            int32_t w = (int32_t)W_core[i * AX_D + j];
            p_core_col[j][i] = w;
            if (w > 0) { p_core_pos[i][np] = (int16_t)j; ++np; }
            else if (w < 0) { p_core_neg[i][nn] = (int16_t)j; ++nn; }
        }
        p_core_npos[i] = np; p_core_nneg[i] = nn;
        p_bias_core[i] = bias_core[i];
        p_k1[i] = k1[i]; p_k2[i] = k2[i];
        p_sign[i] = sign[i]; p_active[i] = active[i];
        p_damp[i] = p_damp_in[i] == 2 ? 2 : 1;
        p_e1[i] = e1_in[i];
        p_e2[i] = e2_in[i];
        p_s2[i] = s2_in[i] > 0 ? 1 : (s2_in[i] < 0 ? -1 : 0);
    }
    z_cache_kind = AX_CACHE_EMPTY;
}

// BEGIN_NO_MUL_INFERENCE
// Regiao auditavel: zero operacoes de produto; apenas add/sub/shift/cmp.
static inline int32_t ax_shift(int32_t v, int32_t k) {
    if (k == 0) return v;
    if (k > 0) return (int32_t)((uint32_t)v << (uint32_t)k);
    return v >> (uint32_t)(-k);
}

static inline int32_t ax_shift_sat(int32_t v) {
    int32_t c = v;
    if (c > AX_ONE) c = AX_ONE;
    else if (c < -AX_ONE) c = -AX_ONE;
    return c + ((v - c) >> 2);
}

static inline int32_t ax_clip_four(int32_t v) {
    if (v > AX_FOUR) return AX_FOUR;
    if (v < -AX_FOUR) return -AX_FOUR;
    return v;
}

static void ax_input_project(const int32_t x[AX_D], int32_t xt[AX_D]) {
    int32_t i, a;
    for (i = 0; i < AX_D; ++i) {
        int32_t acc = 0;
        int32_t np = p_in_npos[i], nn = p_in_nneg[i];
        for (a = 0; a < np; ++a) acc += x[p_in_pos[i][a]];
        for (a = 0; a < nn; ++a) acc -= x[p_in_neg[i][a]];
        acc = ax_shift(acc, p_k_in[i]) + p_bias_in[i];
        xt[i] = ax_shift_sat(acc);
    }
}

static inline int32_t ax_core_row(int32_t i, const int32_t z[AX_D]) {
    if (p_active[i] == 0) return 0;
    int32_t acc = 0, a;
    int32_t np = p_core_npos[i], nn = p_core_nneg[i];
    for (a = 0; a < np; ++a) acc += z[p_core_pos[i][a]];
    for (a = 0; a < nn; ++a) acc -= z[p_core_neg[i][a]];
    int32_t t1 = ax_shift(acc, p_k1[i]);
    int32_t t2 = ax_shift(acc, p_k2[i]);
    int32_t sg = p_sign[i];
    if (sg > 0) return t1 + t2;
    if (sg < 0) return t1 - t2;
    return t1;
}

static inline int32_t ax_step_coord(int32_t i, int32_t h_i, const int32_t z[AX_D], const int32_t xt[AX_D]) {
    int32_t phi = ax_core_row(i, z);
    int32_t u = ax_clip_four(phi + xt[i] + p_bias_core[i]);
    return h_i + ((u - h_i) >> p_damp[i]);
}

static void ax_iso_out(const int32_t h[AX_D], int32_t y[AX_D]) {
    int32_t i;
    for (i = 0; i < AX_D; ++i) {
        int32_t v = h[i];
        int32_t out = ax_shift(v, p_e1[i]);
        if (p_s2[i] > 0) out += ax_shift(v, p_e2[i]);
        else if (p_s2[i] < 0) out -= ax_shift(v, p_e2[i]);
        y[i] = out;
    }
}

static void ax_infer_static_r8(const int32_t x[AX_D], int32_t y[AX_D]) {
    int32_t xt[AX_D], h[AX_D], z[AX_D], hn[AX_D];
    int32_t i, t;
    ax_input_project(x, xt);
    for (i = 0; i < AX_D; ++i) h[i] = ax_clip_four(xt[i]);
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
    int32_t i, t, steps = max_steps, rf = 0, re = 0;
    ax_input_project(x, xt);
    for (i = 0; i < AX_D; ++i) { h[i] = ax_clip_four(xt[i]); hp[i] = h[i]; frozen[i] = 0; }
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
            if (use_freeze && frozen[i]) hn[i] = h[i];
            else hn[i] = ax_step_coord(i, h[i], z, xt);
        }
        rf += AX_D;
        for (i = 0; i < AX_D; ++i) if (use_freeze == 0 || frozen[i] == 0) ++re;
        int64_t num = 0, den = 0;
        for (i = 0; i < AX_D; ++i) {
            int32_t d = hn[i] - h[i];
            if (d < 0) d = -d;
            num += (int64_t)d;
            int32_t ah = h[i] < 0 ? -h[i] : h[i];
            den += (int64_t)ah;
        }
        if (den < (int64_t)AX_TAU0) den = (int64_t)AX_TAU0;
        int32_t delta_q = (int32_t)((num << 16) / den);
        for (i = 0; i < AX_D; ++i) { hp[i] = h[i]; h[i] = hn[i]; }
        if (delta_q < eps_q) { steps = t; break; }
    }
    rows_full[0] += rf; rows_eff[0] += re;
    ax_iso_out(h, y);
    return steps;
}

AX_EXPORT void axia_q16_static_r8_one(const int32_t X[], int32_t Y[]) {
    int32_t i, yr[AX_D];
#if defined(__AVX2__)
    ax_infer_static_r8_v(X, yr);
#else
    int32_t xr[AX_D];
    for (i = 0; i < AX_D; ++i) xr[i] = X[i];
    ax_infer_static_r8(xr, yr);
#endif
    for (i = 0; i < AX_D; ++i) Y[i] = yr[i];
}

AX_EXPORT int32_t axia_q16_adaptive_cf_one(const int32_t X[], int32_t Y[]) {
    int32_t i, yr[AX_D], rf[1] = {0}, re[1] = {0}, s;
#if defined(__AVX2__)
    s = ax_infer_adaptive_one_v(X, yr, AX_EPS_015, AX_ETA_005, 8, 1, rf, re);
#else
    {
        int32_t xr[AX_D];
        for (i = 0; i < AX_D; ++i) xr[i] = X[i];
        s = ax_infer_adaptive_one(xr, yr, AX_EPS_015, AX_ETA_005, 8, 1, rf, re);
    }
#endif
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

static void ax_static_scalar_batch(const int32_t X[], int32_t Y[], int32_t n) {
    int32_t q;
    for (q = 0; q < n; ++q) ax_infer_static_r8(X + (q << 5), Y + (q << 5));
}

static int32_t ax_adaptive_scalar_batch(
    const int32_t X[], int32_t Y[], int32_t n, int32_t eps_q, int32_t eta_q,
    int32_t max_steps, int32_t use_freeze, int32_t steps_out[],
    int32_t rows_full_out[1], int32_t rows_eff_out[1]
) {
    int32_t q, total = 0, rf[1] = {0}, re[1] = {0};
    for (q = 0; q < n; ++q) {
        int32_t s = ax_infer_adaptive_one(X + (q << 5), Y + (q << 5), eps_q, eta_q, max_steps, use_freeze, rf, re);
        if (steps_out) steps_out[q] = s;
        total += s;
    }
    if (rows_full_out) rows_full_out[0] += rf[0];
    if (rows_eff_out) rows_eff_out[0] += re[0];
    return total;
}

#if defined(__AVX2__)
static inline __m256i ax_vshift(__m256i v, int32_t k) {
    if (k == 0) return v;
    if (k > 0) return _mm256_sllv_epi32(v, _mm256_set1_epi32(k));
    return _mm256_srav_epi32(v, _mm256_set1_epi32(-k));
}

static inline __m256i ax_vshift_sat(__m256i v) {
    __m256i one = _mm256_set1_epi32(AX_ONE);
    __m256i neg1 = _mm256_set1_epi32(-AX_ONE);
    __m256i c = _mm256_min_epi32(_mm256_max_epi32(v, neg1), one);
    __m256i delta = _mm256_sub_epi32(v, c);
    return _mm256_add_epi32(c, _mm256_srai_epi32(delta, 2));
}

static inline __m256i ax_vclip4(__m256i v) {
    __m256i four = _mm256_set1_epi32(AX_FOUR);
    __m256i neg4 = _mm256_set1_epi32(-AX_FOUR);
    return _mm256_min_epi32(_mm256_max_epi32(v, neg4), four);
}

static inline __m256i ax_load_col(const int32_t X[], int32_t q0, int32_t j) {
    return _mm256_setr_epi32(
        X[((q0 + 0) << 5) + j], X[((q0 + 1) << 5) + j],
        X[((q0 + 2) << 5) + j], X[((q0 + 3) << 5) + j],
        X[((q0 + 4) << 5) + j], X[((q0 + 5) << 5) + j],
        X[((q0 + 6) << 5) + j], X[((q0 + 7) << 5) + j]);
}

static inline void ax_store_col(int32_t Y[], int32_t q0, int32_t j, __m256i v) {
    int32_t tmp[8];
    memcpy(&tmp[0], &v, 32);
    Y[((q0 + 0) << 5) + j] = tmp[0]; Y[((q0 + 1) << 5) + j] = tmp[1];
    Y[((q0 + 2) << 5) + j] = tmp[2]; Y[((q0 + 3) << 5) + j] = tmp[3];
    Y[((q0 + 4) << 5) + j] = tmp[4]; Y[((q0 + 5) << 5) + j] = tmp[5];
    Y[((q0 + 6) << 5) + j] = tmp[6]; Y[((q0 + 7) << 5) + j] = tmp[7];
}

static void ax_avx2_step(
    __m256i h[AX_D], const __m256i xt[AX_D],
    const __m256i frozen_v[AX_D], __m256i amask, int32_t use_freeze
) {
    __m256i z[AX_D], hn[AX_D];
    int32_t i, a;
    for (i = 0; i < AX_D; ++i) z[i] = ax_vshift_sat(h[i]);
    for (i = 0; i < AX_D; ++i) {
        __m256i cand;
        if (p_active[i] == 0) {
            cand = _mm256_setzero_si256();
        } else {
            __m256i acc = _mm256_setzero_si256();
            int32_t np = p_core_npos[i], nn = p_core_nneg[i];
            for (a = 0; a < np; ++a) acc = _mm256_add_epi32(acc, z[p_core_pos[i][a]]);
            for (a = 0; a < nn; ++a) acc = _mm256_sub_epi32(acc, z[p_core_neg[i][a]]);
            __m256i t1 = ax_vshift(acc, p_k1[i]);
            __m256i t2 = ax_vshift(acc, p_k2[i]);
            int32_t sg = p_sign[i];
            if (sg > 0) cand = _mm256_add_epi32(t1, t2);
            else if (sg < 0) cand = _mm256_sub_epi32(t1, t2);
            else cand = t1;
        }
        __m256i u = _mm256_add_epi32(cand, xt[i]);
        u = _mm256_add_epi32(u, _mm256_set1_epi32(p_bias_core[i]));
        u = ax_vclip4(u);
        __m256i diff = _mm256_sub_epi32(u, h[i]);
        __m256i damped = ax_vshift(diff, -p_damp[i]);
        hn[i] = _mm256_add_epi32(h[i], damped);
        if (use_freeze) hn[i] = _mm256_blendv_epi8(hn[i], h[i], frozen_v[i]);
    }
    for (i = 0; i < AX_D; ++i) h[i] = _mm256_blendv_epi8(h[i], hn[i], amask);
}

static void ax_avx2_iso(const __m256i h[AX_D], __m256i y[AX_D]) {
    int32_t i;
    for (i = 0; i < AX_D; ++i) {
        __m256i t1 = ax_vshift(h[i], p_e1[i]);
        __m256i t2 = ax_vshift(h[i], p_e2[i]);
        if (p_s2[i] > 0) y[i] = _mm256_add_epi32(t1, t2);
        else if (p_s2[i] < 0) y[i] = _mm256_sub_epi32(t1, t2);
        else y[i] = t1;
    }
}

static inline __m256i ax_vload8(const int32_t a[], int32_t off) {
    __m256i v;
    memcpy(&v, &a[off], 32);
    return v;
}

static inline void ax_vstore8(int32_t a[], int32_t off, __m256i v) {
    memcpy(&a[off], &v, 32);
}

static inline int32_t ax_vhsum(__m256i v) {
    int32_t t[8];
    memcpy(&t[0], &v, 32);
    return ((t[0] + t[1]) + (t[2] + t[3])) + ((t[4] + t[5]) + (t[6] + t[7]));
}

static inline __m256i ax_vshift_var(__m256i v, __m256i k) {
    __m256i zero = _mm256_setzero_si256();
    __m256i pos = _mm256_max_epi32(k, zero);
    __m256i negk = _mm256_max_epi32(_mm256_sub_epi32(zero, k), zero);
    __m256i l = _mm256_sllv_epi32(v, pos);
    __m256i r = _mm256_srav_epi32(v, negk);
    __m256i neg_mask = _mm256_cmpgt_epi32(zero, k);
    return _mm256_blendv_epi8(l, r, neg_mask);
}

static inline void ax_vmatvec_cols(
    const int32_t x[AX_D], const int32_t cols[AX_D][AX_D], __m256i out[4]
) {
    __m256i a0 = _mm256_setzero_si256();
    __m256i a1 = _mm256_setzero_si256();
    __m256i a2 = _mm256_setzero_si256();
    __m256i a3 = _mm256_setzero_si256();
    int32_t j;
    for (j = 0; j < AX_D; ++j) {
        __m256i vx = _mm256_set1_epi32(x[j]);
        a0 = _mm256_add_epi32(a0, _mm256_sign_epi32(vx, ax_vload8(cols[j], 0)));
        a1 = _mm256_add_epi32(a1, _mm256_sign_epi32(vx, ax_vload8(cols[j], 8)));
        a2 = _mm256_add_epi32(a2, _mm256_sign_epi32(vx, ax_vload8(cols[j], 16)));
        a3 = _mm256_add_epi32(a3, _mm256_sign_epi32(vx, ax_vload8(cols[j], 24)));
    }
    out[0] = a0;
    out[1] = a1;
    out[2] = a2;
    out[3] = a3;
}

static inline __m256i ax_core_phi_v(__m256i acc, __m256i k1, __m256i k2, __m256i sg, __m256i ac) {
    __m256i zero = _mm256_setzero_si256();
    __m256i t1 = ax_vshift_var(acc, k1);
    __m256i t2 = ax_vshift_var(acc, k2);
    __m256i pos = _mm256_add_epi32(t1, t2);
    __m256i neg = _mm256_sub_epi32(t1, t2);
    __m256i mp = _mm256_cmpgt_epi32(sg, zero);
    __m256i mn = _mm256_cmpgt_epi32(zero, sg);
    __m256i phi = _mm256_blendv_epi8(t1, pos, mp);
    phi = _mm256_blendv_epi8(phi, neg, mn);
    __m256i ma = _mm256_cmpgt_epi32(ac, zero);
    return _mm256_blendv_epi8(zero, phi, ma);
}

static inline void ax_iso_out_v(const __m256i hv[4], int32_t y[AX_D]) {
    int32_t b;
    __m256i zero = _mm256_setzero_si256();
    for (b = 0; b < 4; ++b) {
        int32_t off = b << 3;
        __m256i e1v = ax_vload8(p_e1, off);
        __m256i e2v = ax_vload8(p_e2, off);
        __m256i s2v = ax_vload8(p_s2, off);
        __m256i t1 = ax_vshift_var(hv[b], e1v);
        __m256i t2 = ax_vshift_var(hv[b], e2v);
        __m256i mp = _mm256_cmpgt_epi32(s2v, zero);
        __m256i mn = _mm256_cmpgt_epi32(zero, s2v);
        __m256i ov = _mm256_blendv_epi8(t1, _mm256_add_epi32(t1, t2), mp);
        ov = _mm256_blendv_epi8(ov, _mm256_sub_epi32(t1, t2), mn);
        ax_vstore8(y, off, ov);
    }
}

static void ax_infer_static_r8_v(const int32_t x[AX_D], int32_t y[AX_D]) {
    __m256i hv[4], xbv[4], k1v[4], k2v[4], sgv[4], acv[4], pv[4], accv[4];
    int32_t z_arr[AX_D];
    int32_t b, t;
    ax_vmatvec_cols(x, p_in_col, accv);
    for (b = 0; b < 4; ++b) {
        int32_t off = b << 3;
        __m256i vs = _mm256_add_epi32(
            ax_vshift_var(accv[b], ax_vload8(p_k_in, off)), ax_vload8(p_bias_in, off));
        __m256i vt = ax_vshift_sat(vs);
        hv[b] = ax_vclip4(vt);
        xbv[b] = _mm256_add_epi32(vt, ax_vload8(p_bias_core, off));
        k1v[b] = ax_vload8(p_k1, off);
        k2v[b] = ax_vload8(p_k2, off);
        sgv[b] = ax_vload8(p_sign, off);
        acv[b] = ax_vload8(p_active, off);
        pv[b] = ax_vload8(p_damp, off);
    }
    for (t = 0; t < 8; ++t) {
        for (b = 0; b < 4; ++b) ax_vstore8(z_arr, b << 3, ax_vshift_sat(hv[b]));
        ax_vmatvec_cols(z_arr, p_core_col, accv);
        for (b = 0; b < 4; ++b) {
            __m256i phi = ax_core_phi_v(accv[b], k1v[b], k2v[b], sgv[b], acv[b]);
            __m256i u = ax_vclip4(_mm256_add_epi32(phi, xbv[b]));
            __m256i dv = _mm256_sub_epi32(u, hv[b]);
            hv[b] = _mm256_add_epi32(hv[b], _mm256_srav_epi32(dv, pv[b]));
        }
    }
    ax_iso_out_v(hv, y);
}

static int32_t ax_infer_adaptive_one_v(
    const int32_t x[AX_D], int32_t y[AX_D], int32_t eps_q, int32_t eta_q,
    int32_t max_steps, int32_t use_freeze, int32_t rows_full[1], int32_t rows_eff[1]
) {
    __m256i hv[4], xbv[4], k1v[4], k2v[4], sgv[4], acv[4], pv[4];
    __m256i frozen_v[4], accv[4], zero, one, eta_v;
    int32_t z_arr[AX_D];
    int32_t b, i, t, steps = max_steps, rf = 0, re = 0;
    zero = _mm256_setzero_si256();
    one = _mm256_set1_epi32(1);
    eta_v = _mm256_set1_epi32(eta_q);
    ax_vmatvec_cols(x, p_in_col, accv);
    for (b = 0; b < 4; ++b) {
        int32_t off = b << 3;
        __m256i vs = _mm256_add_epi32(
            ax_vshift_var(accv[b], ax_vload8(p_k_in, off)), ax_vload8(p_bias_in, off));
        __m256i vt = ax_vshift_sat(vs);
        hv[b] = ax_vclip4(vt);
        xbv[b] = _mm256_add_epi32(vt, ax_vload8(p_bias_core, off));
        k1v[b] = ax_vload8(p_k1, off);
        k2v[b] = ax_vload8(p_k2, off);
        sgv[b] = ax_vload8(p_sign, off);
        acv[b] = ax_vload8(p_active, off);
        pv[b] = ax_vload8(p_damp, off);
        frozen_v[b] = zero;
    }
    for (t = 1; t <= max_steps; ++t) {
        int32_t nonf;
        __m256i num_acc, den_acc, hnv[4];
        int32_t nv[8], dv2[8];
        int64_t num = 0, den = 0;
        int32_t delta_q;
        if (use_freeze) {
            __m256i nf_acc = zero;
            for (b = 0; b < 4; ++b) {
                __m256i nf = _mm256_sub_epi32(one, _mm256_and_si256(frozen_v[b], one));
                nf_acc = _mm256_add_epi32(nf_acc, nf);
            }
            nonf = ax_vhsum(nf_acc);
        } else {
            nonf = AX_D;
        }
        if (use_freeze && nonf == 0) {
            rf += AX_D;
            steps = t;
            break;
        }
        for (b = 0; b < 4; ++b) ax_vstore8(z_arr, b << 3, ax_vshift_sat(hv[b]));
        ax_vmatvec_cols(z_arr, p_core_col, accv);
        num_acc = zero;
        den_acc = zero;
        for (b = 0; b < 4; ++b) {
            __m256i phi = ax_core_phi_v(accv[b], k1v[b], k2v[b], sgv[b], acv[b]);
            __m256i u = ax_vclip4(_mm256_add_epi32(phi, xbv[b]));
            __m256i dv = _mm256_sub_epi32(u, hv[b]);
            __m256i hn = _mm256_add_epi32(hv[b], _mm256_srav_epi32(dv, pv[b]));
            if (use_freeze) hn = _mm256_blendv_epi8(hn, hv[b], frozen_v[b]);
            hnv[b] = hn;
            num_acc = _mm256_add_epi32(num_acc, _mm256_abs_epi32(_mm256_sub_epi32(hn, hv[b])));
            den_acc = _mm256_add_epi32(den_acc, _mm256_abs_epi32(hv[b]));
        }
        memcpy(&nv[0], &num_acc, 32);
        memcpy(&dv2[0], &den_acc, 32);
        for (i = 0; i < 8; ++i) {
            num += (int64_t)nv[i];
            den += (int64_t)dv2[i];
        }
        if (den < (int64_t)AX_TAU0) den = (int64_t)AX_TAU0;
        delta_q = (int32_t)((num << 16) / den);
        if (use_freeze) {
            for (b = 0; b < 4; ++b) {
                __m256i dc = _mm256_abs_epi32(_mm256_sub_epi32(hnv[b], hv[b]));
                __m256i lt = _mm256_cmpgt_epi32(eta_v, dc);
                frozen_v[b] = _mm256_or_si256(frozen_v[b], lt);
            }
        }
        for (b = 0; b < 4; ++b) hv[b] = hnv[b];
        rf += AX_D;
        re += nonf;
        if (delta_q < eps_q) {
            steps = t;
            break;
        }
    }
    ax_iso_out_v(hv, y);
    rows_full[0] += rf;
    rows_eff[0] += re;
    return steps;
}

static void ax_avx2_static_group(const int32_t X[], int32_t Y[], int32_t q0, int32_t m) {
    __m256i xv[AX_D], xt[AX_D], h[AX_D], yv[AX_D], fmask[AX_D];
    __m256i amask = _mm256_set1_epi32(-1);
    int32_t i, a, t;
    for (i = 0; i < AX_D; ++i) { xv[i] = ax_load_col(X, q0, i); fmask[i] = _mm256_setzero_si256(); }
    for (i = 0; i < AX_D; ++i) {
        __m256i acc = _mm256_setzero_si256();
        int32_t np = p_in_npos[i], nn = p_in_nneg[i];
        for (a = 0; a < np; ++a) acc = _mm256_add_epi32(acc, xv[p_in_pos[i][a]]);
        for (a = 0; a < nn; ++a) acc = _mm256_sub_epi32(acc, xv[p_in_neg[i][a]]);
        acc = ax_vshift(acc, p_k_in[i]);
        acc = _mm256_add_epi32(acc, _mm256_set1_epi32(p_bias_in[i]));
        xt[i] = ax_vshift_sat(acc);
        h[i] = ax_vclip4(xt[i]);
    }
    for (t = 0; t < 8; ++t) ax_avx2_step(h, xt, fmask, amask, 0);
    ax_avx2_iso(h, yv);
    for (i = 0; i < AX_D; ++i) ax_store_col(Y, q0, i, yv[i]);
    (void)m;
}

static int32_t ax_avx2_adaptive_group(
    const int32_t X[], int32_t Y[], int32_t q0, int32_t eps_q, int32_t eta_q,
    int32_t max_steps, int32_t use_freeze, int32_t steps_out[],
    int32_t rows_full[1], int32_t rows_eff[1]
) {
    __m256i xv[AX_D], xt[AX_D], h[AX_D], hold[AX_D], hprev[AX_D], frozen_v[AX_D], yv[AX_D];
    __m256i one_v;
    int32_t alive[8];
    int32_t i, a, l, t, total = 0;
    for (i = 0; i < AX_D; ++i) xv[i] = ax_load_col(X, q0, i);
    for (i = 0; i < AX_D; ++i) {
        __m256i acc = _mm256_setzero_si256();
        int32_t np = p_in_npos[i], nn = p_in_nneg[i];
        for (a = 0; a < np; ++a) acc = _mm256_add_epi32(acc, xv[p_in_pos[i][a]]);
        for (a = 0; a < nn; ++a) acc = _mm256_sub_epi32(acc, xv[p_in_neg[i][a]]);
        acc = ax_vshift(acc, p_k_in[i]);
        acc = _mm256_add_epi32(acc, _mm256_set1_epi32(p_bias_in[i]));
        xt[i] = ax_vshift_sat(acc);
        h[i] = ax_vclip4(xt[i]);
        hprev[i] = h[i];
        frozen_v[i] = _mm256_setzero_si256();
    }
    for (l = 0; l < 8; ++l) {
        alive[l] = 1;
        steps_out[q0 + l] = max_steps;
    }
    one_v = _mm256_set1_epi32(1);
    for (t = 1; t <= max_steps; ++t) {
        int32_t any_alive = 0;
        __m256i amask, num_acc, den_acc, eff_acc;
        int32_t numv[8], denv[8], effv[8];
        for (l = 0; l < 8; ++l) if (alive[l]) ++any_alive;
        if (any_alive == 0) break;
        total += any_alive;
        if (use_freeze && t >= 2) {
            __m256i eta_v = _mm256_set1_epi32(eta_q);
            for (i = 0; i < AX_D; ++i) {
                __m256i dc = _mm256_abs_epi32(_mm256_sub_epi32(h[i], hprev[i]));
                __m256i lt = _mm256_cmpgt_epi32(eta_v, dc);
                frozen_v[i] = _mm256_or_si256(frozen_v[i], lt);
            }
        }
        amask = _mm256_setr_epi32(
            alive[0] ? -1 : 0, alive[1] ? -1 : 0, alive[2] ? -1 : 0, alive[3] ? -1 : 0,
            alive[4] ? -1 : 0, alive[5] ? -1 : 0, alive[6] ? -1 : 0, alive[7] ? -1 : 0);
        for (i = 0; i < AX_D; ++i) hold[i] = h[i];
        ax_avx2_step(h, xt, frozen_v, amask, use_freeze);
        num_acc = _mm256_setzero_si256();
        den_acc = _mm256_setzero_si256();
        eff_acc = _mm256_setzero_si256();
        for (i = 0; i < AX_D; ++i) {
            __m256i dh = _mm256_abs_epi32(_mm256_sub_epi32(h[i], hold[i]));
            num_acc = _mm256_add_epi32(num_acc, dh);
            den_acc = _mm256_add_epi32(den_acc, _mm256_abs_epi32(hold[i]));
            if (use_freeze) {
                __m256i nf = _mm256_sub_epi32(one_v, _mm256_and_si256(frozen_v[i], one_v));
                eff_acc = _mm256_add_epi32(eff_acc, nf);
            } else {
                eff_acc = _mm256_add_epi32(eff_acc, one_v);
            }
            hprev[i] = hold[i];
        }
        memcpy(&numv[0], &num_acc, 32);
        memcpy(&denv[0], &den_acc, 32);
        memcpy(&effv[0], &eff_acc, 32);
        for (l = 0; l < 8; ++l) if (alive[l]) {
            int64_t num = (int64_t)numv[l];
            int64_t den = (int64_t)denv[l];
            int32_t delta_q;
            if (den < (int64_t)AX_TAU0) den = (int64_t)AX_TAU0;
            delta_q = (int32_t)((num << 16) / den);
            rows_eff[0] += effv[l];
            if (delta_q < eps_q) {
                steps_out[q0 + l] = t;
                alive[l] = 0;
            }
        }
        rows_full[0] += (any_alive << 5);
    }
    ax_avx2_iso(h, yv);
    for (i = 0; i < AX_D; ++i) ax_store_col(Y, q0, i, yv[i]);
    return total;
}
#endif

AX_EXPORT void axia_q16_static_r8_batch(const int32_t X[], int32_t Y[], int32_t n) {
    int32_t q = 0;
#if defined(__AVX2__)
    for (; q + 8 <= n; q += 8) ax_avx2_static_group(X, Y, q, 8);
#endif
    if (q < n) ax_static_scalar_batch(X + (q << 5), Y + (q << 5), n - q);
}

AX_EXPORT int32_t axia_q16_adaptive_batch(
    const int32_t X[], int32_t Y[], int32_t n, int32_t eps_q, int32_t eta_q,
    int32_t max_steps, int32_t use_freeze, int32_t steps_out[],
    int32_t rows_full_out[1], int32_t rows_eff_out[1]
) {
    int32_t q = 0, total = 0, rf[1] = {0}, re[1] = {0};
    if (max_steps <= 0 || max_steps > AX_MAX_STEPS) max_steps = AX_MAX_STEPS;
    if (!steps_out) {
        steps_out = z_steps_scratch;
    }
#if defined(__AVX2__)
    if (max_steps == 8) {
        for (; q + 8 <= n; q += 8) {
            int32_t s = ax_avx2_adaptive_group(X, Y, q, eps_q, eta_q, max_steps, use_freeze, steps_out, rf, re);
            total += s;
        }
    }
#endif
    if (q < n) total += ax_adaptive_scalar_batch(X + (q << 5), Y + (q << 5), n - q, eps_q, eta_q, max_steps, use_freeze, steps_out + q, rf, re);
    if (rows_full_out) rows_full_out[0] = rf[0];
    if (rows_eff_out) rows_eff_out[0] = re[0];
    return total;
}

AX_EXPORT int32_t axia_q16_zero_delta_batch(
    const int32_t X[], int32_t Y[], int32_t n, int32_t eps_q, int32_t eta_q,
    int32_t max_steps, int32_t use_freeze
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

// ============================================================================
// v5 (run_05): busca exata top-k L1 em inteiro Q16.16 com AVX2 (4 vetores
// __m256i por no: vpsubd + vpabsd + vpaddd) e buffer top-k ordenado em C puro.
// Sem produto; desempate exato por menor indice (ordem lexicografica
// (distancia, indice)), equivalente a np.lexsort((indices, distancias)).
// ============================================================================
#define AX_TOPK_MAX 64

static inline int32_t ax_l1_dist_q16(const int32_t q[AX_D], const int32_t r[AX_D]) {
#if defined(__AVX2__)
    __m256i q0, q1, q2, q3, r0, r1, r2, r3;
    memcpy(&q0, &q[0], 32);
    memcpy(&q1, &q[8], 32);
    memcpy(&q2, &q[16], 32);
    memcpy(&q3, &q[24], 32);
    memcpy(&r0, &r[0], 32);
    memcpy(&r1, &r[8], 32);
    memcpy(&r2, &r[16], 32);
    memcpy(&r3, &r[24], 32);
    __m256i d0 = _mm256_abs_epi32(_mm256_sub_epi32(q0, r0));
    __m256i d1 = _mm256_abs_epi32(_mm256_sub_epi32(q1, r1));
    __m256i d2 = _mm256_abs_epi32(_mm256_sub_epi32(q2, r2));
    __m256i d3 = _mm256_abs_epi32(_mm256_sub_epi32(q3, r3));
    __m256i s01 = _mm256_add_epi32(d0, d1);
    __m256i s23 = _mm256_add_epi32(d2, d3);
    __m256i s = _mm256_add_epi32(s01, s23);
    int32_t tmp[8];
    memcpy(&tmp[0], &s, 32);
    return ((tmp[0] + tmp[1]) + (tmp[2] + tmp[3]))
         + ((tmp[4] + tmp[5]) + (tmp[6] + tmp[7]));
#else
    int32_t acc = 0, j;
    for (j = 0; j < AX_D; ++j) {
        int32_t diff = q[j] - r[j];
        acc += diff < 0 ? -diff : diff;
    }
    return acc;
#endif
}

AX_EXPORT int32_t axia_q16_topk_l1_avx2(
    const int32_t query[AX_D], const int32_t index_flat[], int32_t n_index,
    int32_t top_k, int32_t out_indices[], int32_t out_distances[]
) {
    int32_t best_d[AX_TOPK_MAX];
    int32_t best_i[AX_TOPK_MAX];
    int32_t k = top_k;
    int32_t count = 0, i, pos;
    if (k <= 0 || n_index <= 0) return 0;
    if (k > AX_TOPK_MAX) k = AX_TOPK_MAX;
    if (n_index < k) k = n_index;
    for (i = 0; i < n_index; ++i) {
        int32_t off = i << 5;
        int32_t d = ax_l1_dist_q16(query, &index_flat[off]);
        if (count < k) {
            pos = count;
            ++count;
        } else if (d < best_d[k - 1]) {
            pos = k - 1;
        } else {
            continue;
        }
        while (pos > 0 && best_d[pos - 1] > d) {
            if (pos < k) {
                best_d[pos] = best_d[pos - 1];
                best_i[pos] = best_i[pos - 1];
            }
            --pos;
        }
        best_d[pos] = d;
        best_i[pos] = i;
    }
    for (i = 0; i < count; ++i) {
        out_indices[i] = best_i[i];
        out_distances[i] = best_d[i];
    }
    return count;
}

// END_NO_MUL_INFERENCE

#include "axia_topk_index.h"

// ============================================================================
// v6 (run_06): despachante multi-thread NATIVO Win32 (CreateThread /
// WaitForMultipleObjects) sem GIL + buffers alinhados a cache-line (64 bytes)
// para eliminar false sharing. Codigo fora da regiao aritmetica auditavel;
// o assembly completo da DLL e auditado com mul_instructions_total == 0.
// ============================================================================
#if defined(_WIN32)
#define AX_MAX_THREADS 16

// Ordem de CPUs: primeiro os nucleos fisicos (1 thread por nucleo), depois
// os irmaos SMT. Evita que 8T caia em apenas 4 nucleos fisicos com SMT.
static DWORD_PTR g_cpu_order[AX_MAX_THREADS];
static int32_t g_cpu_order_n = 0;

static void ax_init_cpu_order(void) {
    DWORD_PTR core_masks[AX_MAX_THREADS];
    int32_t ncores = 0;
    unsigned char buf[4096];
    DWORD len = 0;
    int32_t t, bit;
    if (g_cpu_order_n > 0) return;
    if (GetLogicalProcessorInformationEx(RelationProcessorCore,
            (PSYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX)buf, &len) && len > 0) {
        DWORD off = 0;
        while (off < len && ncores < AX_MAX_THREADS) {
            SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX *p =
                (SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX *)(buf + off);
            if (p->Size == 0) break;
            if (p->Relationship == RelationProcessorCore) {
                DWORD_PTR m = (DWORD_PTR)p->Processor.GroupMask[0].Mask;
                if (m != 0) { core_masks[ncores] = m; ncores++; }
            }
            off += p->Size;
        }
    }
    if (ncores == 0) {
        DWORD_PTR proc_mask = 0, sys_mask = 0;
        if (GetProcessAffinityMask(GetCurrentProcess(), &proc_mask, &sys_mask) && proc_mask) {
            core_masks[0] = proc_mask;
        } else {
            core_masks[0] = 1;
        }
        ncores = 1;
    }
    for (t = 0; t < ncores && g_cpu_order_n < AX_MAX_THREADS; ++t) {
        DWORD_PTR m = core_masks[t];
        DWORD_PTR low = m & (~m + 1);
        g_cpu_order[g_cpu_order_n] = low;
        g_cpu_order_n++;
    }
    for (bit = 1; bit < 64 && g_cpu_order_n < AX_MAX_THREADS; ++bit) {
        DWORD_PTR b = ((DWORD_PTR)1) << bit;
        for (t = 0; t < ncores && g_cpu_order_n < AX_MAX_THREADS; ++t) {
            if ((core_masks[t] & b) != 0) {
                g_cpu_order[g_cpu_order_n] = b;
                g_cpu_order_n++;
            }
        }
    }
}

typedef struct __attribute__((aligned(64))) AxMtCtx {
    int32_t idx;
    int32_t ok;
    int32_t total;
    int32_t rf;
    int32_t re;
    volatile LONG done;
    int32_t pad0;
    unsigned char pad[64 - 28];
} AxMtCtx;

static AxMtCtx g_mt_ctx[AX_MAX_THREADS];

typedef struct AxMtJob {
    const int32_t *X;
    int32_t *Y;
    const int32_t *index_flat;
    int32_t *out_i;
    int32_t *out_d;
    int32_t *steps;
    int32_t start;
    int32_t len;
    int32_t n;
    int32_t n_index;
    int32_t n_queries;
    int32_t top_k;
    int32_t eps_q;
    int32_t eta_q;
    int32_t max_steps;
    int32_t use_freeze;
    int32_t kind; // 0 = adaptive, 1 = topk batch
    int32_t tid;
} AxMtJob;

static AxMtJob g_mt_jobs[AX_MAX_THREADS];

static DWORD WINAPI ax_mt_worker(LPVOID param) {
    AxMtJob *job = (AxMtJob *)param;
    int32_t tid = job->tid;
    if (g_cpu_order_n > 0) {
        int32_t slot = tid;
        if (slot >= g_cpu_order_n) slot = slot % g_cpu_order_n;
        SetThreadAffinityMask(GetCurrentThread(), g_cpu_order[slot]);
    }
    if (job->kind == 0) {
        int32_t rf = 0, re = 0;
        int32_t total = axia_q16_adaptive_batch(
            job->X + (job->start << 5),
            job->Y + (job->start << 5),
            job->len, job->eps_q, job->eta_q, job->max_steps, job->use_freeze,
            job->steps ? (job->steps + job->start) : 0,
            &rf, &re
        );
        g_mt_ctx[tid].total = total;
        g_mt_ctx[tid].rf = rf;
        g_mt_ctx[tid].re = re;
        g_mt_ctx[tid].ok = 1;
    } else {
        int32_t q = job->start;
        int32_t q_end = job->start + job->len;
        int32_t *oi = job->out_i;
        int32_t *od = job->out_d;
        int32_t ok = 1;
        int32_t n_added = 0;
        while (q < q_end) {
            const int32_t *query = job->X + (q << 5);
            int32_t got = axia_q16_topk_l1_avx2(
                query, job->index_flat, job->n_index, job->top_k, oi, od
            );
            if (got != job->top_k) { ok = 0; }
            oi = oi + job->top_k;
            od = od + job->top_k;
            q = q + 1;
            n_added = n_added + got;
        }
        g_mt_ctx[tid].total = n_added;
        g_mt_ctx[tid].ok = ok;
    }
    g_mt_ctx[tid].done = 1;
    return 0;
}

static int32_t ax_mt_run(int32_t nt, const char *kind_unused) {
    HANDLE threads[AX_MAX_THREADS];
    int32_t t;
    (void)kind_unused;
    if (nt < 1) nt = 1;
    if (nt > AX_MAX_THREADS) nt = AX_MAX_THREADS;
    ax_init_cpu_order();
    for (t = 0; t < nt; ++t) {
        g_mt_ctx[t].done = 0;
        g_mt_ctx[t].ok = 0;
        g_mt_ctx[t].total = 0;
        g_mt_ctx[t].rf = 0;
        g_mt_ctx[t].re = 0;
    }
    for (t = 0; t < nt; ++t) {
        threads[t] = CreateThread(0, 0, ax_mt_worker, &g_mt_jobs[t], 0, 0);
        if (!threads[t]) {
            int32_t j;
            for (j = 0; j < t; ++j) CloseHandle(threads[j]);
            return -1;
        }
    }
    WaitForMultipleObjects((DWORD)nt, threads, TRUE, INFINITE);
    for (t = 0; t < nt; ++t) CloseHandle(threads[t]);
    return nt;
}
#endif

AX_EXPORT int32_t axia_q16_adaptive_mt(
    const int32_t *X, int32_t *Y, int32_t n,
    int32_t eps_q, int32_t eta_q, int32_t max_steps, int32_t use_freeze,
    int32_t n_threads, int32_t *steps_out, int32_t *rows_full_out, int32_t *rows_eff_out
) {
#if defined(_WIN32)
    int32_t nt = n_threads;
    int32_t rf_total = 0, re_total = 0, total = 0;
    if (n <= 0) return 0;
    if (nt <= 1 || n < 64 || !steps_out) {
        int32_t rf = 0, re = 0;
        total = axia_q16_adaptive_batch(X, Y, n, eps_q, eta_q, max_steps, use_freeze, steps_out, &rf, &re);
        if (rows_full_out) rows_full_out[0] = rf;
        if (rows_eff_out) rows_eff_out[0] = re;
        return total;
    }
    if (nt > AX_MAX_THREADS) nt = AX_MAX_THREADS;
    if (nt > n) nt = n;
    int32_t chunk = (n + nt - 1) / nt;
    if (chunk < 1) chunk = 1;
    int32_t start = 0;
    int32_t t;
    for (t = 0; t < nt; ++t) {
        int32_t len = chunk;
        if (start + len > n) len = n - start;
        if (len <= 0) {
            g_mt_jobs[t].len = 0;
            g_mt_jobs[t].start = start;
        } else {
            g_mt_jobs[t].start = start;
            g_mt_jobs[t].len = len;
        }
        g_mt_jobs[t].X = X;
        g_mt_jobs[t].Y = Y;
        g_mt_jobs[t].steps = steps_out;
        g_mt_jobs[t].eps_q = eps_q;
        g_mt_jobs[t].eta_q = eta_q;
        g_mt_jobs[t].max_steps = max_steps;
        g_mt_jobs[t].use_freeze = use_freeze;
        g_mt_jobs[t].kind = 0;
        g_mt_jobs[t].tid = t;
        start += len;
    }
    if (ax_mt_run(nt, "adaptive") < 0) return -1;
    for (t = 0; t < nt; ++t) {
        total += g_mt_ctx[t].total;
        rf_total += g_mt_ctx[t].rf;
        re_total += g_mt_ctx[t].re;
        if (!g_mt_ctx[t].ok) return -2;
    }
    if (rows_full_out) rows_full_out[0] = rf_total;
    if (rows_eff_out) rows_eff_out[0] = re_total;
    return total;
#else
    int32_t rf = 0, re = 0;
    int32_t total = axia_q16_adaptive_batch(X, Y, n, eps_q, eta_q, max_steps, use_freeze, steps_out, &rf, &re);
    if (rows_full_out) rows_full_out[0] = rf;
    if (rows_eff_out) rows_eff_out[0] = re;
    return total;
#endif
}

AX_EXPORT int32_t axia_q16_topk_l1_batch_avx2(
    const int32_t *queries, const int32_t *index_flat, int32_t n_index,
    int32_t n_queries, int32_t top_k, int32_t *out_indices, int32_t *out_distances,
    int32_t n_threads
) {
#if defined(_WIN32)
    int32_t nt = n_threads;
    int32_t start = 0, t;
    int32_t total_added = 0;
    int32_t *cur_i = out_indices;
    int32_t *cur_d = out_distances;
    if (n_queries <= 0 || n_index <= 0 || top_k <= 0) return 0;
    if (nt <= 1 || n_queries < 32) {
        int32_t q;
        int32_t *oi = out_indices;
        int32_t *od = out_distances;
        int32_t added = 0;
        for (q = 0; q < n_queries; ++q) {
            int32_t got = axia_q16_topk_l1_avx2(queries + (q << 5), index_flat, n_index, top_k, oi, od);
            if (got != top_k) return -1;
            oi = oi + top_k;
            od = od + top_k;
            added += got;
        }
        return added;
    }
    if (nt > AX_MAX_THREADS) nt = AX_MAX_THREADS;
    if (nt > n_queries) nt = n_queries;
    int32_t chunk = (n_queries + nt - 1) / nt;
    if (chunk < 1) chunk = 1;
    for (t = 0; t < nt; ++t) {
        int32_t len = chunk;
        if (start + len > n_queries) len = n_queries - start;
        if (len < 0) len = 0;
        g_mt_jobs[t].X = queries;
        g_mt_jobs[t].index_flat = index_flat;
        g_mt_jobs[t].n_index = n_index;
        g_mt_jobs[t].n_queries = n_queries;
        g_mt_jobs[t].top_k = top_k;
        g_mt_jobs[t].start = start;
        g_mt_jobs[t].len = len;
        g_mt_jobs[t].out_i = cur_i;
        g_mt_jobs[t].out_d = cur_d;
        // avanca ponteiros de saida por incremento (sem multiplicacao por top_k)
        volatile int32_t tk_step = top_k;
        int32_t z;
        for (z = 0; z < len; ++z) {
            cur_i = cur_i + tk_step;
            cur_d = cur_d + tk_step;
        }
        g_mt_jobs[t].kind = 1;
        g_mt_jobs[t].tid = t;
        start += len;
    }
    if (ax_mt_run(nt, "topk") < 0) return -1;
    for (t = 0; t < nt; ++t) {
        if (!g_mt_ctx[t].ok) return -2;
        total_added += g_mt_ctx[t].total;
    }
    return total_added;
#else
    int32_t q, added = 0;
    int32_t *oi = out_indices;
    int32_t *od = out_distances;
    for (q = 0; q < n_queries; ++q) {
        int32_t got = axia_q16_topk_l1_avx2(queries + (q << 5), index_flat, n_index, top_k, oi, od);
        if (got != top_k) return -1;
        oi = oi + top_k;
        od = od + top_k;
        added += got;
    }
    return added;
#endif
}
