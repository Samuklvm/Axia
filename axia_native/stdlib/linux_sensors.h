/* Leituras locais para o daemon do Nexo. Mantem os nomes da API std.win32
 * para compilar a mesma fonte Axia nos dois sistemas. Sem ajustes no host. */
#ifndef AXIA_LINUX_SENSORS_H
#define AXIA_LINUX_SENSORS_H

#include <dirent.h>
#include <time.h>
#include <unistd.h>

static AxVal ax_bi_win32_pid_atual(void) { return ax_int((long long)getpid()); }
static AxVal ax_bi_win32_cpu_nucleos(void) {
    long n = sysconf(_SC_NPROCESSORS_ONLN);
    return ax_int(n > 0 ? n : 1);
}
static AxVal ax_bi_win32_timestamp_ms(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) != 0) return ax_int(0);
    return ax_int((long long)t.tv_sec * 1000 + t.tv_nsec / 1000000);
}
static void ax_linux_sleep_ms(long long ms) {
    if (ms <= 0) return;
    struct timespec t = {(time_t)(ms / 1000), (long)(ms % 1000) * 1000000};
    while (nanosleep(&t, &t) != 0 && errno == EINTR) {}
}
static AxVal ax_bi_win32_dormir_ms(AxVal ms) {
    ax_linux_sleep_ms(ax_as_i64(ms));
    return ax_unit();
}

static int ax_linux_cpu_ticks(unsigned long long *total, unsigned long long *idle) {
    FILE *f = fopen("/proc/stat", "r");
    unsigned long long user, nice, sys, wait = 0, irq = 0, soft = 0, steal = 0;
    if (!f) return 0;
    /* Os campos guest e guest_nice ja estao nas duas primeiras colunas. */
    int n = fscanf(f, "cpu %llu %llu %llu %llu %llu %llu %llu %llu",
                   &user, &nice, &sys, idle, &wait, &irq, &soft, &steal);
    fclose(f);
    if (n < 4) return 0;
    *idle += wait;
    *total = user + nice + sys + *idle + irq + soft + steal;
    return 1;
}

static AxVal ax_bi_win32_cpu_uso_pct(void) {
    static unsigned long long last_total, last_idle;
    unsigned long long total, idle;
    if (!ax_linux_cpu_ticks(&total, &idle)) return ax_f64(0.0);
    if (!last_total) {
        last_total = total;
        last_idle = idle;
        ax_linux_sleep_ms(80);
        if (!ax_linux_cpu_ticks(&total, &idle)) return ax_f64(0.0);
    }
    double dt = (double)total - (double)last_total;
    double di = (double)idle - (double)last_idle;
    last_total = total;
    last_idle = idle;
    if (dt <= 0 || di >= dt) return ax_f64(0.0);
    if (di <= 0) return ax_f64(100.0);
    return ax_f64(100.0 * (dt - di) / dt);
}

static double ax_linux_mem(int field) {
    FILE *f = fopen("/proc/meminfo", "r");
    char line[160];
    double total = 0, available = -1, free_kb = -1;
    if (!f) return 0;
    while (fgets(line, sizeof(line), f)) {
        if (sscanf(line, "MemTotal: %lf", &total) == 1) continue;
        if (sscanf(line, "MemFree: %lf", &free_kb) == 1) continue;
        if (sscanf(line, "MemAvailable: %lf", &available) == 1 && total > 0) break;
    }
    fclose(f);
    if (available < 0) available = free_kb;
    if (total <= 0 || available < 0 || available > total) return 0;
    if (field == 0) return total / 1024.0;
    if (field == 1) return (total - available) / 1024.0;
    if (field == 2) return available / 1024.0;
    return 100.0 * (total - available) / total;
}
static AxVal ax_bi_win32_ram_total_mb(void) { return ax_f64(ax_linux_mem(0)); }
static AxVal ax_bi_win32_ram_usada_mb(void) { return ax_f64(ax_linux_mem(1)); }
static AxVal ax_bi_win32_ram_livre_mb(void) { return ax_f64(ax_linux_mem(2)); }
static AxVal ax_bi_win32_ram_uso_pct(void)  { return ax_f64(ax_linux_mem(3)); }

