#include <stdint.h>

/* HOGW 0-MUL: SLP bit-exato com somas/subtracoes e normalizacao diadica (>>1). */
__attribute__((optnone))
void hogw_slp_eval(const int32_t *inputs, int32_t *regs, int n_regs, int width,
                   const int32_t *a_idx, const int32_t *b_idx, const int8_t *ops) {
    int base = 0;
    int prev = 0;
    int layer = 0;
    while (base < n_regs) {
        for (int c = 0; c < width; ++c) {
            int r = base + c;
            int32_t va, vb;
            if (layer == 0) {
                va = inputs[a_idx[r]];
                vb = inputs[b_idx[r]];
            } else {
                va = regs[prev + a_idx[r]];
                vb = regs[prev + b_idx[r]];
            }
            int32_t v = (ops[r] >= 0) ? (va + vb) : (va - vb);
            regs[r] = v >> 1;
        }
        prev = base;
        base += width;
        layer += 1;
    }
}
