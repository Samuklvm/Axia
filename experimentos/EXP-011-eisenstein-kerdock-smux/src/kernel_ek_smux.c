#include <stdint.h>

/* EK-SMUX 0-MUL: rotacao de Eisenstein mu_6 e passo diadico de IHT (>>1). */
__attribute__((optnone))
void ek_eisenstein_rot(int32_t *v, int n, int steps) {
    for (int s = 0; s < steps; ++s) {
        int32_t *p = v;
        for (int i = 0; i + 1 < n; i += 2) {
            int32_t a = p[0];
            int32_t b = p[1];
            p[0] = -b;
            p[1] = a - b;
            p += 2;
        }
    }
}

__attribute__((optnone))
void ek_iht_halve(int32_t *res, const int32_t *grad, const int32_t *meas, int n) {
    for (int i = 0; i < n; ++i) {
        int32_t d = grad[i] - meas[i];
        res[i] = res[i] - (d >> 1);
    }
}

__attribute__((optnone))
int32_t ek_abs_sum(const int32_t *v, int n) {
    int32_t s = 0;
    for (int i = 0; i < n; ++i) {
        int32_t x = v[i];
        if (x < 0) x = -x;
        s += x;
    }
    return s;
}
