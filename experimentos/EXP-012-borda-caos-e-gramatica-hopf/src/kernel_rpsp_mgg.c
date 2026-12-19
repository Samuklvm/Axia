#include <stdint.h>

/* RPSP 0-MUL: expansor MGG (0 bytes de matriz) + pulso ternario de Pontryagin. */
__attribute__((optnone))
void rpsp_mgg_step(const int32_t *x, int32_t *out, int n, int side, int shift, const int8_t *pulse) {
    int base = 0;
    int lastbase = 0;
    for (int i = 1; i < side; ++i) lastbase += side;
    for (int i = 0; i < side; ++i) {
        int nextbase = base + side;
        int prevbase = (i == 0) ? lastbase : base - side;
        int joff = 0;
        for (int j = 0; j < side; ++j) {
            int i1 = (i + 1 == side) ? 0 : nextbase;
            int i0 = prevbase;
            int j1 = (j + 1 == side) ? 0 : j + 1;
            int j0 = (j == 0) ? side - 1 : j - 1;
            int s1base = base + joff;
            if (i + j >= side) s1base -= n;
            int s0base = base - joff;
            if (i < j) s0base += n;
            int idx = base + j;
            int64_t acc = (int64_t)x[i1 + j] + x[i0 + j] + x[base + j1] + x[base + j0]
                        + x[s1base + j] + x[s0base + j];
            int32_t v = (int32_t)(acc >> shift);
            if (pulse) {
                if (pulse[idx] > 0) v += 1;
                else if (pulse[idx] < 0) v -= 1;
            }
            out[idx] = v;
            joff += side;
        }
        base += side;
    }
}
