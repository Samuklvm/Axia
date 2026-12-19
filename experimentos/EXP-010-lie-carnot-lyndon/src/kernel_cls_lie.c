#include <stdint.h>

/* CLS-Lie 0-MUL: aplica sequencia de cisalhamentos nilpotentes v[a] += sign*v[b]
   e o inverso (ordem reversa, sinal oposto). Apenas somas/subtracoes. */
__attribute__((optnone))
void cls_apply_shears(int32_t *v, int n, const int32_t *idx_a, const int32_t *idx_b,
                      const int8_t *signs, int m, int inverse) {
    for (int t = 0; t < m; ++t) {
        int k = inverse ? (m - 1 - t) : t;
        int s = inverse ? -signs[k] : signs[k];
        int a = idx_a[k];
        int b = idx_b[k];
        if (a >= 0 && a < n && b >= 0 && b < n) {
            if (s > 0) v[a] += v[b];
            else if (s < 0) v[a] -= v[b];
        }
    }
}

__attribute__((optnone))
int32_t cls_trace_diff(const int32_t *a, const int32_t *b, int n) {
    int32_t e = 0;
    for (int i = 0; i < n; ++i) {
        int32_t d = a[i] - b[i];
        if (d < 0) d = -d;
        e += d;
    }
    return e;
}
