"""Read-only Windows calls. Only asks for a program's name, path and windows."""
import ctypes
from ctypes import wintypes as W

k32, u32 = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("user32")

class Entry(ctypes.Structure):
    _fields_ = [("size", W.DWORD), ("usage", W.DWORD), ("pid", W.DWORD),
                ("heap", ctypes.c_size_t), ("module", W.DWORD), ("threads", W.DWORD),
                ("parent", W.DWORD), ("priority", W.LONG), ("flags", W.DWORD),
                ("exe", W.WCHAR * 260)]

k32.CreateToolhelp32Snapshot.restype = W.HANDLE
k32.CreateToolhelp32Snapshot.argtypes = [W.DWORD, W.DWORD]
k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [W.HANDLE, ctypes.POINTER(Entry)]
k32.CloseHandle.argtypes = [W.HANDLE]
u32.GetWindowThreadProcessId.argtypes = [W.HWND, ctypes.POINTER(W.DWORD)]
u32.IsWindowVisible.argtypes = [W.HWND]
ENUM = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
u32.EnumWindows.argtypes = [ENUM, W.LPARAM]
k32.OpenProcess.restype = W.HANDLE
k32.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
k32.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, ctypes.POINTER(W.DWORD)]
k32.CreateMutexW.restype = W.HANDLE
k32.CreateMutexW.argtypes = [ctypes.c_void_p, W.BOOL, W.LPCWSTR]

INVALID_HANDLE = W.HANDLE(-1).value

def processes():
    """{pid: lowercase exe name}"""
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == INVALID_HANDLE:
        return {}
    entry, found = Entry(), {}
    entry.size = ctypes.sizeof(Entry)
    try:
        ok = k32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            found[entry.pid] = entry.exe.lower()
            ok = k32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k32.CloseHandle(snap)
    return found

def path_of(pid):
    handle = k32.OpenProcess(0x1000, False, pid)  # limited query only
    if not handle:
        return ""
    size, buffer = W.DWORD(1024), ctypes.create_unicode_buffer(1024)
    ok = k32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size))
    k32.CloseHandle(handle)
    return buffer.value if ok else ""

def windowed():
    """[(exe, full path or "")] for programs that have a visible window."""
    names, pids = processes(), set()
    def visit(hwnd, _):
        if u32.IsWindowVisible(hwnd):
            pid = W.DWORD()
            u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            pids.add(pid.value)
        return True
    u32.EnumWindows(ENUM(visit), 0)
    return [(names[p], path_of(p)) for p in pids if p in names]

def single_instance():
    """False if PlayCard is already running (two copies would double count)."""
    k32.CreateMutexW(None, False, "PlayCardSingleInstance")
    return ctypes.get_last_error() != 183

def dpi_aware():
    try:
        ctypes.WinDLL("shcore").SetProcessDpiAwareness(1)
    except OSError:
        pass
