/* Axia Native Runtime — C99 portavel, deterministico e zero-leak para Axia Core.
 *
 * Recursos:
 *  - SSO (Small String Optimization <= 23 B inline na stack, 0 malloc);
 *  - ARC deterministico (axia_str_retain/release, axia_list_retain/release) + RAII de escopo;
 *  - Arenas lexicas O(1) (`arena nome { ... }`, bump-pointer com reset O(1) e promocao segura);
 *  - Ponto flutuante nativo f32 / f64 (IEEE-754) + aritmetica inteira 0-MUL (shift-add);
 *  - Intervalos O(1) lazy (AX_TAG_RANGE: 0 bytes no heap para `intervalo(0, 1000000)`);
 *  - BLAKE3 ARX 0-MUL + ponte opcional `std.win32`.
 */
#ifndef AXIA_NATIVE_H
#define AXIA_NATIVE_H

#if defined(__linux__) && defined(AXIA_USE_WIN32) && !defined(_POSIX_C_SOURCE)
#define _POSIX_C_SOURCE 200809L
#endif

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <ctype.h>
#include <errno.h>
#include <stdint.h>
#include <limits.h>
#include <math.h>
#ifdef _WIN32
#include <direct.h>
#include <io.h>
#define AX_MKDIR(p) _mkdir(p)
#else
#include <sys/stat.h>
#include <sys/types.h>
#define AX_MKDIR(p) mkdir((p), 0777)
#endif
#include "axia_blake3.h"

enum {
    AX_TAG_UNIT  = 0,
    AX_TAG_INT   = 1,
    AX_TAG_STR   = 2, /* Heap/Arena ARC string (AxStrObj*) */
    AX_TAG_BOOL  = 3,
    AX_TAG_LIST  = 4, /* Heap/Arena ARC list (AxList*) */
    AX_TAG_F64   = 5, /* double (f64 / Real) */
    AX_TAG_F32   = 6, /* float  (f32) */
    AX_TAG_SSO   = 7, /* Small String inline <= 23 bytes (ZERO heap alloc) */
    AX_TAG_RANGE = 8  /* Lazy O(1) integer range [start, end) */
};

#define AX_SSO_MAX 23u

typedef struct AxStrObj AxStrObj;
typedef struct AxList AxList;

struct AxStrObj {
    int32_t rc;   /* >= 1: heap ARC; -1: arena-owned */
    uint32_t len;
    char data[1]; /* flexible tail, NUL-terminated */
};

typedef struct AxRange {
    long long start;
    long long end;
} AxRange;

typedef struct AxVal {
    uint8_t tag;
    uint8_t sso_len;
    union {
        long long i;
        double f;
        AxStrObj *str;
        AxList *list;
        AxRange range;
        char sso[24];
    } u;
} AxVal;

struct AxList {
    int32_t rc;   /* >= 1: heap ARC; -1: arena-owned */
    uint32_t cap;
    long long n;
    AxVal *items;
};

/* ------------------------- Arenas Lexicas O(1) --------------------------- */
#define AX_ARENA_SLAB_BYTES 16384u

typedef struct AxArena {
    uint8_t *base;
    size_t cap;
    size_t off;
    struct AxArena *prev;
    void **ov;
    size_t ov_n;
    size_t ov_cap;
} AxArena;

static AxArena *ax_g_arena = NULL;
static size_t ax_g_arena_depth = 0;

static void ax_arena_push(AxArena *a, uint8_t *slab, size_t cap) {
    a->base = slab;
    a->cap = cap;
    a->off = 0;
    a->prev = ax_g_arena;
    a->ov = NULL;
    a->ov_n = 0;
    a->ov_cap = 0;
    ax_g_arena = a;
    ax_g_arena_depth++;
}

static void ax_arena_pop(AxArena *a) {
    size_t i;
    if (a->ov) {
        for (i = 0; i < a->ov_n; i++) free(a->ov[i]);
        free(a->ov);
        a->ov = NULL;
        a->ov_n = 0;
        a->ov_cap = 0;
    }
    a->off = 0;
    ax_g_arena = a->prev;
    if (ax_g_arena_depth > 0) ax_g_arena_depth--;
}

static void ax_arena_unwind(size_t target_depth) {
    while (ax_g_arena && ax_g_arena_depth > target_depth) {
        ax_arena_pop(ax_g_arena);
    }
}

static void *ax_arena_alloc(size_t sz) {
    size_t aligned = (sz + 7u) & ~(size_t)7u;
    if (ax_g_arena && ax_g_arena->off + aligned <= ax_g_arena->cap) {
        void *p = ax_g_arena->base + ax_g_arena->off;
        ax_g_arena->off += aligned;
        return p;
    }
    if (ax_g_arena) {
        void *p = malloc(sz ? sz : 1u);
        if (!p) exit(2);
        if (ax_g_arena->ov_n + 1 > ax_g_arena->ov_cap) {
            size_t nc = ax_g_arena->ov_cap ? ax_g_arena->ov_cap * 2u : 16u;
            ax_g_arena->ov = (void **)realloc(ax_g_arena->ov, nc * sizeof(void *));
            if (!ax_g_arena->ov) exit(2);
            ax_g_arena->ov_cap = nc;
        }
        ax_g_arena->ov[ax_g_arena->ov_n++] = p;
        return p;
    }
    return NULL;
}

/* --------------------- Temp-Pool & Scope RAII Stacks --------------------- */
typedef struct AxTmpEntry {
    uint8_t tag;
    void *ptr;
} AxTmpEntry;

static AxTmpEntry *ax_g_tmp = NULL;
static size_t ax_g_tmp_n = 0;
static size_t ax_g_tmp_cap = 0;

static AxVal **ax_g_scope = NULL;
static size_t ax_g_scope_n = 0;
static size_t ax_g_scope_cap = 0;

static int ax_g_argc = 0;
static char **ax_g_argv = NULL;

/* Telemetria de diagnostico ARC (zero overhead) */
static long long ax_g_live_str_heap = 0;
static long long ax_g_live_list_heap = 0;

