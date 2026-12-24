/* mako.exe - launcher GUI nativo do Mako Studio instalado (Windows x64).
   Abre pythonw.exe -m axia_lang run <install>\app\mako\app\mako_desktop.ax --workdir <install>\app
   sem janela CMD (CREATE_NO_WINDOW), com SetCurrentDirectoryW(<install>\app) e log em %LOCALAPPDATA%\Axia\mako_launch.log. */
#include <windows.h>
#include <wchar.h>
#include <stdlib.h>

static wchar_t g_exe[4096];
static wchar_t g_root[4096];
static wchar_t g_py[4096];
static wchar_t g_entry[4096];
static wchar_t g_workdir[4096];
static wchar_t g_cmdline[16384];
static wchar_t g_localapp[4096];
static wchar_t g_logdir[4096];
static wchar_t g_logpath[4096];

static void parent_dir(wchar_t *path) {
    wchar_t *p = wcsrchr(path, L'\\');
    if (p) *p = 0;
}

static HANDLE open_launch_log(void) {
    DWORD n = GetEnvironmentVariableW(L"LOCALAPPDATA", g_localapp, 4096);
    if (n == 0 || n >= 4000) return INVALID_HANDLE_VALUE;
    _snwprintf(g_logdir, 4096, L"%s\\Axia", g_localapp);
    CreateDirectoryW(g_logdir, NULL);
    _snwprintf(g_logpath, 4096, L"%s\\mako_launch.log", g_logdir);
    SECURITY_ATTRIBUTES sa;
    ZeroMemory(&sa, sizeof(sa));
    sa.nLength = sizeof(sa);
    sa.bInheritHandle = TRUE;
    return CreateFileW(
        g_logpath,
        GENERIC_WRITE,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        &sa,
        CREATE_ALWAYS,
        FILE_ATTRIBUTE_NORMAL,
        NULL
    );
}

int WINAPI wWinMain(HINSTANCE hInst, HINSTANCE hPrev, PWSTR cmdLine, int nShow) {
    (void)hInst; (void)hPrev; (void)cmdLine; (void)nShow;
    DWORD n = GetModuleFileNameW(NULL, g_exe, 4096);
    if (n == 0 || n >= 4096) return 1;
    wcscpy(g_root, g_exe);
    parent_dir(g_root); /* bin */
    parent_dir(g_root); /* install root */

    _snwprintf(g_py, 4096, L"%s\\python\\pythonw.exe", g_root);
    _snwprintf(g_entry, 4096, L"%s\\app\\mako\\app\\mako_desktop.ax", g_root);
    _snwprintf(g_workdir, 4096, L"%s\\app", g_root);

    SetEnvironmentVariableW(L"PYTHONIOENCODING", L"utf-8");
    SetEnvironmentVariableW(L"PYTHONUTF8", L"1");
    SetCurrentDirectoryW(g_workdir);

    _snwprintf(
        g_cmdline,
        16384,
        L"\"%s\" -m axia_lang run \"%s\" --workdir \"%s\"",
        g_py,
        g_entry,
        g_workdir
    );

    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    ZeroMemory(&pi, sizeof(pi));
    si.cb = sizeof(si);

    HANDLE hLog = open_launch_log();
    BOOL inherit = FALSE;
    if (hLog != INVALID_HANDLE_VALUE) {
        si.dwFlags |= STARTF_USESTDHANDLES;
        si.hStdOutput = hLog;
        si.hStdError = hLog;
        si.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
        inherit = TRUE;
    }

    BOOL ok = CreateProcessW(
        g_py,
        g_cmdline,
        NULL,
        NULL,
        inherit,
        CREATE_NO_WINDOW,
        NULL,
        g_workdir,
        &si,
        &pi
    );

    if (hLog != INVALID_HANDLE_VALUE) {
        CloseHandle(hLog);
    }
    if (!ok) {
        MessageBoxW(
            NULL,
            L"Nao foi possivel iniciar o Mako Studio (pythonw.exe nao encontrado ou bloqueado).",
            L"Mako Studio",
            MB_OK | MB_ICONERROR
        );
        return 1;
    }

    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}
