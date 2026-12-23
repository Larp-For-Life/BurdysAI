"""BURDYS, the LFL assistant."""
import ctypes
import os
import sys


def short_path(path):
    """Windows' short form of a path. Windows cannot load DLLs from very deeply nested folders."""
    if os.name != "nt" or not os.path.isdir(path):
        return path
    buf = ctypes.create_unicode_buffer(1024)
    n = ctypes.windll.kernel32.GetShortPathNameW("\\\\?\\" + os.path.abspath(path), buf, 1024)
    return buf.value.removeprefix("\\\\?\\") if 0 < n < 1024 else path


sys.path[:] = [short_path(p) if p.endswith("site-packages") else p for p in sys.path]