static void axia_str_retain(AxStrObj *o) {
    if (o && o->rc > 0) o->rc++;
}

static void axia_str_release(AxStrObj *o) {
    if (o && o->rc > 0) {
        o->rc--;
        if (o->rc == 0) {
            ax_g_live_str_heap--;
            free(o);
        }
    }
}

static void ax_release(AxVal v);
static AxVal ax_retain(AxVal v);

static void axia_list_retain(AxList *l) {
    if (l && l->rc > 0) l->rc++;
}

static void axia_list_release(AxList *l) {
    if (l && l->rc > 0) {
        l->rc--;
        if (l->rc == 0) {
            long long i;
            for (i = 0; i < l->n; i++) ax_release(l->items[i]);
            free(l->items);
            ax_g_live_list_heap--;
            free(l);
        }
    }
}

static AxVal ax_retain(AxVal v) {
    if (v.tag == AX_TAG_STR) axia_str_retain(v.u.str);
    else if (v.tag == AX_TAG_LIST) axia_list_retain(v.u.list);
    return v;
}

static void ax_release(AxVal v) {
    if (v.tag == AX_TAG_STR) axia_str_release(v.u.str);
    else if (v.tag == AX_TAG_LIST) axia_list_release(v.u.list);
}

static void ax_tmp_push(uint8_t tag, void *ptr) {
    if (!ptr) return;
    if (ax_g_tmp_n + 1 > ax_g_tmp_cap) {
        size_t nc = ax_g_tmp_cap ? ax_g_tmp_cap * 2u : 256u;
        ax_g_tmp = (AxTmpEntry *)realloc(ax_g_tmp, nc * sizeof(AxTmpEntry));
        if (!ax_g_tmp) exit(2);
        ax_g_tmp_cap = nc;
    }
    ax_g_tmp[ax_g_tmp_n].tag = tag;
    ax_g_tmp[ax_g_tmp_n].ptr = ptr;
    ax_g_tmp_n++;
}

static void ax_tmp_track_val(AxVal v) {
    if (v.tag == AX_TAG_STR && v.u.str && v.u.str->rc > 0) ax_tmp_push(AX_TAG_STR, v.u.str);
    else if (v.tag == AX_TAG_LIST && v.u.list && v.u.list->rc > 0) ax_tmp_push(AX_TAG_LIST, v.u.list);
}

static size_t ax_tmp_mark(void) { return ax_g_tmp_n; }

static void ax_tmp_drain(size_t mark) {
    while (ax_g_tmp_n > mark) {
        ax_g_tmp_n--;
        if (ax_g_tmp[ax_g_tmp_n].tag == AX_TAG_STR) {
            axia_str_release((AxStrObj *)ax_g_tmp[ax_g_tmp_n].ptr);
        } else if (ax_g_tmp[ax_g_tmp_n].tag == AX_TAG_LIST) {
            axia_list_release((AxList *)ax_g_tmp[ax_g_tmp_n].ptr);
        }
    }
}

static size_t ax_scope_enter(void) { return ax_g_scope_n; }

static void ax_scope_reg(AxVal *slot) {
    if (ax_g_scope_n + 1 > ax_g_scope_cap) {
        size_t nc = ax_g_scope_cap ? ax_g_scope_cap * 2u : 128u;
        ax_g_scope = (AxVal **)realloc(ax_g_scope, nc * sizeof(AxVal *));
        if (!ax_g_scope) exit(2);
        ax_g_scope_cap = nc;
    }
    ax_g_scope[ax_g_scope_n++] = slot;
}

static void ax_scope_leave(size_t mark) {
    while (ax_g_scope_n > mark) {
        ax_g_scope_n--;
        AxVal *slot = ax_g_scope[ax_g_scope_n];
        if (slot) {
            ax_release(*slot);
            slot->tag = AX_TAG_UNIT;
            slot->u.i = 0;
        }
    }
}

/* ------------------------- Construtores AxVal ---------------------------- */
static AxVal ax_unit(void) { AxVal v; v.tag = AX_TAG_UNIT; v.sso_len = 0; v.u.i = 0; return v; }
static AxVal ax_int(long long x) { AxVal v; v.tag = AX_TAG_INT; v.sso_len = 0; v.u.i = x; return v; }
static AxVal ax_bool(int b) { AxVal v; v.tag = AX_TAG_BOOL; v.sso_len = 0; v.u.i = b ? 1 : 0; return v; }
static AxVal ax_f64(double x) { AxVal v; v.tag = AX_TAG_F64; v.sso_len = 0; v.u.f = x; return v; }
static AxVal ax_f32(float x) { AxVal v; v.tag = AX_TAG_F32; v.sso_len = 0; v.u.f = (double)x; return v; }

static int ax_is_str(AxVal v) { return v.tag == AX_TAG_SSO || v.tag == AX_TAG_STR; }
static int ax_is_float(AxVal v) { return v.tag == AX_TAG_F64 || v.tag == AX_TAG_F32; }

static const char *ax_cstr_ptr(const AxVal *v) {
    if (v->tag == AX_TAG_SSO) return v->u.sso;
    if (v->tag == AX_TAG_STR && v->u.str) return v->u.str->data;
    return "";
}

static size_t ax_str_len_v(const AxVal *v) {
    if (v->tag == AX_TAG_SSO) return (size_t)v->sso_len;
    if (v->tag == AX_TAG_STR && v->u.str) return (size_t)v->u.str->len;
    return 0u;
}

static AxVal ax_str_n(const char *s, size_t n) {
    AxVal v;
    if (!s) { s = ""; n = 0; }
    if (n <= AX_SSO_MAX) {
        v.tag = AX_TAG_SSO;
        v.sso_len = (uint8_t)n;
        if (n) memcpy(v.u.sso, s, n);
        v.u.sso[n] = '\0';
        return v;
    }
    {
        size_t alloc_sz = sizeof(AxStrObj) + n;
        AxStrObj *o = (AxStrObj *)ax_arena_alloc(alloc_sz);
        if (o) {
            o->rc = -1;
        } else {
            o = (AxStrObj *)malloc(alloc_sz);
            if (!o) exit(2);
            o->rc = 1;
            ax_g_live_str_heap++;
            ax_tmp_push(AX_TAG_STR, o);
        }
        o->len = (uint32_t)n;
        memcpy(o->data, s, n);
        o->data[n] = '\0';
        v.tag = AX_TAG_STR;
        v.sso_len = 0;
        v.u.str = o;
        return v;
    }
}

