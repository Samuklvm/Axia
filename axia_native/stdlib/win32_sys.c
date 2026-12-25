/* std.win32 — Ponte nativa Windows para sensores, processos, CPU e controle de RAM.
 *
 * Zero-leak, SSO-friendly, usa Win32 real (kernel32, psapi, pdh) e carregamento
 * dinamico opcional (LoadLibraryA) para drivers de telemetria detalhada
 * (NVML / ADL / LibreHardwareMonitor / AMD SMU) sem nunca travar ou falhar no link.
 */
#ifndef AXIA_WIN32_SYS_C
#define AXIA_WIN32_SYS_C

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef PSAPI_VERSION
#define PSAPI_VERSION 2
#endif
#include <windows.h>
#include <psapi.h>

/* ---------------- RAM Global (GlobalMemoryStatusEx) ---------------- */
static double ax_w32_mem_field(int kind) {
    MEMORYSTATUSEX st;
    st.dwLength = sizeof(st);
    if (!GlobalMemoryStatusEx(&st)) return 0.0;
    if (kind == 0) return (double)st.ullTotalPhys / (1024.0 * 1024.0);
    if (kind == 1) return (double)(st.ullTotalPhys - st.ullAvailPhys) / (1024.0 * 1024.0);
    if (kind == 2) return (double)st.ullAvailPhys / (1024.0 * 1024.0);
    return (double)st.dwMemoryLoad;
}

static AxVal ax_bi_win32_ram_total_mb(void) { return ax_f64(ax_w32_mem_field(0)); }
static AxVal ax_bi_win32_ram_usada_mb(void) { return ax_f64(ax_w32_mem_field(1)); }
static AxVal ax_bi_win32_ram_livre_mb(void) { return ax_f64(ax_w32_mem_field(2)); }
static AxVal ax_bi_win32_ram_uso_pct(void)  { return ax_f64(ax_w32_mem_field(3)); }

/* ---------------- CPU real (GetSystemTimes) ---------------- */
static uint64_t ax_ft_u64(FILETIME ft) {
    return ((uint64_t)ft.dwHighDateTime << 32) | (uint64_t)ft.dwLowDateTime;
}

static uint64_t ax_w32_prev_idle = 0, ax_w32_prev_kern = 0, ax_w32_prev_user = 0;
static int ax_w32_cpu_init = 0;

static AxVal ax_bi_win32_cpu_uso_pct(void) {
    FILETIME fi, fk, fu;
    uint64_t id, ke, us, di, dk, du, tot;
    if (!GetSystemTimes(&fi, &fk, &fu)) return ax_f64(0.0);
    id = ax_ft_u64(fi); ke = ax_ft_u64(fk); us = ax_ft_u64(fu);
    if (!ax_w32_cpu_init) {
        ax_w32_prev_idle = id; ax_w32_prev_kern = ke; ax_w32_prev_user = us;
        ax_w32_cpu_init = 1;
        Sleep(80);
        if (!GetSystemTimes(&fi, &fk, &fu)) return ax_f64(0.0);
        id = ax_ft_u64(fi); ke = ax_ft_u64(fk); us = ax_ft_u64(fu);
    }
    di = (id >= ax_w32_prev_idle) ? (id - ax_w32_prev_idle) : 0;
    dk = (ke >= ax_w32_prev_kern) ? (ke - ax_w32_prev_kern) : 0;
    du = (us >= ax_w32_prev_user) ? (us - ax_w32_prev_user) : 0;
    ax_w32_prev_idle = id; ax_w32_prev_kern = ke; ax_w32_prev_user = us;
    tot = dk + du;
    if (tot == 0) return ax_f64(0.0);
    {
        double busy = (double)(tot > di ? (tot - di) : 0);
        double pct = (busy * 100.0) / (double)tot;
        if (pct < 0.0) pct = 0.0;
        if (pct > 100.0) pct = 100.0;
        return ax_f64(pct);
    }
}

static AxVal ax_bi_win32_cpu_nucleos(void) {
    SYSTEM_INFO si;
    GetSystemInfo(&si);
    return ax_int((long long)si.dwNumberOfProcessors);
}

static AxVal ax_bi_win32_pid_atual(void) {
    return ax_int((long long)GetCurrentProcessId());
}

static AxVal ax_bi_win32_timestamp_ms(void) {
    return ax_int((long long)GetTickCount64());
}

static AxVal ax_bi_win32_dormir_ms(AxVal ms) {
    long long v = ax_as_i64(ms);
    if (v > 0) Sleep((DWORD)v);
    return ax_unit();
}

