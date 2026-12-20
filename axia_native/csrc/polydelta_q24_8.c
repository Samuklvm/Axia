/* PolyDelta — layout declarativo Box/Flexbox em ponto fixo Q24.8.
 * 0 instruções MUL e 0 instruções DIV no assembly (somas, shifts e subtrações).
 * Atualização incremental DBSP: delta zero => zero recálculo (fast-path). */
#include <stdint.h>

#define AXPD_ONE 256

typedef struct {
    int32_t x, y, w, h;
    int32_t min_w, min_h;
    int32_t margin_l, margin_r, margin_t, margin_b;
    int32_t gap, grow, basis, dir;
    int32_t dirty, flags;
} AxPdNode;

typedef struct {
    int64_t nodes_recalc;
    int64_t zero_fastpath;
    int64_t layouts;
    int64_t last_delta_nonzero;
} AxPdStats;

static AxPdStats g_axpd_stats = {0, 0, 0, 0};

static uint64_t axpd_abs64(int64_t x) {
    if (x < 0) return (uint64_t)(-(x + 1)) + 1u;
    return (uint64_t)x;
}

/* Multiplicação inteira 0-MUL (shift-add). */
static int64_t axpd_mul64(int64_t a, int64_t b) {
    int neg = 0;
    uint64_t ua, ub, r = 0;
    if (a < 0) { ua = axpd_abs64(a); neg = !neg; } else ua = (uint64_t)a;
    if (b < 0) { ub = axpd_abs64(b); neg = !neg; } else ub = (uint64_t)b;
    while (ub != 0u) {
        if (ub & 1u) r += ua;
        ua <<= 1;
        ub >>= 1;
    }
    return neg ? -(int64_t)r : (int64_t)r;
}

/* Divisão inteira truncada 0-DIV (divisão longa binária por shifts/subtrações). */
static int64_t axpd_div64(int64_t a, int64_t b) {
    int neg = 0;
    uint64_t ua, ub, q = 0, r = 0;
    int i;
    if (b == 0) return 0;
    if (a < 0) { ua = axpd_abs64(a); neg = !neg; } else ua = (uint64_t)a;
    if (b < 0) { ub = axpd_abs64(b); neg = !neg; } else ub = (uint64_t)b;
    for (i = 63; i >= 0; i--) {
        r = (r << 1) | ((ua >> i) & 1u);
        if (r >= ub) {
            r -= ub;
            q |= ((uint64_t)1 << i);
        }
    }
    return neg ? -(int64_t)q : (int64_t)q;
}

int32_t axpd_add(int32_t a, int32_t b) { return (int32_t)((int64_t)a + (int64_t)b); }
int32_t axpd_sub(int32_t a, int32_t b) { return (int32_t)((int64_t)a - (int64_t)b); }
int32_t axpd_max(int32_t a, int32_t b) { return a > b ? a : b; }
int32_t axpd_min(int32_t a, int32_t b) { return a < b ? a : b; }
int32_t axpd_q24_8_mul(int32_t a, int32_t b) {
    return (int32_t)(axpd_div64(axpd_mul64((int64_t)a, (int64_t)b), AXPD_ONE));
}
int32_t axpd_q24_8_div(int32_t a, int32_t b) {
    return (int32_t)(axpd_div64(axpd_mul64((int64_t)a, AXPD_ONE), (int64_t)b));
}

/* Layout linear/flexbox horizontal em Q24.8. */
int32_t axpd_layout_row(AxPdNode *nodes, int32_t count, int32_t container_w, int32_t gap) {
    int32_t i;
    int64_t total_gap = 0, total_margins = 0, total_grow = 0;
    int64_t avail;
    int64_t cursor = 0;
    g_axpd_stats.nodes_recalc = 0;
    g_axpd_stats.layouts++;
    if (!nodes || count <= 0) return 0;
    if (count > 1) total_gap = axpd_mul64((int64_t)gap, (int64_t)(count - 1));
    for (i = 0; i < count; i++) {
        total_margins += (int64_t)nodes[i].margin_l + (int64_t)nodes[i].margin_r;
        if (nodes[i].grow > 0) total_grow += (int64_t)nodes[i].grow;
    }
    if (total_grow <= 0) total_grow = (int64_t)count;
    avail = (int64_t)container_w - total_margins - total_gap;
    if (avail < 0) avail = 0;
    for (i = 0; i < count; i++) {
        int64_t g = nodes[i].grow > 0 ? (int64_t)nodes[i].grow : 1;
        int64_t extra = axpd_div64(axpd_mul64(avail, g), total_grow);
        int64_t w = (int64_t)nodes[i].basis + extra;
        if (w < (int64_t)nodes[i].min_w) w = (int64_t)nodes[i].min_w;
        cursor += (int64_t)nodes[i].margin_l;
        nodes[i].x = (int32_t)cursor;
        nodes[i].y = nodes[i].margin_t;
        nodes[i].w = (int32_t)w;
        nodes[i].h = nodes[i].min_h > 0 ? nodes[i].min_h : AXPD_ONE;
        cursor += w + (int64_t)nodes[i].margin_r;
        if (i + 1 < count) cursor += (int64_t)gap;
        g_axpd_stats.nodes_recalc++;
    }
    return (int32_t)cursor;
}

