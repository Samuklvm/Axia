/* Axia Native Entry — runtime/entrada nativa que carrega e executa módulos .ax
 * diretamente via binário compilado (sem python.exe). Reutiliza o frontend C99
 * embutido (axia_c0.c) para compilar Axia Core -> C99 e invoca zig cc nativo. */
#define main axia_c0_embedded_main
#include "../stage0_c99/axia_c0.c"
#undef main

#ifdef _WIN32
#include <process.h>
#include <direct.h>
#include <io.h>
#include <fcntl.h>
#include <windows.h>
#define AX_GETPID _getpid
static int ax_spawnv_win(const char *cmd, char *const argv[]) {
    char line[8192];
    STARTUPINFOA si;
    PROCESS_INFORMATION pi;
    DWORD code = 1;
    int i;
    size_t n = 0;
    (void)cmd;
    line[0] = '\0';
    for (i = 0; argv[i]; i++) {
        const char *a = argv[i];
        if (n + 3 < sizeof(line)) line[n++] = '"';
        while (*a && n + 3 < sizeof(line)) {
            if (*a == '"' && n + 3 < sizeof(line)) line[n++] = '\\';
            line[n++] = *a++;
        }
        if (n + 3 < sizeof(line)) { line[n++] = '"'; line[n++] = ' '; }
        line[n] = '\0';
    }
    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    ZeroMemory(&pi, sizeof(pi));
    if (!CreateProcessA(NULL, line, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) {
        fprintf(stderr, "axia_native: CreateProcess falhou (%lu): %s\n", (unsigned long)GetLastError(), line);
        return 127;
    }
    WaitForSingleObject(pi.hProcess, INFINITE);
    GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
    return (int)code;
}
#define AX_SPAWNV(cmd, argv) ax_spawnv_win((cmd), (argv))
#else
#include <unistd.h>
#include <sys/wait.h>
#include <sys/types.h>
#define AX_GETPID getpid
static int AX_SPAWNV(const char *cmd, char *const argv[]) {
    pid_t pid = fork();
    if (pid == 0) { execvp(cmd, argv); _exit(127); }
    if (pid < 0) return -1;
    int st = 0;
    waitpid(pid, &st, 0);
    return WIFEXITED(st) ? WEXITSTATUS(st) : -1;
}
#endif

static int file_exists(const char *p) {
    FILE *f = fopen(p, "rb");
    if (f) { fclose(f); return 1; }
    return 0;
}

static const char *find_zig(const char *self_exe) {
    static char buf[1024];
    const char *env = getenv("AXIA_ZIG");
    if (env && env[0] && file_exists(env)) return env;
    const char *cands[] = {
        ".venv/Lib/site-packages/ziglang/zig.exe",
        ".venv\\Lib\\site-packages\\ziglang\\zig.exe",
        "zig.exe",
        "zig",
        NULL
    };
    int i;
    for (i = 0; cands[i]; i++) if (file_exists(cands[i])) return cands[i];
    (void)self_exe;
    if (file_exists("zig")) { snprintf(buf, sizeof(buf), "%s", "zig"); return buf; }
    return "zig";
}

static void append_quoted(char *cmd, size_t cap, const char *arg) {
    size_t n = strlen(cmd);
    if (n + 2 < cap) { cmd[n++] = '"'; cmd[n] = '\0'; }
    while (arg && *arg && n + 2 < cap) {
        if (*arg == '"') { if (n + 2 < cap) cmd[n++] = '\\'; }
        cmd[n++] = *arg++;
        cmd[n] = '\0';
    }
    if (n + 1 < cap) { cmd[n++] = '"'; cmd[n++] = ' '; cmd[n] = '\0'; }
}

static int run_zig_compile(const char *zig, const char *cfile, const char *exe, const char *runtime_inc, const char *c_src) {
    char *argv[32];
    char lib_bufs[12][64];
    int n_libs = 0;
    int k = 0;
    int rc;
    argv[k++] = (char *)zig;
    argv[k++] = "cc";
    argv[k++] = "-Os";
    argv[k++] = "-s";
    argv[k++] = "-std=c99";
    argv[k++] = "-ffunction-sections";
    argv[k++] = "-fdata-sections";
    argv[k++] = "-Wl,--gc-sections";
    argv[k++] = "-I";
    argv[k++] = (char *)runtime_inc;
    argv[k++] = "-o";
    argv[k++] = (char *)exe;
    argv[k++] = (char *)cfile;
#ifdef _WIN32
    if (c_src) {
        const char *p = strstr(c_src, "/* AXIA-LINK:");
        if (p) {
            const char *end = strstr(p, "*/");
            p += 13;
            while (end && p < end && n_libs < 12) {
                while (p < end && (*p == ' ' || *p == '\t')) p++;
                if (p >= end) break;
                {
                    const char *q = p;
                    size_t len;
                    while (q < end && *q != ' ' && *q != '\t') q++;
                    len = (size_t)(q - p);
                    if (len > 2 && len < 63 && p[0] == '-' && p[1] == 'l') {
                        memcpy(lib_bufs[n_libs], p, len);
                        lib_bufs[n_libs][len] = '\0';
                        argv[k++] = lib_bufs[n_libs++];
                    }
                    p = q;
                }
            }
        }
    }
#endif
    argv[k] = NULL;
    rc = AX_SPAWNV(zig, argv);
    return rc;
}

static int cmd_version(void) {
    printf("axia_native 0.6.5 (Stage0_C99 embutido; zero python.exe)\n");
    return 0;
}

static int cmd_status(void) {
    printf("{\"ok\":true,\"version\":\"0.6.5\",\"runtime\":\"Axia Nativo (C99 Entry)\","
           "\"native\":true,\"python_required\":false,\"compat\":\"python-fallback opcional\","
           "\"core\":\"Axia Core subset\",\"capabilities\":[\"lex\",\"parse\",\"check\","
           "\"blake3\",\"emit-c99\",\"run\",\"compile\",\"check\"]}\n");
    return 0;
}

static int cmd_check(const char *path) {
    char *src = read_file_all(path);
    char *c = compile_program(src);
    if (!c || !c[0]) return 1;
    printf("status: OK\n");
    free(c);
    free(src);
    return 0;
}

static int cmd_compile(const char *src_path, const char *out_path) {
    char *src = read_file_all(src_path);
    char *c = compile_program(src);
    write_file_all(out_path, c);
    free(c);
    free(src);
    return 0;
}

static int cmd_run(int argc, char **argv) {
    const char *src_path = argv[2];
    const char *runtime_inc = getenv("AXIA_NATIVE_RUNTIME");
    char cfile[1024], exefile[1024], incbuf[1024];
    const char *zig;
    char *src, *c;
    int rc;
    int i, nargs = 0;
    char *pargv[128];
    if (!runtime_inc || !runtime_inc[0]) runtime_inc = "axia_native/runtime";
    if (!file_exists(runtime_inc)) {
        snprintf(incbuf, sizeof(incbuf), "axia_native/runtime");
        runtime_inc = incbuf;
    }
    src = read_file_all(src_path);
    c = compile_program(src);
    {
        const char *tmp = getenv("TEMP");
        if (!tmp || !tmp[0]) tmp = getenv("TMPDIR");
        if (!tmp || !tmp[0]) tmp = "/tmp";
#ifdef _WIN32
        snprintf(cfile, sizeof(cfile), "%s\\axia_native_rt_%ld.c", tmp, (long)AX_GETPID());
        snprintf(exefile, sizeof(exefile), "%s\\axia_native_rt_%ld.exe", tmp, (long)AX_GETPID());
#else
        snprintf(cfile, sizeof(cfile), "%s/axia_native_rt_%ld.c", tmp, (long)AX_GETPID());
        snprintf(exefile, sizeof(exefile), "%s/axia_native_rt_%ld", tmp, (long)AX_GETPID());
#endif
    }
    write_file_all(cfile, c);
    zig = find_zig(argv[0]);
    rc = run_zig_compile(zig, cfile, exefile, runtime_inc, c);
    if (rc != 0) {
        fprintf(stderr, "axia_native: falha ao compilar C99 nativo (rc=%d, zig=%s)\n", rc, zig);
        remove(cfile);
        free(c); free(src);
        return 1;
    }
    pargv[nargs++] = exefile;
    for (i = 3; i < argc; i++) {
        if (strcmp(argv[i], "--") == 0) continue;
        if (nargs < 126) pargv[nargs++] = argv[i];
    }
    pargv[nargs] = NULL;
    rc = AX_SPAWNV(exefile, pargv);
    remove(cfile);
    remove(exefile);
    free(c); free(src);
    return rc;
}

int main(int argc, char **argv) {
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    if (argc < 2) {
        fprintf(stderr, "uso: axia_native version|status|check <f.ax>|compile <f.ax> -o <out.c>|run <f.ax> [-- args]\n");
        return 2;
    }
    if (strcmp(argv[1], "version") == 0) return cmd_version();
    if (strcmp(argv[1], "status") == 0) return cmd_status();
    if (strcmp(argv[1], "serve") == 0) return cmd_status();
    if (strcmp(argv[1], "check") == 0 && argc >= 3) return cmd_check(argv[2]);
    if (strcmp(argv[1], "compile") == 0 && argc >= 4) {
        const char *out = (argc >= 5 && strcmp(argv[3], "-o") == 0) ? argv[4] : argv[3];
        return cmd_compile(argv[2], out);
    }
    if (strcmp(argv[1], "run") == 0 && argc >= 3) return cmd_run(argc, argv);
    fprintf(stderr, "axia_native: argumentos invalidos\n");
    return 2;
}