/* PID zero identifica o proprio processo. A lista usa o RSS aproximado
 * de statm. Para a leitura individual usamos as paginas de smaps_rollup. */
static double ax_linux_rss_kb(long pid) {
    char path[64];
    unsigned long pages, resident;
    long page_size = sysconf(_SC_PAGESIZE);
    snprintf(path, sizeof(path), "/proc/%ld/statm", pid);
    FILE *f = fopen(path, "r");
    if (!f) return 0;
    int ok = fscanf(f, "%lu %lu", &pages, &resident);
    fclose(f);
    return ok == 2 && page_size > 0 ? (double)resident * (page_size / 1024.0) : 0.0;
}

static double ax_linux_process_kb(long long pid, int only_private) {
    char path[64], line[192];
    double rss = -1, clean = 0, dirty = 0;
    if (!pid) pid = getpid();
    if (pid < 1 || pid > INT_MAX) return 0;
    snprintf(path, sizeof(path), "/proc/%lld/smaps_rollup", pid);
    FILE *f = fopen(path, "r");
    if (f) {
        while (fgets(line, sizeof(line), f)) {
            if (sscanf(line, "Rss: %lf", &rss) == 1) continue;
            if (sscanf(line, "Private_Clean: %lf", &clean) == 1) continue;
            if (sscanf(line, "Private_Dirty: %lf", &dirty) == 1) break;
        }
        fclose(f);
    }
    if (only_private) return clean + dirty;
    return rss < 0 ? ax_linux_rss_kb((long)pid) : rss;
}
static AxVal ax_bi_win32_processo_ram_kb(AxVal pid) {
    return ax_f64(ax_linux_process_kb(ax_as_i64(pid), 0));
}
static AxVal ax_bi_win32_processo_privada_kb(AxVal pid) {
    return ax_f64(ax_linux_process_kb(ax_as_i64(pid), 1));
}

static AxVal ax_bi_win32_listar_processos(AxVal lim) {
    struct { long pid; double kb; } top[16];
    long long requested = ax_as_i64(lim);
    int limit = requested <= 0 ? 5 : requested > 16 ? 16 : (int)requested;
    int count = 0;
    AxVal result = ax_list_new();
    DIR *dir = opendir("/proc");
    if (!dir) return result;
    struct dirent *item;
    while ((item = readdir(dir)) != NULL) {
        char *end;
        long pid = strtol(item->d_name, &end, 10);
        if (*end || pid <= 0 || pid > INT_MAX) continue;
        double kb = ax_linux_rss_kb(pid);
        if (kb <= 0 || (count == limit && kb <= top[count - 1].kb)) continue;
        int pos = count < limit ? count++ : count - 1;
        while (pos && top[pos - 1].kb < kb) {
            top[pos] = top[pos - 1];
            --pos;
        }
        top[pos].pid = pid;
        top[pos].kb = kb;
    }
    closedir(dir);
    for (int i = 0; i < count; ++i) {
        char path[64], name[48], record[96];
        snprintf(path, sizeof(path), "/proc/%ld/comm", top[i].pid);
        FILE *f = fopen(path, "r");
        if (!f) continue;
        int ok = fgets(name, sizeof(name), f) != NULL;
        fclose(f);
        if (!ok) continue;
        name[strcspn(name, "\r\n")] = 0;
        /* comm pode conter controles, bytes sem UTF-8 ou o separador ':'. */
        for (char *p = name; *p; ++p)
            if ((unsigned char)*p < 32 || (unsigned char)*p > 126 || *p == ':') *p = '_';
        int n = snprintf(record, sizeof(record), "%ld:%s:%.1f",
                         top[i].pid, name[0] ? name : "proc", top[i].kb / 1024.0);
        if (n > 0 && (size_t)n < sizeof(record))
            ax_list_push(result.u.list, ax_str_n(record, (size_t)n));
    }
    return result;
}
#endif
