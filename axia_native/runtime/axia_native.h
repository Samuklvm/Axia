/* Axia Native Runtime — C99 portável para programas Axia Core compilados nativamente.
 * Inclui BLAKE3 ARX 0-MUL e aritmética inteira sem instruções MUL (shift-add). */
#ifndef AXIA_NATIVE_H
#define AXIA_NATIVE_H

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <ctype.h>
#include <errno.h>
#include <stdint.h>
#include <limits.h>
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

typedef struct AxList AxList;

typedef struct AxVal {
    int tag; /* 0 unit, 1 int, 2 str, 3 bool, 4 list */
    long long i;
    char *s;
    AxList *list;
} AxVal;

struct AxList {
    long long n;
    AxVal *items;
};

static int ax_g_argc = 0;
static char **ax_g_argv = NULL;

static AxVal ax_unit(void) { AxVal v; v.tag = 0; v.i = 0; v.s = NULL; v.list = NULL; return v; }
static AxVal ax_int(long long x) { AxVal v; v.tag = 1; v.i = x; v.s = NULL; v.list = NULL; return v; }
static AxVal ax_bool(int b) { AxVal v; v.tag = 3; v.i = b ? 1 : 0; v.s = NULL; v.list = NULL; return v; }

static char *ax_strdup(const char *s) {
    size_t n;
    char *p;
    if (!s) s = "";
    n = strlen(s);
    p = (char *)malloc(n + 1);
    if (!p) exit(2);
    memcpy(p, s, n + 1);
    return p;
}

static AxVal ax_str(const char *s) {
    AxVal v;
    v.tag = 2;
    v.i = 0;
    v.s = ax_strdup(s ? s : "");
    v.list = NULL;
    return v;
}

static AxVal ax_list_new(void) {
    AxVal v;
    v.tag = 4;
    v.i = 0;
    v.s = NULL;
    v.list = (AxList *)malloc(sizeof(AxList));
    if (!v.list) exit(2);
    v.list->n = 0;
    v.list->items = NULL;
    return v;
}

static void ax_list_reserve(AxList *l, long long cap) {
    if (!l) return;
    if (cap <= l->n) return;
    l->items = (AxVal *)realloc(l->items, (size_t)cap * sizeof(AxVal));
    if (!l->items) exit(2);
}

static void ax_list_push(AxList *l, AxVal item) {
    if (!l) return;
    ax_list_reserve(l, l->n + 1);
    l->items[l->n++] = item;
}

static AxVal ax_list_from(int n, ...) {
    AxVal out = ax_list_new();
    va_list ap;
    int i;
    ax_list_reserve(out.list, n);
    va_start(ap, n);
    for (i = 0; i < n; i++) {
        out.list->items[out.list->n++] = va_arg(ap, AxVal);
    }
    va_end(ap);
    return out;
}

static long long ax_list_len(AxVal v) { return (v.tag == 4 && v.list) ? v.list->n : 0; }
static long long ax_len_value(AxVal v) {
    if (v.tag == 4) return ax_list_len(v);
    if (v.tag == 2 && v.s) return (long long)strlen(v.s);
    return 0;
}
static AxVal ax_list_get(AxVal v, AxVal idx) {
    long long i;
    if (v.tag != 4 || !v.list || idx.tag != 1) return ax_unit();
    i = idx.i;
    if (i < 0 || i >= v.list->n) return ax_unit();
    return v.list->items[i];
}
static AxVal ax_list_concat(AxVal a, AxVal b) {
    AxVal out = ax_list_new();
    long long i;
    if (a.tag == 4 && a.list) for (i = 0; i < a.list->n; i++) ax_list_push(out.list, a.list->items[i]);
    if (b.tag == 4 && b.list) for (i = 0; i < b.list->n; i++) ax_list_push(out.list, b.list->items[i]);
    return out;
}

static int ax_truthy(AxVal v) {
    if (v.tag == 0) return 0;
    if (v.tag == 1) return v.i != 0;
    if (v.tag == 3) return v.i != 0;
    if (v.tag == 2) return v.s && v.s[0] != '\0';
    if (v.tag == 4) return v.list && v.list->n > 0;
    return 0;
}

/* Multiplicação inteira sem instrução MUL: soma e deslocamentos (shift-add). */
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

