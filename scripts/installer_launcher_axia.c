/* axia.exe - launcher nativo do CLI Axia instalado (Windows x64).
   Uso: axia.exe <args...>  ->  python\python.exe -m axia_lang <args...> */
#include <windows.h>
#include <process.h>
#include <wchar.h>
#include <stdlib.h>

static void parent_dir(wchar_t *path) {
    wchar_t *p = wcsrchr(path, L'\\');
    if (p) *p = 0;
}

int wmain(int argc, wchar_t **argv) {
    wchar_t exe[4096];
    if (!GetModuleFileNameW(NULL, exe, (DWORD)(sizeof(exe) / sizeof(exe[0])))) return 1;
    wchar_t root[4096];
    wcscpy(root, exe);
    parent_dir(root); /* bin */
    parent_dir(root); /* install root */
    wchar_t py[4096];
    _snwprintf(py, sizeof(py) / sizeof(py[0]), L"%s\\python\\python.exe", root);
    wchar_t **nargv = (wchar_t **)calloc((size_t)argc + 4, sizeof(wchar_t *));
    if (!nargv) return 1;
    int k = 0;
    nargv[k++] = py;
    nargv[k++] = L"-m";
    nargv[k++] = L"axia_lang";
    for (int i = 1; i < argc; i++) nargv[k++] = argv[i];
    nargv[k] = NULL;
    intptr_t rc = _wspawnv(_P_WAIT, py, (const wchar_t *const *)nargv);
    free(nargv);
    return (rc < 0) ? 1 : (int)rc;
}
