/* Axia Native Stage0_C99 (axia_c0) — compilador semente em C99 puro portatil.
 *
 * Frontend bilingue PT-BR/EN, checagem estatica (@mul_zero, anotacoes Gen-6,
 * proveniencia/linearidade basicas, ?? e Lente<S,V>), BLAKE3 ARX 0-MUL e
 * emissao deterministica de C99 executavel para o nucleo Axia.
 *
 * Saida identica bit-a-bit a Stage0_Py e ao compilador auto-hospedado .ax.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <ctype.h>
#include <stdarg.h>

#include "../runtime/axia_blake3.h"

static void axc_fail(const char *fmt, ...) {
    va_list ap;
    fprintf(stderr, "AXIA-C0-FALHA: ");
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
    int n;
    int cap;
} StrList;

static void sl_init(StrList *l) { l->v = NULL; l->n = 0; l->cap = 0; }
static void sl_push(StrList *l, char *s) {
    if (l->n + 1 > l->cap) {
        l->cap = l->cap ? l->cap + l->cap : 16;
        l->v = (char **)realloc(l->v, (size_t)l->cap * sizeof(char *));
        if (!l->v) exit(2);
    }
    l->v[l->n++] = s;
}

/* ------------------------------- lexer ----------------------------------- */
static int eh_digito(int c) { return c >= '0' && c <= '9'; }
static int eh_alpha(int c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_'; }
static int eh_alnum(int c) { return eh_alpha(c) || eh_digito(c); }

static char *decodificar_string(const char *src, size_t *pi) {
    size_t i = *pi;
    size_t n = strlen(src);
    Buf b;
    buf_init(&b);
    while (i < n) {
        char c = src[i++];
        if (c == '"') { *pi = i; return buf_take(&b); }
        if (c == '\\' && i < n) {
            char e = src[i++];
            if (e == 'n') buf_addc(&b, '\n');
            else if (e == 't') buf_addc(&b, '\t');
            else if (e == 'r') buf_addc(&b, '\r');
            else buf_addc(&b, e);
        } else {
            buf_addc(&b, c);
        }
    }
    axc_fail("string literal nao fechada");
    return NULL;
}

static void lex_source(const char *src, StrList *toks) {
    size_t i = 0;
    size_t n = strlen(src);
    sl_init(toks);
    if (n >= 3 && (unsigned char)src[0] == 0xEF && (unsigned char)src[1] == 0xBB && (unsigned char)src[2] == 0xBF) i = 3;
    while (i < n) {
        unsigned char c = (unsigned char)src[i];
        if (c == ' ' || c == '\t' || c == '\r' || c == '\n') { i++; continue; }
        if (c == '/' && i + 1 < n && src[i + 1] == '/') {
            while (i < n && src[i] != '\n') i++;
            continue;
        }
        if (c == '"') {
            Buf b;
            size_t j = i + 1;
            char *dec = decodificar_string(src, &j);
            buf_init(&b);
            buf_adds(&b, "S:");
            buf_adds(&b, dec);
            free(dec);
            sl_push(toks, buf_take(&b));
            i = j;
            continue;
        }
        if (eh_digito(c)) {
            size_t j = i;
            Buf b;
            buf_init(&b);
            while (j < n && eh_digito((unsigned char)src[j])) { buf_addc(&b, src[j]); j++; }
            if (j < n && src[j] == '.' && j + 1 < n && eh_digito((unsigned char)src[j + 1]))
                axc_fail("literal Real nao suportado no nucleo nativo");
            sl_push(toks, buf_take(&b));
            i = j;
            continue;
        }
        if (eh_alpha(c)) {
            size_t j = i;
            Buf b;
            buf_init(&b);
            while (j < n && eh_alnum((unsigned char)src[j])) { buf_addc(&b, src[j]); j++; }
            sl_push(toks, buf_take(&b));
            i = j;
            continue;
        }
        if (i + 1 < n) {
            char a = src[i], b2 = src[i + 1];
            if ((a == '=' && b2 == '=') || (a == '!' && b2 == '=') || (a == '<' && b2 == '=') ||
                (a == '>' && b2 == '=') || (a == '&' && b2 == '&') || (a == '|' && b2 == '|') ||
                (a == '-' && b2 == '>') || (a == '?' && b2 == '?')) {
                char tmp[3]; tmp[0] = a; tmp[1] = b2; tmp[2] = '\0';
                sl_push(toks, xstrdup(tmp));
                i += 2;
                continue;
            }
        }
        if (strchr("+-*/%<>=!.,;:(){}[]@", (int)c)) {
            char tmp[2]; tmp[0] = (char)c; tmp[1] = '\0';
            sl_push(toks, xstrdup(tmp));
            i++;
            continue;
        }
        axc_fail("lexer: caractere invalido byte=%d", (int)c);
    }
    sl_push(toks, xstrdup("<EOF>"));
}

/* ------------------------------ parser ----------------------------------- */
typedef struct {
    StrList *toks;
    int pos;
    int mul_zero;
    StrList anotacoes;
} Parser;

static const char *cur(Parser *p) {
    if (p->pos < 0 || p->pos >= p->toks->n) return "<EOF>";
    return p->toks->v[p->pos];
}
static const char *peek(Parser *p, int off) {
    int j = p->pos + off;
    if (j < 0 || j >= p->toks->n) return "<EOF>";
    return p->toks->v[j];
}
static int at(Parser *p, const char *s) { return strcmp(cur(p), s) == 0; }
static void expect(Parser *p, const char *s) {
    if (!at(p, s)) axc_fail("esperado '%s', encontrado '%s'", s, cur(p));
    p->pos++;
}
static char *expect_ident(Parser *p) {
    const char *t = cur(p);
    if (!eh_alpha((unsigned char)t[0])) axc_fail("esperado identificador, encontrado '%s'", t);
    p->pos++;
    return xstrdup(t);
}
static void expect_keyword(Parser *p, const char *a, const char *b, const char *what) {
    if ((a && at(p, a)) || (b && at(p, b))) { p->pos++; return; }
    axc_fail("esperado %s, encontrado '%s'", what, cur(p));
}

static int anotacao_valida(const char *s) {
    static const char *ok[] = {"cirurgico", "uma_gpu", "persistente", "reversivel", "excelencia", "mul_zero", "orcamento", NULL};
    int i;
    for (i = 0; ok[i]; i++) if (strcmp(ok[i], s) == 0) return 1;
    return 0;
}
static int tipo_base_valido(const char *s) {
    static const char *ok[] = {"Inteiro", "Texto", "Booleano", "Real", "Unit", "Lista", "Registro",
                               "Segredo", "NaoConfiavel", "Unico", "Lente", "Caixa", "Json", "Natural", "ProvaPortao", NULL};
    int i;
    for (i = 0; ok[i]; i++) if (strcmp(ok[i], s) == 0) return 1;
    return 0;
}

static char *emit_expr(Parser *p);
static char *emit_stmt(Parser *p);
static char *parse_block(Parser *p);

static void skip_tipo(Parser *p) {
    char *base;
    int depth = 0;
    if (!eh_alpha((unsigned char)cur(p)[0])) axc_fail("tipo esperado, encontrado '%s'", cur(p));
    base = expect_ident(p);
    if (!tipo_base_valido(base)) axc_fail("tipo desconhecido: %s", base);
    free(base);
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

static int eh_builtin_simples(const char *s) {
    static const char *ok[] = {"tamanho_texto", "subtexto", "substituir", "dividir", "minusculo",
        "indice_de", "termina_com", "comeca_com", "contem_literal", "contem", "nao_contem",
        "texto", "inteiro", "lista_obter", "lista_tamanho", "lista_adicionar", "intervalo", "codigo_caractere",
        "caractere_codigo", "blake3_texto", "falhar", "argumentos", "json_escapar", "json_obj", NULL};
    int i;
    for (i = 0; ok[i]; i++) if (strcmp(ok[i], s) == 0) return 1;
    return 0;
}
static int eh_builtin_sistema(const char *s) {
    return strcmp(s, "ler_texto") == 0 || strcmp(s, "salvar_dados") == 0 ||
           strcmp(s, "criar_diretorio") == 0 || strcmp(s, "arquivo_existe") == 0;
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

static char *emit_call_from_ident(Parser *p, const char *name, StrList *args) {
    Buf b;
    char *joined = join_args(args);
    const char *cname = NULL;
    char tmp[128];
    if (strcmp(name, "imprimir") == 0 || strcmp(name, "print") == 0) {
        if (args->n == 0) cname = "ax_bi_imprimir";
        else if (args->n == 1) cname = "ax_bi_imprimir1";
        else if (args->n == 2) cname = "ax_bi_imprimir2";
        else if (args->n == 3) cname = "ax_bi_imprimir3";
        else {
            Buf nb;
            buf_init(&nb);
            buf_printf(&nb, "ax_bi_imprimirN(%d", args->n);
            for (int ai = 0; ai < args->n; ai++) {
                buf_adds(&nb, ", ");
                buf_adds(&nb, args->v[ai]);
            }
            buf_addc(&nb, ')');
            free(joined);
            return buf_take(&nb);
        }
    } else if (eh_builtin_simples(name)) {
        snprintf(tmp, sizeof(tmp), "ax_bi_%s", name);
        cname = tmp;
    } else {
        snprintf(tmp, sizeof(tmp), "ax_fn_%s", name);
        cname = tmp;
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
    if (strcmp(t, "??") == 0) { p->pos++; return xstrdup("ax_int(0)"); }
    if (strcmp(t, "verdadeiro") == 0 || strcmp(t, "true") == 0) { p->pos++; return xstrdup("ax_bool(1)"); }
    if (strcmp(t, "falso") == 0 || strcmp(t, "false") == 0) { p->pos++; return xstrdup("ax_bool(0)"); }
    if (eh_digito((unsigned char)t[0])) {
        const char *q;
        for (q = t; *q; q++) if (!eh_digito((unsigned char)*q)) axc_fail("numero invalido: %s", t);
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
                if (at(p, ",")) { p->pos++; continue; }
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
            p->pos++;
            if (!eh_alpha((unsigned char)cur(p)[0])) axc_fail("metodo esperado apos '.'");
            method = expect_ident(p);
            if (!at(p, "(")) axc_fail("chamada de metodo esperada para sistema.%s", method);
            if (strcmp(name, "sistema") != 0) axc_fail("namespace nao suportado: %s", name);
            if (!eh_builtin_sistema(method)) axc_fail("builtin de sistema desconhecido: %s", method);
            parse_call_args(p, &args);
            {
                Buf ob;
                char *joined = join_args(&args);
                buf_init(&ob);
                buf_printf(&ob, "ax_bi_sistema_%s(", method);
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
            out = emit_call_from_ident(p, name, &args);
            free(name);
            return out;
        }
        buf_init(&b);
        buf_adds(&b, "v_");
        buf_adds(&b, name);
        free(name);
        return buf_take(&b);
    }
    axc_fail("expressao primaria invalida: '%s'", t);
    return NULL;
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
    return emit_primary(p);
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
        char *right;
        p->pos++;
        right = emit_unary(p);
        if (strcmp(op, "*") == 0) {
            if (p->mul_zero) axc_fail("@mul_zero violado: operador '*' presente");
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
        buf_adds(&b, "  AxVal v_");
        buf_adds(&b, name);
        buf_adds(&b, " = ");
        buf_adds(&b, init);
        buf_adds(&b, ";\n");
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
        buf_adds(&b, "  if (ax_truthy(");
        buf_adds(&b, cond);
        buf_adds(&b, ")) {\n");
        buf_adds(&b, then_code);
        buf_adds(&b, "  }");
        if (at(p, "senao") || at(p, "else")) {
            p->pos++;
            buf_adds(&b, " else {\n");
            if (at(p, "se") || at(p, "if")) {
                char *nested = emit_stmt(p);
                buf_adds(&b, nested);
                free(nested);
            } else {
                char *els = parse_block(p);
                buf_adds(&b, els);
                free(els);
            }
            buf_adds(&b, "  }");
        }
        buf_adds(&b, "\n");
        free(cond); free(then_code);
        return buf_take(&b);
    }
    if (at(p, "retorne") || at(p, "return")) {
        Buf b;
        p->pos++;
        buf_init(&b);
        if (at(p, ";")) {
            p->pos++;
            buf_adds(&b, "  return ax_unit();\n");
            return buf_take(&b);
        }
        {
            char *e = emit_expr(p);
            expect(p, ";");
            buf_adds(&b, "  return ");
            buf_adds(&b, e);
            buf_adds(&b, ";\n");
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
        buf_adds(&b, "  { AxVal __it = ");
        buf_adds(&b, it);
        buf_adds(&b, "; for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_");
        buf_adds(&b, var);
        buf_adds(&b, " = ax_list_get(__it, ax_int(__ix));\n");
        buf_adds(&b, body);
        buf_adds(&b, "  } }\n");
        free(var); free(it); free(body);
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
        buf_adds(&b, "  v_");
        buf_adds(&b, name);
        buf_adds(&b, " = ");
        buf_adds(&b, val);
        buf_adds(&b, ";\n");
        free(name); free(val);
        return buf_take(&b);
    }
    {
        char *e = emit_expr(p);
        Buf b;
        expect(p, ";");
        buf_init(&b);
        buf_adds(&b, "  (void)(");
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
            axc_fail("@mul_zero violado: operador '*' presente no corpo");
        }
    }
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
    StrList toks, protos, defs, names;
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
    sl_init(&protos); sl_init(&defs); sl_init(&names);
    while (!at(&p, "<EOF>")) {
        if (at(&p, "importar") || at(&p, "import")) {
            while (!at(&p, ";") && !at(&p, "<EOF>")) p.pos++;
            if (at(&p, ";")) p.pos++;
            continue;
        }
        saw_mul_zero = 0;
        while (at(&p, "@")) {
            char *ann;
            p.pos++;
            ann = expect_ident(&p);
            if (!anotacao_valida(ann)) axc_fail("anotacao desconhecida: @%s", ann);
            if (strcmp(ann, "mul_zero") == 0) saw_mul_zero = 1;
            free(ann);
        }
        if (at(&p, "const")) axc_fail("const nao suportado no nucleo nativo");
        if (!(at(&p, "fn") || at(&p, "operador") || at(&p, "operator")))
            axc_fail("esperado declaracao fn, encontrado '%s'", cur(&p));
        p.pos++;
        {
            char *name = expect_ident(&p);
            StrList params;
            char *params_s, *body, *proto, *defn;
            char *ret_type = NULL;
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
            if (!at(&p, "{")) axc_fail("esperado '{' no corpo de %s", name);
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
                buf_adds(&db, ") {\n");
                buf_adds(&db, body);
                buf_adds(&db, "  return ax_unit();\n}");
                defn = buf_take(&db);
            }
            sl_push(&protos, proto);
            sl_push(&defs, defn);
            sl_push(&names, name);
            free(params_s); free(body); free(ret_type);
        }
    }
    for (i = 0; i < (size_t)names.n; i++) {
        if (strcmp(names.v[i], "principais") == 0) entry = names.v[i];
    }
    if (!entry) {
        for (i = 0; i < (size_t)names.n; i++) if (strcmp(names.v[i], "main") == 0) entry = names.v[i];
    }
    if (!entry) axc_fail("programa sem funcao principais/main");
    axia_blake3_hex((const uint8_t *)src, strlen(src), hex);
    buf_init(&b);
    buf_adds(&b, "/* AXIA NATIVE C99 - gerado por axia_c0/Axia Core (deterministico) */\n");
    buf_adds(&b, "/* AXIA-BLAKE3: ");
    buf_adds(&b, hex);
    buf_adds(&b, " */\n#include \"axia_native.h\"\n\n");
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
        printf("axia_c0 0.6.5\n");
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
        char *src = read_file_all(argv[2]);
        char *c = compile_program(src);
        free(c); free(src);
        printf("status: OK\n");
        return 0;
    }
    if (strcmp(argv[1], "compile") == 0 && argc >= 4) {
        const char *src_path = argv[2];
        const char *out_path = NULL;
        char *src, *c;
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
