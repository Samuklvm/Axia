/* aria.exe - launcher GUI nativo do Aria Studio instalado (Windows x64).
   Abre pythonw.exe -m axia_lang run <install>\app\aria\app\aria_desktop.ax --workdir <install>\app */
#include <windows.h>
#include <process.h>
#include <wchar.h>
#include <stdlib.h>

static void parent_dir(wchar_t *path) {
    wchar_t *p = wcsrchr(path, L'\\');
    if (p) *p = 0;
}

int WINAPI wWinMain(HINSTANCE hInst, HINSTANCE hPrev, PWSTR cmdLine, int nShow) {
    (void)hInst; (void)hPrev; (void)cmdLine; (void)nShow;
    wchar_t exe[4096];
    if (!GetModuleFileNameW(NULL, exe, (DWORD)(sizeof(exe) / sizeof(exe[0])))) return 1;
    wchar_t root[4096];
    wcscpy(root, exe);
    parent_dir(root); /* bin */
    parent_dir(root); /* install root */
    wchar_t py[4096];
    _snwprintf(py, sizeof(py) / sizeof(py[0]), L"%s\\python\\pythonw.exe", root);
    wchar_t entry[4096];
    _snwprintf(entry, sizeof(entry) / sizeof(entry[0]), L"%s\\app\\aria\\app\\aria_desktop.ax", root);
    wchar_t workdir[4096];
    _snwprintf(workdir, sizeof(workdir) / sizeof(workdir[0]), L"%s\\app", root);
    wchar_t *nargv[9];
    nargv[0] = py;
    nargv[1] = L"-m";
    nargv[2] = L"axia_lang";
    nargv[3] = L"run";
    nargv[4] = entry;
    nargv[5] = L"--workdir";
    nargv[6] = workdir;
    nargv[7] = NULL;
    intptr_t rc = _wspawnv(_P_WAIT, py, (const wchar_t *const *)nargv);
    return (rc < 0) ? 1 : (int)rc;
}
