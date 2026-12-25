/* Axia Native Stage0_C99 (axia_c0) — compilador semente em C99 puro portatil.
 *
 * Recursos:
 *  - Frontend bilingue PT-BR/EN com rastreamento de linha:coluna;
 *  - Resolucao estrita em 2 passagens (simbolos, aridade, Levenshtein <= 2) ANTES de emitir C;
 *  - Emissao C99 deterministica zero-leak (ARC + RAII + SSO + Arenas lexicas O(1));
 *  - Suporte completo a f32/f64 (incluindo 1e-3 e casts `as`/`como`) preservando @mul_zero/@no_mul;
 *  - FFI `extern "C"` e modulo padrao nativo `std.win32`;
 *  - Saida identica bit-a-bit a Stage0_Py e ao compilador auto-hospedado `compiler/*.ax`.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <ctype.h>
#include <stdarg.h>

#include "../runtime/axia_blake3.h"

static const char *axc_source_name = "<input>";

static void axc_fail(const char *fmt, ...) {
    va_list ap;
    fprintf(stderr, "AXIA-C0-FALHA: ");
    va_start(ap, fmt);
    vfprintf(stderr, fmt, ap);
    va_end(ap);
    fprintf(stderr, "\n");
    exit(1);
}

static void axc_fail_loc(const char *code, int line, int col, const char *fmt, ...) {
    va_list ap;
    if (line > 0) {
        fprintf(stderr, "[%s] %s:%d:%d: ", code, axc_source_name, line, col);
    } else {
        fprintf(stderr, "[%s] ", code);
    }
    va_start(ap, fmt);
    vfprintf(stderr, fmt, ap);
    va_end(ap);
    fprintf(stderr, "\n");
    exit(1);
}

/* -------------------------- aritmetica 0-MUL ----------------------------- */
long long axia_arith_mul(long long a, long long b) {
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

/* ------------------------------ buffers ---------------------------------- */
typedef struct {
    char *p;
    size_t n;
    size_t cap;
} Buf;

static void buf_init(Buf *b) { b->cap = 64; b->p = (char *)malloc(b->cap); b->p[0] = '\0'; b->n = 0; }
static void buf_reserve(Buf *b, size_t extra) {
    if (b->n + extra + 1 > b->cap) {
        while (b->n + extra + 1 > b->cap) b->cap += b->cap + 64;
        b->p = (char *)realloc(b->p, b->cap);
        if (!b->p) exit(2);
    }
}
static void buf_addn(Buf *b, const char *s, size_t n) {
    buf_reserve(b, n);
    if (n) memcpy(b->p + b->n, s, n);
    b->n += n;
    b->p[b->n] = '\0';
}
static void buf_adds(Buf *b, const char *s) { buf_addn(b, s ? s : "", strlen(s ? s : "")); }
static void buf_addc(Buf *b, char c) { buf_addn(b, &c, 1); }
static void buf_printf(Buf *b, const char *fmt, ...) {
    char tmp[512];
    va_list ap;
    int n;
    va_start(ap, fmt);
    n = vsnprintf(tmp, sizeof(tmp), fmt, ap);
    va_end(ap);
    if (n > 0) buf_addn(b, tmp, (size_t)n);
}
static char *buf_take(Buf *b) { return b->p; }
static char *xstrdup(const char *s) {
    size_t n = strlen(s);
    char *p = (char *)malloc(n + 1);
    if (!p) exit(2);
    memcpy(p, s, n + 1);
    return p;
}

typedef struct {
    char **v;
    int *lines;
    int *cols;
    int n;
    int cap;
} StrList;

static void sl_init(StrList *l) { l->v = NULL; l->lines = NULL; l->cols = NULL; l->n = 0; l->cap = 0; }
static void sl_push_loc(StrList *l, char *s, int line, int col) {
    if (l->n + 1 > l->cap) {
        l->cap = l->cap ? l->cap + l->cap : 16;
        l->v = (char **)realloc(l->v, (size_t)l->cap * sizeof(char *));
        l->lines = (int *)realloc(l->lines, (size_t)l->cap * sizeof(int));
        l->cols = (int *)realloc(l->cols, (size_t)l->cap * sizeof(int));
        if (!l->v || !l->lines || !l->cols) exit(2);
    }
    l->v[l->n] = s;
    l->lines[l->n] = line;
    l->cols[l->n] = col;
    l->n++;
}
static void sl_push(StrList *l, char *s) { sl_push_loc(l, s, 0, 0); }

/* -------------------------- Levenshtein <= 2 ----------------------------- */
static int ax_levenshtein(const char *a, const char *b) {
    size_t la = strlen(a), lb = strlen(b), i, j;
    int prev[128], curr[128];
    if (la > 120 || lb > 120) return 99;
    for (j = 0; j <= lb; j++) prev[j] = (int)j;
    for (i = 1; i <= la; i++) {
        int ca = tolower((unsigned char)a[i - 1]);
        curr[0] = (int)i;
        for (j = 1; j <= lb; j++) {
            int cb = tolower((unsigned char)b[j - 1]);
            int cost = (ca == cb) ? 0 : 1;
            int d1 = prev[j] + 1;
            int d2 = curr[j - 1] + 1;
            int d3 = prev[j - 1] + cost;
            int m = d1 < d2 ? d1 : d2;
            curr[j] = m < d3 ? m : d3;
        }
        memcpy(prev, curr, (lb + 1) * sizeof(int));
    }
    return prev[lb];
}

/* ------------------------------- lexer ----------------------------------- */
static int eh_digito(int c) { return c >= '0' && c <= '9'; }
static int eh_alpha(int c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_'; }
static int eh_alnum(int c) { return eh_alpha(c) || eh_digito(c); }

static char *decodificar_string(const char *src, size_t *pi, int *pline, int *pcol) {
    size_t i = *pi;
    size_t n = strlen(src);
    Buf b;
    buf_init(&b);
    while (i < n) {
        char c = src[i++];
        if (c == '\n') { (*pline)++; *pcol = 1; } else { (*pcol)++; }
        if (c == '"') { *pi = i; return buf_take(&b); }
        if (c == '\\' && i < n) {
            char e = src[i++];
            (*pcol)++;
            if (e == 'n') buf_addc(&b, '\n');
            else if (e == 't') buf_addc(&b, '\t');
            else if (e == 'r') buf_addc(&b, '\r');
            else buf_addc(&b, e);
        } else {
            buf_addc(&b, c);
        }
    }
    axc_fail_loc("AXIA-E0001", *pline, *pcol, "string literal nao fechada");
    return NULL;
}

static void lex_source(const char *src, StrList *toks) {
    size_t i = 0;
    size_t n = strlen(src);
    int line = 1, col = 1;
    sl_init(toks);
    if (n >= 3 && (unsigned char)src[0] == 0xEF && (unsigned char)src[1] == 0xBB && (unsigned char)src[2] == 0xBF) i = 3;
    while (i < n) {
        unsigned char c = (unsigned char)src[i];
        int tl = line, tc = col;
        if (c == '\n') { line++; col = 1; i++; continue; }
        if (c == ' ' || c == '\t' || c == '\r') { col++; i++; continue; }
        if (c == '/' && i + 1 < n && src[i + 1] == '/') {
            while (i < n && src[i] != '\n') { i++; col++; }
            continue;
        }
        if (c == '"') {
            Buf b;
            size_t j = i + 1;
            int sl = line, sc = col + 1;
            char *dec = decodificar_string(src, &j, &sl, &sc);
            buf_init(&b);
            buf_adds(&b, "S:");
            buf_adds(&b, dec);
            free(dec);
            sl_push_loc(toks, buf_take(&b), tl, tc);
            i = j; line = sl; col = sc;
            continue;
        }
        if (eh_digito(c)) {
            size_t j = i;
            int is_float = 0;
            Buf b;
            buf_init(&b);
            while (j < n && eh_digito((unsigned char)src[j])) { buf_addc(&b, src[j]); j++; col++; }
            if (j < n && src[j] == '.' && j + 1 < n && eh_digito((unsigned char)src[j + 1])) {
                is_float = 1;
                buf_addc(&b, '.'); j++; col++;
                while (j < n && eh_digito((unsigned char)src[j])) { buf_addc(&b, src[j]); j++; col++; }
            }
            if (j < n && (src[j] == 'e' || src[j] == 'E')) {
                size_t k = j + 1;
                if (k < n && (src[k] == '+' || src[k] == '-')) k++;
                if (k < n && eh_digito((unsigned char)src[k])) {
                    is_float = 1;
                    while (j < k) { buf_addc(&b, src[j]); j++; col++; }
                    while (j < n && eh_digito((unsigned char)src[j])) { buf_addc(&b, src[j]); j++; col++; }
                }
            }
            if (is_float) {
                Buf fb;
                buf_init(&fb);
                buf_adds(&fb, "F:");
                buf_adds(&fb, b.p);
                free(b.p);
                sl_push_loc(toks, buf_take(&fb), tl, tc);
            } else {
                sl_push_loc(toks, buf_take(&b), tl, tc);
            }
            i = j;
            continue;
        }
        if (eh_alpha(c)) {
            size_t j = i;
            Buf b;
            buf_init(&b);
            while (j < n && eh_alnum((unsigned char)src[j])) { buf_addc(&b, src[j]); j++; col++; }
            sl_push_loc(toks, buf_take(&b), tl, tc);
            i = j;
            continue;
        }
        if (i + 1 < n) {
            char a = src[i], b2 = src[i + 1];
            if ((a == '=' && b2 == '=') || (a == '!' && b2 == '=') || (a == '<' && b2 == '=') ||
                (a == '>' && b2 == '=') || (a == '&' && b2 == '&') || (a == '|' && b2 == '|') ||
                (a == '-' && b2 == '>') || (a == '?' && b2 == '?')) {
                char tmp[3]; tmp[0] = a; tmp[1] = b2; tmp[2] = '\0';
                sl_push_loc(toks, xstrdup(tmp), tl, tc);
                i += 2; col += 2;
                continue;
            }
        }
        if (strchr("+-*/%<>=!.,;:(){}[]@", (int)c)) {
            char tmp[2]; tmp[0] = (char)c; tmp[1] = '\0';
            sl_push_loc(toks, xstrdup(tmp), tl, tc);
            i++; col++;
            continue;
        }
        axc_fail_loc("AXIA-E0002", tl, tc, "lexer: caractere invalido byte=%d", (int)c);
    }
    sl_push_loc(toks, xstrdup("<EOF>"), line, col);
}

/* --------------------- tabela de simbolos (2 passagens) ------------------ */
typedef struct {
    char *name;
    int arity;
    int is_extern;
} FnSym;

typedef struct {
    FnSym *v;
    int n;
    int cap;
} SymTab;

static void sym_init(SymTab *st) { st->v = NULL; st->n = 0; st->cap = 0; }
static void sym_add(SymTab *st, const char *name, int arity, int is_extern) {
    if (st->n + 1 > st->cap) {
        st->cap = st->cap ? st->cap * 2 : 32;
        st->v = (FnSym *)realloc(st->v, (size_t)st->cap * sizeof(FnSym));
        if (!st->v) exit(2);
    }
    st->v[st->n].name = xstrdup(name);
    st->v[st->n].arity = arity;
    st->v[st->n].is_extern = is_extern;
    st->n++;
}
static int sym_find(const SymTab *st, const char *name) {
    int i;
    for (i = 0; i < st->n; i++) if (strcmp(st->v[i].name, name) == 0) return i;
    return -1;
}

typedef struct { const char *name; int min_a; int max_a; } BiSig;
static const BiSig AX_SIMPLE_BI[] = {
    {"imprimir", 0, -1}, {"print", 0, -1},
    {"tamanho_texto", 1, 1}, {"subtexto", 3, 3}, {"substituir", 3, 3},
    {"dividir", 2, 2}, {"minusculo", 1, 1}, {"indice_de", 2, 2},
    {"termina_com", 2, 2}, {"comeca_com", 2, 2}, {"contem_literal", 2, 2},
    {"contem", 2, 2}, {"nao_contem", 2, 2}, {"texto", 1, 1}, {"inteiro", 1, 1},
    {"real", 1, 1}, {"f64", 1, 1}, {"f32", 1, 1}, {"formatar_f64", 2, 2}, {"formatar_real", 2, 2},
    {"lista_obter", 2, 2}, {"lista_tamanho", 1, 1}, {"lista_adicionar", 2, 2},
    {"intervalo", 2, 2}, {"codigo_caractere", 2, 2}, {"caractere_codigo", 1, 1},
    {"blake3_texto", 1, 1}, {"falhar", 1, 1}, {"argumentos", 0, 0},
    {"json_escapar", 1, 1}, {"json_obj", 2, 2},
    {NULL, 0, 0}
};
static const BiSig AX_SYS_BI[] = {
    {"ler_texto", 1, 1}, {"salvar_dados", 2, 2}, {"criar_diretorio", 1, 1}, {"arquivo_existe", 1, 1},
    {NULL, 0, 0}
};
static const BiSig AX_WIN32_BI[] = {
    {"ram_total_mb", 0, 0}, {"ram_usada_mb", 0, 0}, {"ram_livre_mb", 0, 0}, {"ram_uso_pct", 0, 0},
    {"cpu_uso_pct", 0, 0}, {"cpu_nucleos", 0, 0}, {"pid_atual", 0, 0},
    {"processo_ram_kb", 1, 1}, {"processo_privada_kb", 1, 1}, {"listar_processos", 1, 1},
    {"trim_working_set", 1, 1}, {"temperatura_cpu_c", 0, 0}, {"temperatura_cpu_f64", 0, 0},
    {"sensor_ok", 1, 1}, {"sensor_valor", 1, 1}, {"dormir_ms", 1, 1},
    {"timestamp_ms", 0, 0}, {"escrever_pipe_json", 2, 2},
    {NULL, 0, 0}
};

static const BiSig *find_bi(const BiSig *tab, const char *name) {
    int i;
    for (i = 0; tab[i].name; i++) if (strcmp(tab[i].name, name) == 0) return &tab[i];
    return NULL;
}

static void suggest_symbol(const SymTab *st, const char *name, char *out, size_t cap) {
    int best_d = 3, i;
    const char *best = NULL;
    out[0] = '\0';
    for (i = 0; i < st->n; i++) {
        int d = ax_levenshtein(name, st->v[i].name);
        if (d > 0 && d <= 2 && d < best_d) { best_d = d; best = st->v[i].name; }
    }
    for (i = 0; AX_SIMPLE_BI[i].name; i++) {
        int d = ax_levenshtein(name, AX_SIMPLE_BI[i].name);
        if (d > 0 && d <= 2 && d < best_d) { best_d = d; best = AX_SIMPLE_BI[i].name; }
    }
    if (best) snprintf(out, cap, " — voce quis dizer: %s?", best);
}

/* ------------------------------ parser ----------------------------------- */
typedef struct {
    StrList *toks;
    int pos;
    int mul_zero;
    int uses_win32;
    SymTab syms;
    StrList link_libs;
} Parser;

static const char *cur(Parser *p) {
    if (p->pos < 0 || p->pos >= p->toks->n) return "<EOF>";
    return p->toks->v[p->pos];
}
static int cur_line(Parser *p) {
    if (p->pos < 0 || p->pos >= p->toks->n) return 0;
    return p->toks->lines[p->pos];
}
static int cur_col(Parser *p) {
    if (p->pos < 0 || p->pos >= p->toks->n) return 0;
    return p->toks->cols[p->pos];
}
static const char *peek(Parser *p, int off) {
    int j = p->pos + off;
    if (j < 0 || j >= p->toks->n) return "<EOF>";
    return p->toks->v[j];
}
static int at(Parser *p, const char *s) { return strcmp(cur(p), s) == 0; }
static void expect(Parser *p, const char *s) {
    if (!at(p, s)) axc_fail_loc("AXIA-E0003", cur_line(p), cur_col(p), "esperado '%s', encontrado '%s'", s, cur(p));
    p->pos++;
}
static char *expect_ident(Parser *p) {
    const char *t = cur(p);
    if (!eh_alpha((unsigned char)t[0]) || strncmp(t, "S:", 2) == 0 || strncmp(t, "F:", 2) == 0)
        axc_fail_loc("AXIA-E0003", cur_line(p), cur_col(p), "esperado identificador, encontrado '%s'", t);
    p->pos++;
    return xstrdup(t);
}
static void expect_keyword(Parser *p, const char *a, const char *b, const char *what) {
    if ((a && at(p, a)) || (b && at(p, b))) { p->pos++; return; }
    axc_fail_loc("AXIA-E0003", cur_line(p), cur_col(p), "esperado %s, encontrado '%s'", what, cur(p));
}

static int anotacao_valida(const char *s) {
    static const char *ok[] = {"cirurgico", "uma_gpu", "persistente", "reversivel", "excelencia", "mul_zero", "no_mul", "orcamento", NULL};
    int i;
    for (i = 0; ok[i]; i++) if (strcmp(ok[i], s) == 0) return 1;
    return 0;
}
static int tipo_base_valido(const char *s) {
    static const char *ok[] = {
        "Inteiro", "i64", "Texto", "Booleano", "Real", "f64", "f32", "Unit", "Lista", "Registro",
        "Segredo", "NaoConfiavel", "Unico", "Lente", "Caixa", "Json", "Natural", "ProvaPortao", "Resultado", NULL
    };
    int i;
    for (i = 0; ok[i]; i++) if (strcmp(ok[i], s) == 0) return 1;
    return 0;
}

static char *emit_expr(Parser *p);
static char *emit_stmt(Parser *p);
static char *parse_block(Parser *p);

static char *parse_tipo_base(Parser *p) {
    char *base;
    int depth = 0;
    if (!eh_alpha((unsigned char)cur(p)[0]))
        axc_fail_loc("AXIA-E1003", cur_line(p), cur_col(p), "tipo esperado, encontrado '%s'", cur(p));
    base = expect_ident(p);
    if (!tipo_base_valido(base))
        axc_fail_loc("AXIA-E1003", cur_line(p), cur_col(p), "tipo desconhecido: %s", base);
    if (at(p, "[")) {
        depth = 1;
        p->pos++;
        while (depth > 0) {
            if (at(p, "<EOF>")) axc_fail("tipo com '[' nao fechado");
            if (at(p, "[")) depth++;
            else if (at(p, "]")) depth--;
            p->pos++;
        }
    }
    return base;
}

static void skip_tipo(Parser *p) { free(parse_tipo_base(p)); }

static void add_link_lib(Parser *p, const char *lib) {
    int i;
    if (!lib || !lib[0]) return;
    for (i = 0; i < p->link_libs.n; i++) if (strcmp(p->link_libs.v[i], lib) == 0) return;
    sl_push(&p->link_libs, xstrdup(lib));
}

/* PASSAGEM 1: coleta todas as funcoes e externs antes de parsear corpos */
static void pass1_collect_symbols(Parser *p) {
    int i = 0;
    int n = p->toks->n;
    sym_init(&p->syms);
    while (i < n && strcmp(p->toks->v[i], "<EOF>") != 0) {
        const char *t = p->toks->v[i];
        if (strcmp(t, "importar") == 0 || strcmp(t, "import") == 0) {
            while (i < n && strcmp(p->toks->v[i], ";") != 0 && strcmp(p->toks->v[i], "<EOF>") != 0) {
                if (strcmp(p->toks->v[i], "win32") == 0) p->uses_win32 = 1;
                i++;
            }
            if (i < n && strcmp(p->toks->v[i], ";") == 0) i++;
            continue;
        }
        if (strcmp(t, "@") == 0) { i += 2; continue; }
        if (strcmp(t, "extern") == 0 || strcmp(t, "externo") == 0) {
            i++;
            if (i < n && strncmp(p->toks->v[i], "S:", 2) == 0) i++;
            if (i < n && strcmp(p->toks->v[i], "(") == 0) {
                while (i < n && strcmp(p->toks->v[i], ")") != 0) i++;
                if (i < n) i++;
            }
            if (i < n && strcmp(p->toks->v[i], "{") == 0) {
                i++;
                while (i < n && strcmp(p->toks->v[i], "}") != 0 && strcmp(p->toks->v[i], "<EOF>") != 0) {
                    if (strcmp(p->toks->v[i], "fn") == 0 && i + 2 < n) {
                        const char *fn = p->toks->v[i + 1];
                        int ar = 0;
                        i += 2;
                        if (i < n && strcmp(p->toks->v[i], "(") == 0) {
                            int pd = 1; i++;
                            if (i < n && strcmp(p->toks->v[i], ")") != 0) ar = 1;
                            while (i < n && pd > 0) {
                                if (strcmp(p->toks->v[i], "(") == 0 || strcmp(p->toks->v[i], "[") == 0) pd++;
                                else if (strcmp(p->toks->v[i], ")") == 0 || strcmp(p->toks->v[i], "]") == 0) pd--;
                                else if (pd == 1 && strcmp(p->toks->v[i], ",") == 0 && i + 1 < n && strcmp(p->toks->v[i + 1], ")") != 0) ar++;
                                i++;
                            }
                        }
                        sym_add(&p->syms, fn, ar, 1);
                    }
                    while (i < n && strcmp(p->toks->v[i], ";") != 0 && strcmp(p->toks->v[i], "}") != 0) i++;
                    if (i < n && strcmp(p->toks->v[i], ";") == 0) i++;
                }
                if (i < n && strcmp(p->toks->v[i], "}") == 0) i++;
            } else if (i < n && strcmp(p->toks->v[i], "fn") == 0 && i + 2 < n) {
                const char *fn = p->toks->v[i + 1];
                int ar = 0;
                i += 2;
                if (i < n && strcmp(p->toks->v[i], "(") == 0) {
                    int pd = 1; i++;
                    if (i < n && strcmp(p->toks->v[i], ")") != 0) ar = 1;
                    while (i < n && pd > 0) {
                        if (strcmp(p->toks->v[i], "(") == 0 || strcmp(p->toks->v[i], "[") == 0) pd++;
                        else if (strcmp(p->toks->v[i], ")") == 0 || strcmp(p->toks->v[i], "]") == 0) pd--;
                        else if (pd == 1 && strcmp(p->toks->v[i], ",") == 0 && i + 1 < n && strcmp(p->toks->v[i + 1], ")") != 0) ar++;
                        i++;
                    }
                }
                sym_add(&p->syms, fn, ar, 1);
                while (i < n && strcmp(p->toks->v[i], ";") != 0) i++;
                if (i < n) i++;
            }
            continue;
        }
        if (strcmp(t, "fn") == 0 || strcmp(t, "operador") == 0 || strcmp(t, "operator") == 0) {
            if (i + 1 < n) {
                const char *fn = p->toks->v[i + 1];
                int ar = 0;
                i += 2;
                if (i < n && strcmp(p->toks->v[i], "(") == 0) {
                    int pd = 1; i++;
                    if (i < n && strcmp(p->toks->v[i], ")") != 0) ar = 1;
                    while (i < n && pd > 0) {
                        if (strcmp(p->toks->v[i], "(") == 0 || strcmp(p->toks->v[i], "[") == 0) pd++;
                        else if (strcmp(p->toks->v[i], ")") == 0 || strcmp(p->toks->v[i], "]") == 0) pd--;
                        else if (pd == 1 && strcmp(p->toks->v[i], ",") == 0 && i + 1 < n && strcmp(p->toks->v[i + 1], ")") != 0) ar++;
                        i++;
                    }
                }
                sym_add(&p->syms, fn, ar, 0);
                /* pula ate o fim do corpo { ... } */
                while (i < n && strcmp(p->toks->v[i], "{") != 0 && strcmp(p->toks->v[i], "<EOF>") != 0) i++;
                if (i < n && strcmp(p->toks->v[i], "{") == 0) {
                    int bd = 1; i++;
                    while (i < n && bd > 0) {
                        if (strcmp(p->toks->v[i], "{") == 0) bd++;
                        else if (strcmp(p->toks->v[i], "}") == 0) bd--;
                        i++;
                    }
                }
                continue;
            }
        }
        i++;
    }
}

static char *c_escape(const char *s) {
    Buf b;
    size_t i;
    buf_init(&b);
    for (i = 0; s[i]; i++) {
        unsigned char c = (unsigned char)s[i];
        if (c == '\\') buf_adds(&b, "\\\\");
        else if (c == '"') buf_adds(&b, "\\\"");
        else if (c == '\n') buf_adds(&b, "\\n");
        else if (c == '\r') buf_adds(&b, "\\r");
        else if (c == '\t') buf_adds(&b, "\\t");
        else buf_addc(&b, (char)c);
    }
    return buf_take(&b);
}

static char *join_args(StrList *args) {
    Buf b;
    int i;
    buf_init(&b);
    for (i = 0; i < args->n; i++) {
        if (i) buf_adds(&b, ", ");
        buf_adds(&b, args->v[i]);
    }
    return buf_take(&b);
}

static void parse_call_args(Parser *p, StrList *args) {
    sl_init(args);
    expect(p, "(");
    if (at(p, ")")) { p->pos++; return; }
    for (;;) {
        sl_push(args, emit_expr(p));
        if (at(p, ",")) {
            p->pos++;
            if (at(p, ")")) break;
            continue;
        }
        break;
    }
    expect(p, ")");
}

static char *emit_call_from_ident(Parser *p, const char *name, int line, int col, StrList *args) {
    Buf b;
    char *joined = join_args(args);
    const char *cname = NULL;
    char tmp[128];
    const BiSig *bi;
    int idx;
    if (strcmp(name, "imprimir") == 0 || strcmp(name, "print") == 0) {
        if (args->n == 0) cname = "ax_bi_imprimir";
        else if (args->n == 1) cname = "ax_bi_imprimir1";
        else if (args->n == 2) cname = "ax_bi_imprimir2";
        else if (args->n == 3) cname = "ax_bi_imprimir3";
        else {
            Buf nb;
            int ai;
            buf_init(&nb);
            buf_printf(&nb, "ax_bi_imprimirN(%d", args->n);
            for (ai = 0; ai < args->n; ai++) {
                buf_adds(&nb, ", ");
                buf_adds(&nb, args->v[ai]);
            }
            buf_addc(&nb, ')');
            free(joined);
            return buf_take(&nb);
        }
    } else if ((bi = find_bi(AX_SIMPLE_BI, name)) != NULL) {
        if (args->n < bi->min_a || (bi->max_a >= 0 && args->n > bi->max_a)) {
            axc_fail_loc("AXIA-E1002", line, col, "aridade incorreta no builtin '%s': esperado %d, recebido %d",
                         name, bi->min_a, args->n);
        }
        snprintf(tmp, sizeof(tmp), "ax_bi_%s", name);
        cname = tmp;
    } else if ((idx = sym_find(&p->syms, name)) >= 0) {
        if (args->n != p->syms.v[idx].arity) {
            axc_fail_loc("AXIA-E1002", line, col, "aridade incorreta na chamada '%s': esperado %d, recebido %d",
                         name, p->syms.v[idx].arity, args->n);
        }
        snprintf(tmp, sizeof(tmp), "ax_fn_%s", name);
        cname = tmp;
    } else {
        char hint[160];
        suggest_symbol(&p->syms, name, hint, sizeof(hint));
        axc_fail_loc("AXIA-E1001", line, col, "simbolo indefinido: funcao '%s' nao declarada%s", name, hint);
    }
    buf_init(&b);
    buf_adds(&b, cname);
    buf_addc(&b, '(');
    buf_adds(&b, joined);
    buf_addc(&b, ')');
    free(joined);
    return buf_take(&b);
}

static char *emit_primary(Parser *p) {
    const char *t = cur(p);
    int tl = cur_line(p), tc = cur_col(p);
    Buf b;
    if (strncmp(t, "S:", 2) == 0) {
        char *esc = c_escape(t + 2);
        buf_init(&b);
        buf_adds(&b, "ax_str(\"");
        buf_adds(&b, esc);
        buf_adds(&b, "\")");
        free(esc);
        p->pos++;
        return buf_take(&b);
    }
    if (strncmp(t, "F:", 2) == 0) {
        /* O lexer ja validou o decimal. Preservar o token como no Stage2. */
        buf_init(&b);
        buf_printf(&b, "ax_f64(%s)", t + 2);
        p->pos++;
        return buf_take(&b);
    }
    if (strcmp(t, "??") == 0) { p->pos++; return xstrdup("ax_int(0)"); }
    if (strcmp(t, "verdadeiro") == 0 || strcmp(t, "true") == 0) { p->pos++; return xstrdup("ax_bool(1)"); }
    if (strcmp(t, "falso") == 0 || strcmp(t, "false") == 0) { p->pos++; return xstrdup("ax_bool(0)"); }
    if (eh_digito((unsigned char)t[0])) {
        const char *q;
        for (q = t; *q; q++) if (!eh_digito((unsigned char)*q)) axc_fail_loc("AXIA-E0004", tl, tc, "numero invalido: %s", t);
        buf_init(&b);
        buf_adds(&b, "ax_int(");
        buf_adds(&b, t);
        buf_addc(&b, ')');
        p->pos++;
        return buf_take(&b);
    }
    if (strcmp(t, "(") == 0) {
        char *inner;
        p->pos++;
        inner = emit_expr(p);
        expect(p, ")");
        return inner;
    }
    if (strcmp(t, "[") == 0) {
        StrList els;
        char *joined;
        p->pos++;
        sl_init(&els);
        if (!at(p, "]")) {
            for (;;) {
                sl_push(&els, emit_expr(p));
                if (at(p, ",")) { p->pos++; if (at(p, "]")) break; continue; }
                break;
            }
        }
        expect(p, "]");
        if (els.n == 0) return xstrdup("ax_list_new()");
        joined = join_args(&els);
        buf_init(&b);
        buf_printf(&b, "ax_list_from(%d, ", els.n);
        buf_adds(&b, joined);
        buf_addc(&b, ')');
        free(joined);
        return buf_take(&b);
    }
    if (eh_alpha((unsigned char)t[0])) {
        char *name = expect_ident(p);
        if (at(p, ".")) {
            char *method;
            StrList args;
            const BiSig *bi = NULL;
            const char *prefix = NULL;
            p->pos++;
            if (!eh_alpha((unsigned char)cur(p)[0])) axc_fail_loc("AXIA-E0003", cur_line(p), cur_col(p), "metodo esperado apos '.'");
            method = expect_ident(p);
            if (!at(p, "(")) axc_fail_loc("AXIA-E0003", cur_line(p), cur_col(p), "chamada de metodo esperada para %s.%s", name, method);
            if (strcmp(name, "sistema") == 0) {
                bi = find_bi(AX_SYS_BI, method);
                prefix = "ax_bi_sistema_";
            } else if (strcmp(name, "win32") == 0) {
                p->uses_win32 = 1;
                bi = find_bi(AX_WIN32_BI, method);
                prefix = "ax_bi_win32_";
            } else {
                axc_fail_loc("AXIA-E1001", tl, tc, "namespace desconhecido '%s' em '%s.%s'", name, name, method);
            }
            if (!bi) axc_fail_loc("AXIA-E1001", tl, tc, "simbolo indefinido: '%s.%s' nao existe", name, method);
            parse_call_args(p, &args);
            if (args.n < bi->min_a || (bi->max_a >= 0 && args.n > bi->max_a)) {
                axc_fail_loc("AXIA-E1002", tl, tc, "aridade incorreta em '%s.%s': esperado %d, recebido %d",
                             name, method, bi->min_a, args.n);
            }
            {
                Buf ob;
                char *joined = join_args(&args);
                buf_init(&ob);
                buf_adds(&ob, prefix);
                buf_adds(&ob, method);
                buf_addc(&ob, '(');
                buf_adds(&ob, joined);
                buf_addc(&ob, ')');
                free(joined); free(method); free(name);
                return buf_take(&ob);
            }
        }
        if (at(p, "(")) {
            StrList args;
            char *out;
            parse_call_args(p, &args);
            out = emit_call_from_ident(p, name, tl, tc, &args);
            free(name);
            return out;
        }
        buf_init(&b);
        buf_adds(&b, "v_");
        buf_adds(&b, name);
        free(name);
        return buf_take(&b);
    }
    axc_fail_loc("AXIA-E0003", tl, tc, "expressao primaria invalida: '%s'", t);
    return NULL;
}

static char *emit_postfix(Parser *p) {
    char *expr = emit_primary(p);
    while (at(p, "as") || at(p, "como")) {
        char *tb;
        Buf b;
        p->pos++;
        tb = parse_tipo_base(p);
        buf_init(&b);
        if (strcmp(tb, "f64") == 0 || strcmp(tb, "Real") == 0) {
            buf_adds(&b, "ax_cast_f64("); buf_adds(&b, expr); buf_addc(&b, ')');
        } else if (strcmp(tb, "f32") == 0) {
            buf_adds(&b, "ax_cast_f32("); buf_adds(&b, expr); buf_addc(&b, ')');
        } else if (strcmp(tb, "i64") == 0 || strcmp(tb, "Inteiro") == 0 || strcmp(tb, "Natural") == 0) {
            buf_adds(&b, "ax_cast_i64("); buf_adds(&b, expr); buf_addc(&b, ')');
        } else if (strcmp(tb, "Texto") == 0) {
            buf_adds(&b, "ax_bi_texto("); buf_adds(&b, expr); buf_addc(&b, ')');
        } else {
            buf_adds(&b, expr);
        }
        free(tb);
        free(expr);
        expr = buf_take(&b);
    }
    return expr;
}

static char *emit_unary(Parser *p) {
    if (at(p, "-")) {
        char *e;
        Buf b;
        p->pos++;
        e = emit_unary(p);
        buf_init(&b);
        buf_adds(&b, "ax_neg(");
        buf_adds(&b, e);
        buf_addc(&b, ')');
        free(e);
        return buf_take(&b);
    }
    if (at(p, "!")) {
        char *e;
        Buf b;
        p->pos++;
        e = emit_unary(p);
        buf_init(&b);
        buf_adds(&b, "ax_not(");
        buf_adds(&b, e);
        buf_addc(&b, ')');
        free(e);
        return buf_take(&b);
    }
    return emit_postfix(p);
}

static char *wrap_bin(const char *fn, char *l, char *r) {
    Buf b;
    buf_init(&b);
    buf_adds(&b, fn);
    buf_addc(&b, '(');
    buf_adds(&b, l);
    buf_adds(&b, ", ");
    buf_adds(&b, r);
    buf_addc(&b, ')');
    free(l); free(r);
    return buf_take(&b);
}

static char *emit_mul(Parser *p) {
    char *left = emit_unary(p);
    while (at(p, "*") || at(p, "/") || at(p, "%")) {
        const char *op = cur(p);
        int tl = cur_line(p), tc = cur_col(p);
        char *right;
        p->pos++;
        right = emit_unary(p);
        if (strcmp(op, "*") == 0) {
            if (p->mul_zero) axc_fail_loc("AXIA-E1006", tl, tc, "@mul_zero/@no_mul violado: operador '*' presente");
            left = wrap_bin("ax_mul", left, right);
        } else if (strcmp(op, "/") == 0) left = wrap_bin("ax_div", left, right);
        else left = wrap_bin("ax_mod", left, right);
    }
    return left;
}
static char *emit_add(Parser *p) {
    char *left = emit_mul(p);
    while (at(p, "+") || at(p, "-")) {
        const char *op = cur(p);
        char *right;
        p->pos++;
        right = emit_mul(p);
        left = wrap_bin(strcmp(op, "+") == 0 ? "ax_add" : "ax_sub", left, right);
    }
    return left;
}
static char *emit_cmp(Parser *p) {
    char *left = emit_add(p);
    while (at(p, "<") || at(p, ">") || at(p, "<=") || at(p, ">=")) {
        const char *op = cur(p);
        char *right;
        const char *fn = strcmp(op, "<") == 0 ? "ax_lt" : (strcmp(op, ">") == 0 ? "ax_gt" :
                          (strcmp(op, "<=") == 0 ? "ax_le" : "ax_ge"));
        p->pos++;
        right = emit_add(p);
        left = wrap_bin(fn, left, right);
    }
    return left;
}
static char *emit_eq(Parser *p) {
    char *left = emit_cmp(p);
    while (at(p, "==") || at(p, "!=")) {
        const char *op = cur(p);
        char *right;
        p->pos++;
        right = emit_cmp(p);
        left = wrap_bin(strcmp(op, "==") == 0 ? "ax_eq" : "ax_neq", left, right);
    }
    return left;
}
static char *emit_and(Parser *p) {
    char *left = emit_eq(p);
    while (at(p, "&&")) {
        char *right;
        p->pos++;
        right = emit_eq(p);
        left = wrap_bin("ax_and", left, right);
    }
    return left;
}
static char *emit_or(Parser *p) {
    char *left = emit_and(p);
    while (at(p, "||")) {
        char *right;
        p->pos++;
        right = emit_and(p);
        left = wrap_bin("ax_or", left, right);
    }
    return left;
}
static char *emit_expr(Parser *p) { return emit_or(p); }

static char *parse_block(Parser *p) {
    Buf b;
    expect(p, "{");
    buf_init(&b);
    while (!at(p, "}")) {
        char *st;
        if (at(p, "<EOF>")) axc_fail("bloco sem '}' de fechamento");
        st = emit_stmt(p);
        buf_adds(&b, st);
        free(st);
    }
    p->pos++;
    return buf_take(&b);
}

static char *emit_stmt(Parser *p) {
    if (at(p, "let") || at(p, "deixe") || at(p, "mut") || at(p, "var")) {
        char *name, *init;
        Buf b;
        p->pos++;
        name = expect_ident(p);
        if (at(p, ":")) { p->pos++; skip_tipo(p); }
        expect(p, "=");
        init = emit_expr(p);
        expect(p, ";");
        buf_init(&b);
        buf_adds(&b, "  AX_LET(v_");
        buf_adds(&b, name);
        buf_adds(&b, ", ");
        buf_adds(&b, init);
        buf_adds(&b, ");\n");
        free(name); free(init);
        return buf_take(&b);
    }
    if (at(p, "se") || at(p, "if")) {
        char *cond, *then_code;
        Buf b;
        p->pos++;
        cond = emit_expr(p);
        then_code = parse_block(p);
        buf_init(&b);
        buf_adds(&b, "  { size_t __ax_cm = ax_tmp_mark(); int __ax_ok = ax_truthy(");
        buf_adds(&b, cond);
        buf_adds(&b, "); ax_tmp_drain(__ax_cm); if (__ax_ok) { AX_SCOPE_BEGIN\n");
        buf_adds(&b, then_code);
        buf_adds(&b, "  AX_SCOPE_END }");
        if (at(p, "senao") || at(p, "else")) {
            p->pos++;
            buf_adds(&b, " else { AX_SCOPE_BEGIN\n");
            if (at(p, "se") || at(p, "if")) {
                char *nested = emit_stmt(p);
                buf_adds(&b, nested);
                free(nested);
            } else {
                char *els = parse_block(p);
                buf_adds(&b, els);
                free(els);
            }
            buf_adds(&b, "  AX_SCOPE_END }");
        }
        buf_adds(&b, " }\n");
        free(cond); free(then_code);
        return buf_take(&b);
    }
    if (at(p, "retorne") || at(p, "return")) {
        Buf b;
        p->pos++;
        buf_init(&b);
        if (at(p, ";")) {
            p->pos++;
            buf_adds(&b, "  AX_RET_UNIT;\n");
            return buf_take(&b);
        }
        {
            char *e = emit_expr(p);
            expect(p, ";");
            buf_adds(&b, "  AX_RET(");
            buf_adds(&b, e);
            buf_adds(&b, ");\n");
            free(e);
        }
        return buf_take(&b);
    }
    if (at(p, "para") || at(p, "for")) {
        char *var, *it, *body;
        Buf b;
        p->pos++;
        var = expect_ident(p);
        expect_keyword(p, "em", "in", "'em/in'");
        it = emit_expr(p);
        body = parse_block(p);
        buf_init(&b);
        buf_adds(&b, "  { AX_SCOPE_BEGIN AX_LET(__it, ");
        buf_adds(&b, it);
        buf_adds(&b, "); for (long long __ix = 0; __ix < ax_list_len(__it); __ix = __ix + 1) { AX_SCOPE_BEGIN AX_LET(v_");
        buf_adds(&b, var);
        buf_adds(&b, ", ax_list_get(__it, ax_int(__ix)));\n");
        buf_adds(&b, body);
        buf_adds(&b, "  AX_SCOPE_END } AX_SCOPE_END }\n");
        free(var); free(it); free(body);
        return buf_take(&b);
    }
    if (at(p, "enquanto") || at(p, "while")) {
        char *cond, *body;
        Buf b;
        p->pos++;
        cond = emit_expr(p);
        body = parse_block(p);
        buf_init(&b);
        buf_adds(&b, "  for (;;) { size_t __ax_cm = ax_tmp_mark(); int __ax_ok = ax_truthy(");
        buf_adds(&b, cond);
        buf_adds(&b, "); ax_tmp_drain(__ax_cm); if (!__ax_ok) break; { AX_SCOPE_BEGIN\n");
        buf_adds(&b, body);
        buf_adds(&b, "  AX_SCOPE_END } }\n");
        free(cond); free(body);
        return buf_take(&b);
    }
    if (at(p, "arena")) {
        char *aname, *body;
        Buf b;
        p->pos++;
        aname = expect_ident(p);
        body = parse_block(p);
        buf_init(&b);
        buf_adds(&b, "  { AX_ARENA_BEGIN(");
        buf_adds(&b, aname);
        buf_adds(&b, ") AX_SCOPE_BEGIN\n");
        buf_adds(&b, body);
        buf_adds(&b, "  AX_SCOPE_END AX_ARENA_END(");
        buf_adds(&b, aname);
        buf_adds(&b, ") }\n");
        free(aname); free(body);
        return buf_take(&b);
    }
    if (eh_alpha((unsigned char)cur(p)[0]) && strcmp(peek(p, 1), "=") == 0) {
        char *name = expect_ident(p);
        char *val;
        Buf b;
        p->pos++;
        val = emit_expr(p);
        expect(p, ";");
        buf_init(&b);
        buf_adds(&b, "  AX_SET(v_");
        buf_adds(&b, name);
        buf_adds(&b, ", ");
        buf_adds(&b, val);
        buf_adds(&b, ");\n");
        free(name); free(val);
        return buf_take(&b);
    }
    {
        char *e = emit_expr(p);
        Buf b;
        expect(p, ";");
        buf_init(&b);
        buf_adds(&b, "  AX_EXPR(");
        buf_adds(&b, e);
        buf_adds(&b, ");\n");
        free(e);
        return buf_take(&b);
    }
}

static void check_mul_zero_body(Parser *p) {
    int depth = 0;
    int i = p->pos;
    for (; i < p->toks->n; i++) {
        const char *t = p->toks->v[i];
        if (strcmp(t, "{") == 0) depth++;
        else if (strcmp(t, "}") == 0) {
            depth--;
            if (depth == 0) return;
        } else if (strcmp(t, "*") == 0 && depth > 0) {
            axc_fail_loc("AXIA-E1006", p->toks->lines[i], p->toks->cols[i], "@mul_zero/@no_mul violado: operador '*' presente no corpo");
        }
    }
}

static const char *c_type_for_ext(const char *b) {
    if (!b || strcmp(b, "Unit") == 0) return "void";
    if (strcmp(b, "Inteiro") == 0 || strcmp(b, "i64") == 0 || strcmp(b, "Natural") == 0) return "long long";
    if (strcmp(b, "Real") == 0 || strcmp(b, "f64") == 0) return "double";
    if (strcmp(b, "f32") == 0) return "float";
    if (strcmp(b, "Booleano") == 0) return "int";
    if (strcmp(b, "Texto") == 0) return "const char *";
    return "void";
}

static char *parse_one_extern(Parser *p, const char *lib) {
    char *name, *ret_b = NULL;
    StrList pnames, ptypes;
    Buf b;
    int i;
    sl_init(&pnames); sl_init(&ptypes);
    expect(p, "fn");
    name = expect_ident(p);
    expect(p, "(");
    if (!at(p, ")")) {
        for (;;) {
            char *pn = expect_ident(p);
            char *pt;
            expect(p, ":");
            pt = parse_tipo_base(p);
            sl_push(&pnames, pn);
            sl_push(&ptypes, pt);
            if (at(p, ",")) { p->pos++; if (at(p, ")")) break; continue; }
            break;
        }
    }
    expect(p, ")");
    if (at(p, "->")) { p->pos++; ret_b = parse_tipo_base(p); }
    expect(p, ";");
    if (lib) add_link_lib(p, lib);
    buf_init(&b);
    buf_printf(&b, "extern %s %s(", c_type_for_ext(ret_b), name);
    if (pnames.n == 0) buf_adds(&b, "void");
    for (i = 0; i < pnames.n; i++) {
        if (i) buf_adds(&b, ", ");
        buf_printf(&b, "%s p_%s", c_type_for_ext(ptypes.v[i]), pnames.v[i]);
    }
    buf_adds(&b, ");\nstatic AxVal ax_fn_");
    buf_adds(&b, name);
    buf_addc(&b, '(');
    if (pnames.n == 0) buf_adds(&b, "void");
    for (i = 0; i < pnames.n; i++) {
        if (i) buf_adds(&b, ", ");
        buf_printf(&b, "AxVal v_%s", pnames.v[i]);
    }
    buf_adds(&b, ") { ");
    if (!ret_b || strcmp(ret_b, "Unit") == 0) {
        buf_printf(&b, "%s(", name);
    } else if (strcmp(ret_b, "Inteiro") == 0 || strcmp(ret_b, "i64") == 0 || strcmp(ret_b, "Natural") == 0) {
        buf_printf(&b, "return ax_int((long long)%s(", name);
    } else if (strcmp(ret_b, "Real") == 0 || strcmp(ret_b, "f64") == 0) {
        buf_printf(&b, "return ax_f64((double)%s(", name);
    } else if (strcmp(ret_b, "f32") == 0) {
        buf_printf(&b, "return ax_f32((float)%s(", name);
    } else if (strcmp(ret_b, "Booleano") == 0) {
        buf_printf(&b, "return ax_bool(%s(", name);
    } else if (strcmp(ret_b, "Texto") == 0) {
        buf_printf(&b, "return ax_str(%s(", name);
    } else {
        buf_printf(&b, "%s(", name);
    }
    for (i = 0; i < pnames.n; i++) {
        const char *pt = ptypes.v[i];
        if (i) buf_adds(&b, ", ");
        if (strcmp(pt, "Real") == 0 || strcmp(pt, "f64") == 0) buf_printf(&b, "ax_as_double(v_%s)", pnames.v[i]);
        else if (strcmp(pt, "f32") == 0) buf_printf(&b, "(float)ax_as_double(v_%s)", pnames.v[i]);
        else if (strcmp(pt, "Booleano") == 0) buf_printf(&b, "ax_truthy(v_%s)", pnames.v[i]);
        else if (strcmp(pt, "Texto") == 0) buf_printf(&b, "ax_cstr_ptr(&v_%s)", pnames.v[i]);
        else buf_printf(&b, "ax_as_i64(v_%s)", pnames.v[i]);
    }
    if (!ret_b || strcmp(ret_b, "Unit") == 0) buf_adds(&b, "); return ax_unit(); }");
    else if (strcmp(ret_b, "Booleano") == 0) buf_adds(&b, ") != 0); }");
    else buf_adds(&b, ")); }");
    free(name); free(ret_b);
    return buf_take(&b);
}

static char *build_params(StrList *params) {
    Buf b;
    int i;
    buf_init(&b);
    if (params->n == 0) { buf_adds(&b, "void"); return buf_take(&b); }
    for (i = 0; i < params->n; i++) {
        if (i) buf_adds(&b, ", ");
        buf_adds(&b, "AxVal v_");
        buf_adds(&b, params->v[i]);
    }
    return buf_take(&b);
}

static char *normalizar_fonte(const char *src) {
    Buf b;
    size_t i = 0;
    if ((unsigned char)src[0] == 0xEF && (unsigned char)src[1] == 0xBB && (unsigned char)src[2] == 0xBF) i = 3;
    buf_init(&b);
    while (src[i]) {
        if (src[i] == '\r') {
            if (src[i + 1] == '\n') i++;
            buf_addc(&b, '\n');
            i++;
        } else {
            buf_addc(&b, src[i]);
            i++;
        }
    }
    return buf_take(&b);
}

static char *compile_program(const char *src_raw) {
    StrList toks, protos, defs, names, externs;
    Parser p;
    size_t i;
    char *entry = NULL;
    char hex[65];
    char *out;
    char *src;
    Buf b;
    int saw_mul_zero;

    src = normalizar_fonte(src_raw);
    lex_source(src, &toks);
    p.toks = &toks;
    p.pos = 0;
    p.mul_zero = 0;
    p.uses_win32 = 0;
    sl_init(&p.link_libs);
    pass1_collect_symbols(&p);

    sl_init(&protos); sl_init(&defs); sl_init(&names); sl_init(&externs);
    while (!at(&p, "<EOF>")) {
        if (at(&p, "importar") || at(&p, "import")) {
            while (!at(&p, ";") && !at(&p, "<EOF>")) {
                if (at(&p, "win32")) p.uses_win32 = 1;
                p.pos++;
            }
            if (at(&p, ";")) p.pos++;
            continue;
        }
        if (at(&p, "extern") || at(&p, "externo")) {
            char *lib = NULL;
            p.pos++;
            if (strncmp(cur(&p), "S:", 2) == 0) p.pos++; /* ABI "C" */
            if (at(&p, "(")) {
                p.pos++;
                if (strncmp(cur(&p), "S:", 2) == 0) { lib = xstrdup(cur(&p) + 2); p.pos++; }
                expect(&p, ")");
            }
            if (at(&p, "{")) {
                p.pos++;
                while (!at(&p, "}") && !at(&p, "<EOF>")) {
                    sl_push(&externs, parse_one_extern(&p, lib));
                }
                expect(&p, "}");
            } else {
                sl_push(&externs, parse_one_extern(&p, lib));
            }
            free(lib);
            continue;
        }
        saw_mul_zero = 0;
        while (at(&p, "@")) {
            char *ann;
            p.pos++;
            ann = expect_ident(&p);
            if (!anotacao_valida(ann)) axc_fail_loc("AXIA-E1005", cur_line(&p), cur_col(&p), "anotacao desconhecida: @%s", ann);
            if (strcmp(ann, "mul_zero") == 0 || strcmp(ann, "no_mul") == 0) saw_mul_zero = 1;
            free(ann);
        }
        if (at(&p, "const")) axc_fail("const nao suportado no nucleo nativo");
        if (!(at(&p, "fn") || at(&p, "operador") || at(&p, "operator")))
            axc_fail_loc("AXIA-E0003", cur_line(&p), cur_col(&p), "esperado declaracao fn, encontrado '%s'", cur(&p));
        p.pos++;
        {
            char *name = expect_ident(&p);
            StrList params;
            char *params_s, *body, *proto, *defn;
            sl_init(&params);
            expect(&p, "(");
            if (!at(&p, ")")) {
                for (;;) {
                    char *pn = expect_ident(&p);
                    sl_push(&params, pn);
                    expect(&p, ":");
                    skip_tipo(&p);
                    if (at(&p, ",")) {
                        p.pos++;
                        if (at(&p, ")")) break;
                        continue;
                    }
                    break;
                }
            }
            expect(&p, ")");
            if (at(&p, "->")) { p.pos++; skip_tipo(&p); }
            if (!at(&p, "{")) axc_fail_loc("AXIA-E0003", cur_line(&p), cur_col(&p), "esperado '{' no corpo de %s", name);
            if (saw_mul_zero) check_mul_zero_body(&p);
            p.mul_zero = saw_mul_zero;
            body = parse_block(&p);
            p.mul_zero = 0;
            params_s = build_params(&params);
            {
                Buf pb, db;
                buf_init(&pb);
                buf_adds(&pb, "static AxVal ax_fn_");
                buf_adds(&pb, name);
                buf_addc(&pb, '(');
                buf_adds(&pb, params_s);
                buf_adds(&pb, ");");
                proto = buf_take(&pb);
                buf_init(&db);
                buf_adds(&db, "static AxVal ax_fn_");
                buf_adds(&db, name);
                buf_addc(&db, '(');
                buf_adds(&db, params_s);
                buf_adds(&db, ") {\n  AX_FN_BEGIN\n");
                buf_adds(&db, body);
                buf_adds(&db, "  AX_RET_UNIT;\n}");
                defn = buf_take(&db);
            }
            sl_push(&protos, proto);
            sl_push(&defs, defn);
            sl_push(&names, name);
            free(params_s); free(body);
        }
    }
    for (i = 0; i < (size_t)names.n; i++) {
        if (strcmp(names.v[i], "principais") == 0) entry = names.v[i];
    }
    if (!entry) {
        for (i = 0; i < (size_t)names.n; i++) if (strcmp(names.v[i], "main") == 0) entry = names.v[i];
    }
    if (!entry) axc_fail_loc("AXIA-E1009", 0, 0, "programa sem funcao principais/main");
    if (p.uses_win32) {
        add_link_lib(&p, "kernel32");
        add_link_lib(&p, "psapi");
    }
    axia_blake3_hex((const uint8_t *)src, strlen(src), hex);
    buf_init(&b);
    buf_adds(&b, "/* AXIA NATIVE C99 - gerado por axia_c0/Axia Core (deterministico) */\n");
    buf_adds(&b, "/* AXIA-BLAKE3: ");
    buf_adds(&b, hex);
    buf_adds(&b, " */\n");
    if (p.link_libs.n > 0) {
        buf_adds(&b, "/* AXIA-LINK:");
        for (i = 0; i < (size_t)p.link_libs.n; i++) {
            buf_adds(&b, " -l");
            buf_adds(&b, p.link_libs.v[i]);
        }
        buf_adds(&b, " */\n");
    }
    if (p.uses_win32) buf_adds(&b, "#define AXIA_USE_WIN32 1\n");
    buf_adds(&b, "#include \"axia_native.h\"\n\n");
    for (i = 0; i < (size_t)externs.n; i++) { buf_adds(&b, externs.v[i]); buf_addc(&b, '\n'); }
    if (externs.n > 0) buf_addc(&b, '\n');
    for (i = 0; i < (size_t)protos.n; i++) { buf_adds(&b, protos.v[i]); buf_addc(&b, '\n'); }
    buf_addc(&b, '\n');
    for (i = 0; i < (size_t)defs.n; i++) { buf_adds(&b, defs.v[i]); buf_adds(&b, "\n\n"); }
    buf_adds(&b, "int main(int argc, char **argv) {\n  ax_set_args(argc, argv);\n  AxVal __ret = ax_fn_");
    buf_adds(&b, entry);
    buf_adds(&b, "();\n  ax_emit_result(__ret);\n  return 0;\n}\n");
    out = buf_take(&b);
    return out;
}

static char *read_file_all(const char *path) {
    FILE *f = fopen(path, "rb");
    long sz;
    char *buf;
    size_t got;
    if (!f) axc_fail("nao foi possivel abrir '%s'", path);
    fseek(f, 0, SEEK_END); sz = ftell(f); fseek(f, 0, SEEK_SET);
    if (sz < 0) sz = 0;
    buf = (char *)malloc((size_t)sz + 1);
    if (!buf) exit(2);
    got = fread(buf, 1, (size_t)sz, f);
    buf[got] = '\0';
    fclose(f);
    return buf;
}

static void write_file_all(const char *path, const char *data) {
    FILE *f = fopen(path, "wb");
    size_t n = strlen(data);
    if (!f) axc_fail("nao foi possivel escrever '%s'", path);
    if (n) fwrite(data, 1, n, f);
    fclose(f);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "uso: axia_c0 version | check <src.ax> | compile <src.ax> -o <out.c> | hash <src.ax>\n");
        return 2;
    }
    if (strcmp(argv[1], "version") == 0) {
        printf("axia_c0 0.7.5\n");
        return 0;
    }
    if (strcmp(argv[1], "hash") == 0 && argc >= 3) {
        char *src = read_file_all(argv[2]);
        char hex[65];
        axia_blake3_hex((const uint8_t *)src, strlen(src), hex);
        printf("%s\n", hex);
        free(src);
        return 0;
    }
    if (strcmp(argv[1], "check") == 0 && argc >= 3) {
        char *src;
        char *c;
        axc_source_name = argv[2];
        src = read_file_all(argv[2]);
        c = compile_program(src);
        free(c); free(src);
        printf("status: OK\n");
        return 0;
    }
    if (strcmp(argv[1], "compile") == 0 && argc >= 4) {
        const char *src_path = argv[2];
        const char *out_path = NULL;
        char *src, *c;
        axc_source_name = src_path;
        if (argc >= 5 && strcmp(argv[3], "-o") == 0) out_path = argv[4];
        else out_path = argv[3];
        src = read_file_all(src_path);
        c = compile_program(src);
        write_file_all(out_path, c);
        free(c); free(src);
        return 0;
    }
    fprintf(stderr, "axia_c0: argumentos invalidos\n");
    return 2;
}
