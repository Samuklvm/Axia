// Indice L1 reutilizavel das DLLs v5/v6. Entradas validadas pelo host:
// 32 inteiros Q16 por linha, modulo <= 2^24, logo D <= 2^30.
// Cada snapshot tem seus proprios buffers. Nao ha estado global do indice.
#ifndef AXIA_TOPK_INDEX_H
#define AXIA_TOPK_INDEX_H

#if defined(__AVX2__) && !defined(AX_INDEX_SCALAR)
#define AXI_W 16
typedef __m256i axi_vec;
#define AXI_OP(op) _mm256_##op
#define AXI_SHL _mm256_slli_epi64
#define AXI_OR _mm256_or_si256
#elif defined(__SSE2__) && !defined(AX_INDEX_SCALAR)
#include <emmintrin.h>
#define AXI_W 8
typedef __m128i axi_vec;
#define AXI_OP(op) _mm_##op
#define AXI_SHL _mm_slli_epi64
#define AXI_OR _mm_or_si128
#else
#define AXI_W 1
#endif

AX_EXPORT int32_t axia_q16_index_width(void) { return AXI_W; }

static inline uint8_t axi_code(int32_t x) {
    if (x <= -131072) return 0;
    if (x >= 131072) return 255;
    return (uint8_t)((x + 131072) >> 10);
}

// O host aloca first[n], next[n], scratch[capacity] e codes[ceil(n/W)*W][32].
// O agrupamento e opcional. Colisoes nunca bastam para unir dois vetores.
AX_EXPORT int32_t axia_q16_group(const int32_t base[], int32_t n,
        int32_t first[], int32_t next[], int32_t scratch[], int32_t capacity) {
    if (n < 1 || n > (1 << 20) || capacity < n || capacity > (1 << 22) ||
            (capacity & (capacity - 1))) return -1;
    memset(scratch, 0, (size_t)capacity << 2);
    int m = 0;
    for (int i = 0; i < n; ++i) {
        const int32_t *v = base + (i << 5);
        uint32_t h = 0;
        for (int j = 0; j < AX_D; ++j)
            h = ((h << 5) | (h >> 27)) + (uint32_t)v[j];
        int slot = (int)((h ^ (h >> 16)) & (uint32_t)(capacity - 1));
        int prev = -1;
        // Limite de sondagens evita um preparo quadratico em entradas degeneradas.
        for (int probe = 0; probe < 12; ++probe) {
            int last = scratch[slot] - 1;
            if (last < 0 || !memcmp(v, base + (last << 5), sizeof(int32_t) << 5)) {
                prev = last;
                scratch[slot] = i + 1;
                break;
            }
            slot = (slot + 1) & (capacity - 1);
        }
        if (prev < 0) first[m++] = i;
        else next[prev] = i;
        next[i] = -1;
    }
    return m;
}

// Cada grupo armazena as mesmas 8 coordenadas de quatro (ou dois) vetores
// adjacentes na memoria. O primeiro SAD ja soma por candidato.
AX_EXPORT void axia_q16_pack(const int32_t base[], int32_t m,
                            const int32_t first[], uint8_t codes[]) {
    for (int i = 0; i < m; ++i) {
        const int32_t *v = base + (first[i] << 5);
#if AXI_W > 1
        int offset = ((i & ~(AXI_W - 1)) << 5) + ((i & 3) << (AXI_W == 16 ? 7 : 6))
                     + (((i & (AXI_W - 1)) >> 2) << 3);
        for (int s = 0; s < 4; ++s) {
            for (int j = 0; j < 8; ++j)
                codes[offset + j] = axi_code(v[(s << 3) + j]);
            offset += sizeof(axi_vec);
        }
#else
        for (int j = 0; j < AX_D; ++j) codes[(i << 5) + j] = axi_code(v[j]);
#endif
    }
}

#if AXI_W > 1
static inline axi_vec axi_sad(const axi_vec q[], const uint8_t *codes) {
    axi_vec a[4];
    memcpy(a, codes, sizeof(a));
    axi_vec s0 = AXI_OP(sad_epu8)(q[0], a[0]);
    axi_vec s1 = AXI_OP(sad_epu8)(q[1], a[1]);
    axi_vec s2 = AXI_OP(sad_epu8)(q[2], a[2]);
    axi_vec s3 = AXI_OP(sad_epu8)(q[3], a[3]);
    return AXI_OP(add_epi64)(AXI_OP(add_epi64)(s0, s1), AXI_OP(add_epi64)(s2, s3));
}

