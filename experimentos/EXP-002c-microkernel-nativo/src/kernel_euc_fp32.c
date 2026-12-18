// Baseline FP32 denso: 32 -> 64 -> 64 (duas camadas, ReLU na primeira),
// compilado com -O3 -march=native (SIMD auto-vetorizado).
#include <stdint.h>

#define E_IN 32
#define E_H  64

static float w1[E_H][E_IN];
static float b1[E_H];
static float w2[E_H][E_H];
static float b2[E_H];

void euc_fp32_forward(const float *x, float *y) {
    float h[E_H];
    for (int i = 0; i < E_H; ++i) {
        float acc = b1[i];
        for (int j = 0; j < E_IN; ++j) acc += w1[i][j] * x[j];
        h[i] = acc > 0.0f ? acc : 0.0f;
    }
    for (int i = 0; i < E_H; ++i) {
        float acc = b2[i];
        for (int j = 0; j < E_H; ++j) acc += w2[i][j] * h[j];
        y[i] = acc;
    }
}
