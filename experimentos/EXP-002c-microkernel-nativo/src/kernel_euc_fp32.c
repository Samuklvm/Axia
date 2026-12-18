// Baseline FP32 denso (EXP-002c): 32 -> 64 -> 64, ReLU na camada oculta.
// Compilado com as mesmas flags do kernel Axia: -O3 -march=native -shared.
#include <stdint.h>

#ifdef _WIN32
#define EUC_EXPORT __declspec(dllexport)
#else
#define EUC_EXPORT __attribute__((visibility("default")))
#endif

#define E_IN 32
#define E_H  64

static float w1[E_H][E_IN];
static float b1[E_H];
static float w2[E_H][E_H];
static float b2[E_H];

EUC_EXPORT void euc_fp32_load_params(
    const float *W1, const float *b1_in,
    const float *W2, const float *b2_in
) {
    int i, j;
    for (i = 0; i < E_H; ++i) {
        for (j = 0; j < E_IN; ++j) w1[i][j] = W1[i * E_IN + j];
        b1[i] = b1_in[i];
        for (j = 0; j < E_H; ++j) w2[i][j] = W2[i * E_H + j];
        b2[i] = b2_in[i];
    }
}

EUC_EXPORT void euc_fp32_forward_one(const float * restrict x, float * restrict y) {
    float h[E_H];
    int i, j;
    for (i = 0; i < E_H; ++i) {
        float acc = b1[i];
        for (j = 0; j < E_IN; ++j) acc += w1[i][j] * x[j];
        h[i] = acc > 0.0f ? acc : 0.0f;
    }
    for (i = 0; i < E_H; ++i) {
        float acc = b2[i];
        for (j = 0; j < E_H; ++j) acc += w2[i][j] * h[j];
        y[i] = acc;
    }
}

EUC_EXPORT void euc_fp32_forward_batch(const float * restrict X, float * restrict Y, int n) {
    int q;
    for (q = 0; q < n; ++q) {
        euc_fp32_forward_one(X + (int64_t)q * E_IN, Y + (int64_t)q * E_H);
    }
}