/* Layout linear/flexbox vertical (coluna) em Q24.8. */
int32_t axpd_layout_col(AxPdNode *nodes, int32_t count, int32_t container_h, int32_t gap) {
    int32_t i;
    int64_t total_gap = 0, total_margins = 0, total_grow = 0;
    int64_t avail;
    int64_t cursor = 0;
    g_axpd_stats.nodes_recalc = 0;
    g_axpd_stats.layouts++;
    if (!nodes || count <= 0) return 0;
    if (count > 1) total_gap = axpd_mul64((int64_t)gap, (int64_t)(count - 1));
    for (i = 0; i < count; i++) {
        total_margins += (int64_t)nodes[i].margin_t + (int64_t)nodes[i].margin_b;
        if (nodes[i].grow > 0) total_grow += (int64_t)nodes[i].grow;
    }
    if (total_grow <= 0) total_grow = (int64_t)count;
    avail = (int64_t)container_h - total_margins - total_gap;
    if (avail < 0) avail = 0;
    for (i = 0; i < count; i++) {
        int64_t g = nodes[i].grow > 0 ? (int64_t)nodes[i].grow : 1;
        int64_t extra = axpd_div64(axpd_mul64(avail, g), total_grow);
        int64_t h = (int64_t)nodes[i].basis + extra;
        if (h < (int64_t)nodes[i].min_h) h = (int64_t)nodes[i].min_h;
        cursor += (int64_t)nodes[i].margin_t;
        nodes[i].y = (int32_t)cursor;
        nodes[i].x = nodes[i].margin_l;
        nodes[i].h = (int32_t)h;
        nodes[i].w = nodes[i].min_w > 0 ? nodes[i].min_w : AXPD_ONE;
        cursor += h + (int64_t)nodes[i].margin_b;
        if (i + 1 < count) cursor += (int64_t)gap;
        g_axpd_stats.nodes_recalc++;
    }
    return (int32_t)cursor;
}

/* Atualização incremental DBSP: translação delta (dx,dy) em Q24.8.
 * Δx = Δy = 0 => fast-path sem tocar nos nós (zero recálculo). */
int32_t axpd_update_delta(AxPdNode *nodes, int32_t count, int32_t dx, int32_t dy) {
    int32_t i;
    g_axpd_stats.nodes_recalc = 0;
    if (dx == 0 && dy == 0) {
        g_axpd_stats.zero_fastpath++;
        g_axpd_stats.last_delta_nonzero = 0;
        return 0;
    }
    if (!nodes || count <= 0) return 0;
    for (i = 0; i < count; i++) {
        nodes[i].x = (int32_t)((int64_t)nodes[i].x + (int64_t)dx);
        nodes[i].y = (int32_t)((int64_t)nodes[i].y + (int64_t)dy);
        g_axpd_stats.nodes_recalc++;
    }
    g_axpd_stats.last_delta_nonzero = 1;
    return count;
}

int64_t axpd_get_nodes_recalc(void) { return g_axpd_stats.nodes_recalc; }
int64_t axpd_get_zero_fastpath(void) { return g_axpd_stats.zero_fastpath; }
int64_t axpd_get_layouts(void) { return g_axpd_stats.layouts; }
int64_t axpd_get_last_delta_nonzero(void) { return g_axpd_stats.last_delta_nonzero; }
void axpd_reset_stats(void) { g_axpd_stats.nodes_recalc = 0; g_axpd_stats.zero_fastpath = 0; g_axpd_stats.layouts = 0; g_axpd_stats.last_delta_nonzero = 0; }
int32_t axpd_struct_size(void) { return (int32_t)sizeof(AxPdNode); }
