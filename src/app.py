# -*- coding: utf-8 -*-
"""GitHub 快启 — a tiny native Win32 quick launcher for GitHub.

No third-party GUI toolkit: pure ctypes + Win32 API so PyInstaller can freeze it
into a small single-file .exe. Double-click a button to open the page in the
default browser; connectivity is probed on startup and can be re-checked.
"""
import ctypes
import ctypes.wintypes as wt
import os
import ssl
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, ctypes.c_size_t, ctypes.c_ssize_t)

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
user32.DefWindowProcW.restype = LRESULT
user32.CreateWindowExW.argtypes = [
    wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, ctypes.c_void_p,
]
user32.CreateWindowExW.restype = wt.HWND
user32.SendMessageW.argtypes = [wt.HWND, wt.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
user32.SendMessageW.restype = LRESULT
user32.SetTimer.argtypes = [wt.HWND, ctypes.c_size_t, wt.UINT, ctypes.c_void_p]
user32.SetTimer.restype = ctypes.c_size_t
user32.GetMessageW.argtypes = [ctypes.c_void_p, wt.HWND, wt.UINT, wt.UINT]
user32.GetMessageW.restype = ctypes.c_int
user32.TranslateMessage.argtypes = [ctypes.c_void_p]
user32.DispatchMessageW.argtypes = [ctypes.c_void_p]
user32.DispatchMessageW.restype = LRESULT
user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
user32.UpdateWindow.argtypes = [wt.HWND]
user32.PostQuitMessage.argtypes = [ctypes.c_int]
user32.DestroyWindow.argtypes = [wt.HWND]
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.IsWindowVisible.restype = wt.BOOL
user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.SetWindowTextW.argtypes = [wt.HWND, wt.LPCWSTR]
user32.GetSysColorBrush.argtypes = [ctypes.c_int]
user32.GetSysColorBrush.restype = wt.HBRUSH
user32.LoadCursorW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
user32.LoadCursorW.restype = wt.HANDLE
user32.LoadIconW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
user32.LoadIconW.restype = wt.HICON
user32.AdjustWindowRectEx.argtypes = [ctypes.POINTER(wt.RECT), wt.DWORD, wt.BOOL, wt.DWORD]
user32.SystemParametersInfoW.argtypes = [wt.UINT, wt.UINT, ctypes.c_void_p, wt.UINT]
user32.GetDC.argtypes = [wt.HWND]
user32.GetDC.restype = wt.HDC
user32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
user32.SetProcessDPIAware.argtypes = []
user32.SetProcessDPIAware.restype = wt.BOOL
user32.GetDpiForSystem.argtypes = []
user32.GetDpiForSystem.restype = wt.UINT
user32.MessageBoxW.argtypes = [wt.HWND, wt.LPCWSTR, wt.LPCWSTR, wt.UINT]

gdi32.CreateFontW.argtypes = [ctypes.c_int] * 5 + [wt.DWORD] * 8 + [wt.LPCWSTR]
gdi32.CreateFontW.restype = wt.HFONT
gdi32.SetTextColor.argtypes = [wt.HDC, wt.COLORREF]
gdi32.SetTextColor.restype = wt.COLORREF
gdi32.SetBkMode.argtypes = [wt.HDC, ctypes.c_int]
gdi32.GetDeviceCaps.argtypes = [wt.HDC, ctypes.c_int]

kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
kernel32.GetModuleHandleW.restype = wt.HMODULE

WS_OVERLAPPED = 0x00000000
WS_CAPTION = 0x00C00000
WS_SYSMENU = 0x00080000
WS_MINIMIZEBOX = 0x00020000
WS_CHILD = 0x40000000
WS_VISIBLE = 0x10000000
WS_TABSTOP = 0x00010000
WS_CLIPCHILDREN = 0x02000000
WS_EX_APPWINDOW = 0x00040000
BS_PUSHBUTTON = 0x00000000
SS_LEFT = 0x00000000
SS_NOPREFIX = 0x00000080
WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_COMMAND = 0x0111
WM_TIMER = 0x0113
WM_SETFONT = 0x0030
WM_CTLCOLORSTATIC = 0x0138
WM_ICONERASEBKGND = 0x0027
SW_SHOW = 5
SPI_GETWORKAREA = 0x0030
COLOR_WINDOW = 5
TRANSPARENT = 1
FW_NORMAL = 400
FW_SEMIBOLD = 600
DEFAULT_CHARSET = 1
CLEARTYPE_QUALITY = 5

R, G, B = 0, 1, 2


def rgb(r, g, b):
    return r | (g << 8) | (b << 16)


C_TITLE = rgb(17, 24, 39)
C_MUTED = rgb(107, 114, 128)
C_OK = rgb(22, 163, 74)
C_BAD = rgb(220, 38, 38)
C_WARN = rgb(180, 83, 9)
C_TEXT = rgb(55, 65, 81)

PAGES = [
    ("GitHub 首页", "https://github.com"),
    ("控制台", "https://github.com/dashboard"),
    ("新建仓库", "https://github.com/new"),
    ("通知", "https://github.com/notifications"),
    ("Issues", "https://github.com/issues"),
    ("Pull requests", "https://github.com/pulls"),
    ("安全与 2FA", "https://github.com/settings/security"),
    ("邮箱验证", "https://github.com/settings/emails"),
    ("访问令牌 Tokens", "https://github.com/settings/tokens"),
    ("个人设置", "https://github.com/settings/profile"),
]

PROBES = [
    ("github", "github.com", "https://github.com"),
    ("api", "api.github.com", "https://api.github.com"),
    ("assets", "静态资源", "https://github.githubassets.com/favicons/favicon.svg"),
]

state_lock = threading.Lock()
state = {"github": None, "api": None, "assets": None}
state_running = {"v": False}


def probe(url, timeout=7.0):
    t0 = time.perf_counter()
    req = urllib.request.Request(url, headers={"User-Agent": "GitHubQuickLauncher/1.0"})
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            resp.read(32)
        return True, int((time.perf_counter() - t0) * 1000)
    except Exception as exc:  # timeouts, TLS, DNS ...
        if isinstance(exc, TimeoutError) or "timed out" in str(exc).lower():
            return False, None
        return False, None


def run_checks(done_cb=None):
    with state_lock:
        if state_running["v"]:
            return
        state_running["v"] = True
        for k in state:
            state[k] = None
    os.environ.pop("HTTP_PROXY", None)
    os.environ.pop("HTTPS_PROXY", None)
    os.environ.pop("ALL_PROXY", None)
    os.environ.pop("http_proxy", None)
    os.environ.pop("https_proxy", None)
    os.environ.pop("all_proxy", None)

    def worker():
        try:
            results = {}
            for key, _label, url in PROBES:
                ok, ms = probe(url)
                results[key] = (ok, ms)
                with state_lock:
                    state[key] = (ok, ms)
            if done_cb:
                done_cb(results)
        finally:
            with state_lock:
                state_running["v"] = False

    threading.Thread(target=worker, daemon=True).start()


def main():
    selftest = "--selftest" in sys.argv
    out_path = None
    if selftest:
        i = sys.argv.index("--selftest")
        if len(sys.argv) > i + 1:
            out_path = sys.argv[i + 1]

    try:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            user32.SetProcessDPIAware()
        try:
            dpi = user32.GetDpiForSystem() or 96
        except Exception:
            dpi = 96
        scale = dpi / 96.0

        def S(v):
            return int(round(v * scale))

        hinst = kernel32.GetModuleHandleW(None)
        icur = user32.LoadCursorW(None, 32512)
        hicon = user32.LoadIconW(hinst, ctypes.c_void_p(1)) or user32.LoadIconW(None, 32512)

        class WNDCLASSW(ctypes.Structure):
            _fields_ = [
                ("style", wt.UINT), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON),
                ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH),
                ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR),
            ]

        class MSG(ctypes.Structure):
            _fields_ = [
                ("hwnd", wt.HWND), ("message", wt.UINT), ("wParam", ctypes.c_size_t),
                ("lParam", ctypes.c_ssize_t), ("time", wt.DWORD), ("pt", wt.POINT),
            ]

        W = 460
        H = 398
        style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX
        rc = wt.RECT(0, 0, S(W), S(H))
        user32.AdjustWindowRectEx(ctypes.byref(rc), style, False, 0)
        ww, wh = rc.right - rc.left, rc.bottom - rc.top
        wa = wt.RECT()
        user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(wa), 0)
        wx = wa.left + (wa.right - wa.left - ww) // 2
        wy = wa.top + (wa.bottom - wa.top - wh) // 2 - S(20)

        ctl_colors = {}
        ctl_texts = {}
        buttons = {}
        status_hwnds = {}
        hint_hwnd = [None]
        font_base = gdi32.CreateFontW(S(14), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0,
                                      CLEARTYPE_QUALITY, 0, "Microsoft YaHei UI")
        font_title = gdi32.CreateFontW(S(21), 0, 0, 0, FW_SEMIBOLD, 0, 0, 0, DEFAULT_CHARSET, 0, 0,
                                       CLEARTYPE_QUALITY, 0, "Microsoft YaHei UI")
        font_small = gdi32.CreateFontW(S(12), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0,
                                       CLEARTYPE_QUALITY, 0, "Microsoft YaHei UI")

        def add_static(text, x, y, w, h, font, color):
            hwnd = user32.CreateWindowExW(0, "STATIC", text, WS_CHILD | WS_VISIBLE | SS_LEFT | SS_NOPREFIX,
                                          S(x), S(y), S(w), S(h), hwnd_main, None, hinst, None)
            user32.SendMessageW(hwnd, WM_SETFONT, font, 1)
            ctl_colors[hwnd] = color
            return hwnd

        def add_button(text, x, y, w, h, cid, font):
            hwnd = user32.CreateWindowExW(0, "BUTTON", text,
                                          WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_PUSHBUTTON,
                                          S(x), S(y), S(w), S(h), hwnd_main, ctypes.c_void_p(cid), hinst, None)
            user32.SendMessageW(hwnd, WM_SETFONT, font, 1)
            return hwnd

        def on_command(cid):
            if cid == 900:
                run_checks()
                update_ui(force=True)
                return
            if cid in buttons:
                url = buttons[cid]
                try:
                    webbrowser.open(url)
                except Exception:
                    pass

        def update_ui(force=False):
            with state_lock:
                snap = dict(state)
            all_done = all(snap[k] is not None for k, _, _ in PROBES)
            for key, label, _url in PROBES:
                h = status_hwnds.get(key)
                if not h:
                    continue
                res = snap[key]
                if res is None:
                    text, color = "● %s 检测中…" % label, C_MUTED
                elif res[0]:
                    text, color = "● %s 正常 %d ms" % (label, res[1]), C_OK
                else:
                    text, color = "● %s 不通" % label, C_BAD
                ctl_colors[h] = color
                if force or ctl_texts.get(h) != text:
                    ctl_texts[h] = text
                    user32.SetWindowTextW(h, text)
            hh = hint_hwnd[0]
            if hh:
                github_ok = snap["github"] is not None and snap["github"][0]
                if not all_done:
                    text, color = "正在检测到 GitHub 的连通性…", C_MUTED
                elif github_ok:
                    text, color = "连通正常：点击上方按钮直接打开对应页面", C_OK
                else:
                    text, color = "github.com 不通：请切换网络（如手机热点）或开启代理后重试", C_WARN
                ctl_colors[hh] = color
                if force or ctl_texts.get(hh) != text:
                    ctl_texts[hh] = text
                    user32.SetWindowTextW(hh, text)

        def wndproc(hwnd, msg, wparam, lparam):
            try:
                if msg == WM_COMMAND:
                    cid = wparam & 0xFFFF
                    if (wparam >> 16) == 0:
                        on_command(cid)
                    return 0
                if msg == WM_TIMER:
                    update_ui()
                    return 0
                if msg == WM_CTLCOLORSTATIC:
                    hdc = wparam
                    ctl = lparam
                    gdi32.SetBkMode(hdc, TRANSPARENT)
                    gdi32.SetTextColor(hdc, ctl_colors.get(ctl, C_TEXT))
                    return user32.GetSysColorBrush(COLOR_WINDOW)
                if msg == WM_DESTROY:
                    user32.PostQuitMessage(0)
                    return 0
                if msg == WM_CLOSE:
                    user32.DestroyWindow(hwnd)
                    return 0
            except Exception:
                pass
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        wc = WNDCLASSW()
        wc.style = 0
        wc.lpfnWndProc = WNDPROC(wndproc)
        wc.cbClsExtra = 0
        wc.cbWndExtra = 0
        wc.hInstance = hinst
        wc.hIcon = hicon
        wc.hCursor = icur
        wc.hbrBackground = user32.GetSysColorBrush(COLOR_WINDOW)
        wc.lpszMenuName = None
        wc.lpszClassName = "GitHubQuickLauncherWnd"
        atom = user32.RegisterClassW(ctypes.byref(wc))
        if not atom:
            raise ctypes.WinError(ctypes.get_last_error())

        title = "GitHub 快启"
        hwnd_main = user32.CreateWindowExW(
            WS_EX_APPWINDOW, "GitHubQuickLauncherWnd", title,
            style | WS_CLIPCHILDREN, wx, wy, ww, wh, None, None, hinst, None)
        if not hwnd_main:
            raise ctypes.WinError(ctypes.get_last_error())

        add_static(title, 24, 14, 300, 32, font_title, C_TITLE)
        add_static("常用页面一键直达 · 启动自动检测连通性", 25, 50, 400, 20, font_small, C_MUTED)

        for i, (key, label, _url) in enumerate(PROBES):
            h = add_static("● %s 检测中…" % label, 24 + i * 140, 78, 138, 20, font_small, C_MUTED)
            status_hwnds[key] = h

        cid = 910
        for i, (text, url) in enumerate(PAGES):
            col = i % 2
            row = i // 2
            x = 24 + col * 214
            y = 106 + row * 46
            bh = add_button(text, x, y, 198, 36, cid, font_base)
            buttons[cid] = url
            cid += 1

        add_button("重新检测", 24, 346, 110, 34, 900, font_base)
        hint_hwnd[0] = add_static("正在检测到 GitHub 的连通性…", 148, 352, 290, 22, font_small, C_MUTED)

        user32.SetTimer(hwnd_main, 1, 150, None)

        user32.ShowWindow(hwnd_main, SW_SHOW)
        user32.UpdateWindow(hwnd_main)

        def finish_selftest(results):
            if not out_path:
                return
            try:
                lines = ["window_visible=%d" % (1 if user32.IsWindowVisible(hwnd_main) else 0)]
                wr = wt.RECT()
                user32.GetWindowRect(hwnd_main, ctypes.byref(wr))
                lines.append("window_rect=%d,%d,%d,%d" % (wr.left, wr.top, wr.right, wr.bottom))
                for k, _, _ in PROBES:
                    ok, ms = results[k]
                    lines.append("%s=%s,%s" % (k, "ok" if ok else "fail", ms))
                with open(out_path, "w", encoding="utf-8") as f:
                    f.write("\n".join(lines) + "\n")
            except Exception:
                pass
            user32.PostMessageW(hwnd_main, WM_CLOSE, 0, 0)

        run_checks(done_cb=finish_selftest)

        if selftest and out_path:
            def killer():
                time.sleep(14)
                try:
                    if not os.path.exists(out_path):
                        with open(out_path, "w", encoding="utf-8") as f:
                            f.write("selftest_timeout=1\n")
                except Exception:
                    pass
                user32.PostMessageW(hwnd_main, WM_CLOSE, 0, 0)
            threading.Thread(target=killer, daemon=True).start()

        msg = MSG()
        while True:
            ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if ret == 0 or ret == -1:
                break
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
    except Exception:
        tb = traceback.format_exc()
        if out_path:
            try:
                with open(out_path, "w", encoding="utf-8") as f:
                    f.write("error=1\n" + tb)
            except Exception:
                pass
        else:
            user32.MessageBoxW(None, "启动失败：\n" + tb[-600:], "GitHub 快启", 0x10)


if __name__ == "__main__":
    main()