static char *ax_concat2(const char *a, const char *b) {
    size_t na = a ? strlen(a) : 0;
    size_t nb = b ? strlen(b) : 0;
    char *p = (char *)malloc(na + nb + 1);
    if (!p) exit(2);
    if (na) memcpy(p, a, na);
    if (nb) memcpy(p + na, b, nb);
    p[na + nb] = '\0';
    return p;
}

static char *ax_i64_str(long long x) {
    char buf[64];
    snprintf(buf, sizeof(buf), "%lld", x);
    return ax_strdup(buf);
}

static char *ax_val_to_cstr(AxVal v) {
    if (v.tag == 2) return ax_strdup(v.s ? v.s : "");
    if (v.tag == 1) return ax_i64_str(v.i);
    if (v.tag == 3) return ax_strdup(v.i ? "verdadeiro" : "falso");
    if (v.tag == 0) return ax_strdup("");
    if (v.tag == 4) {
        char *acc = ax_strdup("[");
        long long i;
        for (i = 0; i < (v.list ? v.list->n : 0); i++) {
            char *part = ax_val_to_cstr(v.list->items[i]);
            char *old = acc;
            acc = ax_concat2(acc, part);
            free(old); free(part);
            if (i + 1 < v.list->n) { old = acc; acc = ax_concat2(acc, ", "); free(old); }
        }
        { char *old = acc; acc = ax_concat2(acc, "]"); free(old); }
        return acc;
    }
    return ax_strdup("");
}

static AxVal ax_add(AxVal a, AxVal b) {
    if (a.tag == 1 && b.tag == 1) return ax_int(a.i + b.i);
    if (a.tag == 2 && b.tag == 2) {
        char *s = ax_concat2(a.s, b.s);
        AxVal v = ax_str(s);
        free(s);
        return v;
    }
    if (a.tag == 4 && b.tag == 4) return ax_list_concat(a, b);
    if (a.tag == 2 || b.tag == 2) {
        char *sa = ax_val_to_cstr(a);
        char *sb = ax_val_to_cstr(b);
        char *s = ax_concat2(sa, sb);
        AxVal v = ax_str(s);
        free(sa); free(sb); free(s);
        return v;
    }
    return ax_int(a.i + b.i);
}
static AxVal ax_sub(AxVal a, AxVal b) { return ax_int(a.i - b.i); }
static AxVal ax_mul(AxVal a, AxVal b) { return ax_int(axia_arith_mul(a.i, b.i)); }
static AxVal ax_div(AxVal a, AxVal b) { return ax_int(b.i == 0 ? 0 : a.i / b.i); }
static AxVal ax_mod(AxVal a, AxVal b) { return ax_int(b.i == 0 ? 0 : a.i % b.i); }
static AxVal ax_neg(AxVal a) { return ax_int(-a.i); }
static AxVal ax_not(AxVal a) { return ax_bool(!ax_truthy(a)); }
static AxVal ax_and(AxVal a, AxVal b) { return ax_bool(ax_truthy(a) && ax_truthy(b)); }
static AxVal ax_or(AxVal a, AxVal b) { return ax_bool(ax_truthy(a) || ax_truthy(b)); }

static int ax_cmp(AxVal a, AxVal b) {
    if (a.tag == 2 || b.tag == 2) {
        char *sa = ax_val_to_cstr(a);
        char *sb = ax_val_to_cstr(b);
        int r = strcmp(sa, sb);
        free(sa); free(sb);
        return r < 0 ? -1 : (r > 0 ? 1 : 0);
    }
    if (a.tag == 4 || b.tag == 4) {
        long long x = ax_list_len(a), y = ax_list_len(b);
        return x < y ? -1 : (x > y ? 1 : 0);
    }
    return a.i < b.i ? -1 : (a.i > b.i ? 1 : 0);
}
static AxVal ax_eq(AxVal a, AxVal b) {
    if (a.tag != b.tag) {
        if ((a.tag == 1 || a.tag == 3) && (b.tag == 1 || b.tag == 3)) return ax_bool(a.i == b.i);
        if (a.tag == 0 && b.tag == 0) return ax_bool(1);
        return ax_bool(0);
    }
    if (a.tag == 2) return ax_bool(strcmp(a.s ? a.s : "", b.s ? b.s : "") == 0);
    if (a.tag == 4) {
        long long i, n = ax_list_len(a);
        if (n != ax_list_len(b)) return ax_bool(0);
        for (i = 0; i < n; i++) {
            if (!ax_truthy(ax_eq(a.list->items[i], b.list->items[i]))) return ax_bool(0);
        }
        return ax_bool(1);
    }
    if (a.tag == 0) return ax_bool(1);
    return ax_bool(a.i == b.i);
}
static AxVal ax_neq(AxVal a, AxVal b) { return ax_not(ax_eq(a, b)); }
static AxVal ax_lt(AxVal a, AxVal b) { return ax_bool(ax_cmp(a, b) < 0); }
static AxVal ax_gt(AxVal a, AxVal b) { return ax_bool(ax_cmp(a, b) > 0); }
static AxVal ax_le(AxVal a, AxVal b) { return ax_bool(ax_cmp(a, b) <= 0); }
static AxVal ax_ge(AxVal a, AxVal b) { return ax_bool(ax_cmp(a, b) >= 0); }