static AxVal ax_str(const char *s) {
    return ax_str_n(s ? s : "", s ? strlen(s) : 0u);
}

static AxVal ax_list_new(void) {
    AxVal v;
    AxList *l = (AxList *)ax_arena_alloc(sizeof(AxList));
    if (l) {
        l->rc = -1;
    } else {
        l = (AxList *)malloc(sizeof(AxList));
        if (!l) exit(2);
        l->rc = 1;
        ax_g_live_list_heap++;
        ax_tmp_push(AX_TAG_LIST, l);
    }
    l->n = 0;
    l->cap = 0;
    l->items = NULL;
    v.tag = AX_TAG_LIST;
    v.sso_len = 0;
    v.u.list = l;
    return v;
}

static AxVal ax_promote_val_heap(AxVal v);

static void ax_list_reserve(AxList *l, long long need) {
    uint32_t nc;
    if (!l || need <= (long long)l->cap) return;
    nc = l->cap ? l->cap : 8u;
    while ((long long)nc < need) nc = nc * 2u;
    if (l->rc < 0) {
        AxVal *ni = (AxVal *)ax_arena_alloc((size_t)nc * sizeof(AxVal));
        if (ni) {
            if (l->items && l->n > 0) memcpy(ni, l->items, (size_t)l->n * sizeof(AxVal));
            l->items = ni;
            l->cap = nc;
            return;
        }
    }
    l->items = (AxVal *)realloc(l->items, (size_t)nc * sizeof(AxVal));
    if (!l->items) exit(2);
    l->cap = nc;
}

static void ax_list_push(AxList *l, AxVal item) {
    if (!l) return;
    ax_list_reserve(l, l->n + 1);
    if (l->rc > 0) {
        /* Lista no heap: promove item de arena para heap se necessario e faz retain */
        item = ax_promote_val_heap(item);
        ax_retain(item);
    }
    l->items[l->n++] = item;
}

static AxVal ax_promote_val_heap(AxVal v) {
    if (v.tag == AX_TAG_STR && v.u.str && v.u.str->rc < 0) {
        size_t n = (size_t)v.u.str->len;
        AxStrObj *o = (AxStrObj *)malloc(sizeof(AxStrObj) + n);
        if (!o) exit(2);
        o->rc = 1;
        o->len = (uint32_t)n;
        memcpy(o->data, v.u.str->data, n + 1);
        ax_g_live_str_heap++;
        ax_tmp_push(AX_TAG_STR, o);
        v.u.str = o;
        return v;
    }
    if (v.tag == AX_TAG_LIST && v.u.list && v.u.list->rc < 0) {
        AxList *src = v.u.list;
        AxList *dst = (AxList *)malloc(sizeof(AxList));
        long long i;
        if (!dst) exit(2);
        dst->rc = 1;
        dst->n = 0;
        dst->cap = 0;
        dst->items = NULL;
        ax_g_live_list_heap++;
        ax_tmp_push(AX_TAG_LIST, dst);
        ax_list_reserve(dst, src->n);
        for (i = 0; i < src->n; i++) {
            ax_list_push(dst, src->items[i]);
        }
        v.u.list = dst;
        return v;
    }
    return v;
}

static AxVal ax_list_from(int n, ...) {
    AxVal out = ax_list_new();
    va_list ap;
    int i;
    ax_list_reserve(out.u.list, n);
    va_start(ap, n);
    for (i = 0; i < n; i++) {
        ax_list_push(out.u.list, va_arg(ap, AxVal));
    }
    va_end(ap);
    return out;
}

static long long ax_list_len(AxVal v) {
    if (v.tag == AX_TAG_LIST && v.u.list) return v.u.list->n;
    if (v.tag == AX_TAG_RANGE) return (v.u.range.end > v.u.range.start) ? (v.u.range.end - v.u.range.start) : 0;
    return 0;
}

static long long ax_len_value(AxVal v) {
    if (v.tag == AX_TAG_LIST || v.tag == AX_TAG_RANGE) return ax_list_len(v);
    if (ax_is_str(v)) return (long long)ax_str_len_v(&v);
    return 0;
}

static AxVal ax_list_get(AxVal v, AxVal idx) {
    long long i;
    if (idx.tag != AX_TAG_INT) return ax_unit();
    i = idx.u.i;
    if (v.tag == AX_TAG_RANGE) {
        long long n = ax_list_len(v);
        if (i < 0 || i >= n) return ax_unit();
        return ax_int(v.u.range.start + i);
    }
    if (v.tag != AX_TAG_LIST || !v.u.list) return ax_unit();
    if (i < 0 || i >= v.u.list->n) return ax_unit();
    return v.u.list->items[i];
}

static AxVal ax_list_concat(AxVal a, AxVal b) {
    AxVal out = ax_list_new();
    long long i, na = ax_list_len(a), nb = ax_list_len(b);
    ax_list_reserve(out.u.list, na + nb);
    for (i = 0; i < na; i++) ax_list_push(out.u.list, ax_list_get(a, ax_int(i)));
    for (i = 0; i < nb; i++) ax_list_push(out.u.list, ax_list_get(b, ax_int(i)));
    return out;
}

static int ax_truthy(AxVal v) {
    if (v.tag == AX_TAG_UNIT) return 0;
    if (v.tag == AX_TAG_INT || v.tag == AX_TAG_BOOL) return v.u.i != 0;
    if (ax_is_float(v)) return v.u.f != 0.0;
    if (ax_is_str(v)) return ax_str_len_v(&v) > 0u;
    if (v.tag == AX_TAG_LIST || v.tag == AX_TAG_RANGE) return ax_list_len(v) > 0;
    return 0;
}