/* ---------------- Memoria por Processo + Trim Working Set ---------------- */
static double ax_w32_proc_mem_kb(DWORD pid, int priv_only) {
    HANDLE h;
    PROCESS_MEMORY_COUNTERS_EX pmc;
    double kb = 0.0;
    if (pid == 0 || pid == GetCurrentProcessId()) {
        h = GetCurrentProcess();
    } else {
        h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_VM_READ, FALSE, pid);
        if (!h) h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
        if (!h) return 0.0;
    }
    memset(&pmc, 0, sizeof(pmc));
    pmc.cb = sizeof(pmc);
    if (GetProcessMemoryInfo(h, (PROCESS_MEMORY_COUNTERS *)&pmc, sizeof(pmc))) {
        kb = priv_only ? ((double)pmc.PrivateUsage / 1024.0)
                       : ((double)pmc.WorkingSetSize / 1024.0);
    }
    if (h != GetCurrentProcess()) CloseHandle(h);
    return kb;
}

static AxVal ax_bi_win32_processo_ram_kb(AxVal pid) {
    return ax_f64(ax_w32_proc_mem_kb((DWORD)ax_as_i64(pid), 0));
}

static AxVal ax_bi_win32_processo_privada_kb(AxVal pid) {
    return ax_f64(ax_w32_proc_mem_kb((DWORD)ax_as_i64(pid), 1));
}

static AxVal ax_bi_win32_trim_working_set(AxVal pid_v) {
    DWORD pid = (DWORD)ax_as_i64(pid_v);
    HANDLE h;
    BOOL ok = FALSE;
    if (pid == 0 || pid == GetCurrentProcessId()) {
        h = GetCurrentProcess();
    } else {
        h = OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_SET_QUOTA, FALSE, pid);
        if (!h) return ax_bool(0);
    }
    ok = SetProcessWorkingSetSizeEx(h, (SIZE_T)-1, (SIZE_T)-1, 0);
    if (!ok) ok = EmptyWorkingSet(h);
    if (h != GetCurrentProcess()) CloseHandle(h);
    return ax_bool(ok ? 1 : 0);
}

typedef struct AxProcRec {
    DWORD pid;
    double ram_mb;
    char name[48];
} AxProcRec;

static AxVal ax_bi_win32_listar_processos(AxVal lim_v) {
    DWORD pids[1024];
    DWORD needed = 0, count, i, j;
    long long lim = ax_as_i64(lim_v);
    AxProcRec top[16];
    int top_n = 0;
    AxVal out = ax_list_new();
    if (lim <= 0) lim = 5;
    if (lim > 16) lim = 16;
    if (!EnumProcesses(pids, sizeof(pids), &needed)) return out;
    count = needed / sizeof(DWORD);
    for (i = 0; i < count; i++) {
        HANDLE h;
        PROCESS_MEMORY_COUNTERS pmc;
        char full[260];
        DWORD sz = sizeof(full);
        const char *base = "proc";
        double mb;
        if (pids[i] == 0) continue;
        h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_VM_READ, FALSE, pids[i]);
        if (!h) continue;
        memset(&pmc, 0, sizeof(pmc));
        pmc.cb = sizeof(pmc);
        if (!GetProcessMemoryInfo(h, &pmc, sizeof(pmc))) { CloseHandle(h); continue; }
        mb = (double)pmc.WorkingSetSize / (1024.0 * 1024.0);
        if (QueryFullProcessImageNameA(h, 0, full, &sz)) {
            const char *s1 = strrchr(full, '\\');
            const char *s2 = strrchr(full, '/');
            base = (s1 && s2) ? (s1 > s2 ? s1 + 1 : s2 + 1) : (s1 ? s1 + 1 : (s2 ? s2 + 1 : full));
        }
        CloseHandle(h);
        if (top_n < (int)lim || mb > top[top_n - 1].ram_mb) {
            int pos = (top_n < (int)lim) ? top_n++ : (top_n - 1);
            top[pos].pid = pids[i];
            top[pos].ram_mb = mb;
            snprintf(top[pos].name, sizeof(top[pos].name), "%.47s", base);
            for (j = (DWORD)pos; j > 0 && top[j].ram_mb > top[j - 1].ram_mb; j--) {
                AxProcRec tmp = top[j]; top[j] = top[j - 1]; top[j - 1] = tmp;
            }
        }
    }
    for (i = 0; i < (DWORD)top_n; i++) {
        char line[96];
        int n = snprintf(line, sizeof(line), "%lu:%s:%.1f",
                         (unsigned long)top[i].pid, top[i].name, top[i].ram_mb);
        ax_list_push(out.u.list, ax_str_n(line, n > 0 ? (size_t)n : 0u));
    }
    return out;
}

