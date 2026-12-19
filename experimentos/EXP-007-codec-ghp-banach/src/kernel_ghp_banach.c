#include <stdint.h>

/* GHP-Banach 0-MUL: wavelet inteira reversivel (lifting), FWHT e cisalhamentos. */
void ghp_wavelet53_fwd(const int32_t *in, int32_t *out, int n) {
    int m = n >> 1;
    const int32_t *p = in;
    for (int i = 0; i < m; ++i) {
        int32_t e = p[0];
        int32_t o = p[1];
        int32_t d = o - e;
        int32_t s = e + (d >> 1);
        out[i] = s;
        out[m + i] = d;
        p += 2;
    }
}

void ghp_wavelet53_inv(const int32_t *in, int32_t *out, int n) {
    int m = n >> 1;
    int32_t *p = out;
    for (int i = 0; i < m; ++i) {
        int32_t s = in[i];
        int32_t d = in[m + i];
        int32_t e = s - (d >> 1);
        p[0] = e;
        p[1] = d + e;
        p += 2;
    }
}

__attribute__((optnone)) void ghp_fwht(int32_t *a, int n) {
    for (int len = 1; len < n; len = len + len) {
        int step = len + len;
        for (int i = 0; i < n; i += step) {
            int32_t *x = a + i;
            int32_t *y = x + len;
            for (int j = 0; j < len; ++j) {
                int32_t u = x[j];
                int32_t v = y[j];
                x[j] = u + v;
                y[j] = u - v;
            }
        }
    }
}

void ghp_apply_shear(int32_t *v, int i, int j, int sign) {
    if (sign > 0) v[i] += v[j];
    else if (sign < 0) v[i] -= v[j];
}

void ghp_eisenstein_rot(int32_t *v, int n, int steps) {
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