/* Multiplicacao inteira sem instrucao MUL: soma e deslocamentos (shift-add). */
static long long axia_arith_mul(long long a, long long b) {
    int neg = 0;
    unsigned long long ua, ub, r = 0;
    if (a < 0) { ua = (unsigned long long)(-(a + 1)) + 1u; neg = !neg; } else { ua = (unsigned long long)a; }
    if (b < 0) { ub = (unsigned long long)(-(b + 1)) + 1u; neg = !neg; } else { ub = (unsigned long long)b; }
    while (ub != 0u) {
        if (ub & 1u) r += ua;
        ua <<= 1;
        ub >>= 1;
    }
    return neg ? -(long long)r : (long long)r;
}

static double ax_as_double(AxVal v) {
    if (v.tag == AX_TAG_F64 || v.tag == AX_TAG_F32) return v.u.f;
    if (v.tag == AX_TAG_INT || v.tag == AX_TAG_BOOL) return (double)v.u.i;
    if (ax_is_str(v)) return strtod(ax_cstr_ptr(&v), NULL);
    return 0.0;
}

static long long ax_as_i64(AxVal v) {
    if (v.tag == AX_TAG_INT || v.tag == AX_TAG_BOOL) return v.u.i;
    if (v.tag == AX_TAG_F64 || v.tag == AX_TAG_F32) return (long long)v.u.f;
    if (ax_is_str(v)) return strtoll(ax_cstr_ptr(&v), NULL, 10);
    return 0;
}

static AxVal ax_cast_f64(AxVal v) { return ax_f64(ax_as_double(v)); }
static AxVal ax_cast_f32(AxVal v) { return ax_f32((float)ax_as_double(v)); }
static AxVal ax_cast_i64(AxVal v) { return ax_int(ax_as_i64(v)); }

static AxVal ax_val_to_str_val(AxVal v) {
    char buf[96];
    if (ax_is_str(v)) return v;
    if (v.tag == AX_TAG_INT) {
        int n = snprintf(buf, sizeof(buf), "%lld", v.u.i);
        return ax_str_n(buf, n > 0 ? (size_t)n : 0u);
    }
    if (v.tag == AX_TAG_F64 || v.tag == AX_TAG_F32) {
        int n = snprintf(buf, sizeof(buf), "%.10g", v.u.f);
        return ax_str_n(buf, n > 0 ? (size_t)n : 0u);
    }
    if (v.tag == AX_TAG_BOOL) return ax_str(v.u.i ? "verdadeiro" : "falso");
    if (v.tag == AX_TAG_UNIT) return ax_str("");
    if (v.tag == AX_TAG_LIST || v.tag == AX_TAG_RANGE) {
        size_t cap = 64u, len = 0u;
        char *acc = (char *)malloc(cap);
        long long i, cnt = ax_list_len(v);
        if (!acc) exit(2);
        acc[len++] = '[';
        for (i = 0; i < cnt; i++) {
            AxVal pv = ax_val_to_str_val(ax_list_get(v, ax_int(i)));
            const char *ps = ax_cstr_ptr(&pv);
            size_t pl = ax_str_len_v(&pv);
            size_t need = len + pl + 4u;
            if (need > cap) { while (need > cap) cap *= 2u; acc = (char *)realloc(acc, cap); if (!acc) exit(2); }
            if (pl) memcpy(acc + len, ps, pl);
            len += pl;
            if (i + 1 < cnt) { acc[len++] = ','; acc[len++] = ' '; }
        }
        acc[len++] = ']';
        acc[len] = '\0';
        { AxVal r = ax_str_n(acc, len); free(acc); return r; }
    }
    return ax_str("");
}

static AxVal ax_concat_vals(AxVal a, AxVal b) {
    AxVal sa = ax_val_to_str_val(a);
    AxVal sb = ax_val_to_str_val(b);
    const char *pa = ax_cstr_ptr(&sa);
    const char *pb = ax_cstr_ptr(&sb);
    size_t na = ax_str_len_v(&sa);
    size_t nb = ax_str_len_v(&sb);
    size_t tot = na + nb;
    if (tot <= AX_SSO_MAX) {
        AxVal v;
        v.tag = AX_TAG_SSO;
        v.sso_len = (uint8_t)tot;
        if (na) memcpy(v.u.sso, pa, na);
        if (nb) memcpy(v.u.sso + na, pb, nb);
        v.u.sso[tot] = '\0';
        return v;
    }
    {
        size_t alloc_sz = sizeof(AxStrObj) + tot;
        AxStrObj *o = (AxStrObj *)ax_arena_alloc(alloc_sz);
        if (o) {
            o->rc = -1;
        } else {
            o = (AxStrObj *)malloc(alloc_sz);
            if (!o) exit(2);
            o->rc = 1;
            ax_g_live_str_heap++;
            ax_tmp_push(AX_TAG_STR, o);
        }
        o->len = (uint32_t)tot;
        if (na) memcpy(o->data, pa, na);
        if (nb) memcpy(o->data + na, pb, nb);
        o->data[tot] = '\0';
        { AxVal v; v.tag = AX_TAG_STR; v.sso_len = 0; v.u.str = o; return v; }
    }
}