/* ---------------- Sensores de Temperatura (PDH / NVML / Fallback Seguro) ---------------- */
typedef LONG (WINAPI *ax_PdhOpenQueryA_fn)(LPCSTR, DWORD_PTR, HANDLE *);
typedef LONG (WINAPI *ax_PdhAddCounterA_fn)(HANDLE, LPCSTR, DWORD_PTR, HANDLE *);
typedef LONG (WINAPI *ax_PdhCollectQueryData_fn)(HANDLE);
typedef LONG (WINAPI *ax_PdhGetFormattedCounterValue_fn)(HANDLE, DWORD, LPDWORD, void *);
typedef LONG (WINAPI *ax_PdhCloseQuery_fn)(HANDLE);

typedef struct ax_PDH_FMT_COUNTERVALUE {
    DWORD CStatus;
    union {
        LONG longValue;
        double doubleValue;
        LONGLONG largeValue;
        LPCSTR AnsiStringValue;
        LPCWSTR WideStringValue;
    } u;
} ax_PDH_FMT_COUNTERVALUE;

/* Ponte dinamica opcional para NVML (NVIDIA) quando presente */
typedef int (*ax_nvmlInit_fn)(void);
typedef int (*ax_nvmlDeviceGetHandleByIndex_fn)(unsigned int, void **);
typedef int (*ax_nvmlDeviceGetTemperature_fn)(void *, int, unsigned int *);

static int ax_w32_pdh_avail = 0;  /* 0=nao sondado, 1=disponivel, -1=indisponivel */
static int ax_w32_nvml_avail = 0; /* 0=nao sondado, 1=disponivel, -1=indisponivel */

static int ax_w32_read_temp_celsius(double *out_c, char *err_buf, size_t err_cap) {
    /* 1) PDH Thermal Zone (Windows nativo, zero privilegio admin) */
    if (ax_w32_pdh_avail >= 0) {
        HMODULE hpdh = LoadLibraryA("pdh.dll");
        if (hpdh) {
            ax_PdhOpenQueryA_fn pOpen = (ax_PdhOpenQueryA_fn)GetProcAddress(hpdh, "PdhOpenQueryA");
            ax_PdhAddCounterA_fn pAdd = (ax_PdhAddCounterA_fn)GetProcAddress(hpdh, "PdhAddEnglishCounterA");
            ax_PdhCollectQueryData_fn pCol = (ax_PdhCollectQueryData_fn)GetProcAddress(hpdh, "PdhCollectQueryData");
            ax_PdhGetFormattedCounterValue_fn pGet = (ax_PdhGetFormattedCounterValue_fn)GetProcAddress(hpdh, "PdhGetFormattedCounterValue");
            ax_PdhCloseQuery_fn pClose = (ax_PdhCloseQuery_fn)GetProcAddress(hpdh, "PdhCloseQuery");
            if (!pAdd) pAdd = (ax_PdhAddCounterA_fn)GetProcAddress(hpdh, "PdhAddCounterA");
            if (pOpen && pAdd && pCol && pGet && pClose) {
                HANDLE hq = NULL, hc = NULL;
                if (pOpen(NULL, 0, &hq) == 0 && hq) {
                    if (pAdd(hq, "\\Thermal Zone Information(*)\\Temperature", 0, &hc) == 0 && hc) {
                        if (pCol(hq) == 0) {
                            ax_PDH_FMT_COUNTERVALUE val;
                            memset(&val, 0, sizeof(val));
                            /* PDH_FMT_DOUBLE = 0x00000200 */
                            if (pGet(hc, 0x00000200u, NULL, &val) == 0 && val.u.doubleValue > 200.0 && val.u.doubleValue < 450.0) {
                                *out_c = val.u.doubleValue - 273.15;
                                ax_w32_pdh_avail = 1;
                                pClose(hq);
                                FreeLibrary(hpdh);
                                return 1;
                            }
                        }
                    }
                    pClose(hq);
                }
            }
            FreeLibrary(hpdh);
        }
        if (ax_w32_pdh_avail == 0) ax_w32_pdh_avail = -1;
    }
    /* 2) Ponte opcional NVML se existir nvml.dll */
    if (ax_w32_nvml_avail >= 0) {
        HMODULE hnv = LoadLibraryA("nvml.dll");
        if (hnv) {
            ax_nvmlInit_fn pInit = (ax_nvmlInit_fn)GetProcAddress(hnv, "nvmlInit_v2");
            ax_nvmlDeviceGetHandleByIndex_fn pDev = (ax_nvmlDeviceGetHandleByIndex_fn)GetProcAddress(hnv, "nvmlDeviceGetHandleByIndex_v2");
            ax_nvmlDeviceGetTemperature_fn pTmp = (ax_nvmlDeviceGetTemperature_fn)GetProcAddress(hnv, "nvmlDeviceGetTemperature");
            if (pInit && pDev && pTmp && pInit() == 0) {
                void *dev = NULL;
                unsigned int tc = 0;
                if (pDev(0, &dev) == 0 && pTmp(dev, 0, &tc) == 0 && tc > 0 && tc < 130) {
                    *out_c = (double)tc;
                    ax_w32_nvml_avail = 1;
                    FreeLibrary(hnv);
                    return 1;
                }
            }
            FreeLibrary(hnv);
        }
        if (ax_w32_nvml_avail == 0) ax_w32_nvml_avail = -1;
    }
    snprintf(err_buf, err_cap, "sensor_termico_indisponivel_sem_driver_smu");
    return 0;
}