// 32 * 255 = 8160. As quatro somas cabem em quatro campos de 16 bits.
// O bit 2*j de movemask representa a linha j, em ordem de primeiro ID.
static inline unsigned axi_candidates(const axi_vec q[], const uint8_t *p, int limit) {
    axi_vec a = axi_sad(q, p);
    axi_vec b = axi_sad(q, p + (AXI_W << 3));
    axi_vec c = axi_sad(q, p + (AXI_W << 4));
    axi_vec d = axi_sad(q, p + (AXI_W << 4) + (AXI_W << 3));
    axi_vec ab = AXI_OR(a, AXI_SHL(b, 16));
    axi_vec cd = AXI_OR(c, AXI_SHL(d, 16));
    axi_vec sums = AXI_OR(ab, AXI_SHL(cd, 32));
    axi_vec keep = AXI_OP(cmpgt_epi16)(AXI_OP(set1_epi16)((short)limit), sums);
    return (unsigned)AXI_OP(movemask_epi8)(keep) & 0x55555555u;
}
#endif

static inline int axi_first_bit(unsigned mask) {
#if defined(__GNUC__) || defined(__clang__)
    return __builtin_ctz(mask);
#else
    int bit = 0;
    while (!(mask & 1u)) { ++bit; mask >>= 1; }
    return bit;
#endif
}

static int axi_one(const int32_t query[], const int32_t base[], const uint8_t codes[],
        const int32_t first[], const int32_t next[], int m, int k,
        int32_t ids[], int32_t distances[]) {
    uint8_t qc[AX_D];
    for (int j = 0; j < AX_D; ++j) qc[j] = axi_code(query[j]);
#if AXI_W > 1
    axi_vec q[4];
    for (int s = 0; s < 4; ++s) {
        int64_t chunk;
        memcpy(&chunk, qc + (s << 3), sizeof(chunk));
        q[s] = AXI_OP(set1_epi64x)(chunk);
    }
#endif
    uint64_t best[AX_TOPK_MAX];
    uint64_t worst = UINT64_MAX;
    int size = 0, exact = 0, limit = 8161;
    for (int start = 0; start < m; start += AXI_W) {
#if AXI_W > 1
        unsigned mask = axi_candidates(q, codes + (start << 5), limit);
#else
        int sum = 0;
        for (int j = 0; j < AX_D; ++j) {
            int diff = (int)qc[j] - codes[(start << 5) + j];
            sum += diff < 0 ? -diff : diff;
        }
        unsigned mask = (unsigned)(sum < limit);
#endif
        while (mask) {
            int row = start + (axi_first_bit(mask) >> 1);
            if (row >= m) break;
            mask &= mask - 1;
            int id = first[row];
            uint32_t d = (uint32_t)ax_l1_dist_q16(query, base + (id << 5));
            ++exact;
            // Um grupo pode conter IDs maiores que os do grupo seguinte.
            // Comparar o par inteiro preserva a ordem inclusive nos empates.
            for (; id >= 0; id = next[id]) {
                uint64_t key = ((uint64_t)d << 32) | (uint32_t)id;
                if (key >= worst) break;
                int pos = size < k ? size++ : k - 1;
                while (pos > 0 && best[pos - 1] > key) {
                    best[pos] = best[pos - 1];
                    --pos;
                }
                best[pos] = key;
                if (size == k) worst = best[k - 1];
            }
        }
        // D >= (SAD - 32) * 1024. Manter igualdade, pois um ID menor pode vencer.
        if (size == k) {
            int bound = 33 + (int)(worst >> 42);
            limit = bound < 8161 ? bound : 8161;
        }
    }
    for (int i = 0; i < k; ++i) {
        ids[i] = (int32_t)(uint32_t)best[i];
        distances[i] = (int32_t)(best[i] >> 32);
    }
    return exact;
}

// A busca integral continua disponivel como controle no mesmo binario.
AX_EXPORT int64_t axia_q16_search_index(int prepared, const int32_t queries[], int32_t nq,
        const int32_t base[], int32_t n, const uint8_t codes[], const int32_t first[],
        const int32_t next[], int32_t m, int32_t k, int32_t ids[], int32_t distances[]) {
    if (nq < 1 || nq > (1 << 20) || n < k || n > (1 << 20) ||
            m < 1 || m > n || k < 1 || k > AX_TOPK_MAX) return -1;
    int64_t count = 0;
    for (int i = 0; i < nq; ++i) {
        const int32_t *q = queries + (i << 5);
        if (prepared) count += axi_one(q, base, codes, first, next, m, k, ids, distances);
        else {
            axia_q16_topk_l1_avx2(q, base, n, k, ids, distances);
            count += n;
        }
        ids += k;
        distances += k;
    }
    return count;
}
#endif