static AxVal ax_add(AxVal a, AxVal b) {
    if (a.tag == AX_TAG_INT && b.tag == AX_TAG_INT) return ax_int(a.u.i + b.u.i);
    if (ax_is_str(a) || ax_is_str(b)) return ax_concat_vals(a, b);
    if ((a.tag == AX_TAG_LIST || a.tag == AX_TAG_RANGE) && (b.tag == AX_TAG_LIST || b.tag == AX_TAG_RANGE))
        return ax_list_concat(a, b);
    if (ax_is_float(a) || ax_is_float(b)) {
        if (a.tag == AX_TAG_F32 && b.tag == AX_TAG_F32) return ax_f32((float)a.u.f + (float)b.u.f);
        return ax_f64(ax_as_double(a) + ax_as_double(b));
    }
    return ax_int(a.u.i + b.u.i);
}
static AxVal ax_sub(AxVal a, AxVal b) {
    if (ax_is_float(a) || ax_is_float(b)) {
        if (a.tag == AX_TAG_F32 && b.tag == AX_TAG_F32) return ax_f32((float)a.u.f - (float)b.u.f);
        return ax_f64(ax_as_double(a) - ax_as_double(b));
    }
    return ax_int(a.u.i - b.u.i);
}
static AxVal ax_mul(AxVal a, AxVal b) {
    if (ax_is_float(a) || ax_is_float(b)) {
        if (a.tag == AX_TAG_F32 && b.tag == AX_TAG_F32) return ax_f32((float)a.u.f * (float)b.u.f);
        return ax_f64(ax_as_double(a) * ax_as_double(b));
    }
    return ax_int(axia_arith_mul(a.u.i, b.u.i));
}
static AxVal ax_div(AxVal a, AxVal b) {
    if (ax_is_float(a) || ax_is_float(b)) {
        double bd = ax_as_double(b);
        if (bd == 0.0) return ax_f64(0.0);
        if (a.tag == AX_TAG_F32 && b.tag == AX_TAG_F32) return ax_f32((float)a.u.f / (float)b.u.f);
        return ax_f64(ax_as_double(a) / bd);
    }
    return ax_int(b.u.i == 0 ? 0 : a.u.i / b.u.i);
}
static AxVal ax_mod(AxVal a, AxVal b) {
    if (ax_is_float(a) || ax_is_float(b)) {
        double bd = ax_as_double(b);
        return ax_f64(bd == 0.0 ? 0.0 : fmod(ax_as_double(a), bd));
    }
    return ax_int(b.u.i == 0 ? 0 : a.u.i % b.u.i);
}
static AxVal ax_neg(AxVal a) {
    if (a.tag == AX_TAG_F32) return ax_f32(-(float)a.u.f);
    if (a.tag == AX_TAG_F64) return ax_f64(-a.u.f);
    return ax_int(-a.u.i);
}
static AxVal ax_not(AxVal a) { return ax_bool(!ax_truthy(a)); }
static AxVal ax_and(AxVal a, AxVal b) { return ax_bool(ax_truthy(a) && ax_truthy(b)); }
static AxVal ax_or(AxVal a, AxVal b) { return ax_bool(ax_truthy(a) || ax_truthy(b)); }

static int ax_cmp(AxVal a, AxVal b) {
    if (ax_is_str(a) || ax_is_str(b)) {
        AxVal sa = ax_val_to_str_val(a);
        AxVal sb = ax_val_to_str_val(b);
        int r = strcmp(ax_cstr_ptr(&sa), ax_cstr_ptr(&sb));
        return r < 0 ? -1 : (r > 0 ? 1 : 0);
    }
    if (a.tag == AX_TAG_LIST || b.tag == AX_TAG_LIST || a.tag == AX_TAG_RANGE || b.tag == AX_TAG_RANGE) {
        long long x = ax_list_len(a), y = ax_list_len(b);
        return x < y ? -1 : (x > y ? 1 : 0);
    }
    if (ax_is_float(a) || ax_is_float(b)) {
        double da = ax_as_double(a), db = ax_as_double(b);
        return da < db ? -1 : (da > db ? 1 : 0);
    }
    return a.u.i < b.u.i ? -1 : (a.u.i > b.u.i ? 1 : 0);
}

static AxVal ax_eq(AxVal a, AxVal b) {
    if (ax_is_str(a) && ax_is_str(b)) {
        if (ax_str_len_v(&a) != ax_str_len_v(&b)) return ax_bool(0);
        return ax_bool(memcmp(ax_cstr_ptr(&a), ax_cstr_ptr(&b), ax_str_len_v(&a)) == 0);
    }
    if ((ax_is_float(a) || a.tag == AX_TAG_INT) && (ax_is_float(b) || b.tag == AX_TAG_INT)) {
        if (ax_is_float(a) || ax_is_float(b)) return ax_bool(ax_as_double(a) == ax_as_double(b));
        return ax_bool(a.u.i == b.u.i);
    }
    if (a.tag != b.tag) {
        if ((a.tag == AX_TAG_INT || a.tag == AX_TAG_BOOL) && (b.tag == AX_TAG_INT || b.tag == AX_TAG_BOOL))
            return ax_bool(a.u.i == b.u.i);
        return ax_bool(0);
    }
    if (a.tag == AX_TAG_LIST || a.tag == AX_TAG_RANGE) {
        long long i, n = ax_list_len(a);
        if (n != ax_list_len(b)) return ax_bool(0);
        for (i = 0; i < n; i++) {
            if (!ax_truthy(ax_eq(ax_list_get(a, ax_int(i)), ax_list_get(b, ax_int(i))))) return ax_bool(0);
        }
        return ax_bool(1);
    }
    if (a.tag == AX_TAG_UNIT) return ax_bool(1);
    return ax_bool(a.u.i == b.u.i);
}
static AxVal ax_neq(AxVal a, AxVal b) { return ax_not(ax_eq(a, b)); }
static AxVal ax_lt(AxVal a, AxVal b) { return ax_bool(ax_cmp(a, b) < 0); }
static AxVal ax_gt(AxVal a, AxVal b) { return ax_bool(ax_cmp(a, b) > 0); }
static AxVal ax_le(AxVal a, AxVal b) { return ax_bool(ax_cmp(a, b) <= 0); }
static AxVal ax_ge(AxVal a, AxVal b) { return ax_bool(ax_cmp(a, b) >= 0); }

/* --------------------- Macros RAII / Escopo / Arena ---------------------- */
#define AX_FN_BEGIN \
    size_t __ax_fn_sd = ax_scope_enter(); \
    size_t __ax_fn_ad = ax_g_arena_depth; \
    (void)__ax_fn_sd; (void)__ax_fn_ad;

#define AX_SCOPE_BEGIN \
    size_t __ax_sd = ax_scope_enter();

