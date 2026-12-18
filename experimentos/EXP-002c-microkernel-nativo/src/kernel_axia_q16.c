// Axia Q16.16 micro-kernel: FWHT-16 + Sparse-CSD-Banach (K=5/7) + Shift-Sat
// + IsoCSD-16 + Parada Delta + CoordFreeze + Zero-Delta.
// Ponto fixo int32 Q16.16 (1.0 = 1 << 16). ZERO multiplicacoes no loop de inferencia.
// Os parametros (pesos ternarios, expoentes, biases Q16.16) sao carregados
// pelo host antes de chamar axia_q16_forward / axia_q16_adaptive.

#include <stdint.h>
#include <string.h>

#define AX_D 32
#define AX_BLOCKS 2
#define AX_ONE 65536
#define AX_FOUR (4 * AX_ONE)
#define AX_MAX_STEPS 8
#define AX_MAX_BATCH 2048

// ---- parametros carregados pelo host (fora do loop de inferencia) ----
static int8_t  p_W_in[AX_D][AX_D];
static int32_t p_k_in[AX_D];
static int32_t p_bias_in[AX_D];
static int8_t  p_W_core[AX_D][AX_D];
static int32_t p_bias_core[AX_D];
static int32_t p_k1_eff[AX_D];
static int32_t p_k2_eff[AX_D];
static int32_t p_sign[AX_D];
static int32_t p_active[AX_D];
static int32_t p_g_spec;
static int32_t p_iso_e1;
static int32_t p_iso_s2;
static int32_t p_iso_e2;

// ---- estado de trabalho (sem ponteiros; zero multiplicacoes) ----
static int32_t g_x[AX_D];
static int32_t g_xtilde[AX_D];
static int32_t g_h[AX_D];
static int32_t g_hprev[AX_D];
static int32_t g_z[AX_D];
static int32_t g_u[AX_D];
static int32_t g_tmp[AX_D];
static int32_t g_out[AX_D];
static int32_t g_frozen[AX_D];

static void load_params(
    const int8_t W_in[AX_D][AX_D], const int32_t k_in[AX_D], const int32_t bias_in[AX_D],
    const int8_t W_core[AX_D][AX_D], const int32_t bias_core[AX_D],
    const int32_t k1_eff[AX_D], const int32_t k2_eff[AX_D],
    const int32_t sign[AX_D], const int32_t active[AX_D],
    int32_t g_spec, int32_t iso_e1, int32_t iso_s2, int32_t iso_e2
) {
    memcpy(p_W_in, W_in, sizeof(p_W_in));
    memcpy(p_W_core, W_core, sizeof(p_W_core));
    for (int i = 0; i < AX_D; ++i) {
        p_k_in[i] = k_in[i];
        p_bias_in[i] = bias_in[i];
        p_bias_core[i] = bias_core[i];
        p_k1_eff[i] = k1_eff[i];
        p_k2_eff[i] = k2_eff[i];
        p_sign[i] = sign[i];
        p_active[i] = active[i];
    }
    p_g_spec = g_spec;
    p_iso_e1 = iso_e1;
    p_iso_s2 = iso_s2;
    p_iso_e2 = iso_e2;
}

static int32_t shift_q(int32_t v, int32_t k) {
    if (k >= 0) return (int32_t)((uint32_t)v << k);
    return v >> (-k);
}

static int32_t shift_sat_q(int32_t v) {
    int32_t c = v;
    if (c > AX_ONE) c = AX_ONE;
    if (c < -AX_ONE) c = -AX_ONE;
    return c + ((v - c) >> 2);
}

static void fwht16_q(int32_t a[16]) {
    int32_t t[16];
    for (int s = 1; s < 16; s = s << 1) {
        int half = s;
        int block = s << 1;
        for (int b = 0; b < 16; b += block) {
            for (int i = 0; i < half; ++i) {
                int32_t u = a[b + i];
                int32_t v = a[b + i + half];
                t[b + i] = u + v;
                t[b + i + half] = u - v;
            }
        }
        for (int i = 0; i < 16; ++i) a[i] = t[i];
    }
    for (int i = 0; i < 16; ++i) a[i] = a[i] >> 2;
}

// BEGIN_NO_MUL_INFERENCE
// Regiao auditavel: zero operacoes de produto; apenas add/sub/shift/cmp.
static void axia_fwht_perm(int32_t even_step) {
    int32_t blocks[2][16];
    if (even_step) {
        for (int i = 0; i < 16; ++i) {
            blocks[0][i] = g_z[i >> 1];
        }
    } else {
        for (int b = 0; b < 2; ++b) {
            for (int i = 0; i < 16; ++i) blocks[b][i] = g_z[(b << 4) + i];
        }
    }
    if (even_step) {
        int32_t inter[AX_D];
        for (int i = 0; i < 16; ++i) inter[i << 1] = g_z[i];
        for (int i = 0; i < 16; ++i) inter[(i << 1) + 1] = g_z[16 + i];
        for (int b = 0; b < 2; ++b) {
            for (int i = 0; i < 16; ++i) blocks[b][i] = inter[(b << 4) + i];
        }
    }
    for (int b = 0; b < 2; ++b) fwht16_q(blocks[b]);
    for (int b = 0; b < 2; ++b) {
        for (int i = 0; i < 16; ++i) g_z[(b << 4) + i] = blocks[b][i];
    }
}

