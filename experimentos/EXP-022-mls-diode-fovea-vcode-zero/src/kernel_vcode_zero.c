/* EXP-022 — Axia-VCode-Zero: kernel de referência sem qualquer opcode MUL (auditoria IR/assembly) */
#include <stdint.h>

uint32_t vcz_mix(uint32_t a, uint32_t b) {
    uint32_t h = a ^ (b << 7);
    h += h >> 5;
    h ^= h << 3;
    h += (b >> 2);
    return h;
}

int32_t vcz_dot8(const int32_t *x, const int32_t *y, int n) {
    int32_t acc = 0;
    for (int i = 0; i < n; i++) {
        uint32_t m = (uint32_t)x[i] & 7u;
        int32_t term = 0;
        int32_t yv = y[i];
        while (m) {
            if (m & 1u) term += yv;
            yv <<= 1;
            m >>= 1;
        }
        acc += term;
    }
    return acc;
}