/* ------------------------------- builtins -------------------------------- */
static AxVal ax_bi_tamanho_texto(AxVal v) { return ax_int(ax_len_value(v)); }
static AxVal ax_bi_lista_tamanho(AxVal v) { return ax_int(ax_list_len(v)); }
static AxVal ax_bi_lista_obter(AxVal l, AxVal i) { return ax_list_get(l, i); }
static AxVal ax_bi_lista_adicionar(AxVal l, AxVal item) {
    if (l.tag == 4 && l.list) { ax_list_push(l.list, item); return l; }
    { AxVal one = ax_list_from(1, item); return ax_list_concat(l, one); }
}
static AxVal ax_bi_texto(AxVal v) { char *s = ax_val_to_cstr(v); AxVal r = ax_str(s); free(s); return r; }
static AxVal ax_bi_inteiro(AxVal v) {
    if (v.tag == 1) return v;
    if (v.tag == 3) return ax_int(v.i ? 1 : 0);
    if (v.tag == 2 && v.s) return ax_int(strtoll(v.s, NULL, 10));
    return ax_int(0);
}
static AxVal ax_bi_subtexto(AxVal s, AxVal ini, AxVal fim) {
    long long n, a, b;
    char *out;
    if (s.tag != 2 || !s.s) return ax_str("");
    n = (long long)strlen(s.s);
    a = ini.i; b = fim.i;
    if (a < 0) a = 0;
    if (b < 0) b = 0;
    if (a > n) a = n;
    if (b > n) b = n;
    if (b < a) b = a;
    out = (char *)malloc((size_t)(b - a) + 1);
    if (!out) exit(2);
    memcpy(out, s.s + a, (size_t)(b - a));
    out[b - a] = '\0';
    { AxVal r = ax_str(out); free(out); return r; }
}
static AxVal ax_bi_indice_de(AxVal s, AxVal sub) {
    const char *p;
    if (s.tag != 2 || !s.s || sub.tag != 2 || !sub.s) return ax_int(-1);
    p = strstr(s.s, sub.s);
    return ax_int(p ? (long long)(p - s.s) : -1);
}
static AxVal ax_bi_contem_literal(AxVal s, AxVal sub) {
    AxVal r = ax_bi_indice_de(s, sub);
    return ax_bool(r.i >= 0);
}
static AxVal ax_bi_contem(AxVal s, AxVal sub) { return ax_bi_contem_literal(s, sub); }
static AxVal ax_bi_nao_contem(AxVal s, AxVal sub) { return ax_not(ax_bi_contem_literal(s, sub)); }
static AxVal ax_bi_minusculo(AxVal s) {
    char *p;
    int i;
    AxVal r;
    if (s.tag != 2 || !s.s) return ax_str("");
    p = ax_strdup(s.s);
    for (i = 0; p[i]; i++) p[i] = (char)tolower((unsigned char)p[i]);
    r = ax_str(p); free(p); return r;
}
static AxVal ax_bi_termina_com(AxVal s, AxVal suf) {
    size_t ns, nt;
    if (s.tag != 2 || !s.s || suf.tag != 2 || !suf.s) return ax_bool(0);
    ns = strlen(s.s); nt = strlen(suf.s);
    if (nt > ns) return ax_bool(0);
    return ax_bool(strcmp(s.s + ns - nt, suf.s) == 0);
}
static AxVal ax_bi_comeca_com(AxVal s, AxVal pre) {
    if (s.tag != 2 || !s.s || pre.tag != 2 || !pre.s) return ax_bool(0);
    return ax_bool(strncmp(s.s, pre.s, strlen(pre.s)) == 0);
}
static AxVal ax_bi_substituir(AxVal s, AxVal old, AxVal nw) {
    const char *src, *o, *nn, *p, *q;
    size_t no, nnl;
    char *out;
    size_t cap, len = 0;
    if (s.tag != 2 || !s.s) return ax_str("");
    src = s.s;
    o = (old.tag == 2 && old.s) ? old.s : "";
    nn = (nw.tag == 2 && nw.s) ? nw.s : "";
    no = strlen(o); nnl = strlen(nn);
    if (no == 0) return ax_str(src);
    cap = strlen(src) + 1;
    out = (char *)malloc(cap);
    if (!out) exit(2);
    p = src;
    while ((q = strstr(p, o)) != NULL) {
        size_t chunk = (size_t)(q - p);
        size_t need = len + chunk + nnl + 1;
        if (need > cap) { cap = need + 64; out = (char *)realloc(out, cap); if (!out) exit(2); }
        memcpy(out + len, p, chunk); len += chunk;
        memcpy(out + len, nn, nnl); len += nnl;
        p = q + no;
    }
    {
        size_t chunk = strlen(p);
        size_t need = len + chunk + 1;
        if (need > cap) { cap = need; out = (char *)realloc(out, cap); if (!out) exit(2); }
        memcpy(out + len, p, chunk); len += chunk;
    }
    out[len] = '\0';
    { AxVal r = ax_str(out); free(out); return r; }
}
static AxVal ax_bi_dividir(AxVal s, AxVal sep) {
    AxVal out = ax_list_new();
    if (s.tag != 2 || !s.s) return out;
    if (sep.tag != 2 || !sep.s || sep.s[0] == '\0') {
        ax_list_push(out.list, ax_str(s.s));
        return out;
    }
    {
        const char *p = s.s;
        const char *q;
        size_t ns = strlen(sep.s);
        while ((q = strstr(p, sep.s)) != NULL) {
            size_t chunk = (size_t)(q - p);
            char *tmp = (char *)malloc(chunk + 1);
            if (!tmp) exit(2);
            memcpy(tmp, p, chunk); tmp[chunk] = '\0';
            ax_list_push(out.list, ax_str(tmp));
            free(tmp);
            p = q + ns;
        }
        ax_list_push(out.list, ax_str(p));
    }
    return out;
}
static AxVal ax_bi_intervalo(AxVal a, AxVal b) {
    AxVal out = ax_list_new();
    long long i;
    for (i = a.i; i < b.i; i++) ax_list_push(out.list, ax_int(i));
    return out;
}
static AxVal ax_bi_codigo_caractere(AxVal s, AxVal idx) {
    long long n;
    if (s.tag != 2 || !s.s) return ax_int(-1);
    n = (long long)strlen(s.s);
    if (idx.i < 0 || idx.i >= n) return ax_int(-1);
    return ax_int((unsigned char)s.s[idx.i]);
}
static AxVal ax_bi_caractere_codigo(AxVal code) {
    char b[2];
    long long c = code.i;
    if (c < 0) c = 0;
    if (c > 255) c = 63;
    b[0] = (char)c; b[1] = '\0';
    return ax_str(b);
}
static void ax_bi_imprimir_impl(int n, AxVal *args) {
    int i;
    for (i = 0; i < n; i++) {
        char *s = ax_val_to_cstr(args[i]);
        if (i) fputc(' ', stdout);
        fputs(s, stdout);
        free(s);
    }
    fputc('\n', stdout);
}
static AxVal ax_bi_imprimir(void) { return ax_unit(); }
static AxVal ax_bi_print(AxVal a) { ax_bi_imprimir_impl(1, &a); return ax_unit(); }
static AxVal ax_bi_imprimir1(AxVal a) { ax_bi_imprimir_impl(1, &a); return ax_unit(); }
static AxVal ax_bi_imprimir2(AxVal a, AxVal b) { AxVal v[2]; v[0] = a; v[1] = b; ax_bi_imprimir_impl(2, v); return ax_unit(); }
static AxVal ax_bi_imprimir3(AxVal a, AxVal b, AxVal c) { AxVal v[3]; v[0] = a; v[1] = b; v[2] = c; ax_bi_imprimir_impl(3, v); return ax_unit(); }
static AxVal ax_bi_imprimirN(int n, ...) {
    AxVal *args = (AxVal *)malloc(sizeof(AxVal) * (size_t)(n > 0 ? n : 1));
    va_list ap;
    int i;
    if (!args) exit(2);
    va_start(ap, n);
    for (i = 0; i < n; i++) args[i] = va_arg(ap, AxVal);
    va_end(ap);
    ax_bi_imprimir_impl(n, args);
    free(args);
    return ax_unit();
}
static AxVal ax_bi_blake3_texto(AxVal s) {
    char hex[65];
    const char *p = (s.tag == 2 && s.s) ? s.s : "";
    axia_blake3_hex((const uint8_t *)p, strlen(p), hex);
    return ax_str(hex);
}
static AxVal ax_bi_falhar(AxVal msg) {
    char *m = ax_val_to_cstr(msg);
    fprintf(stderr, "AXIA-FALHA: %s\n", m);
    free(m);
    exit(1);
    return ax_unit();
}
static AxVal ax_bi_argumentos(void) {
    AxVal out = ax_list_new();
    int i;
    for (i = 1; i < ax_g_argc; i++) ax_list_push(out.list, ax_str(ax_g_argv[i]));
    return out;
}
static AxVal ax_bi_sistema_ler_texto(AxVal path) {
    char *p = ax_val_to_cstr(path);
    FILE *f = fopen(p, "rb");
    long sz;
    char *buf;
    size_t got;
    AxVal out;
    free(p);
    if (!f) return ax_str("");
    fseek(f, 0, SEEK_END); sz = ftell(f); fseek(f, 0, SEEK_SET);
    if (sz < 0) sz = 0;
    buf = (char *)malloc((size_t)sz + 1);
    if (!buf) { fclose(f); return ax_str(""); }
    got = fread(buf, 1, (size_t)sz, f);
    buf[got] = '\0';
    fclose(f);
    out = ax_str(buf);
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
    char *p = ax_val_to_cstr(path);
    char *c = ax_val_to_cstr(content);
    FILE *f;
    char *slash = strrchr(p, '/');
    char *bslash = strrchr(p, '\\');
    char *sep = (slash && bslash) ? (slash > bslash ? slash : bslash) : (slash ? slash : bslash);
    if (sep) {
        char saved = *sep;
        *sep = '\0';
        ax_mkdir_p(p);
        *sep = saved;
    }
    f = fopen(p, "wb");
    if (!f) { free(p); free(c); return ax_bool(0); }
    fwrite(c, 1, strlen(c), f);
    fclose(f);
    free(p); free(c);
    return ax_bool(1);
}
static AxVal ax_bi_sistema_criar_diretorio(AxVal path) {
    char *p = ax_val_to_cstr(path);
    int r = ax_mkdir_p(p);
    free(p);
    return ax_bool(r == 0);
}
static AxVal ax_bi_sistema_arquivo_existe(AxVal path) {
    char *p = ax_val_to_cstr(path);
    FILE *f = fopen(p, "rb");
    free(p);
    if (f) { fclose(f); return ax_bool(1); }
    return ax_bool(0);
}
static AxVal ax_bi_json_escapar(AxVal v) {
    char *s = ax_val_to_cstr(v);
    size_t n = strlen(s);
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
    { AxVal r = ax_str(out); free(out); free(s); return r; }
}
static AxVal ax_bi_json_obj(AxVal a, AxVal b) {
    char *sa = ax_val_to_cstr(a);
    char *sb = ax_val_to_cstr(b);
    char *x = ax_bi_json_escapar(ax_str(sa)).s;
    char *y = ax_bi_json_escapar(ax_str(sb)).s;
    char *all = ax_concat2(ax_concat2(ax_concat2(ax_concat2("{", x), ":"), y), "}");
    AxVal r = ax_str(all);
    free(sa); free(sb); free(all);
    return r;
}

static void ax_set_args(int argc, char **argv) { ax_g_argc = argc; ax_g_argv = argv; }
static void ax_emit_result(AxVal v) {
    if (v.tag == 1) { printf("%lld\n", v.i); }
    else if (v.tag == 2) { printf("%s\n", v.s ? v.s : ""); }
    else if (v.tag == 3) { printf("%s\n", v.i ? "verdadeiro" : "falso"); }
}

#endif
