"""Gera kernel_axia_q16_v6.c preservando v5 (cópia + despachante Win32 nativo)."""
from pathlib import Path

SRC = Path(__file__).resolve().parent
v5 = (SRC / "kernel_axia_q16_v5.c").read_text(encoding="utf-8")
v6 = v5.replace(
    "// Axia Q16.16 micro-kernel v5 (EXP-002c run_05): kernel v4 + busca top-k L1 AVX2 exata (0 MUL).\n// Base v4 (EXP-002c run_04):",
    "// Axia Q16.16 micro-kernel v6 (EXP-002c run_06): v5 + despachante multi-thread\n// nativo Win32 (CreateThread/WaitForMultipleObjects, sem GIL) com buffers\n// alinhados a cache-line de 64 bytes + busca top-k L1 em lote AVX2 (0 MUL).\n// Base v5 (EXP-002c run_05) / v4 (run_04):",
)
# inclui windows.h fora da regiao aritmetica auditavel
anchor = "#include <stdint.h>\n#include <string.h>\n"
assert anchor in v6
v6 = v6.replace(
    anchor,
    "#define WIN32_LEAN_AND_MEAN\n#define NOMINMAX\n#include <stdint.h>\n#include <string.h>\n#if defined(_WIN32)\n#include <windows.h>\n#endif\n",
    1,
)
addition = r'''

// ============================================================================
// v6 (run_06): despachante multi-thread NATIVO Win32 (CreateThread /
// WaitForMultipleObjects) sem GIL + buffers alinhados a cache-line (64 bytes)
// para eliminar false sharing. Codigo fora da regiao aritmetica auditavel;
// o assembly completo da DLL e auditado com mul_instructions_total == 0.
// ============================================================================
#if defined(_WIN32)
#define AX_MAX_THREADS 16

// Ordem de CPUs: primeiro os nucleos fisicos (1 thread por nucleo), depois
// os irmaos SMT. Evita que 8T caia em apenas 4 nucleos fisicos com SMT.
static DWORD_PTR g_cpu_order[AX_MAX_THREADS];
static int32_t g_cpu_order_n = 0;

static void ax_init_cpu_order(void) {
    DWORD_PTR core_masks[AX_MAX_THREADS];
    int32_t ncores = 0;
    unsigned char buf[4096];
    DWORD len = 0;
    int32_t t, bit;
    if (g_cpu_order_n > 0) return;
    if (GetLogicalProcessorInformationEx(RelationProcessorCore,
            (PSYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX)buf, &len) && len > 0) {
        DWORD off = 0;
        while (off < len && ncores < AX_MAX_THREADS) {
            SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX *p =
                (SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX *)(buf + off);
            if (p->Size == 0) break;
            if (p->Relationship == RelationProcessorCore) {
                DWORD_PTR m = (DWORD_PTR)p->Processor.GroupMask[0].Mask;
                if (m != 0) { core_masks[ncores] = m; ncores++; }
            }
            off += p->Size;
        }
    }
    if (ncores == 0) {
        DWORD_PTR proc_mask = 0, sys_mask = 0;
        if (GetProcessAffinityMask(GetCurrentProcess(), &proc_mask, &sys_mask) && proc_mask) {
            core_masks[0] = proc_mask;
        } else {
            core_masks[0] = 1;
        }
        ncores = 1;
    }
    for (t = 0; t < ncores && g_cpu_order_n < AX_MAX_THREADS; ++t) {
        DWORD_PTR m = core_masks[t];
        DWORD_PTR low = m & (~m + 1);
        g_cpu_order[g_cpu_order_n] = low;
        g_cpu_order_n++;
    }
    for (bit = 1; bit < 64 && g_cpu_order_n < AX_MAX_THREADS; ++bit) {
        DWORD_PTR b = ((DWORD_PTR)1) << bit;
        for (t = 0; t < ncores && g_cpu_order_n < AX_MAX_THREADS; ++t) {
            if ((core_masks[t] & b) != 0) {
                g_cpu_order[g_cpu_order_n] = b;
                g_cpu_order_n++;
            }
        }
    }
}

typedef struct __attribute__((aligned(64))) AxMtCtx {
    int32_t idx;
    int32_t ok;
    int32_t total;
    int32_t rf;
    int32_t re;
    volatile LONG done;
    int32_t pad0;
    unsigned char pad[64 - 28];
} AxMtCtx;

static AxMtCtx g_mt_ctx[AX_MAX_THREADS];

typedef struct AxMtJob {
    const int32_t *X;
    int32_t *Y;
    const int32_t *index_flat;
    int32_t *out_i;
    int32_t *out_d;
    int32_t *steps;
    int32_t start;
    int32_t len;
    int32_t n;
    int32_t n_index;
    int32_t n_queries;
    int32_t top_k;
    int32_t eps_q;
    int32_t eta_q;
    int32_t max_steps;
    int32_t use_freeze;
    int32_t kind; // 0 = adaptive, 1 = topk batch
    int32_t tid;
} AxMtJob;

static AxMtJob g_mt_jobs[AX_MAX_THREADS];

static DWORD WINAPI ax_mt_worker(LPVOID param) {
    AxMtJob *job = (AxMtJob *)param;
    int32_t tid = job->tid;
    if (g_cpu_order_n > 0) {
        int32_t slot = tid;
        if (slot >= g_cpu_order_n) slot = slot % g_cpu_order_n;
        SetThreadAffinityMask(GetCurrentThread(), g_cpu_order[slot]);
    }
    if (job->kind == 0) {
        int32_t rf = 0, re = 0;
        int32_t total = axia_q16_adaptive_batch(
            job->X + (job->start << 5),
            job->Y + (job->start << 5),
            job->len, job->eps_q, job->eta_q, job->max_steps, job->use_freeze,
            job->steps ? (job->steps + job->start) : 0,
            &rf, &re
        );
        g_mt_ctx[tid].total = total;
        g_mt_ctx[tid].rf = rf;
        g_mt_ctx[tid].re = re;
        g_mt_ctx[tid].ok = 1;
    } else {
        int32_t q = job->start;
        int32_t q_end = job->start + job->len;
        int32_t *oi = job->out_i;
        int32_t *od = job->out_d;
        int32_t ok = 1;
        int32_t n_added = 0;
        while (q < q_end) {
            const int32_t *query = job->X + (q << 5);
            int32_t got = axia_q16_topk_l1_avx2(
                query, job->index_flat, job->n_index, job->top_k, oi, od
            );
            if (got != job->top_k) { ok = 0; }
            oi = oi + job->top_k;
            od = od + job->top_k;
            q = q + 1;
            n_added = n_added + got;
        }
        g_mt_ctx[tid].total = n_added;
        g_mt_ctx[tid].ok = ok;
    }
    g_mt_ctx[tid].done = 1;
    return 0;
}

static int32_t ax_mt_run(int32_t nt, const char *kind_unused) {
    HANDLE threads[AX_MAX_THREADS];
    int32_t t;
    (void)kind_unused;
    if (nt < 1) nt = 1;
    if (nt > AX_MAX_THREADS) nt = AX_MAX_THREADS;
    ax_init_cpu_order();
    for (t = 0; t < nt; ++t) {
        g_mt_ctx[t].done = 0;
        g_mt_ctx[t].ok = 0;
        g_mt_ctx[t].total = 0;
        g_mt_ctx[t].rf = 0;
        g_mt_ctx[t].re = 0;
    }
    for (t = 0; t < nt; ++t) {
        threads[t] = CreateThread(0, 0, ax_mt_worker, &g_mt_jobs[t], 0, 0);
        if (!threads[t]) {
            int32_t j;
            for (j = 0; j < t; ++j) CloseHandle(threads[j]);
            return -1;
        }
    }
    WaitForMultipleObjects((DWORD)nt, threads, TRUE, INFINITE);
    for (t = 0; t < nt; ++t) CloseHandle(threads[t]);
    return nt;
}
#endif

AX_EXPORT int32_t axia_q16_adaptive_mt(
    const int32_t *X, int32_t *Y, int32_t n,
    int32_t eps_q, int32_t eta_q, int32_t max_steps, int32_t use_freeze,
    int32_t n_threads, int32_t *steps_out, int32_t *rows_full_out, int32_t *rows_eff_out
) {
#if defined(_WIN32)
    int32_t nt = n_threads;
    int32_t rf_total = 0, re_total = 0, total = 0;
    if (n <= 0) return 0;
    if (nt <= 1 || n < 64 || !steps_out) {
        int32_t rf = 0, re = 0;
        total = axia_q16_adaptive_batch(X, Y, n, eps_q, eta_q, max_steps, use_freeze, steps_out, &rf, &re);
        if (rows_full_out) rows_full_out[0] = rf;
        if (rows_eff_out) rows_eff_out[0] = re;
        return total;
    }
    if (nt > AX_MAX_THREADS) nt = AX_MAX_THREADS;
    if (nt > n) nt = n;
    int32_t chunk = (n + nt - 1) / nt;
    if (chunk < 1) chunk = 1;
    int32_t start = 0;
    int32_t t;
    for (t = 0; t < nt; ++t) {
        int32_t len = chunk;
        if (start + len > n) len = n - start;
        if (len <= 0) {
            g_mt_jobs[t].len = 0;
            g_mt_jobs[t].start = start;
        } else {
            g_mt_jobs[t].start = start;
            g_mt_jobs[t].len = len;
        }
        g_mt_jobs[t].X = X;
        g_mt_jobs[t].Y = Y;
        g_mt_jobs[t].steps = steps_out;
        g_mt_jobs[t].eps_q = eps_q;
        g_mt_jobs[t].eta_q = eta_q;
        g_mt_jobs[t].max_steps = max_steps;
        g_mt_jobs[t].use_freeze = use_freeze;
        g_mt_jobs[t].kind = 0;
        g_mt_jobs[t].tid = t;
        start += len;
    }
    if (ax_mt_run(nt, "adaptive") < 0) return -1;
    for (t = 0; t < nt; ++t) {
        total += g_mt_ctx[t].total;
        rf_total += g_mt_ctx[t].rf;
        re_total += g_mt_ctx[t].re;
        if (!g_mt_ctx[t].ok) return -2;
    }
    if (rows_full_out) rows_full_out[0] = rf_total;
    if (rows_eff_out) rows_eff_out[0] = re_total;
    return total;
#else
    int32_t rf = 0, re = 0;
    int32_t total = axia_q16_adaptive_batch(X, Y, n, eps_q, eta_q, max_steps, use_freeze, steps_out, &rf, &re);
    if (rows_full_out) rows_full_out[0] = rf;
    if (rows_eff_out) rows_eff_out[0] = re;
    return total;
#endif
}

AX_EXPORT int32_t axia_q16_topk_l1_batch_avx2(
    const int32_t *queries, const int32_t *index_flat, int32_t n_index,
    int32_t n_queries, int32_t top_k, int32_t *out_indices, int32_t *out_distances,
    int32_t n_threads
) {
#if defined(_WIN32)
    int32_t nt = n_threads;
    int32_t start = 0, t;
    int32_t total_added = 0;
    int32_t *cur_i = out_indices;
    int32_t *cur_d = out_distances;
    if (n_queries <= 0 || n_index <= 0 || top_k <= 0) return 0;
    if (nt <= 1 || n_queries < 32) {
        int32_t q;
        int32_t *oi = out_indices;
        int32_t *od = out_distances;
        int32_t added = 0;
        for (q = 0; q < n_queries; ++q) {
            int32_t got = axia_q16_topk_l1_avx2(queries + (q << 5), index_flat, n_index, top_k, oi, od);
            if (got != top_k) return -1;
            oi = oi + top_k;
            od = od + top_k;
            added += got;
        }
        return added;
    }
    if (nt > AX_MAX_THREADS) nt = AX_MAX_THREADS;
    if (nt > n_queries) nt = n_queries;
    int32_t chunk = (n_queries + nt - 1) / nt;
    if (chunk < 1) chunk = 1;
    for (t = 0; t < nt; ++t) {
        int32_t len = chunk;
        if (start + len > n_queries) len = n_queries - start;
        if (len < 0) len = 0;
        g_mt_jobs[t].X = queries;
        g_mt_jobs[t].index_flat = index_flat;
        g_mt_jobs[t].n_index = n_index;
        g_mt_jobs[t].n_queries = n_queries;
        g_mt_jobs[t].top_k = top_k;
        g_mt_jobs[t].start = start;
        g_mt_jobs[t].len = len;
        g_mt_jobs[t].out_i = cur_i;
        g_mt_jobs[t].out_d = cur_d;
        // avanca ponteiros de saida por incremento (sem multiplicacao por top_k)
        volatile int32_t tk_step = top_k;
        int32_t z;
        for (z = 0; z < len; ++z) {
            cur_i = cur_i + tk_step;
            cur_d = cur_d + tk_step;
        }
        g_mt_jobs[t].kind = 1;
        g_mt_jobs[t].tid = t;
        start += len;
    }
    if (ax_mt_run(nt, "topk") < 0) return -1;
    for (t = 0; t < nt; ++t) {
        if (!g_mt_ctx[t].ok) return -2;
        total_added += g_mt_ctx[t].total;
    }
    return total_added;
#else
    int32_t q, added = 0;
    int32_t *oi = out_indices;
    int32_t *od = out_distances;
    for (q = 0; q < n_queries; ++q) {
        int32_t got = axia_q16_topk_l1_avx2(queries + (q << 5), index_flat, n_index, top_k, oi, od);
        if (got != top_k) return -1;
        oi = oi + top_k;
        od = od + top_k;
        added += got;
    }
    return added;
#endif
}
'''
v6 = v6.rstrip() + addition
(SRC / "kernel_axia_q16_v6.c").write_text(v6, encoding="utf-8")
print("written kernel_axia_q16_v6.c", len(v6))
