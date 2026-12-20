/* EXP-028 — FluxoAV DSP Musical MUL = 0 (CIC-3 Caminho Duplo + Croma + BPM)
 * Todo produto inteiro e feito por soma de deslocamentos (shift-add); o
 * assembly gerado nao contem nenhuma instrucao mul/imul/pmul/vpmul/vfmadd.
 */
#include <stdint.h>
#include <stddef.h>

int32_t axia_dsp_abi_version(void) { return 1; }

static inline int64_t dsp_mul_sa64(int32_t a, int32_t b) {
    int neg = 0;
    int64_t ua = (int64_t)a;
    int64_t bb = (int64_t)b;
    if (ua < 0) { ua = -ua; neg ^= 1; }
    if (bb < 0) { bb = -bb; neg ^= 1; }
    int64_t acc = 0;
    while (ua) {
        if (ua & 1) acc += bb;
        ua >>= 1;
        bb <<= 1;
    }
    return neg ? -acc : acc;
}

/* CIC-3 caminho duplo: 3 integradores -> decimacao -> 3 combs. */
int32_t axia_cic3_dualpath(const int32_t *pcm, int32_t n, int32_t decim,
                           int32_t *out_env, int32_t max_out) {
    if (decim <= 0) return 0;
    int64_t i1 = 0, i2 = 0, i3 = 0;
    int64_t p0a = 0, p0b = 0;   /* atrasos do comb 1 (taxa decimada) */
    int64_t p1a = 0, p1b = 0;   /* comb 2 */
    int64_t p2a = 0, p2b = 0;   /* comb 3 */
    int32_t out_n = 0;
    int32_t cnt = 0;
    const int32_t *p = pcm;
    for (int32_t k = 0; k < n; k++) {
        int64_t x = (int64_t)(*p++);
        i1 += x;
        i2 += i1;
        i3 += i2;
        cnt++;
        if (cnt >= decim) {
            cnt = 0;
            int64_t d = i3 >> 20;
            int64_t c1 = d - p0a; p0a = d;
            int64_t c2 = c1 - p1a; p1a = c1;
            int64_t c3 = c2 - p2a; p2a = c2;
            (void)p0b; (void)p1b; (void)p2b;
            int64_t v = c3 < 0 ? -c3 : c3;
            if (out_n < max_out) out_env[out_n++] = (int32_t)(v > 2147483647 ? 2147483647 : v);
        }
    }
    return out_n;
}

/* Envelope de energia por frame: soma de |pcm| (0 MUL). */
int32_t axia_dsp_envelope(const int16_t *pcm, int32_t n, int32_t hop,
                          int32_t *out_env, int32_t max_frames) {
    if (hop <= 0) return 0;
    int32_t frames = 0;
    const int16_t *p = pcm;
    int32_t remaining = n;
    while (remaining >= hop && frames < max_frames) {
        int32_t acc = 0;
        for (int32_t i = 0; i < hop; i++) {
            int32_t v = (int32_t)(*p++);
            if (v < 0) v = -v;
            acc += v;
        }
        out_env[frames++] = acc >> 8;
        remaining -= hop;
    }
    return frames;
}

/* Onsets = parte positiva da diferenca de energia. */
int32_t axia_dsp_onsets(const int32_t *env, int32_t n, int32_t *out_onsets) {
    int32_t prev = n > 0 ? env[0] : 0;
    for (int32_t i = 0; i < n; i++) {
        int32_t cur = env[i];
        int32_t d = cur - prev;
        out_onsets[i] = d > 0 ? d : 0;
        prev = cur;
    }
    return n;
}

/* Autocorrelacao por shift-add: retorna o lag (em frames) de maior pico. */
int32_t axia_dsp_best_lag(const int32_t *onset, int32_t n, int32_t min_lag, int32_t max_lag) {
    int32_t best_lag = min_lag;
    int64_t best = -1;
    for (int32_t lag = min_lag; lag <= max_lag && lag < n; lag++) {
        int64_t acc = 0;
        const int32_t *a = onset;
        const int32_t *b = onset + lag;
        int32_t m = n - lag;
        for (int32_t i = 0; i < m; i++) {
            acc += dsp_mul_sa64(*a++, *b++);
        }
        if (acc > best) {
            best = acc;
            best_lag = lag;
        }
    }
    return best_lag;
}

/* Croma de 12 notas por janela: projecao DFT via tabela cos/sin (0 MUL). */
void axia_dsp_chroma_window(const int16_t *pcm, int32_t win_len,
                            const int16_t *cos_tab, const int16_t *sin_tab,
                            int32_t n_bins, int32_t *chroma12) {
    for (int32_t c = 0; c < 12; c++) chroma12[c] = 0;
    const int16_t *ct = cos_tab;
    const int16_t *st = sin_tab;
    int32_t pc = 0;
    for (int32_t b = 0; b < n_bins; b++) {
        int64_t re = 0, im = 0;
        const int16_t *pp = pcm;
        const int16_t *ctb = ct;
        const int16_t *stb = st;
        for (int32_t i = 0; i < win_len; i++) {
            int32_t s = (int32_t)(*pp++);
            re += dsp_mul_sa64(s, (int32_t)(*ctb++));
            im += dsp_mul_sa64(s, (int32_t)(*stb++));
        }
        ct += win_len;
        st += win_len;
        if (re < 0) re = -re;
        if (im < 0) im = -im;
        int64_t mag = (re + im) >> 20;
        chroma12[pc] += (int32_t)mag;
        pc++;
        if (pc >= 12) pc = 0;
    }
}

/* Envelope de alta frequencia (|pcm[i]-pcm[i-1]| por frame) para onsets/BPM — 0 MUL. */
int32_t axia_dsp_hf_env(const int16_t *pcm, int32_t n, int32_t hop,
                        int32_t *out_env, int32_t max_frames) {
    if (hop <= 0) return 0;
    int32_t frames = 0;
    int32_t prev = 0;
    const int16_t *p = pcm;
    int32_t remaining = n;
    while (remaining > 0 && frames < max_frames) {
        int32_t acc = 0;
        int32_t step = remaining < hop ? remaining : hop;
        for (int32_t i = 0; i < step; i++) {
            int32_t v = (int32_t)(*p++);
            int32_t d = v - prev;
            prev = v;
            if (d < 0) d = -d;
            acc += d;
        }
        out_env[frames++] = acc >> 7;
        remaining -= step;
    }
    return frames;
}
