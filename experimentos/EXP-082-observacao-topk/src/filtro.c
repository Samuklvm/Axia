// EXP-082 sobre o kernel da EXP-002c. A referencia e o filtro usam o mesmo kernel e flags.
// A interface Python limita os valores e conserva uma copia imutavel do indice.
#include "../../EXP-002c-microkernel-nativo/src/kernel_axia_q16_v5.c"

enum { AX_SHIFT = 10, AX_OFFSET = 128 << AX_SHIFT };

static inline uint8_t ax_code(int32_t x) {
    if (x <= -AX_OFFSET) return 0;
    if (x >= AX_OFFSET) return 255;
    return (uint8_t)((x + AX_OFFSET) >> AX_SHIFT);
}

AX_EXPORT void ax_pack_index(const int32_t x[], int32_t rows, uint8_t codes[]) {
    for (int i = 0; i < (rows << 5); ++i) codes[i] = ax_code(x[i]);
}

// Quatro somas de 32 diferencas absolutas de bytes. A versao portavel
// abaixo tambem cobre os ultimos vetores quando n nao e multiplo de quatro.
#if defined(__AVX2__)
static inline __m256i ax_sad_pair(__m256i q, const uint8_t r[]) {
    __m256i a, b;
    memcpy(&a, r, 32);
    memcpy(&b, r + 32, 32);
    a = _mm256_sad_epu8(q, a);
    b = _mm256_sad_epu8(q, b);
    return _mm256_add_epi64(_mm256_unpacklo_epi64(a, b), _mm256_unpackhi_epi64(a, b));
}
static inline __m256i ax_sad_four(const uint8_t q[], const uint8_t r[]) {
    __m256i v;
    memcpy(&v, q, 32);
    __m256i a = ax_sad_pair(v, r);
    __m256i b = ax_sad_pair(v, r + 64);
    __m256i s = _mm256_add_epi64(_mm256_permute2x128_si256(a, b, 0x20),
                                  _mm256_permute2x128_si256(a, b, 0x31));
    return s;
}
#endif

static int ax_filtered(const int32_t q[], const int32_t idx[], const uint8_t codes[],
                       int n, int k, int32_t ids[], int32_t dist[]) {
    uint8_t qc[AX_D];
    int used = 0, exact = 0;
    ax_pack_index(q, 1, qc);
    for (int i = 0; i < n;) {
        uint64_t sums[4];
        int width = 1;
#if defined(__AVX2__)
        if (n - i >= 4) {
            __m256i sad = ax_sad_four(qc, codes + (i << 5));
            if (used == k) {
                // Descartar os quatro juntos somente se nenhum puder entrar.
                int limit = AX_D + ((dist[k - 1] + (1 << AX_SHIFT) - 1) >> AX_SHIFT);
                __m256i keep = _mm256_cmpgt_epi64(_mm256_set1_epi64x(limit), sad);
                if (_mm256_testz_si256(keep, keep)) {
                    i += 4;
                    continue;
                }
            }
            memcpy(sums, &sad, 32);
            width = 4;
        } else
#endif
        {
            int sum = 0;
            for (int j = 0; j < AX_D; ++j) {
                int gap = (int)qc[j] - (int)codes[(i << 5) + j];
                sum += gap < 0 ? -gap : gap;
            }
            sums[0] = (uint64_t)sum;
        }
        for (int t = 0; t < width; ++t, ++i) {
            // d >= (soma - 32) << 10. Empate favorece o ID anterior.
            // Deslocar a soma sem subtrair evita deslocamento de negativo.
            if (used == k && (sums[t] << AX_SHIFT) >=
                    (uint64_t)dist[k - 1] + (AX_D << AX_SHIFT)) continue;
            int d = ax_l1_dist_q16(q, idx + (i << 5));
            ++exact;
            if (used == k && d >= dist[k - 1]) continue;
            int pos = used < k ? used++ : k - 1;
            while (pos > 0 && dist[pos - 1] > d) {
                dist[pos] = dist[pos - 1];
                ids[pos] = ids[pos - 1];
                --pos;
            }
            dist[pos] = d;
            ids[pos] = i;
            if (used == k && dist[k - 1] == 0) return exact;
        }
    }
    return exact;
}

// k de 1 a 64. Ambos os caminhos retornam IDs E distancias de todas as linhas.
AX_EXPORT int64_t ax_search(int filtered, const int32_t queries[], int nq,
                            const int32_t idx[], const uint8_t codes[], int n,
                            int k, int32_t ids[], int32_t dist[]) {
    if (k < 1 || k > AX_TOPK_MAX || k > n || n > (1 << 20) ||
        nq < 1 || nq > (1 << 20)) return -1;
    int64_t exact = 0;
    for (int r = 0; r < nq; ++r) {
        const int32_t *q = queries + (r << 5);
        if (filtered) exact += ax_filtered(q, idx, codes, n, k, ids, dist);
        else {
            axia_q16_topk_l1_avx2(q, idx, n, k, ids, dist);
            exact += n;
        }
        ids += k;
        dist += k;
    }
    return exact;
}

AX_EXPORT int ax_filter_avx2(void) {
#if defined(__AVX2__)
    return 1;
#else
    return 0;
#endif
}