static void axia_projection(void) {
    for (int i = 0; i < AX_D; ++i) {
        int32_t acc = 0;
        for (int j = 0; j < AX_D; ++j) {
            int32_t w = (int32_t)p_W_in[i][j];
            if (w > 0) acc = acc + g_x[j];
            else if (w < 0) acc = acc - g_x[j];
        }
        acc = shift_q(acc, p_k_in[i]) + p_bias_in[i];
        g_xtilde[i] = shift_sat_q(acc);
        g_h[i] = g_xtilde[i];
        if (g_h[i] > AX_FOUR) g_h[i] = AX_FOUR;
        if (g_h[i] < -AX_FOUR) g_h[i] = -AX_FOUR;
        g_hprev[i] = g_h[i];
        g_frozen[i] = 0;
    }
}

static int32_t axia_core_row(int row) {
    int32_t acc = 0;
    for (int j = 0; j < AX_D; ++j) {
        int32_t w = (int32_t)p_W_core[row][j];
        if (w > 0) acc = acc + g_z[j];
        else if (w < 0) acc = acc - g_z[j];
    }
    if (p_active[row] == 0) {
        return 0;
    }
    int32_t t1 = shift_q(acc, p_k1_eff[row]);
    int32_t t2 = shift_q(acc, p_k2_eff[row]);
    int32_t phi = t1;
    if (p_sign[row] > 0) phi = t1 + t2;
    else if (p_sign[row] < 0) phi = t1 - t2;
    if (p_g_spec > 0) phi = phi >> p_g_spec;
    return phi;
}

static void axia_one_step(int t) {
    for (int i = 0; i < AX_D; ++i) g_z[i] = shift_sat_q(g_h[i]);
    axia_fwht_perm((t % 2) == 0);
    for (int i = 0; i < AX_D; ++i) g_u[i] = 0;
    for (int i = 0; i < AX_D; ++i) {
        int32_t v = axia_core_row(i);
        int32_t u = v + g_xtilde[i] + p_bias_core[i];
        if (u > AX_FOUR) u = AX_FOUR;
        if (u < -AX_FOUR) u = -AX_FOUR;
        int32_t diff = u - g_h[i];
        g_tmp[i] = g_h[i] + (diff >> 1);
    }
    for (int i = 0; i < AX_D; ++i) g_h[i] = g_tmp[i];
}

static void axia_iso16_output(void) {
    for (int i = 0; i < AX_D; ++i) {
        int32_t t1 = shift_q(g_h[i], p_iso_e1);
        if (p_iso_s2 == 0) {
            g_out[i] = t1;
        } else {
            int32_t t2 = shift_q(g_h[i], p_iso_e2);
            if (p_iso_s2 > 0) g_out[i] = t1 + t2;
            else g_out[i] = t1 - t2;
        }
    }
}

void axia_q16_forward(int32_t x[AX_D], int32_t y[AX_D], int steps) {
    for (int i = 0; i < AX_D; ++i) g_x[i] = x[i];
    axia_projection();
    for (int t = 1; t <= steps; ++t) axia_one_step(t);
    axia_iso16_output();
    for (int i = 0; i < AX_D; ++i) y[i] = g_out[i];
}

int axia_q16_adaptive(int32_t x[AX_D], int32_t y[AX_D], int eps_q, int eta_q, int max_steps, int use_freeze) {
    for (int i = 0; i < AX_D; ++i) g_x[i] = x[i];
    axia_projection();
    int steps_used = max_steps;
    int active = 1;
    for (int t = 1; t <= max_steps; ++t) {
        if (!active) break;
        if (use_freeze && t >= 2) {
            for (int i = 0; i < AX_D; ++i) {
                int32_t dc = g_h[i] - g_hprev[i];
                if (dc < 0) dc = -dc;
                if (dc < eta_q) g_frozen[i] = 1;
            }
        }
        for (int i = 0; i < AX_D; ++i) g_z[i] = shift_sat_q(g_h[i]);
        axia_fwht_perm((t % 2) == 0);
        for (int i = 0; i < AX_D; ++i) {
            if (use_freeze && g_frozen[i]) {
                g_tmp[i] = g_h[i];
                continue;
            }
            int32_t v = axia_core_row(i);
            int32_t u = v + g_xtilde[i] + p_bias_core[i];
            if (u > AX_FOUR) u = AX_FOUR;
            if (u < -AX_FOUR) u = -AX_FOUR;
            int32_t diff = u - g_h[i];
            g_tmp[i] = g_h[i] + (diff >> 1);
        }
        int32_t num = 0;
        int32_t den = 0;
        for (int i = 0; i < AX_D; ++i) {
            int32_t d = g_tmp[i] - g_h[i];
            if (d < 0) d = -d;
            num = num + d;
            int32_t a = g_h[i];
            if (a < 0) a = -a;
            den = den + a;
        }
        if (den < AX_ONE) den = AX_ONE;
        int32_t delta_q = (int32_t)(((int64_t)num << 16) / den);
        if (delta_q < eps_q) {
            steps_used = t;
            active = 0;
        }
        for (int i = 0; i < AX_D; ++i) {
            g_hprev[i] = g_h[i];
            g_h[i] = g_tmp[i];
        }
    }
    axia_iso16_output();
    for (int i = 0; i < AX_D; ++i) y[i] = g_out[i];
    return steps_used;
}
// END_NO_MUL_INFERENCE