#define AX_SCOPE_END \
    ax_scope_leave(__ax_sd);

#define AX_LET(vname, expr) \
    AxVal vname; \
    do { \
        size_t __ax_m = ax_tmp_mark(); \
        AxVal __ax_v = (expr); \
        vname = ax_retain(__ax_v); \
        ax_tmp_drain(__ax_m); \
        ax_scope_reg(&vname); \
    } while (0)

#define AX_SET(vname, expr) \
    do { \
        size_t __ax_m = ax_tmp_mark(); \
        AxVal __ax_nv = ax_retain((expr)); \
        ax_release(vname); \
        vname = __ax_nv; \
        ax_tmp_drain(__ax_m); \
    } while (0)

#define AX_EXPR(expr) \
    do { \
        size_t __ax_m = ax_tmp_mark(); \
        (void)(expr); \
        ax_tmp_drain(__ax_m); \
    } while (0)

#define AX_RET(expr) \
    do { \
        size_t __ax_m = ax_tmp_mark(); \
        AxVal __ax_rv = (expr); \
        if (ax_g_arena_depth > __ax_fn_ad) __ax_rv = ax_promote_val_heap(__ax_rv); \
        __ax_rv = ax_retain(__ax_rv); \
        ax_tmp_drain(__ax_m); \
        ax_scope_leave(__ax_fn_sd); \
        ax_arena_unwind(__ax_fn_ad); \
        ax_tmp_track_val(__ax_rv); \
        return __ax_rv; \
    } while (0)

#define AX_RET_UNIT \
    do { \
        ax_scope_leave(__ax_fn_sd); \
        ax_arena_unwind(__ax_fn_ad); \
        return ax_unit(); \
    } while (0)

static int ax_eval_cond(AxVal cond, size_t mark) {
    int r = ax_truthy(cond);
    ax_tmp_drain(mark);
    return r;
}

