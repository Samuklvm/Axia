#include <stdint.h>

/* Sheaf-H1 0-MUL: difusao ancorada de Tikhonov 8 passos diadicos (eta=1/8, alpha=1/16)
   sobre ciclo de 3 especialistas (3 blocos de dim inteiros Q16.16). */
__attribute__((optnone))
int32_t sheaf_h1_diffuse(const int32_t *in, int32_t *out, int dim, int steps) {
    int d2 = dim + dim;
    int d3 = d2 + dim;
    for (int i = 0; i < d3; ++i) out[i] = in[i];
    for (int s = 0; s < steps; ++s) {
        const int32_t *a0 = out;
        const int32_t *b0 = out + dim;
        const int32_t *c0 = out + d2;
        int32_t *ao = out;
        int32_t *bo = out + dim;
        int32_t *co = out + d2;
        for (int d = 0; d < dim; ++d) {
            int32_t a = a0[d];
            int32_t b = b0[d];
            int32_t c = c0[d];
            int32_t r0 = (b + c) - (a + a);
            int32_t r1 = (a + c) - (b + b);
            int32_t r2 = (a + b) - (c + c);
            ao[d] = a - (r0 >> 3) + ((in[d] - a) >> 4);
            bo[d] = b - (r1 >> 3) + ((in[dim + d] - b) >> 4);
            co[d] = c - (r2 >> 3) + ((in[d2 + d] - c) >> 4);
        }
    }
    int32_t energy = 0;
    for (int d = 0; d < dim; ++d) {
        int32_t a = out[d], b = out[dim + d], c = out[d2 + d];
        int32_t r0 = a - b; if (r0 < 0) r0 = -r0;
        int32_t r1 = b - c; if (r1 < 0) r1 = -r1;
        int32_t r2 = c - a; if (r2 < 0) r2 = -r2;
        energy += r0 + r1 + r2;
    }
    return energy;
}
