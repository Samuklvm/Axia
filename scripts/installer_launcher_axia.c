/* axia.exe - launcher nativo do CLI Axia instalado (Windows x64).
   Uso: axia.exe <args...>  ->  python\python.exe -m axia_lang <args...> */
#include <windows.h>
#include <wchar.h>
#include <stdlib.h>

static wchar_t g_exe[4096];
static wchar_t g_root[4096];
static wchar_t g_py[4096];
static wchar_t g_cmdline[32768];

static void parent_dir(wchar_t *path) {
    wchar_t *p = wcsrchr(path, L'\\');
    if (p) *p = 0;
}

static void append_quoted(wchar_t *dst, size_t cap, const wchar_t *arg) {
    size_t len = wcslen(dst);
    int need_quote = (arg[0] == 0) || (wcschr(arg, L' ') != NULL) || (wcschr(arg, L'\t') != NULL) || (wcschr(arg, L'"') != NULL);
    if (len + 4 >= cap) return;
    if (len > 0) dst[len++] = L' ';
    if (need_quote) dst[len++] = L'"';
    for (const wchar_t *p = arg; *p && len + 4 < cap; p++) {
        if (*p == L'"') dst[len++] = L'\\';
        dst[len++] = *p;
    }
    if (need_quote) dst[len++] = L'"';
    dst[len] = 0;
}

int wmain(int argc, wchar_t **argv) {
    DWORD n = GetModuleFileNameW(NULL, g_exe, 4096);
    if (n == 0 || n >= 4096) return 1;
    wcscpy(g_root, g_exe);
    parent_dir(g_root); /* bin */
    parent_dir(g_root); /* install root */
    _snwprintf(g_py, 4096, L"%s\\python\\python.exe", g_root);

    g_cmdline[0] = 0;
    append_quoted(g_cmdline, 32768, g_py);
    append_quoted(g_cmdline, 32768, L"-m");
    append_quoted(g_cmdline, 32768, L"axia_lang");
    for (int i = 1; i < argc; i++) {
        append_quoted(g_cmdline, 32768, argv[i]);
    }

    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    ZeroMemory(&pi, sizeof(pi));
    si.cb = sizeof(si);

    if (!CreateProcessW(g_py, g_cmdline, NULL, NULL, TRUE, 0, NULL, NULL, &si, &pi)) {
        return 1;
    }
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD exit_code = 0;
    GetExitCodeProcess(pi.hProcess, &exit_code);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return (int)exit_code;
}