#define AX_ARENA_BEGIN(aname) \
    uint8_t __ax_slab_##aname[AX_ARENA_SLAB_BYTES]; \
    AxArena __ax_ar_##aname; \
    ax_arena_push(&__ax_ar_##aname, __ax_slab_##aname, sizeof(__ax_slab_##aname));

#define AX_ARENA_END(aname) \
    ax_arena_pop(&__ax_ar_##aname);

/* ------------------------------- builtins -------------------------------- */
static AxVal ax_bi_tamanho_texto(AxVal v) { return ax_int(ax_len_value(v)); }
static AxVal ax_bi_lista_tamanho(AxVal v) { return ax_int(ax_list_len(v)); }
static AxVal ax_bi_lista_obter(AxVal l, AxVal i) { return ax_list_get(l, i); }
static AxVal ax_bi_lista_adicionar(AxVal l, AxVal item) {
    if (l.tag == AX_TAG_LIST && l.u.list) { ax_list_push(l.u.list, item); return l; }
    { AxVal one = ax_list_from(1, item); return ax_list_concat(l, one); }
}
static AxVal ax_bi_texto(AxVal v) { return ax_val_to_str_val(v); }
static AxVal ax_bi_inteiro(AxVal v) { return ax_int(ax_as_i64(v)); }
static AxVal ax_bi_real(AxVal v) { return ax_f64(ax_as_double(v)); }
static AxVal ax_bi_f64(AxVal v) { return ax_f64(ax_as_double(v)); }
static AxVal ax_bi_f32(AxVal v) { return ax_f32((float)ax_as_double(v)); }
static AxVal ax_bi_formatar_f64(AxVal v, AxVal casas) {
    char buf[96];
    int dec = (int)ax_as_i64(casas);
    int n;
    if (dec < 0) dec = 0;
    if (dec > 12) dec = 12;
    n = snprintf(buf, sizeof(buf), "%.*f", dec, ax_as_double(v));
    return ax_str_n(buf, n > 0 ? (size_t)n : 0u);
}
static AxVal ax_bi_formatar_real(AxVal v, AxVal casas) { return ax_bi_formatar_f64(v, casas); }

static AxVal ax_bi_subtexto(AxVal s, AxVal ini, AxVal fim) {
    long long n, a, b;
    const char *p;
    if (!ax_is_str(s)) return ax_str("");
    p = ax_cstr_ptr(&s);
    n = (long long)ax_str_len_v(&s);
    a = ax_as_i64(ini); b = ax_as_i64(fim);
    if (a < 0) a = 0;
    if (b < 0) b = 0;
    if (a > n) a = n;
    if (b > n) b = n;
    if (b < a) b = a;
    return ax_str_n(p + a, (size_t)(b - a));
}
static AxVal ax_bi_indice_de(AxVal s, AxVal sub) {
    const char *ps, *pt, *p;
    if (!ax_is_str(s) || !ax_is_str(sub)) return ax_int(-1);
    ps = ax_cstr_ptr(&s);
    pt = ax_cstr_ptr(&sub);
    p = strstr(ps, pt);
    return ax_int(p ? (long long)(p - ps) : -1);
}
static AxVal ax_bi_contem_literal(AxVal s, AxVal sub) {
    AxVal r = ax_bi_indice_de(s, sub);
    return ax_bool(r.u.i >= 0);
}
static AxVal ax_bi_contem(AxVal s, AxVal sub) { return ax_bi_contem_literal(s, sub); }
static AxVal ax_bi_nao_contem(AxVal s, AxVal sub) { return ax_not(ax_bi_contem_literal(s, sub)); }
static AxVal ax_bi_minusculo(AxVal s) {
    size_t n, i;
    const char *src;
    char sbuf[24];
    char *p;
    if (!ax_is_str(s)) return ax_str("");
    src = ax_cstr_ptr(&s);
    n = ax_str_len_v(&s);
    if (n <= AX_SSO_MAX) {
        for (i = 0; i < n; i++) sbuf[i] = (char)tolower((unsigned char)src[i]);
        sbuf[n] = '\0';
        return ax_str_n(sbuf, n);
    }
    p = (char *)malloc(n + 1);
    if (!p) exit(2);
    for (i = 0; i < n; i++) p[i] = (char)tolower((unsigned char)src[i]);
    p[n] = '\0';
    { AxVal r = ax_str_n(p, n); free(p); return r; }
}
static AxVal ax_bi_termina_com(AxVal s, AxVal suf) {
    size_t ns, nt;
    if (!ax_is_str(s) || !ax_is_str(suf)) return ax_bool(0);
    ns = ax_str_len_v(&s); nt = ax_str_len_v(&suf);
    if (nt > ns) return ax_bool(0);
    return ax_bool(memcmp(ax_cstr_ptr(&s) + ns - nt, ax_cstr_ptr(&suf), nt) == 0);
}
static AxVal ax_bi_comeca_com(AxVal s, AxVal pre) {
    size_t ns, nt;
    if (!ax_is_str(s) || !ax_is_str(pre)) return ax_bool(0);
    ns = ax_str_len_v(&s); nt = ax_str_len_v(&pre);
    if (nt > ns) return ax_bool(0);
    return ax_bool(memcmp(ax_cstr_ptr(&s), ax_cstr_ptr(&pre), nt) == 0);
}
static AxVal ax_bi_substituir(AxVal s, AxVal old, AxVal nw) {
    const char *src, *o, *nn, *p, *q;
    size_t no, nnl, cap, len = 0;
    char *out;
    if (!ax_is_str(s)) return ax_str("");
    src = ax_cstr_ptr(&s);
    o = ax_is_str(old) ? ax_cstr_ptr(&old) : "";
    nn = ax_is_str(nw) ? ax_cstr_ptr(&nw) : "";
    no = strlen(o); nnl = strlen(nn);
    if (no == 0) return s;
    cap = ax_str_len_v(&s) + 1;
    out = (char *)malloc(cap);
    if (!out) exit(2);
    p = src;
    while ((q = strstr(p, o)) != NULL) {
        size_t chunk = (size_t)(q - p);
        size_t need = len + chunk + nnl + 1;
        if (need > cap) { cap = need + 64; out = (char *)realloc(out, cap); if (!out) exit(2); }
        if (chunk) memcpy(out + len, p, chunk);
        len += chunk;
        if (nnl) memcpy(out + len, nn, nnl);
        len += nnl;
        p = q + no;
    }
    {
        size_t chunk = strlen(p);
        size_t need = len + chunk + 1;
        if (need > cap) { cap = need; out = (char *)realloc(out, cap); if (!out) exit(2); }
        if (chunk) memcpy(out + len, p, chunk);
        len += chunk;
    }
    out[len] = '\0';
    { AxVal r = ax_str_n(out, len); free(out); return r; }
}
static AxVal ax_bi_dividir(AxVal s, AxVal sep) {
    AxVal out = ax_list_new();
    const char *p, *q, *sp;
    size_t ns;
    if (!ax_is_str(s)) return out;
    if (!ax_is_str(sep) || ax_str_len_v(&sep) == 0u) {
        ax_list_push(out.u.list, s);
        return out;
    }
    p = ax_cstr_ptr(&s);
    sp = ax_cstr_ptr(&sep);
    ns = ax_str_len_v(&sep);
    while ((q = strstr(p, sp)) != NULL) {
        ax_list_push(out.u.list, ax_str_n(p, (size_t)(q - p)));
        p = q + ns;
    }
    ax_list_push(out.u.list, ax_str(p));
    return out;
}
/* O(1) lazy range: zero alocacoes no heap mesmo para intervalo(0, 1000000)! */
static AxVal ax_bi_intervalo(AxVal a, AxVal b) {
    AxVal v;
    v.tag = AX_TAG_RANGE;
    v.sso_len = 0;
    v.u.range.start = ax_as_i64(a);
    v.u.range.end = ax_as_i64(b);
    return v;
}
static AxVal ax_bi_codigo_caractere(AxVal s, AxVal idx) {
    long long n, i = ax_as_i64(idx);
    if (!ax_is_str(s)) return ax_int(-1);
    n = (long long)ax_str_len_v(&s);
    if (i < 0 || i >= n) return ax_int(-1);
    return ax_int((unsigned char)ax_cstr_ptr(&s)[i]);
}
static AxVal ax_bi_caractere_codigo(AxVal code) {
    char b[2];
    long long c = ax_as_i64(code);
    if (c < 0) c = 0;
    if (c > 255) c = 63;
    b[0] = (char)c; b[1] = '\0';
    return ax_str_n(b, 1u);
}
static void ax_bi_imprimir_impl(int n, AxVal *args) {
    int i;
    size_t m = ax_tmp_mark();
    for (i = 0; i < n; i++) {
        AxVal sv = ax_val_to_str_val(args[i]);
        if (i) fputc(' ', stdout);
        fputs(ax_cstr_ptr(&sv), stdout);
    }
    fputc('\n', stdout);
    fflush(stdout);
    ax_tmp_drain(m);
}
static AxVal ax_bi_imprimir(void) { return ax_unit(); }
static AxVal ax_bi_print(AxVal a) { ax_bi_imprimir_impl(1, &a); return ax_unit(); }
static AxVal ax_bi_imprimir1(AxVal a) { ax_bi_imprimir_impl(1, &a); return ax_unit(); }
static AxVal ax_bi_imprimir2(AxVal a, AxVal b) { AxVal v[2]; v[0] = a; v[1] = b; ax_bi_imprimir_impl(2, v); return ax_unit(); }
static AxVal ax_bi_imprimir3(AxVal a, AxVal b, AxVal c) { AxVal v[3]; v[0] = a; v[1] = b; v[2] = c; ax_bi_imprimir_impl(3, v); return ax_unit(); }
static AxVal ax_bi_imprimirN(int n, ...) {
    AxVal stack_args[16];
    AxVal *args = (n <= 16) ? stack_args : (AxVal *)malloc(sizeof(AxVal) * (size_t)(n > 0 ? n : 1));
    va_list ap;
    int i;
    if (!args) exit(2);
    va_start(ap, n);
    for (i = 0; i < n; i++) args[i] = va_arg(ap, AxVal);
    va_end(ap);
    ax_bi_imprimir_impl(n, args);
    if (args != stack_args) free(args);
    return ax_unit();
}
static AxVal ax_bi_blake3_texto(AxVal s) {
    char hex[65];
    const char *p = ax_is_str(s) ? ax_cstr_ptr(&s) : "";
    size_t n = ax_is_str(s) ? ax_str_len_v(&s) : 0u;
    axia_blake3_hex((const uint8_t *)p, n, hex);
    return ax_str_n(hex, 64u);
}
static AxVal ax_bi_falhar(AxVal msg) {
    AxVal sv = ax_val_to_str_val(msg);
    fprintf(stderr, "AXIA-FALHA: %s\n", ax_cstr_ptr(&sv));
    exit(1);
    return ax_unit();
}
static AxVal ax_bi_argumentos(void) {
    AxVal out = ax_list_new();
    int i;
    for (i = 1; i < ax_g_argc; i++) ax_list_push(out.u.list, ax_str(ax_g_argv[i]));
    return out;
}
static AxVal ax_bi_sistema_ler_texto(AxVal path) {
    AxVal pv = ax_val_to_str_val(path);
    FILE *f = fopen(ax_cstr_ptr(&pv), "rb");
    long sz;
    char *buf;
    size_t got;
    AxVal out;
    if (!f) return ax_str("");
    fseek(f, 0, SEEK_END); sz = ftell(f); fseek(f, 0, SEEK_SET);
    if (sz < 0) sz = 0;
    buf = (char *)malloc((size_t)sz + 1);
    if (!buf) { fclose(f); return ax_str(""); }
    got = fread(buf, 1, (size_t)sz, f);
    buf[got] = '\0';
    fclose(f);
    out = ax_str_n(buf, got);
    free(buf);
    return out;
}
static int ax_mkdir_p(const char *path) {
    char tmp[1024];
    size_t len, i;
    if (!path || !path[0]) return 0;
    len = strlen(path);
    if (len >= sizeof(tmp)) return -1;
    memcpy(tmp, path, len + 1);
    for (i = 1; i < len; i++) {
        if (tmp[i] == '/' || tmp[i] == '\\') {
            char save = tmp[i];
            tmp[i] = '\0';
            if (tmp[i - 1] != ':') AX_MKDIR(tmp);
            tmp[i] = save;
        }
    }
    AX_MKDIR(tmp);
    return 0;
}
static AxVal ax_bi_sistema_salvar_dados(AxVal path, AxVal content) {
    AxVal pv = ax_val_to_str_val(path);
    AxVal cv = ax_val_to_str_val(content);
    size_t plen = ax_str_len_v(&pv);
    char *p = (char *)malloc(plen + 1);
    FILE *f;
    char *slash, *bslash, *sep;
    if (!p) exit(2);
    memcpy(p, ax_cstr_ptr(&pv), plen + 1);
    slash = strrchr(p, '/');
    bslash = strrchr(p, '\\');
    sep = (slash && bslash) ? (slash > bslash ? slash : bslash) : (slash ? slash : bslash);
    if (sep) {
        char saved = *sep;
        *sep = '\0';
        ax_mkdir_p(p);
        *sep = saved;
    }
    f = fopen(p, "wb");
    free(p);
    if (!f) return ax_bool(0);
    fwrite(ax_cstr_ptr(&cv), 1, ax_str_len_v(&cv), f);
    fclose(f);
    return ax_bool(1);
}
static AxVal ax_bi_sistema_criar_diretorio(AxVal path) {
    AxVal pv = ax_val_to_str_val(path);
    return ax_bool(ax_mkdir_p(ax_cstr_ptr(&pv)) == 0);
}
static AxVal ax_bi_sistema_arquivo_existe(AxVal path) {
    AxVal pv = ax_val_to_str_val(path);
    FILE *f = fopen(ax_cstr_ptr(&pv), "rb");
    if (f) { fclose(f); return ax_bool(1); }
    return ax_bool(0);
}
static AxVal ax_bi_json_escapar(AxVal v) {
    AxVal sv = ax_val_to_str_val(v);
    const char *s = ax_cstr_ptr(&sv);
    size_t n = ax_str_len_v(&sv);
    char *out = (char *)malloc(n * 2 + 8);
    size_t j = 0, i;
    if (!out) exit(2);
    out[j++] = '"';
    for (i = 0; i < n; i++) {
        unsigned char c = (unsigned char)s[i];
        if (c == '"' || c == '\\') { out[j++] = '\\'; out[j++] = (char)c; }
        else if (c == '\n') { out[j++] = '\\'; out[j++] = 'n'; }
        else if (c == '\r') { out[j++] = '\\'; out[j++] = 'r'; }
        else if (c == '\t') { out[j++] = '\\'; out[j++] = 't'; }
        else { out[j++] = (char)c; }
    }
    out[j++] = '"'; out[j] = '\0';
    { AxVal r = ax_str_n(out, j); free(out); return r; }
}
static AxVal ax_bi_json_obj(AxVal a, AxVal b) {
    AxVal x = ax_bi_json_escapar(a);
    AxVal y = ax_bi_json_escapar(b);
    return ax_concat_vals(ax_concat_vals(ax_concat_vals(ax_concat_vals(ax_str("{"), x), ax_str(":")), y), ax_str("}"));
}

static void ax_set_args(int argc, char **argv) { ax_g_argc = argc; ax_g_argv = argv; }
static void ax_emit_result(AxVal v) {
    if (v.tag == AX_TAG_INT) { printf("%lld\n", v.u.i); }
    else if (ax_is_float(v)) { printf("%.10g\n", v.u.f); }
    else if (ax_is_str(v)) { printf("%s\n", ax_cstr_ptr(&v)); }
    else if (v.tag == AX_TAG_BOOL) { printf("%s\n", v.u.i ? "verdadeiro" : "falso"); }
}

#ifdef AXIA_USE_WIN32
#include "../stdlib/win32_sys.c"
#endif

#endif