static AxVal ax_bi_win32_temperatura_cpu_c(void) {
    double c = 0.0;
    char err[64];
    char out[96];
    int n;
    if (ax_w32_read_temp_celsius(&c, err, sizeof(err))) {
        n = snprintf(out, sizeof(out), "ok:%.2f", c);
    } else {
        n = snprintf(out, sizeof(out), "erro:%s", err);
    }
    return ax_str_n(out, n > 0 ? (size_t)n : 0u);
}

static AxVal ax_bi_win32_temperatura_cpu_f64(void) {
    double c = -1.0;
    char err[64];
    if (ax_w32_read_temp_celsius(&c, err, sizeof(err))) return ax_f64(c);
    return ax_f64(-1.0);
}

static AxVal ax_bi_win32_sensor_ok(AxVal res) {
    if (!ax_is_str(res)) return ax_bool(0);
    return ax_bool(strncmp(ax_cstr_ptr(&res), "ok:", 3) == 0);
}

static AxVal ax_bi_win32_sensor_valor(AxVal res) {
    if (!ax_is_str(res)) return ax_f64(-1.0);
    if (strncmp(ax_cstr_ptr(&res), "ok:", 3) != 0) return ax_f64(-1.0);
    return ax_f64(strtod(ax_cstr_ptr(&res) + 3, NULL));
}

static AxVal ax_bi_win32_escrever_pipe_json(AxVal pipe_v, AxVal json_v) {
    AxVal pv = ax_val_to_str_val(pipe_v);
    AxVal jv = ax_val_to_str_val(json_v);
    HANDLE hp = CreateFileA(ax_cstr_ptr(&pv), GENERIC_WRITE, 0, NULL, OPEN_EXISTING, 0, NULL);
    DWORD written = 0;
    BOOL ok;
    if (hp == INVALID_HANDLE_VALUE) return ax_bool(0);
    ok = WriteFile(hp, ax_cstr_ptr(&jv), (DWORD)ax_str_len_v(&jv), &written, NULL);
    CloseHandle(hp);
    return ax_bool(ok ? 1 : 0);
}

#else
#if defined(__linux__)
#include "linux_sensors.h"
#else
/* Outras plataformas mantem os retornos de indisponibilidade. */
static AxVal ax_bi_win32_ram_total_mb(void) { return ax_f64(0.0); }
static AxVal ax_bi_win32_ram_usada_mb(void) { return ax_f64(0.0); }
static AxVal ax_bi_win32_ram_livre_mb(void) { return ax_f64(0.0); }
static AxVal ax_bi_win32_ram_uso_pct(void)  { return ax_f64(0.0); }
static AxVal ax_bi_win32_cpu_uso_pct(void)  { return ax_f64(0.0); }
static AxVal ax_bi_win32_cpu_nucleos(void)  { return ax_int(1); }
static AxVal ax_bi_win32_pid_atual(void)    { return ax_int(0); }
static AxVal ax_bi_win32_timestamp_ms(void) { return ax_int(0); }
static AxVal ax_bi_win32_dormir_ms(AxVal ms) { (void)ms; return ax_unit(); }
static AxVal ax_bi_win32_processo_ram_kb(AxVal pid) { (void)pid; return ax_f64(0.0); }
static AxVal ax_bi_win32_processo_privada_kb(AxVal pid) { (void)pid; return ax_f64(0.0); }
static AxVal ax_bi_win32_listar_processos(AxVal lim) { (void)lim; return ax_list_new(); }
#endif
/* Sem alteracao de memoria, drivers de temperatura ou pipes fora do Windows. */
static AxVal ax_bi_win32_trim_working_set(AxVal pid) { (void)pid; return ax_bool(0); }
static AxVal ax_bi_win32_temperatura_cpu_c(void) { return ax_str("erro:nao_windows"); }
static AxVal ax_bi_win32_temperatura_cpu_f64(void) { return ax_f64(-1.0); }
static AxVal ax_bi_win32_sensor_ok(AxVal res) { (void)res; return ax_bool(0); }
static AxVal ax_bi_win32_sensor_valor(AxVal res) { (void)res; return ax_f64(-1.0); }
static AxVal ax_bi_win32_escrever_pipe_json(AxVal p, AxVal j) { (void)p; (void)j; return ax_bool(0); }
#endif

#endif
